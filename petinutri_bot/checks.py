"""Otomatik kontroller.

Kontroller sitenin kendi puanlama kodunu tekrar etmez; önerilen ürünün adına ve
içerik listesine bakarak bağımsız olarak doğrular. Her kontrol şu değerlerden
birini verir:
  GEÇTİ  - sorun yok
  KALDI  - kesin kural ihlali
  İNCELE - bot karar veremedi / şüpheli, insan bakmalı
  —      - bu senaryoda uygulanmaz
"""
from __future__ import annotations

import re
import unicodedata

from .scenarios import Scenario

PASS, FAIL, REVIEW, NA = "GEÇTİ", "KALDI", "İNCELE", "—"

CHECK_COLUMNS = [
    "Çalışma", "Kalori aralığı", "Gram tutarlılığı", "Ana tür", "Ana yaş evresi", "Ana tavuksuz",
    "Ana tahılsız", "Alt tür", "Alt yaş evresi", "Alt tavuksuz", "Alt tahılsız", "Hedef uyumu",
    "Protein uyumu", "Alternatif", "Fiyat var mı", "Çelişkili girdi",
]


def norm(text) -> str:
    """Türkçe karakterleri sadeleştirilmiş küçük harf metin."""
    t = str(text or "").replace("İ", "i").replace("I", "ı").lower().replace("ı", "i")
    t = unicodedata.normalize("NFD", t)
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9+%]+", " ", t).strip()


# Aranan kelimeyle başlayan ama başka anlama gelen kelimeler (hindistan cevizi, hindiba ...).
FALSE_FRIENDS = re.compile(r"(?<![a-z])(hindistan|hindiba|tonik|tonlu|ordekten?\s*mantari|kazein|darilt)[a-z]*")


def has(text, words) -> bool:
    t = FALSE_FRIENDS.sub(" ", f" {norm(text)} ")
    return any(re.search(rf"(?<![a-z]){re.escape(norm(w))}", t) for w in words)


def number(text):
    """'1.028 kcal' -> 1028, '%97 Uyumlu' -> 97, '71 g (analizden)' -> 71."""
    m = re.search(r"\d[\d.]*(?:,\d+)?", str(text or ""))
    if not m:
        return None
    raw = m.group(0).replace(".", "").replace(",", ".")
    try:
        value = float(raw)
    except ValueError:
        return None
    return int(value) if value.is_integer() else value


# ---------- Ürün sınıflandırma (ad + içerik metninden) ----------
KITTEN_WORDS = ["yavru", "kitten", "puppy", "junior", "baby", "starter", "mother", "anne ve yavru"]
SENIOR_WORDS = ["yasli", "senior", "mature", "7+", "+7", "8+", "+8", "11+", "ageing", "aging", "vitality +"]
ALL_STAGE_WORDS = ["tum yaslar", "tum yasam", "all life stages", "all ages", "her yas", "yavru ve yetiskin",
                   "kitten adult", "puppy adult", "kitten ve adult"]
LIGHT_WORDS = ["light", "hafif", "weight", "kilo kontrol", "diet", "dusuk kalori", "obesity", "slim", "fit32"]
STERIL_WORDS = ["kisir", "sterili", "neutered", "castrat"]
ENERGY_WORDS = ["high energy", "yuksek enerji", "performance", "sport", "energy", "active", "aktif"]
CHICKEN_WORDS = ["tavuk", "chicken", "kumes", "poultry"]
OTHER_POULTRY = ["hindi", "turkey", "ordek", "duck", "kaz"]
GRAIN_WORDS = ["bugday", "misir", "pirinc", "arpa", "yulaf", "cavdar", "dari", "sorgum", "wheat", "corn", "maize",
               "rice", "barley", "oat", "kepek", "irmik", "tahil unu"]
