"""Sonuçları örnek rapordaki düzende Excel'e yazar.

Sayfalar: Özet (formüllü), Testler, İçerikler, Rehber.
Özet sayfası formüllerle hesaplandığı için "Senin değerlendirmen" sütunlarını
doldurdukça (alaka puanı vb.) özet kendiliğinden güncellenir.
"""
from __future__ import annotations

from openpyxl import Workbook
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from .checks import CHECK_COLUMNS
from .scenarios import SCENARIO_TYPES

HEAD_FILL = PatternFill("solid", fgColor="214D65")
HEAD_FONT = Font(bold=True, color="FFFFFF")
GROUP_FILLS = {
    "in": PatternFill("solid", fgColor="DCE6F1"),
    "out": PatternFill("solid", fgColor="E2EFDA"),
    "chk": PatternFill("solid", fgColor="FFF2CC"),
    "you": PatternFill("solid", fgColor="FCE4D6"),
}
INPUT_COLS = ["Test ID", "Senaryo türü", "Senaryo", "Tür", "Irk", "Kilo (kg)", "Yaş evresi", "Cinsiyet", "Kısır",
              "Hedef", "BCS (kullanılan)", "Aktivite", "Protein tercihi", "Hassasiyet", "Paket (kg)"]
OUTPUT_COLS = ["Kalori (kcal)", "Beklenen kalori", "Günlük gram", "Öneri marka", "Öneri ürün", "Uyum %", "Fiyat",
               "İlk içerik", "Alternatif marka", "Alternatif ürün", "Alt. uyum %", "Aylık tasarruf (TL)"]
RESULT_COLS = ["Otomatik sonuç", "Bot notları"]
YOU_COLS = ["Alaka puanı (0–3)", "Hata türü", "Senin notun"]
ALL_COLS = INPUT_COLS + OUTPUT_COLS + CHECK_COLUMNS + RESULT_COLS + YOU_COLS
WIDTHS = {"Test ID": 10, "Senaryo türü": 22, "Senaryo": 31, "Irk": 22, "Hedef": 20, "BCS (kullanılan)": 16,
          "Protein tercihi": 17, "Hassasiyet": 22, "Öneri ürün": 40, "Alternatif ürün": 36, "İlk içerik": 24,
          "Öneri marka": 15, "Alternatif marka": 16, "Fiyat": 16, "Bot notları": 60, "Senin notun": 34,
          "Alaka puanı (0–3)": 16, "Hata türü": 18, "Beklenen kalori": 15, "Aylık tasarruf (TL)": 18}
ERROR_TYPES = ["Yok", "Yanlış tür", "Yanlış yaş evresi", "Alerjen var", "Tahıl var", "Hedefe uygun değil",
               "Protein uyumsuz", "Alternatif zayıf", "Fiyat hatası", "Kalori hatası", "Sonuç çıkmadı",
               "Veri eksik", "Mantık hatası", "Diğer"]


def col(name: str) -> str:
    return get_column_letter(ALL_COLS.index(name) + 1)


