# PetiNutrition test botu

[petinutrition.netlify.app](https://petinutrition.netlify.app/) için rastgele senaryo üreten,
her senaryoyu siteye gerçek bir tarayıcıyla sorduran ve sonuçları **Excel** raporuna yazan bot.

Bot, kullanıcı gibi formu doldurur ve "Rapor oluştur"a basar. Öneriyi sitenin kendi kodu hesaplar,
bot yalnızca ekrana çıkanı okur ve kontrol eder. Sitede değişiklik yapınca botu yeniden çalıştırman yeterli.

## Nasıl çalıştırılır

### 1) GitHub üzerinden (kurulum gerekmez)

1. Repoda **Actions** sekmesine gir → soldan **PetiNutrition test raporu**.
2. **Run workflow** butonuna bas.
3. **Kaç rastgele sorgu** kutusuna sayıyı yaz (ör. 50, 100, 300). İstersen senaryo karışımını ve seed'i de değiştir.
4. Çalışma bitince (100 test ≈ 1–2 dk) çalışmanın sayfasındaki **Artifacts** bölümünden
   `petinutri-test-raporu` dosyasını indir. İçinde Excel var.

### 2) Kendi bilgisayarında

```bash
pip install -r requirements.txt
python -m playwright install chromium
python -m petinutri_bot --count 100
```

Excel `reports/` klasörüne yazılır.

| Seçenek | Ne yapar |
|---|---|
| `--count 100` | Kaç sorgu çalışacağı |
| `--mix standart=40,alerji=30,celiskili=30` | Senaryo türlerinin oranı (yazılmayan tür 0 olur) |
| `--seed 17` | Aynı seed aynı senaryoları üretir (bir hatayı tekrar görmek için) |
| `-o rapor.xlsx` | Çıktı dosyası |
| `--url ...` | Başka bir adresi (ör. test sürümü) dene |

## Senaryo türleri

| Anahtar | Excel'deki adı | Varsayılan oran | Ne dener |
|---|---|---|---|
| `standart` | Standart | %35 | Sık görülen kedi/köpek profilleri |
| `alerji` | Alerji / hassasiyet | %20 | Tahılsız, tavuksuz, hassas sindirim, tüy-deri (tek ya da ikili) |
| `protein` | Protein tercihi | %15 | Tek bir protein tercihi |
| `uc` | Uç değer | %15 | 0,5 kg yavru, 85 kg köpek, obez/zayıf, tüysüz, iri ırk, melez... |
| `celiskili` | Çelişkili / zor | %15 | Zayıf hayvana kilo verme, tavuk alerjisi + tavuk tercihi, kediye 20 kg paket... |

Irk listesi ve protein seçenekleri her çalışmada siteden canlı okunur.

## Excel raporu

- **Özet**: toplam, GEÇTİ / KALDI / İNCELE sayıları, kontrol bazında ve senaryo türüne göre dağılım.
  Formüllüdür: Testler sayfasında puan verdikçe ortalama alaka puanı ve Precision@1 güncellenir.
- **Testler**: her satır bir sorgu. Girdiler, sitenin önerisi, otomatik kontroller ve
  **Senin değerlendirmen** sütunları (alaka puanı 0–3 ve hata türü açılır listeli).
- **İçerikler**: önerilen ve alternatif ürünün tam içerik listesi.
- **Rehber**: puan ve sonuç açıklamaları.

### Otomatik kontroller

| Kontrol | Nasıl bakılır |
|---|---|
| Çalışma | Rapor çıktı mı? |
| Kalori aralığı | Günlük kalori, RER (70 × kg^0,75) × yaşa/hedefe göre makul katsayı aralığında mı? |
| Gram tutarlılığı | Günlük gram = kalori ÷ mamanın enerji değeri mi? |
| Ana/Alt tür, yaş evresi | Ürün adı doğru tür ve yaş için mi? (yavruya yetişkin maması = KALDI) |
| Ana/Alt tavuksuz, tahılsız | İçerik listesinde tavuk/kümes hayvanı ya da tahıl var mı? |
| Hedef uyumu | Kilo vermede light/kısır, kilo almada light olmayan mama mı? |
| Protein uyumu | Tercih edilen protein adda/ilk içerikte mi? |
| Alternatif | Farklı ve yeterince uyumlu bir alternatif var mı? |
| Fiyat var mı | Fiyat gösteriliyor mu? |
| Çelişkili girdi | Çelişkili seçimlerde İNCELE: site uyarı göstermeli mi? |

Sonuçlar: **GEÇTİ** sorun yok · **KALDI** kesin kural ihlali · **İNCELE** bot karar veremedi, sen bak · **—** uygulanmadı.
Kontroller sitenin puanlama kodunu tekrar etmez; ürün adı ve içerik listesine bakarak bağımsız doğrular.

## Dosyalar

```
petinutri_bot/
  scenarios.py   rastgele senaryo üretimi
  site.py        siteyi tarayıcıda açıp formu doldurma, raporu okuma
  checks.py      otomatik kontroller
  excel.py       Excel raporu
  __main__.py    komut satırı
.github/workflows/test-raporu.yml   Actions'tan "Run workflow" ile çalıştırma
```