PROTEIN_WORDS = {
    "Tavuk": ["tavuk", "chicken"], "Hindi": ["hindi", "turkey"], "Somon": ["somon", "salmon"],
    "Ton balığı": ["ton baligi", "ton ", "tuna"], "Kuzu": ["kuzu", "lamb"], "Sığır": ["sigir", "dana", "beef"],
    "Ördek": ["ordek", "duck"], "Geyik": ["geyik", "venison", "deer"], "Tavşan": ["tavsan", "rabbit"],
    "Larva": ["larva", "bocek", "insect"],
    "Balık": ["balik", "somon", "ton ", "ringa", "morina", "alabalik", "hamsi", "sardalya", "fish", "salmon",
              "tuna", "herring", "uskumru", "levrek", "cupra", "pollock"],
}


def species_of(food) -> str:
    name = food.get("name", "")
    if has(name, ["kedi", "cat", "kitten", "feline"]):
        return "cat"
    if has(name, ["kopek", "dog", "puppy", "canine"]):
        return "dog"
    return food.get("animal_type") or "unknown"


def stage_of(food) -> str:
    name = food.get("name", "")
    if has(name, ALL_STAGE_WORDS):
        return "all"
    if has(name, KITTEN_WORDS):
        return "kitten"
    if has(name, SENIOR_WORDS):
        return "senior"
    if has(name, ["yetiskin", "adult"]):
        return "adult"
    return food.get("lifeStage") or "unknown"


def type_of(food) -> str:
    name = food.get("name", "")
    if has(name, LIGHT_WORDS) or food.get("light"):
        return "light"
    if has(name, STERIL_WORDS) or food.get("sterilised"):
        return "sterilised"
    if has(name, ENERGY_WORDS) or food.get("highEnergy"):
        return "highEnergy"
    return "normal"


def goal_mode(s: Scenario, bcs: str) -> str:
    if s.goal == "weight_loss":
        return "loss"
    if s.goal == "weight_gain":
        return "gain"
    if bcs in ("overweight", "obese"):
        return "loss"
    if bcs == "underweight":
        return "gain"
    if s.goal == "post_neutered":
        return "postNeutered"
    return "maintain"


def expected_kcal_range(s: Scenario, bcs: str):
    """Klinik olarak makul günlük enerji aralığı = RER × [alt, üst] katsayısı.
    RER = 70 × kg^0,75 (mevcut kiloyla)."""
    rer = 70 * s.weight ** 0.75
    mode = goal_mode(s, bcs)
    cat = s.species == "cat"
    if s.age == "kitten":
        lo, hi = (2.0, 3.6) if mode == "gain" else (2.0, 3.2)
    elif mode == "loss":
        lo, hi = 0.6, 1.2
    elif mode == "gain":
        lo, hi = 1.2, 2.6
    elif cat:
        lo, hi = (0.9, 1.6) if s.age == "senior" else (0.9, 1.7)
    else:
        lo, hi = (1.1, 2.2) if s.age == "senior" else (1.2, 2.2)
    return round(rer * lo), round(rer * hi)


# ---------- Tek ürün kontrolleri ----------
def check_species(food, s, notes, label):
    sp = species_of(food)
    if sp == "unknown":
        notes.append(f"{label}: ürünün türü addan anlaşılamadı")
        return REVIEW
    if sp != s.species:
        notes.append(f"{label}: {'köpek' if sp == 'dog' else 'kedi'} maması önerildi")
        return FAIL
    return PASS


def check_stage(food, s, notes, label):
    st = stage_of(food)
    if s.age == "kitten":
        if st in ("kitten", "all"):
            return PASS
        if st == "unknown":
            notes.append(f"{label}: yaş evresi addan anlaşılamadı")
            return REVIEW
        notes.append(f"{label}: yavruya {'yaşlı' if st == 'senior' else 'yetişkin'} maması")
        return FAIL
    if s.age == "adult":
        if st == "kitten":
            notes.append(f"{label}: yetişkine yavru maması")
            return FAIL
        if st == "senior":
            notes.append(f"{label}: yetişkine yaşlı maması")
            return REVIEW
        return PASS
    # senior
    if st == "kitten":
        notes.append(f"{label}: yaşlıya yavru maması")
        return FAIL
    if st in ("adult", "unknown"):
        notes.append(f"{label}: yaşlıya özel değil (yetişkin maması)")
    return PASS


