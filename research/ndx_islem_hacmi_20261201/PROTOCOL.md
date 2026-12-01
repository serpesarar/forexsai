# HV-01 — NASDAQ: işlem açıldıktan sonra hacmin toplamı / ortalaması TP olanı SL olandan ayırır mı? (ön kayıt 2026-12-01)

Kullanıcı: "sinyal çıktıktan sonra ve TP oluşumu içerisinde hacimlerin toplamı, TP olan vs SL olan, yalnız Nasdaq; toplam,
ortalama, aklına gelen tüm kurnazlıkları dene." Sonuçlara bakılmadan yazıldı.

Önceki kanıt: IO-03 (canlı, 12 hacim ölçüsü ayırmıyor; ⚠ toplam yön oranı tanım gereği ayırır), IO-17 (−0,5R'de hacim
dinamiği AUC 0,50–0,51), SH-03/05 (bu gün: sert hareket ve mum/fitil derinliğe bilgi eklemiyor).

## Veri (VERİ KURALI karnesi)
- Ana: Tur 6 kilitli motor M1 tabanı, DAYCOMBO + REENTRY BUY, MT5 NAS100 M1 2017-06→2026-11 (`../sl_sert_hareket_20261201/data`).
  Hacim karnesi `research/veri_kalitesi_20261129/results/hacim_denetimi.txt`: yıllık ρ(hacim, aralık) 0,78–0,88, boş %0
  (2026 %0,7). MANIFEST: yalnız göreli kullan; 2025–26 ≈ 300 tik/dk tavanı; 2024 ABD seansı ρ 0,33 şüpheli → **2024 hariç
  duyarlılık** raporlanır.
- İkinci kaynak (hacim bulgusu iki kaynakta): CME NQ 5m gerçek borsa hacmi 2019-08→2024 (`NQ_kalibre.parquet`, ρ 0,67–0,89),
  aynı işlemlerin zaman pencerelerinde.
- Canlı: tüm NDX işlemleri (VIXREG SELL, DAYCOMBO, REENTRY, DECIDER SELL, CHREV, MOMSR…), broker 1m `indicator_snapshots`
  (aylık ρ 0,74–0,77, boş %0), yön işaretli.

## Normalleştirme
vs = hacim / aynı dakika-dilimindeki önceki 20 işlem gününün medyanı (nedensel; NQ'da 5m dilimi). Tüm toplam/ortalamalar vs ile.

## Ölçüler (işlem yönüne göre işaretli; "lehte bar" = BUY'da yeşil)
M1 ortalama vs/dk · M2 toplam vs · M3 lehte bar hacim payı (Σ lehte / Σ hepsi) · M4 CLV akışı Σ(CLV·vs)/Σvs, CLV = yönlü
kapanış konumu −1…+1 · M5 emilim: Σvs / Σ|Δkapanış|/ATR1 (nokta başına hacim) · M6 hacim eğilimi son üçte bir / ilk üçte bir ·
M7 sıçrama sayısı (vs ≥ 3) / dk · M8 hacim ağırlıklı ortalama konum (R) · M9 kârdayken dk başı vs / zarardayken dk başı vs ·
M10 OBV eğimi (Σ işaret·vs) / Σvs · M11 giriş öncesi 30 dk ort vs · M12 ilk 1 dk vs / giriş öncesi · M13 en düşük 5 dk
hareketli vs (kuruma) · M14 girişe çapalı VWAP − fiyat (R).

## A — Geriye bakan ayrım (girişten çıkışa, ÇIKIŞ BARI HARİÇ) — KARAR İÇİN KULLANILAMAZ
TP vs SL AUC + süre eşli (süre ondalıkları içinde) AUC. Hüküm dili: "SL'lerin hacim imzası şudur"; M3, M4, M8, M10, M14 fiyat
yolunu içerdiği için ayırması mekaniktir (IO-03) — ayrıca etiketlenir. Bilgi değeri olan: M1, M2 (süre eşli), M5, M6, M7, M9,
M11, M12, M13.

## B — Kullanılabilir ayrım (girişten k dk sonra, işlem hâlâ açık; k ∈ {5, 10, 15, 30})
Ölçüler yalnız ilk k dk'dan. Taban = martingal P0(s_k). (1) Her ölçünün tertilinde fazla SL (gözlenen − P0), TRAIN ≤2022 /
VAL 2023–24 / OOS 2025–26; (2) lojistik s + 14 ölçü vs yalnız s, TRAIN'de eğitim, VAL/OOS AUC farkı; (3) politika: P̂ − P0 > e
(TRAIN'de seçilir) → sonraki açılışta kes, VAL/OOS ΔR.
**Geçme:** bir ölçünün uç tertilinde fazla SL aynı yönde ≥ 3 puan üç dönemde VE NQ'da (2019–24) aynı yön VE canlı NDX iki yarıda aynı
yön; model için AUC farkı ≥ 0,02 VAL ve OOS'ta VE politika ΔR > 0 ikisinde. Çoklu test: 14 ölçü × 4 k = 56 → Holm (kör dönem
bootstrap p).

## EK-1 (sonuçlardan SONRA): A'da ortalama hacim SL'de yüksek çıktı → oynaklığın gölgesi mi? İşlem içi ortalama aralık /
girişteki ATR ile süre eşli AUC, ve hacmin oynaklıktan arındırılmış artığı (`src/hv_oynaklik.py`).

## EK-2 — DAX, XAU, USOIL (2026-12-01, kullanıcı: "diğer sembollerde de aynısını yap"). Sonuçlara bakılmadan yazıldı.
Bu sembollerde canlı stratejinin uzun geçmiş kopyası yok → iki katman:
1. **Canlı işlemler** (broker 1m, karne aylık ρ DAX 0,66–0,81 / USOIL 0,77–0,82 / XAU 0,65–0,71, boş %0): GDAXI 117, USOIL 159,
   XAU 385 TP/SL işlemi; sembol ve strateji bazında, iki yarı (≤ 09-14 / ≥ 09-15).
2. **Uzun geçmiş sentetik braket:** her saat başı (DAX 07–15 UTC, USOIL 12–19 UTC, XAU 01–20 UTC) iki yönde giriş, sonraki 1m
   açılışında; SL = canlı işlemlerin medyan SL/ATR14(5m) × ATR14(5m) (DAX 2,03 · USOIL 2,83 · XAU 1,51), TP = SL × canlı medyan
   RR (0,60 · 0,88 · 0,67); en çok 480 dk, çözülmeyen atılır; aynı barda iki seviye → SL. Bu bir **piyasa özelliği** sınamasıdır
   (botun giriş seçimi yok). Kaynaklar: DAX MT5 GER40 2020-06→2025 (ana) + Dukascopy DAX 2018→2026 (ikinci kaynak);
   USOIL MT5 SpotCrude 2017-08→2025; XAU Dukascopy 2018→2026. Dönemler TRAIN ≤2022 / VAL 2023–24 / OOS 2025–26.
   Yalnız 1m adımlı günler (günün medyan bar adımı 60 sn).
Ölçüler, A/B ayrımı, model ve geçme ölçütü HV-01 ile aynı; "ikinci kaynak" = DAX'ta Duka, USOIL/XAU'da canlı. Holm ana kaynakta
sembol başına 56 hücre.
