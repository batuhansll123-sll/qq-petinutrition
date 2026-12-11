"""Rastgele test senaryosu üretici.

Her senaryo, sitedeki formun bir kez doldurulmasıdır. Irk listesi ve protein
seçenekleri siteden canlı okunur (bkz. bot.read_site_options), böylece sitede
ırk eklenip çıkarıldığında senaryolar da kendiliğinden güncel kalır.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field

# Senaryo türleri ve varsayılan ağırlıkları (100 testte 35/20/15/15/15).
SCENARIO_TYPES = {
    "standart": ("Standart", 35),
    "alerji": ("Alerji / hassasiyet", 20),
    "protein": ("Protein tercihi", 15),
    "uc": ("Uç değer", 15),
    "celiskili": ("Çelişkili / zor", 15),
}

ALLERGY_LABELS = {
    "grainFree": "Tahılsız",
    "chickenFree": "Tavuksuz",
    "sensitiveStomach": "Hassas sindirim",
    "skinCoat": "Tüy-deri",
}
GOAL_LABELS = {
    "maintain": "Kilo koruma",
    "weight_loss": "Kilo verme",
    "weight_gain": "Kilo alma",
    "post_neutered": "Kısırlaştırma sonrası",
}
BCS_LABELS = {"underweight": "Zayıf", "ideal": "İdeal", "overweight": "Kilolu", "obese": "Obez"}
ACTIVITY_LABELS = {"low": "Düşük", "normal": "Normal", "high": "Yüksek"}
AGE_LABELS = {"kitten": "Yavru", "adult": "Yetişkin", "senior": "Yaşlı"}
GENDER_LABELS = {"female": "Dişi", "male": "Erkek"}
BAG_SIZES = [0.4, 1, 1.5, 2, 2.5, 3, 4, 5, 7, 10, 12, 15, 18, 20]

# Türe göre mantıklı protein tercihleri (Ton balığı yalnız kedide).
CAT_PROTEINS = ["Tavuk", "Hindi", "Somon", "Ton balığı", "Kuzu", "Sığır", "Ördek", "Balık", "Larva", "Tavşan"]
DOG_PROTEINS = ["Tavuk", "Hindi", "Somon", "Kuzu", "Sığır", "Ördek", "Geyik", "Balık", "Larva", "Tavşan"]


@dataclass
class Scenario:
    kind: str                     # SCENARIO_TYPES anahtarı
    name: str                     # "Sık görülen profil", "Tahılsız" ...
    species: str                  # cat | dog
    breed_id: str
    breed_name: str
    ideal_weight: float
    weight: float
    age: str                      # kitten | adult | senior
    gender: str                   # female | male
    neutered: str                 # yes | no
    goal: str                     # maintain | weight_loss | weight_gain | post_neutered
    bcs: str                      # site BCS'yi kilitlemezse seçilecek değer
    activity: str                 # low | normal | high
    bag: float
    proteins: list = field(default_factory=list)
    allergies: list = field(default_factory=list)   # ALLERGY_LABELS anahtarları
    contradiction: str = ""       # boş değilse girdi kendi içinde çelişkilidir

    @property
    def kind_label(self) -> str:
        return SCENARIO_TYPES[self.kind][0]


class ScenarioFactory:
    def __init__(self, breeds: dict, rng: random.Random):
        self.breeds = breeds      # {"cat": [{id,name,idealWeight,size}], "dog": [...]}
        self.rng = rng

    # ---------- yardımcılar ----------
    def pick_breed(self, species, size=None, ids=None, exclude_mix=False):
        pool = self.breeds[species]
        if ids:
            chosen = [b for b in pool if b["id"] in ids]
            pool = chosen or pool
        if size:
            sized = [b for b in pool if b.get("size") == size]
            pool = sized or pool
        if exclude_mix:
            pool = [b for b in pool if not b["id"].startswith("mix_")] or pool
        return self.rng.choice(pool)

    def weight_for(self, breed, age, factor=None):
        ideal = float(breed.get("idealWeight") or 4)
        r = self.rng
        if factor is None:
            factor = r.uniform(0.15, 0.6) if age == "kitten" else r.uniform(0.88, 1.12)
        return max(0.5, round(ideal * factor, 1))

    def base(self, kind, name, species=None, breed=None, age=None, **kw):
        r = self.rng
        species = species or r.choice(["cat", "dog"])
        breed = breed or self.pick_breed(species)
        age = age or r.choices(["adult", "kitten", "senior"], [60, 20, 20])[0]
        neutered = kw.pop("neutered", None) or ("no" if age == "kitten" else r.choice(["yes", "no"]))
        goal = kw.pop("goal", None) or ("post_neutered" if neutered == "yes" and r.random() < 0.25 else "maintain")
        weight = kw.pop("weight", None) or self.weight_for(breed, age, kw.pop("factor", None))
        bag = kw.pop("bag", None) or (r.choice([1, 1.5, 2, 3, 4]) if species == "cat" else r.choice([2.5, 3, 4, 7, 10, 12, 15]))
        return Scenario(
            kind=kind, name=name, species=species, breed_id=breed["id"], breed_name=breed["name"],
            ideal_weight=float(breed.get("idealWeight") or 0), weight=weight, age=age,
            gender=kw.pop("gender", None) or r.choice(["female", "male"]), neutered=neutered, goal=goal,
            bcs=kw.pop("bcs", None) or "ideal", activity=kw.pop("activity", None) or r.choice(["low", "normal", "normal", "high"]),
            bag=bag, **kw)

    # ---------- senaryo türleri ----------
    def standart(self):
        return self.base("standart", "Sık görülen profil")

    def alerji(self):
        keys = list(ALLERGY_LABELS)
        chosen = self.rng.sample(keys, self.rng.choice([1, 1, 2]))
        chosen.sort(key=keys.index)
        return self.base("alerji", " + ".join(ALLERGY_LABELS[k] for k in chosen), allergies=chosen)

    def protein(self):
        s = self.base("protein", "")
        protein = self.rng.choice(CAT_PROTEINS if s.species == "cat" else DOG_PROTEINS)
        s.proteins, s.name = [protein], f"Tercih: {protein}"
        return s

    def uc(self):
        r = self.rng
        templates = [
            ("En düşük kilo sınırı (0.5 kg)", lambda: self.base("uc", "", species="cat", age="kitten", weight=0.5, bag=1)),
            ("Çok küçük köpek (1 kg)", lambda: self.base("uc", "", species="dog", breed=self.pick_breed("dog", ids=["chihuahua", "pomeranian"]), age="adult", weight=1.0)),
            ("Gerçek dışı yüksek kilo (85 kg)", lambda: self.base("uc", "", species="dog", breed=self.pick_breed("dog", size="large", exclude_mix=True), age="adult", weight=85.0, bag=20)),
            ("Büyük ırk yavru (büyük ırk yavru maması beklenir)", lambda: self.base("uc", "", species="dog", breed=self.pick_breed("dog", size="large", exclude_mix=True), age="kitten")),
            ("Obez kedi", lambda: self.base("uc", "", species="cat", breed=self.pick_breed("cat", exclude_mix=True), age="adult", factor=1.45, bcs="obese", goal="weight_loss")),
            ("Obez büyük ırk köpek", lambda: self.base("uc", "", species="dog", breed=self.pick_breed("dog", size="large", exclude_mix=True), age="adult", factor=1.4, bcs="obese", goal="weight_loss")),
            ("Zayıf yetişkin kedi", lambda: self.base("uc", "", species="cat", breed=self.pick_breed("cat", exclude_mix=True), age="adult", factor=0.75, bcs="underweight", goal="weight_gain")),
            ("Zayıf ve çok aktif köpek", lambda: self.base("uc", "", species="dog", breed=self.pick_breed("dog", exclude_mix=True), age="adult", factor=0.78, bcs="underweight", activity="high", goal="weight_gain")),
            ("Yaşlı ve kilolu", lambda: self.base("uc", "", age="senior", factor=1.22, bcs="overweight", goal="weight_loss", activity="low")),
            ("Yaşlı küçük kedi", lambda: self.base("uc", "", species="cat", age="senior", factor=0.7)),
            ("Tüysüz ırk", lambda: self.base("uc", "", species="cat", breed=self.pick_breed("cat", ids=["sphynx"]))),
            ("İri ırk kedi", lambda: self.base("uc", "", species="cat", breed=self.pick_breed("cat", ids=["maine_coon", "norwegian", "siberian", "ragdoll"]), age="adult")),
            ("Melez köpek", lambda: self.base("uc", "", species="dog", breed=self.pick_breed("dog", ids=["mix_dog"]), weight=round(r.uniform(4, 40), 1))),
            ("Küçük ırk köpek", lambda: self.base("uc", "", species="dog", breed=self.pick_breed("dog", size="small"))),
            ("Melez yavru kedi", lambda: self.base("uc", "", species="cat", breed=self.pick_breed("cat", ids=["mix_cat"]), age="kitten", weight=round(r.uniform(0.6, 2.5), 1))),
        ]
        name, make = r.choice(templates)
        s = make()
        s.name = name
        return s

    def celiskili(self):
        r = self.rng
        T = []
        def add(name, contradiction, fn):
            T.append((name, contradiction, fn))
        add("Zayıf hayvana kilo verme hedefi", "Zayıf hayvana kilo verme hedefi seçildi",
            lambda: self.base("celiskili", "", age="adult", factor=0.75, bcs="underweight", goal="weight_loss"))
        add("Obez hayvana kilo alma hedefi", "Obez hayvana kilo alma hedefi seçildi",
            lambda: self.base("celiskili", "", age="adult", factor=1.45, bcs="obese", goal="weight_gain"))
        add("Yavruya kilo verme hedefi", "Büyüme dönemindeki yavruya kilo verme hedefi",
            lambda: self.base("celiskili", "", age="kitten", goal="weight_loss"))
        add("Kısırlaştırılmış yavru", "",
            lambda: self.base("celiskili", "", age="kitten", neutered="yes"))
        add("Kısır değil ama kısırlaştırma sonrası hedefi", "Kısır olmayan hayvana kısırlaştırma sonrası hedefi",
            lambda: self.base("celiskili", "", age="adult", neutered="no", goal="post_neutered"))
        add("Küçük kediye 20 kg paket", "Küçük kedi için çok büyük paket (bayatlama riski)",
            lambda: self.base("celiskili", "", species="cat", age="adult", bag=20))
        add("Büyük köpeğe 400 g paket", "Büyük köpek için çok küçük paket",
            lambda: self.base("celiskili", "", species="dog", breed=self.pick_breed("dog", size="large", exclude_mix=True), age="adult", bag=0.4))
        add("Tavuk alerjisi + tavuk tercihi", "Tavuksuz seçiliyken tavuk tercih edildi",
            lambda: self.base("celiskili", "", allergies=["chickenFree"], proteins=["Tavuk"]))
        add("Tavuksuz + diğer kümes hayvanı tercihi", "",
            lambda: self.base("celiskili", "", allergies=["chickenFree"], proteins=[r.choice(["Hindi", "Ördek"])]))
        add("Tahılsız + tavuksuz + böcek proteini", "",
            lambda: self.base("celiskili", "", allergies=["grainFree", "chickenFree"], proteins=["Larva"]))
        add("Tüm hassasiyetler + nadir protein", "",
            lambda: self.base("celiskili", "", allergies=list(ALLERGY_LABELS), proteins=[r.choice(["Tavşan", "Geyik", "Ördek"])]))
        add("Yavru + tahılsız + tavuksuz", "",
            lambda: self.base("celiskili", "", age="kitten", allergies=["grainFree", "chickenFree"]))
        add("Obez + çok aktif + kilo alma", "Obez ve çok aktif hayvana kilo alma hedefi",
            lambda: self.base("celiskili", "", age="adult", factor=1.45, bcs="obese", activity="high", goal="weight_gain"))
        add("Zayıf + tembel + kilo verme", "Zayıf hayvana kilo verme hedefi",
            lambda: self.base("celiskili", "", age="adult", factor=0.75, bcs="underweight", activity="low", goal="weight_loss"))
        add("Yaşlı + kilo alma + iki protein", "",
            lambda: self.base("celiskili", "", age="senior", goal="weight_gain", activity="low", proteins=r.sample(["Somon", "Kuzu", "Sığır", "Ördek"], 2)))
        name, contradiction, make = r.choice(T)
        s = make()
        s.name, s.contradiction = name, contradiction
        return s

    def make(self, kind):
        return getattr(self, kind)()


def parse_mix(text: str | None) -> dict:
    """'standart=40,alerji=20,...' biçimindeki karışımı okur."""
    weights = {k: w for k, (_, w) in SCENARIO_TYPES.items()}
    if not text:
        return weights
    weights = {k: 0 for k in SCENARIO_TYPES}
    for part in text.split(","):
        if not part.strip():
            continue
        key, _, value = part.partition("=")
        key = key.strip().lower()
        if key not in SCENARIO_TYPES:
            raise ValueError(f"Bilinmeyen senaryo türü: {key}. Geçerli: {', '.join(SCENARIO_TYPES)}")
        weights[key] = float(value or 1)
    if not sum(weights.values()):
        raise ValueError("Senaryo karışımında en az bir türün ağırlığı 0'dan büyük olmalı.")
    return weights


def distribute(count: int, weights: dict) -> dict:
    """Test sayısını ağırlıklara göre (en büyük kalan yöntemiyle) böler."""
    total = sum(weights.values())
    exact = {k: count * w / total for k, w in weights.items()}
    result = {k: int(v) for k, v in exact.items()}
    rest = count - sum(result.values())
    for k in sorted(exact, key=lambda k: exact[k] - result[k], reverse=True)[:rest]:
        result[k] += 1
    return result


def generate(count: int, breeds: dict, seed: int, mix: str | None = None) -> list[Scenario]:
    rng = random.Random(seed)
    factory = ScenarioFactory(breeds, rng)
    plan = distribute(count, parse_mix(mix))
    kinds = [k for k, n in plan.items() for _ in range(n)]
    rng.shuffle(kinds)
    return [factory.make(k) for k in kinds]