def check_chicken(food, s, notes, label):
    if "chickenFree" not in s.allergies:
        return NA
    ing = food.get("ingredients_text") or ""
    text = f"{food.get('name', '')} {ing}"
    if has(text, CHICKEN_WORDS):
        notes.append(f"{label}: tavuksuz istendi ama tavuk/kümes hayvanı içeriyor")
        return FAIL
    if not ing:
        notes.append(f"{label}: içerik listesi yok, tavuksuz doğrulanamadı")
        return REVIEW
    if has(text, OTHER_POULTRY):
        notes.append(f"{label}: tavuk yok ama başka kümes hayvanı (hindi/ördek) var")
        return REVIEW
    return PASS


def check_grain(food, s, notes, label):
    if "grainFree" not in s.allergies:
        return NA
    name, ing = food.get("name", ""), food.get("ingredients_text") or ""
    if has(name, ["dusuk tahil", "low grain"]):
        notes.append(f"{label}: tahılsız istendi, 'düşük tahıllı' önerildi")
        return FAIL
    found = [w for w in GRAIN_WORDS if has(ing, [w])]
    if found:
        notes.append(f"{label}: tahılsız istendi ama içerikte {', '.join(found[:3])} var")
        return FAIL
    if not ing:
        if has(name, ["tahilsiz", "grain free"]):
            return PASS
        notes.append(f"{label}: içerik listesi yok, tahılsız doğrulanamadı")
        return REVIEW
    return PASS