def write_report(path: str, rows: list[dict], meta: dict) -> None:
    from .checks import number
    from .scenarios import ACTIVITY_LABELS, AGE_LABELS, ALLERGY_LABELS, BCS_LABELS, GENDER_LABELS, GOAL_LABELS

    wb = Workbook()
    summary = wb.active
    summary.title = "Özet"
    tests = wb.create_sheet("Testler")
    contents = wb.create_sheet("İçerikler")
    guide = wb.create_sheet("Rehber")

    n = len(rows)
    first, last = 3, max(3, n + 2)

    # ---------------- Testler ----------------
    groups = [("GİRDİLER (botun seçtikleri)", INPUT_COLS[0], "in"), ("ÇIKTILAR (sitenin önerisi)", OUTPUT_COLS[0], "out"),
              ("OTOMATİK KONTROLLER", CHECK_COLUMNS[0], "chk"), ("SENİN DEĞERLENDİRMEN", YOU_COLS[0], "you")]
    for title, start, key in groups:
        cell = tests[f"{col(start)}1"]
        cell.value, cell.font, cell.fill = title, Font(bold=True), GROUP_FILLS[key]
    spans = [(INPUT_COLS, "in"), (OUTPUT_COLS, "out"), (CHECK_COLUMNS + RESULT_COLS, "chk"), (YOU_COLS, "you")]
    for names, key in spans:
        for name in names:
            tests[f"{col(name)}1"].fill = GROUP_FILLS[key]
    for i, name in enumerate(ALL_COLS, 1):
        cell = tests.cell(row=2, column=i, value=name)
        cell.font, cell.fill = HEAD_FONT, HEAD_FILL
        cell.alignment = Alignment(wrap_text=True, vertical="center")
        tests.column_dimensions[get_column_letter(i)].width = WIDTHS.get(name, 13 if name in CHECK_COLUMNS else 11)
    tests.row_dimensions[2].height = 32

    for idx, row in enumerate(rows):
        s, r, checks = row["scenario"], row["result"], row["checks"]
        p, a = r.get("primary") or {}, r.get("alt") or {}
        bcs = r.get("bcsUsed") or s.bcs
        values = {
            "Test ID": row["id"], "Senaryo türü": s.kind_label, "Senaryo": s.name,
            "Tür": "Kedi" if s.species == "cat" else "Köpek", "Irk": s.breed_name, "Kilo (kg)": s.weight,
            "Yaş evresi": AGE_LABELS[s.age], "Cinsiyet": GENDER_LABELS[s.gender],
            "Kısır": "Evet" if s.neutered == "yes" else "Hayır", "Hedef": GOAL_LABELS[s.goal],
            "BCS (kullanılan)": BCS_LABELS.get(bcs, bcs) + (" (oto)" if r.get("bcsAuto") else ""),
            "Aktivite": ACTIVITY_LABELS[s.activity], "Protein tercihi": ", ".join(s.proteins) or "—",
            "Hassasiyet": " + ".join(ALLERGY_LABELS[k] for k in s.allergies) or "Yok", "Paket (kg)": s.bag,
        }
        if r.get("reportShown"):
            alt_ok = bool(r.get("alt"))
            values.update({
                "Kalori (kcal)": number(r.get("targetCalories")), "Beklenen kalori": r.get("expectedKcal", ""),
                "Günlük gram": number(r.get("dailyGram")), "Öneri marka": r.get("primaryBrand"),
                "Öneri ürün": r.get("primaryName"), "Uyum %": number(r.get("matchScore")),
                "Fiyat": r.get("primaryPrice"), "İlk içerik": r.get("firstIngredient"),
                "Alternatif marka": r.get("altBrand") if alt_ok else "—",
                "Alternatif ürün": r.get("altName") if alt_ok else "—",
                "Alt. uyum %": r.get("altScoreValue") if alt_ok else None,
                "Aylık tasarruf (TL)": round(r["savings"]) if r.get("savings") is not None and r["savings"] > 0 else None,
            })
        values.update(checks)
        values["Otomatik sonuç"] = row["overall"]
        values["Bot notları"] = "; ".join(row["notes"])
        rr = first + idx
        for i, name in enumerate(ALL_COLS, 1):
            if name in values and values[name] not in (None, ""):
                tests.cell(row=rr, column=i, value=values[name])
        contents.append([row["id"], p.get("name") or "—", p.get("ingredients_text") or "—",
                         a.get("name") or "—", a.get("ingredients_text") or "—"])

    tests.freeze_panes = "D3"
    tests.auto_filter.ref = f"A2:{col(ALL_COLS[-1])}{last}"
    chk_range = f"{col(CHECK_COLUMNS[0])}{first}:{col('Otomatik sonuç')}{last}"
    top_left = f"{col(CHECK_COLUMNS[0])}{first}"
    for value, color in (("GEÇTİ", "C6EFCE"), ("KALDI", "FFC7CE"), ("İNCELE", "FFEB9C")):
        tests.conditional_formatting.add(chk_range, FormulaRule(formula=[f'{top_left}="{value}"'],
                                                                fill=PatternFill("solid", bgColor=color)))
    score_dv = DataValidation(type="list", formula1='"0,1,2,3"', allow_blank=True)
    score_dv.add(f"{col('Alaka puanı (0–3)')}{first}:{col('Alaka puanı (0–3)')}{last}")
    err_dv = DataValidation(type="list", formula1=f"=Rehber!$A$15:$A${14 + len(ERROR_TYPES)}", allow_blank=True)
    err_dv.add(f"{col('Hata türü')}{first}:{col('Hata türü')}{last}")
    tests.add_data_validation(score_dv)
    tests.add_data_validation(err_dv)

    # ---------------- İçerikler ----------------
    contents.insert_rows(1)
    for i, name in enumerate(["Test ID", "Öneri ürün", "Öneri içerik listesi", "Alternatif ürün", "Alternatif içerik listesi"], 1):
        cell = contents.cell(row=1, column=i, value=name)
        cell.font, cell.fill = HEAD_FONT, HEAD_FILL
    for letter, width in zip("ABCDE", (9, 36, 90, 36, 90)):
        contents.column_dimensions[letter].width = width

    # ---------------- Özet ----------------
    def rng(name):
        return f"Testler!{col(name)}{first}:{col(name)}{last}"

    summary["A1"], summary["A1"].font = "PetiNutrition test özeti", Font(bold=True, size=14)
    summary["A2"] = (f"Tarih: {meta['date']} | Site: {meta['url']} | Seed: {meta['seed']} | "
                     f"Mama profili: {meta['foods']} | Bot v{meta['version']}")
    res, score = rng("Otomatik sonuç"), rng("Alaka puanı (0–3)")
    lines = [
        (4, "Toplam test", f"=COUNTA(Testler!A{first}:A{last})", None),
        (5, "Otomatik GEÇTİ", f'=COUNTIF({res},"GEÇTİ")', None),
        (6, "Otomatik KALDI", f'=COUNTIF({res},"KALDI")', None),
        (7, "Otomatik İNCELE", f'=COUNTIF({res},"İNCELE")', None),
        (8, "Geçme oranı", "=IF(B4=0,0,B5/B4)", "0%"),
        (10, "Puanladığın test", f"=COUNT({score})", None),
        (11, "Ortalama alaka puanı (0–3)", f'=IF(B10=0,"",AVERAGE({score}))', "0.00"),
        (12, "Precision@1 (puanı 2 ve üstü)", f'=IF(B10=0,"",COUNTIF({score},">=2")/B10)', "0%"),
    ]
    for r_, label, formula, fmt in lines:
        summary[f"A{r_}"] = label
        summary[f"B{r_}"] = formula
        if fmt:
            summary[f"B{r_}"].number_format = fmt

    def header(row, labels):
        for i, label in enumerate(labels):
            cell = summary.cell(row=row, column=1 + i, value=label)
            cell.font, cell.fill = HEAD_FONT, HEAD_FILL

    summary["A14"], summary["A14"].font = "Kontrol bazında", Font(bold=True)
    header(15, ["Kontrol", "GEÇTİ", "KALDI", "İNCELE", "Uygulanmadı (—)"])
    for i, name in enumerate(CHECK_COLUMNS):
        r_ = 16 + i
        summary[f"A{r_}"] = name
        for letter, value in zip("BCDE", ("GEÇTİ", "KALDI", "İNCELE", "—")):
            summary[f"{letter}{r_}"] = f'=COUNTIF({rng(name)},"{value}")'
    start = 16 + len(CHECK_COLUMNS) + 1
    summary[f"A{start}"], summary[f"A{start}"].font = "Senaryo türüne göre", Font(bold=True)
    header(start + 1, ["Senaryo türü", "Test", "GEÇTİ", "KALDI", "İNCELE"])
    kind = rng("Senaryo türü")
    for i, (label, _) in enumerate(SCENARIO_TYPES.values()):
        r_ = start + 2 + i
        summary[f"A{r_}"] = label
        summary[f"B{r_}"] = f"=COUNTIF({kind},A{r_})"
        for letter, value in zip("CDE", ("GEÇTİ", "KALDI", "İNCELE")):
            summary[f"{letter}{r_}"] = f'=COUNTIFS({kind},A{r_},{res},"{value}")'
    summary.column_dimensions["A"].width = 34
    for letter in "BCDE":
        summary.column_dimensions[letter].width = 16

    # ---------------- Rehber ----------------
    guide_rows = [
        ("Alaka puanı (Senin değerlendirmen sütunu)", None, True),
        ("3", "Tam uygun: tür, yaş, hedef, hassasiyet ve protein tercihi karşılanıyor.", False),
        ("2", "Kısmen uygun: temel kriterler doğru, bir tercih (ör. protein) tam karşılanmıyor.", False),
        ("1", "Zayıf: kullanılabilir ama önemli bir kriter (hedef, beden) zayıf.", False),
        ("0", "Uygunsuz: yanlış tür/yaş, alerjen içeriyor ya da hedefe ters.", False),
        (None, None, False),
        ("Otomatik sonuçlar", None, True),
        ("GEÇTİ", "Kontrol sorunsuz.", False),
        ("KALDI", "Kesin hata: kural ihlali bulundu (notlarda sebebi yazar).", False),
        ("İNCELE", "Bot karar veremedi ya da şüpheli; sen bak.", False),
        ("—", "Bu senaryoda uygulanmayan kontrol.", False),
        (None, None, False),
        ("Hata türleri (açılır liste)", None, True),
    ]
    for i, (a_, b_, bold) in enumerate(guide_rows, 1):
        if a_ is not None:
            guide.cell(row=i, column=1, value=a_).font = Font(bold=bold)
        if b_ is not None:
            guide.cell(row=i, column=2, value=b_)
    for i, err in enumerate(ERROR_TYPES):
        guide.cell(row=15 + i, column=1, value=err)
    guide.column_dimensions["A"].width = 44
    guide.column_dimensions["B"].width = 90

    wb.save(path)
