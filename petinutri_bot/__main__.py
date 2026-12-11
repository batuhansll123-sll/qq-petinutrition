"""Komut satırı: python -m petinutri_bot --count 50"""
from __future__ import annotations

import argparse
import os
import random
import sys
import time
from datetime import datetime
from zoneinfo import ZoneInfo

from . import __version__
from .checks import evaluate
from .excel import write_report
from .scenarios import SCENARIO_TYPES, generate
from .site import SITE_URL, SiteRunner


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="petinutri_bot", description="PetiNutrition rastgele senaryo test botu")
    ap.add_argument("-n", "--count", type=int, default=50, help="Kaç rastgele sorgu çalışsın (varsayılan 50)")
    ap.add_argument("--seed", type=int, default=None, help="Aynı senaryoları tekrar üretmek için sayı (boşsa rastgele)")
    ap.add_argument("--mix", default=None,
                    help="Senaryo karışımı, ör. 'standart=40,alerji=20,protein=15,uc=15,celiskili=10'. "
                         f"Türler: {', '.join(SCENARIO_TYPES)}. Varsayılan 35/20/15/15/15.")
    ap.add_argument("--url", default=SITE_URL, help="Test edilecek site adresi")
    ap.add_argument("-o", "--output", default=None, help="Excel dosya yolu (varsayılan reports/petinutri_test_<tarih>.xlsx)")
    args = ap.parse_args(argv)
    if not 1 <= args.count <= 2000:
        ap.error("--count 1 ile 2000 arasında olmalı")

    seed = args.seed if args.seed is not None else random.randint(1, 99999)
    now = datetime.now(ZoneInfo("Europe/Istanbul"))
    out = args.output or os.path.join("reports", f"petinutri_test_{now:%Y%m%d_%H%M}.xlsx")
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)

    print(f"Site açılıyor: {args.url}", flush=True)
    t0 = time.time()
    rows = []
    with SiteRunner(args.url) as site:
        info = site.site_info()
        print(f"{info['status']} · {info['foods']} mama profili · seed {seed}", flush=True)
        scenarios = generate(args.count, info["breeds"], seed, args.mix)
        for i, s in enumerate(scenarios, 1):
            tid = f"T{i:03d}"
            try:
                result = site.run(s)
            except Exception as exc:  # bir test takılsa da diğerleri sürsün
                result = {"reportShown": False, "emptyMessage": "", "alerts": [f"Bot hatası: {exc}"]}
            checks, notes, overall = evaluate(s, result)
            rows.append({"id": tid, "scenario": s, "result": result, "checks": checks, "notes": notes, "overall": overall})
            print(f"  {tid} {overall:7} {s.kind_label} · {s.name} → {result.get('primaryName') or '-'}", flush=True)

    meta = {"date": now.strftime("%d.%m.%Y %H:%M"), "url": args.url, "seed": seed,
            "foods": info["foods"], "version": __version__}
    write_report(out, rows, meta)
    counts = {k: sum(r["overall"] == k for r in rows) for k in ("GEÇTİ", "KALDI", "İNCELE")}
    print(f"\n{len(rows)} test · GEÇTİ {counts['GEÇTİ']} · KALDI {counts['KALDI']} · İNCELE {counts['İNCELE']}"
          f" · {time.time() - t0:.0f} sn")
    print(f"Excel: {out}")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write(f"### PetiNutrition test raporu\n\n| Test | GEÇTİ | KALDI | İNCELE | Seed |\n|---|---|---|---|---|\n"
                    f"| {len(rows)} | {counts['GEÇTİ']} | {counts['KALDI']} | {counts['İNCELE']} | {seed} |\n\n"
                    f"Excel dosyası bu çalışmanın **Artifacts** bölümünde.\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
