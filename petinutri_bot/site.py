"""Siteyi gerçek bir tarayıcıda (Playwright / Chromium) açıp formu doldurur ve
raporu okur. Öneri hesabı sitenin kendi kodunda yapılır; bot yalnızca kullanıcı
gibi formu doldurur, "Rapor oluştur"a basar ve ekrana çıkanı okur.
"""
from __future__ import annotations

import os
from dataclasses import asdict

from playwright.sync_api import sync_playwright

from .scenarios import Scenario

SITE_URL = "https://petinutrition.netlify.app/"

# Formu kullanıcı gibi doldurur: değerleri yazar, sitenin kendi change/input
# olaylarını tetikler (BCS otomatik kilitlenmesi vb. böylece aynen çalışır).
FILL_JS = r"""
(s) => {
  resetForm();
  const fire = (el, type='change') => el.dispatchEvent(new Event(type, {bubbles:true}));
  const radio = document.querySelector(`input[name="species"][value="${s.species}"]`);
  radio.checked = true; fire(radio);
  const set = (id, value, type='change') => { const el = document.getElementById(id); el.value = String(value); fire(el, type); return el; };
  set('breed', s.breed_id);
  set('weight', s.weight, 'input');
  set('ageStage', s.age);
  set('gender', s.gender);
  set('neutered', s.neutered);
  set('goal', s.goal);
  const bcs = document.getElementById('bcs');
  const bcsAuto = bcs.disabled && bcs.dataset.auto === '1';
  if (!bcsAuto) set('bcs', s.bcs);
  set('activity', s.activity);
  if (!s.allergies.length) {
    const none = document.getElementById('noAllergy'); none.checked = true; fire(none);
  } else {
    for (const id of s.allergies) { const el = document.getElementById(id); el.checked = true; fire(el); }
  }
  document.querySelectorAll('input[name="protein"]').forEach(cb => { cb.checked = s.proteins.includes(cb.value); });
  const bagOpt = [...document.getElementById('bagSize').options].find(o => o.value && parseFloat(o.value) === s.bag);
  set('bagSize', bagOpt ? bagOpt.value : s.bag);
  return {bcsAuto, bcsValue: bcs.value};
}
"""

READ_JS = r"""
() => {
  const txt = id => (document.getElementById(id)?.textContent || '').trim();
  const visible = id => { const el = document.getElementById(id); return !!el && !el.classList.contains('hidden'); };
  const pick = f => f ? {
    brand: f.brand, name: f.name, animal_type: f.animal_type, lifeStage: f.lifeStage,
    light: !!f.light, sterilised: !!f.sterilised, highEnergy: !!f.highEnergy,
    grainFree: f.grainFree, chickenFree: f.chickenFree, mainProtein: f.mainProtein,
    proteins: f.proteins || [], kcalKg: f.kcalKg || null, kcalSource: f.kcalSource || '',
    first_ingredient: f.first_ingredient || '', ingredients_text: f.ingredients_text || '',
    pricePerKg: f.pricePerKg || null, hasContent: !!f.hasContent, id: f.id
  } : null;
  const tier = currentAlternativeTier ? alternativeTiers[currentAlternativeTier] : null;
  return {
    reportShown: visible('reportContent'),
    emptyMessage: visible('emptyReportState') ? (document.querySelector('#emptyReportState p')?.textContent || '').trim() : '',
    targetCalories: txt('targetCalories'),
    dailyGram: txt('dailyGram'),
    matchScore: txt('matchScoreBadge'),
    primaryBrand: txt('primaryFoodBrand'),
    primaryName: txt('primaryFoodName'),
    primaryPrice: txt('primaryPrice'),
    monthlyCost: txt('monthlyCost'),
    firstIngredient: txt('firstIngredientText'),
    ingredients: txt('ingredientsText'),
    altBrand: txt('altFoodBrand'),
    altName: txt('altFoodName'),
    altScore: txt('altScore'),
    altPrice: txt('altPrice'),
    altFirstIngredient: txt('altFirstIngredient'),
    altIngredients: txt('altIngredientsText'),
    altTier: currentAlternativeTier || '',
    savingsShown: visible('savingsBadge'),
    savingsText: txt('monthlySavingsText'),
    savings: tier && tier.savings != null ? tier.savings : null,
    altScoreValue: tier ? tier.score : null,
    primaryScoreValue: typeof currentRecommendedScore === 'number' ? currentRecommendedScore : null,
    primary: pick(currentRecommendedFood),
    alt: pick(tier?.food),
    bcsUsed: document.getElementById('bcs').value,
  };
}
"""


class SiteRunner:
    def __init__(self, url: str = SITE_URL, headless: bool = True):
        self.url = url
        self.headless = headless

    def __enter__(self):
        self._pw = sync_playwright().start()
        exe = os.environ.get("CHROMIUM_PATH") or None
        self.browser = self._pw.chromium.launch(headless=self.headless, executable_path=exe)
        self.page = self.browser.new_page(locale="tr-TR", viewport={"width": 1400, "height": 1000})
        self.alerts = []
        self.page.on("dialog", lambda d: (self.alerts.append(d.message), d.dismiss()))
        # Görsel kaynaklar sonuçları etkilemez; atlamak testleri hızlandırır.
        self.page.route("**/*", lambda route: route.abort()
                        if route.request.resource_type in ("image", "font", "media") else route.continue_())
        self.page.goto(self.url, wait_until="domcontentloaded", timeout=90_000)
        self.page.wait_for_function("typeof databaseReady !== 'undefined' && databaseReady === true", timeout=120_000)
        return self

    def __exit__(self, *exc):
        self.browser.close()
        self._pw.stop()

    def site_info(self) -> dict:
        return self.page.evaluate("""() => ({
            foods: foodsData.length,
            status: document.getElementById('dbStatus')?.textContent || '',
            breeds: breedsData,
            proteins: [...document.querySelectorAll('input[name="protein"]')].map(c => c.value)
        })""")

    def run(self, scenario: Scenario) -> dict:
        self.alerts.clear()
        fill = self.page.evaluate(FILL_JS, asdict(scenario))
        # Kullanıcı gibi formu gönder (sitenin "Rapor Oluştur" düğmesiyle aynı yol).
        self.page.evaluate("document.getElementById('petForm').requestSubmit()")
        self.page.wait_for_function("""() => {
            const hidden = id => document.getElementById(id).classList.contains('hidden');
            return hidden('loadingState') && (!hidden('reportContent') || !hidden('emptyReportState'));
        }""", timeout=30_000)
        result = self.page.evaluate(READ_JS)
        result.update(bcsAuto=fill["bcsAuto"], alerts=list(self.alerts))
        return result
