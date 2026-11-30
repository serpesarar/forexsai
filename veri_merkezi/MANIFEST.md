# Veri Merkezi — MANIFEST (2026-11-29)

Tüm araştırma ve testler için **tek veri kataloğu**. Defter §0 "VERİ KURALI" bu dosyaya atıf yapar:
her ön kayıt, hangi veriyi kullandığını ve aşağıdaki yardımcı verilerden hangisini neden kullanmadığını yazar.
Veriler `veri_merkezi/data/` altında ve **git dışında** (`.gitignore`). Kod (`src/`) ve bu dosya commit'lenir.
Hacim karnesi: `python research/veri_kalitesi_20261129/src/hacim_denetimi.py` (sonuç `research/veri_kalitesi_20261129/results/`).

## 1. Gün içi fiyat + HACİM (birincil)

| Veri | Yol | Kapsam | Hacim | Kullanım kuralı |
|---|---|---|---|---|
| **MT5 NAS100 M1** (Pepperstone, tik hacmi + spread) | `research/ndx_sl_derin_20261128/data/mt5_nas100_m1_2017_2026.parquet` | 2017-06 → 2026-11 | tik sayısı, ρ(hacim, aralık) 0,78–0,88 | **Yalnız göreli** (≤ 60 bar normalize). 2025–26 ≈ 300 tik/dk tavanı (ABD seansında barların %2,6–4,7'si); 2024 ABD seansı ρ 0,33 → şüpheli; yıllar arası seviye kıyaslanmaz |
| **Dukascopy 1m, hacimli** (BID + ASK → spread) | `veri_merkezi/data/duka_m1/<SYM>.parquet` (ham: `data/duka/<SYM>/<SIDE>/`) | 2016-01 → (indiriliyor) | Dukascopy hacmi; gün içi ρ medyan 0,68–0,80, 2016–17 ABD seansı 0,36–0,40 | Gün içinde / yürüyen pencerede normalize; ölçek yıllar arası değişiyor. Semboller: USATECHIDXUSD (NDX), USA500IDXUSD, USA30IDXUSD, DEUIDXEUR, LIGHTCMDUSD, XAUUSD |
| **MT5 hcc diğer endeksler** (tik hacmi + spread) | `veri_merkezi/data/mt5_m1/<SYM>.parquet` | 2017 → 2025 (2026 dosyası terminal kilidinde) | tik sayısı | Bağımsız piyasa testleri (E23). **Kuruldu 2026-11-29, 11 sembolün tüm yılları hacim kuralını geçti** (yıllık ρ min 0,56–0,81; boş %0): US30, US2000, UK100, EUSTX50, FRA40, HK50, SpotCrude, USDX 2017-08 →; US500, GER40, AUS200 2020-06/07 →. Yerel açılış zirveleriyle saat ekseni doğrulandı |
| Broker `indicator_snapshots` (NDX, XAU 1m) | `output/islem_otopsi/_cache/*_1m_raw.parquet` | 2026-06 → | sağlıklı (ρ 0,65–0,77) | Canlı dönem doğrulaması |
| Dukascopy DAX / XAU / CAC 1m | `research/fibo_altin_bolge_20261116/cache/*_1m_raw.parquet` | 2018 → 2026 | var, DAX/CAC 2024–25 kuantize | Normalize ederek |

## 2. Gerçek BORSA hacmi (tercih edilir)

| Veri | Yol | Kapsam |
|---|---|---|
| CME NQ vadeli 5m | `research/ndx_tf_yapilandirma_20261117/out/ek/NQ_kalibre.parquet` | 2019 → 2024 |
| Yahoo NQ=F, ES=F, QQQ, SPY, ^VIX, TQQQ, SQQQ, NVDA, AAPL, MSFT — **1h** | `veri_merkezi/data/gunluk/yahoo_1h/` | ≈ son 730 gün |
| Aynıları **5m** / **1m** | `veri_merkezi/data/gunluk/yahoo_5m/`, `yahoo_1m/` | 60 gün / 7 gün (dosya adında indirme tarihi — düzenli koşulursa birikir) |

## 3. Yardımcı veriler (günlük)

| Grup | Yol | İçerik |
|---|---|---|
| Günlük OHLCV (Yahoo, period=max) | `veri_merkezi/data/gunluk/yahoo_1d/{endeks,vol,vadeli,etf,hisse,faiz_doviz}/` | ^NDX ^GSPC ^DJI ^RUT ^IXIC ^GDAXI ^STOXX50E ^FTSE ^N225 ^HSI · ^VIX ^VIX9D ^VIX3M ^VIX6M ^VVIX ^VXN ^SKEW ^MOVE · NQ=F ES=F YM=F RTY=F CL=F GC=F ZN=F ZB=F 6E=F 6J=F · 32 ETF (QQQ SPY IWM DIA TQQQ SQQQ QQQE RSP SMH SOXX 11 sektör HYG LQD TLT IEF SHY GLD USO UUP FXY VXX SVXY) · 14 mega hisse · ^TNX ^IRX ^FVX ^TYX DX-Y.NYB EURUSD JPY BTC |
| CBOE oynaklık ailesi | `veri_merkezi/data/gunluk/cboe/` | VIX (1990→), VIX9D, VIX3M, VIX6M, VVIX, SKEW, VXN, VIX1D (2022→), OVX, GVZ · put/call arşivi (total/equity/index/vix) |
| FRED | `veri_merkezi/data/gunluk/fred/` | DGS10 DGS2 DGS3MO T10Y2Y T10Y3M DFF SOFR · BAMLH0A0HYM2 / BAMLC0A0CM (**yalnız son 3 yıl**, ICE lisansı) · DTWEXBGS NFCI STLFSI4 WALCL RRPONTSYD WTREGEN VIXCLS DCOILWTICO ICSA T5YIE DFII10 |
| SqueezeMetrics | `veri_merkezi/data/gunluk/squeeze/DIX_GEX.csv` | DIX (karanlık havuz) + GEX, 2011-05 → |
| CFTC COT (TFF, futures-only) | `veri_merkezi/data/gunluk/cftc/` | tüm finansal vadeliler 2006 → (47.517 satır); Nasdaq-100 mini (209742) 1.067 hafta |
| Makro takvim | `research/xau_best_days_20261015/makro/out/calendar.csv` | FOMC / CPI / NFP saatleri 2008 → 2027 |
| Mevcut ek kaynaklar | `research/korku_evren_20261119/data/` (40 hisse/ETF günlük), `research/kt02_dis_bilgi_20261111/data/VIX1D.parquet`, `research/gamma_momentum_20261015/data/DIX.csv` | eski kopyalar — yenisi bu klasörde |

## 4. YASAK birincil veri (yalnız fiyat onarımı / çapraz kontrol)
- Hacim sütunu olmayan Dukascopy NDX parquet'leri: `research/nom_20261113/data/ndx_1m_v3_duka.parquet`, `research/haber_derin_20261105/data/NDX_1m.parquet`,
  `backend/data/nom_cache/ndx_1m.parquet`, `research/ndx_tf_yapilandirma_20261117/out/ek/duka_2025_tik_1m.parquet` ve bunlardan türeyenler.
- `~/Downloads/USATECHIDXUSD_M1.csv` — hacim her barda 1 (%100 tekrar).
- `research/ndx_tf_yapilandirma_20261117/out/ek/mt5_m1_ek_gunler.parquet` — 2026'da %41,7 hacim boş.

## 5. Yenileme
```bash
# Dukascopy bölüşümü (2026-11-29): Mac DUKA_END=2021-05-31, kutu calistir/25_duka_indir.bat (2021-06-01→, C:\forexsai_veri\duka)
# kutu→Mac: veri_merkezi/src/duka_senkron.sh (3 saatte bir duka_kutu_aktar.py yukle/al)
DUKA_END=2021-05-31 .venv/bin/python veri_merkezi/src/duka_m1_indir.py   # Mac yarısı (sıralı, devam eder; DUKA_ONLY=SYM:SIDE)
.venv/bin/python veri_merkezi/src/duka_m1_kur.py USATECHIDXUSD USA500IDXUSD USA30IDXUSD
.venv/bin/python veri_merkezi/src/gunluk_indir.py           # yardımcı veriler (Yahoo 1m/5m için düzenli koşulmalı)
python3 scripts/remote.py sh "python calistir/arac_mt5_gecmis_liste.py --semboller US500 --yillar 2017-2025 --yukle"
.venv/bin/python veri_merkezi/src/mt5_hcc_kur.py US500 US30 GER40 --sil
```

## 6. Ücretsiz hesap gerektiren (önerilen; kullanıcı açarsa)
| Kaynak | Ne verir | Neden önemli |
|---|---|---|
| **Databento** (ilk kayıtta ücretsiz kredi) | CME NQ/ES 1m gerçek borsa hacmi, 2010 → | Endeksin kendi vadeli hacmi; MT5 tik tavanı ve Dukascopy ölçek sorunu yok — **altın standart** |
| **Alpaca** (ücretsiz plan) | QQQ / SPY 1m konsolide (SIP) hacim, 2016 → | ABD nakit seansı gerçek hacmi; anahtar gelince `.env` `ALPACA_API_KEY/SECRET` |
| Polygon / Massive (ücretsiz katman) | ABD hisse/ETF dakika verisi, ≈ 2 yıl | Alpaca'ya yedek |