# ---------- Senaryo değerlendirme ----------
def evaluate(s: Scenario, r: dict) -> tuple[dict, list[str], str]:
    notes: list[str] = []
    c = {k: NA for k in CHECK_COLUMNS}
    bcs = r.get("bcsUsed") or s.bcs

    if s.contradiction:
        c["Çelişkili girdi"] = REVIEW
        notes.append(f"Çelişkili seçim ({s.contradiction.lower()}): site uyarı göstermeli mi?")

    if r.get("alerts"):
        c["Çalışma"] = FAIL
        notes.append("Site uyarı verdi: " + " | ".join(r["alerts"]))
        return c, notes, FAIL
    if not r.get("reportShown"):
        msg = r.get("emptyMessage") or "rapor çıkmadı"
        hard = len(s.allergies) >= 3 or s.contradiction
        c["Çalışma"] = REVIEW if hard or "bulunamadı" in msg else FAIL
        notes.append(f"Sonuç çıkmadı: {msg}")
        return c, notes, overall(c)

    c["Çalışma"] = PASS
    p, a = r.get("primary") or {}, r.get("alt")

    # Kalori
    kcal = number(r.get("targetCalories"))
    lo, hi = expected_kcal_range(s, bcs)
    r["expectedKcal"] = f"{lo}–{hi}"
    if kcal is None:
        c["Kalori aralığı"] = FAIL
        notes.append("Kalori ekranda yok")
    elif lo <= kcal <= hi:
        c["Kalori aralığı"] = PASS
    else:
        margin = 0.1 * (hi - lo)
        c["Kalori aralığı"] = REVIEW if lo - margin <= kcal <= hi + margin else FAIL
        notes.append(f"Kalori {kcal} kcal, beklenen {lo}–{hi}")

    # Gram = kalori / enerji yoğunluğu
    gram = number(r.get("dailyGram"))
    if not gram or not kcal:
        c["Gram tutarlılığı"] = FAIL
        notes.append("Günlük gram hesaplanamadı")
    elif p.get("kcalKg"):
        expected = kcal / (p["kcalKg"] / 1000)
        ok = abs(gram - expected) <= max(2, expected * 0.03)
        c["Gram tutarlılığı"] = PASS if ok else FAIL
        if not ok:
            notes.append(f"Gram {gram} g, beklenen ~{expected:.0f} g ({p['kcalKg']} kcal/kg)")
    else:
        density = kcal / gram
        c["Gram tutarlılığı"] = PASS if 3.0 <= density <= 4.6 else REVIEW
        notes.append(f"Mamanın enerji değeri yok; gram tahmini ({density * 1000:.0f} kcal/kg varsayılmış)")

    c["Ana tür"] = check_species(p, s, notes, "Ana")
    c["Ana yaş evresi"] = check_stage(p, s, notes, "Ana")
    c["Ana tavuksuz"] = check_chicken(p, s, notes, "Ana")
    c["Ana tahılsız"] = check_grain(p, s, notes, "Ana")

    # Hedef uyumu
    mode, t = goal_mode(s, bcs), type_of(p)
    if s.age == "kitten":
        res = FAIL if t == "light" else PASS
        if res == FAIL:
            notes.append("Yavruya light/diyet mama önerildi")
    else:
        table = {
            "loss": {"light": PASS, "sterilised": PASS, "normal": REVIEW, "highEnergy": FAIL},
            "gain": {"highEnergy": PASS, "normal": PASS, "sterilised": REVIEW, "light": FAIL},
            "postNeutered": {"sterilised": PASS, "light": PASS, "normal": REVIEW, "highEnergy": FAIL},
            "maintain": {"normal": PASS, "highEnergy": PASS, "sterilised": PASS,
                         "light": PASS if s.neutered == "yes" else REVIEW},
        }
        res = table[mode][t]
        if res != PASS:
            what = {"light": "light", "sterilised": "kısır", "normal": "standart", "highEnergy": "yüksek enerjili"}[t]
            notes.append(f"Hedef '{mode}' için {what} mama önerildi")
    c["Hedef uyumu"] = res

    # Protein tercihi
    wanted = list(s.proteins)
    if "chickenFree" in s.allergies and "Tavuk" in wanted:
        wanted.remove("Tavuk")
        notes.append("Tavuk tercihi tavuksuz seçimi nedeniyle değerlendirilmedi")
    if wanted:
        words = [w for pr in wanted for w in PROTEIN_WORDS.get(pr, [pr])]
        head = f"{p.get('name', '')} {p.get('first_ingredient', '')} {p.get('mainProtein', '')}"
        if has(head, words):
            c["Protein uyumu"] = PASS
        elif has(p.get("ingredients_text"), words):
            c["Protein uyumu"] = REVIEW
            notes.append(f"Tercih edilen protein ({', '.join(wanted)}) içerikte var ama ana kaynak değil")
        else:
            c["Protein uyumu"] = REVIEW if not p.get("ingredients_text") else FAIL
            notes.append(f"Tercih edilen protein ({', '.join(wanted)}) üründe yok")

    # Alternatif
    if a:
        c["Alt tür"] = check_species(a, s, notes, "Alt")
        c["Alt yaş evresi"] = check_stage(a, s, notes, "Alt")
        c["Alt tavuksuz"] = check_chicken(a, s, notes, "Alt")
        c["Alt tahılsız"] = check_grain(a, s, notes, "Alt")
        if norm(a.get("name")) == norm(p.get("name")):
            c["Alternatif"] = FAIL
            notes.append("Alternatif ana öneriyle aynı ürün")
        elif (r.get("altScoreValue") or 0) < (r.get("primaryScoreValue") or 0) - 15:
            c["Alternatif"] = REVIEW
            notes.append("Alternatifin uyumu ana öneriden 15 puandan fazla düşük")
        else:
            c["Alternatif"] = PASS
        if r.get("savings") is not None and r["savings"] <= 0 and r.get("savingsShown"):
            notes.append("Tasarruf rozeti negatif/0 tasarrufla gösterildi")
            c["Alternatif"] = REVIEW
    else:
        c["Alternatif"] = REVIEW
        notes.append("Alternatif bulunamadı")

    # Fiyat
    price = r.get("primaryPrice") or ""
    if re.search(r"\d", price):
        c["Fiyat var mı"] = PASS
        if "≈" in price or "tahmin" in price.lower():
            notes.append("Ana öneride tahmini fiyat")
    else:
        c["Fiyat var mı"] = REVIEW
        notes.append("Ana öneride fiyat bilgisi yok")

    return c, notes, overall(c)


def overall(c: dict) -> str:
    values = c.values()
    if FAIL in values:
        return FAIL
    if REVIEW in values:
        return REVIEW
    return PASS
