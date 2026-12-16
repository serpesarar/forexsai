# DSO-01 — NDX DAYCOMBO + REENTRY SL otopsisi, motor sadakati ve dondurulmuş adaylar (2026-12-15)

Ön kayıt: `PROTOCOL.md` (commit d672e875). Kasa defteri: `program=daycombo_sl_otopsi`, `dalga=DSO-01`, m = 4,
kasa 2026-11-27 11:16 → 2026-12-15 21:50 UTC (iki açılış; ikincisi ön kayıt sonrası bulunan MT5 boşluğunun
broker 1m ile doldurulması için — adaylar ve pencere aynı, kasa sonucu ilk koşumda görülmüştü).
Canlı bota, config'e, bayraklara ve süreçlere dokunulmadı. Kutudan yalnız salt-okuma yapıldı.

## Kısa hüküm

1. **SL sayısını azaltan, kanıtı olan yeni bir ayar bulunmadı.** Dört donmuş adayın hiçbiri ön kayıtlı "ileri lehte"
   ölçütünü geçmedi. F1/F2'nin ileri pencerelerde hiç olayı yok, F3 ve F4 canlıda aleyhte, F5 (canlıdaki SL-08 braketi)
   iki ileri pencerede ters yönde.
2. **Botun giriş anı rastgeleden iyi.** Gerçek giriş − aynı geometride rastgele giriş eşli farkı +0,20R
   [+0,03…+0,37], P %98,9. SL'lerin büyük kısmı braketin doğal sonucu. "HİÇ ÇALIŞMADI" ve "YÖN DOĞRU DAR STOP" payları
   rastgele girişten **düşük**. Bota özgü fazla bir SL mekanizması yok.
3. **Hacim, giriş anında SL'yi ayırmıyor** (AUC 0,51). Ayıran yalnız çıkış barı hacmi (AUC 0,78) ve çıkıştan önceki
   10 dk (0,73). Bunlar SL olurken hacmin arttığını söylüyor, önceden haber vermiyor. Teşhis, önlem değil.
4. **Araştırma motoru canlıyı birebir yansıtmıyor.** Bu, VSO-01'in VIXREG için bulduğu sadakat sorununun DAYCOMBO
   karşılığı. Eylül–Kasım'da sinyal düzeyinde 34/34 uyum var, ama işlem düzeyinde yalnız %68. Eşleşen işlemlerde motor
   +0,15R/işlem iyimser. Motorun ürettiği 32 DC işlemini canlı açmadı. Motor sonuçları paritesi ölçülmeden canlıya
   taşınmamalı (E192).
5. **REENTRY bağımsız bir ailedir.** Canlı REENTRY'ler yalnız DAYCOMBO'dan doğmuyor. 18 RE işlemi VIXREG
   ebeveynli (4 BUY + 14 SELL) ve hepsi DC ebeveynlilerden iyi. "RE yalnız DC'den" (F4) bu kazananları silerdi.

## S0 — canlı otopsi (`output/islem_otopsi/2026-12-16_0229_ndx_daycombo,reentry/`)

- Kaynak: `bot_trades`. Saat ekseni ALIGNED (%99), yol yeniden oynatması %99 uyumlu.
- **Tüm canlı (07-30 → 12-15), 105 işlem:** 77 TP / 28 SL, WR %73,3 (başabaş %57,8), ort +0,27R [+0,12…+0,42],
  net +45.218 $.
- **Odak (11-23 →, SL-08 braketi canlı), 21 işlem:** 14 TP / 7 SL, +0,15R [−0,18…+0,49], P(EV>0) %78.

| Aile | n | ort R | SL |
|---|---|---|---|
| DAYCOMBO BUY | 57 | +0,19 | 18 |
| REENTRY BUY | 34 | +0,32 | 8 |
| REENTRY SELL | 14 | +0,48 | 2 |

**SL mekanizmaları (28 SL)** ve aynı geometrideki rastgele girişle kıyas:

| Mekanizma | n | pay | rastgelede | yorum |
|---|---|---|---|---|
| GÜRÜLTÜ | 8 | %29 | — | mekanik |
| HİÇ ÇALIŞMADI | 6 | %21 | %36,5 | rastgeleden **az** |
| NEREDEYSE TP | 5 | %18 | — | hedef/çıkış; M9 BE/kilit X |
| YÖN YANLIŞ | 4 | %14 | — | |
| YÖN DOĞRU DAR STOP | 3 | %11 | %21,5 | rastgeleden **az** |
| HACİMLİ KIRILIM | 2 | %7 | — | |

- **Bayraklar:** TERS_TREND_1H, SL oranını +13,5 puan artırıyor ama n = 20; STOP_YAPI_İÇİNDE +9,9 puan. İkisi de
  defterde sınanmış ailelere düşüyor. 1h trend kapısı için IO-21 K2–K6 X, SLD/SY "SL girişte tanınmıyor".
  Yeni kapı olarak önerilmedi.
- **§10 adayı:** `pre_slope_ema50_1h ≤ 0,09` keşifte seçildi, odakta düştü.
- **§11 geometri:** SL/TP çarpanını değiştirmek aynı riskte R'yi artırmıyor (1,0/1,0 en iyisi, +0,26). Bu, OLD-20 ve
  TD-01 ile tutarlı.

## S1 — motor ↔ canlı sadakati

Motor `research/ndx_sl_derin_20261128/src/dc_re_engine.py` ile çalıştırıldı (`lag=1`, probasyon, braket, Cuma bloğu).
Veri MT5 birleşik parquet + broker `indicator_snapshots` 1m. Ön kayıt sonrası bir boşluk bulundu: MT5 dosyasında
2026-11-19 kısmi, 11-20 yok, 11-23 yalnız 20 bar, Pazar akşamları eksik. Bu boşluk broker 1m ile dolduruldu
(6.137 bar). Örtüşen 104.702 dakikada kapanış %99,2 birebir, hacim Spearman 0,998. Parite betiği `s1c`'de braket
dönemi sınırı `sl_d > 120` olarak düzeltildi; `s1`'deki 111 yanlıştı, çünkü canlı dolum SL'si 107–111,5 arasında oynuyor.

| Dönem | canlı DC | eşleşen (±3 dk) | sonuç uyumu | canlı ΣR (eşl.) | motor ΣR (eşl.) | motor-var/canlı-yok |
|---|---|---|---|---|---|---|
| Tem–Ağu | 19 | 2 (%11) | 2/2 | +1,46 | +1,45 | 16 (7 SL / 9 TP, −0,45R) |
| Eyl–Kas | 34 | 23 (%68) | %91 | +1,16 | +4,64 | 32 (11 SL / 21 TP, +4,27R) |

- **Temmuz–Ağustos sadakat ölçütünü sağlamıyor; bu dönem karşılaştırma dışı.** 19 canlı DC'nin 10'u o dönemde
  probasyonsuz (anında) açılmış, 4'ü Cuma (motor Cuma'yı bloklar), 5'i probasyonla uyumlu.
- **Eylül–Kasım:** 34 canlı sinyalin 34'ü motorun probasyonlu sinyaliyle uyumlu. Yani sinyal tanımı doğru modellenmiş.
  Ama işlem eşleşmesi %68 (eşik %85) → **"sadık" değil.**
  - Eşleşenlerde motorun fazladan +3,5R'si iki sonuç ayrışmasından geliyor: 11-04 14:46 (giriş fiyatı farkı
    43,3 p) ve 11-23 15:21 (5,3 p). İkisi de canlıda SL, motorda TP.
- **Motor-var/canlı-yok 32 işlemin nedeni:** kutudaki `gate_skipped.jsonl` salt-okuma tarandı.
  - Bu günlerde yalnız 3 günde gerçek atlama kaydı var, o da `probation_cancel`: 09-16, 09-21, 09-29. Canlı probasyon
    bandı motorunkinden farklı tetiklendi.
  - Diğer kayıtlar `shadow:squeeze`, yani blok değil.
  - Geri kalan farkların kaydı yok. Pozisyon tavanı, açık pozisyon, zincir sırası ve kesinti olası nedenler;
    ayrıştırılamadı.

## F4 — REENTRY ebeveynleri (canlı, betimsel)

| RE yönü | ebeveyn | n | TP/SL | ΣR | ort R |
|---|---|---|---|---|---|
| BUY | DAYCOMBO | 30 | 22/8 | +7,97 | +0,27 |
| BUY | VIXREG | 4 | 4/0 | +2,93 | +0,73 |
| SELL | VIXREG | 14 | 12/2 | +6,71 | +0,48 |

F4 ("RE BUY yalnız DC ebeveynliyse") 4 kazananı (12-10 ×3, 12-15) silerdi. **Aleyhte → X (örneklem içi, n küçük).**

## S2 — aday tablosu (eşikler donmuş)

| Aday | W-H (referans, kanıt değil) | W-K kasa 11-27→12-15 | W-L canlı ileri | Ölçüt | Hüküm |
|---|---|---|---|---|---|
| F1 DC_S1 → SELL | 87 olay, SELL−BUY ΔR +39,7 (SELL 58 TP / 29 SL) | 0 olay | 0 olay | veri yok | gölge sürsün (C+, sınıf değişmez) |
| F2 DC_AB blok | taban +174,8R → kapılı +218,3R | 14 işlem, 0 işaret | 4 DC, 0 işaret | veri yok | gölge sürsün (C+/B değişmez) |
| F3 U2 RE engeli | 130 işaret, −16,0R (lehte) | 0 işaret | 4 işaret, 4/4 TP, +2,93R → engel **−2,93R** | W-L aleyhte, W-K yok | **C → canlıda aleyhte not** (tüm canlıda işaretli 12 RE +0,44R vs diğer 36 RE +0,34R) |
| F4 RE yalnız DC | üretilemez | üretilemez | −2,93R (4 TP silinir) | aleyhte | **X** |
| F5 SL-08 braket vs sabit 80/110 | 2017–26 +174,8 vs +143,4; 2025–26 +35,3 vs +37,9 | braket −3,64R (8 SL / 6 TP, n 14) vs sabit −1,00R (9 SL / 11 TP, n 20) → **ΔR −2,64** | gerçek +3,25R (7 SL) vs sabit yeniden oynatma +1,46R (8 SL) → **ΔR +1,80** | karışık (ne lehte ne aleyhte) | **SL-08 canlıda kalır (B)**; ileri kanıt güçlendirmiyor |

**F5'in mekanizması:** Braket, sakin piyasada sabit 80/110'a eşittir. Oynak piyasada SL'yi genişletir ve lotu küçültür,
böylece dolar riski sabit kalır. Bu yüzden SL **sayısını** az azaltır (kasa 9→8, canlı 8→7), ama TP sayısını da
orantılı azaltır. Kasa penceresinde braketli işlem sayısı da düştü (20→14). Net etki iki pencerede ters yönde.

**Canlı dönem kıyası** (n küçük, rejim karışık):

| Aile | braket öncesi | braketli |
|---|---|---|
| DC | 47 işlem, +0,216R | 10 işlem, +0,051R |
| RE BUY | 23 işlem, +0,355R | 11 işlem, +0,249R |

Bu düşüş braket kaynaklı sayılamaz. W-L yeniden oynatmasında aynı girişler sabit 80/110 ile daha kötü çıkıyor
(+1,46 vs +3,25R).

Toplam etkilenen n her adayda < 30 → ön kayıt gereği **hiçbir sınıf yükselmez**. Program m = 4, tavan C+.

## Önlemler (üç kademe)

- **(a) Kanıtlı ve uygulanabilir:** YOK. Canlı ayar değişikliği önerilmiyor.
- **(b) Gölge/izleme:**
  - DC_S1 (`dc_s1_shadow`) ve DC_AB ileri karnesi. 11-27'den beri hiç tetiklenmediler; tetiklenme sıklığı tarihsel
    olarak yılda ~10. Karar için ≥ 30 ileri olay gerekir, bu da yıllar alır. İzleme sürsün, beklenti düşük tutulsun.
  - Motor paritesi: canlı probasyon bandının motordan farklı iptal ettiği günler (09-16/21/29) ve kaydı olmayan atlamalar
    için botun DC sinyal anlarını tek satır loglaması (atlama nedeni dahil). Kod işi, canlıya ancak kullanıcı onayıyla
    → backlog.
- **(c) Denenmiş ve elenmiş, yapma:**
  - TD-01 (tepe/destek/limit/ATR stop/zaman çıkışı 0/89)
  - M9 BE/kilit
  - M7 zaman stopu
  - IO-21 K2–K6
  - SL-06 (SL ile TP girişte ayrılmıyor, r 0,996)
  - SLD-D1…D4 (kör OOS kör değil)
  - U1/U3/U5 X
  - F3 (U2) ve F4 (bu çalışma)

## Kanıt hatası (E192)

Araştırma motorunun canlı paritesi ölçülmeden motor sonucu canlı kurala taşınamaz. Sinyal düzeyindeki uyum (34/34)
işlem düzeyindeki uyumu (%68) garanti etmez: probasyon bandı, pozisyon tavanı, zincir sırası ve kesinti işlemleri
ayırır. Eşleşen işlemlerde bile motor +0,15R/işlem iyimser çıktı. Ayrıca MT5 birleşik M1 dosyasında 2026-11-19, 11-20
ve 11-23 eksik. Motor bu dosyayla son haftaları yanlış üretir; yeni pencere sınanmadan önce gün başına bar sayısı
denetlenmeli.

## Dosyalar

- `src/s0_hacim_karnesi.py` → `results/s0_hacim_karnesi.csv` (VERİ KURALI: MT5 ρ 0,78–0,88, broker ρ 0,79, boş %0–0,7 → geçer)
- `src/s1_s2_sadakat_ileri.py`: kasa açılışı, motor koşuları, F1–F5. Çıktılar:
  - `results/s1_s2_ozet.json`
  - `results/s2_canli_zengin.csv`
  - `results/s2_motor_vb{0,1}.csv.gz` (git dışı, .gitignore)
- `src/s1b_sinyal_paritesi.py` → `results/s1b_sinyal_paritesi.csv`
- `src/s1c_parite_duzeltilmis.py` → `results/s1c_parite*.csv/json` (düzeltilmiş parite, esas alınan)
- Canlı otopsi: `output/islem_otopsi/2026-12-16_0229_ndx_daycombo,reentry/` (git dışı; `SENTEZ.md` orada)

## EK — 2026-12-16 veri onarımı ve duyarlılık (S1d)

- **Kaynak:** Birleşik dosya `research/ndx_sl_derin_20261128/data/mt5_nas100_m1_2017_2026.parquet` (git dışı)
  2026-11-28'de kurulmuştu. Son kutu dökümü 11-19 07:18'deydi. Sonrası broker `indicator_snapshots` ile ekleniyordu,
  ama kaydedici 11-19→23 durmuştu. Sonuç: 11-19 kısmi, 11-20 yok, 11-23 yalnız 20 bar.
- **Onarım:**
  - Kutudan salt-okuma taze döküm alındı: `calistir/arac_nas100_mum_export.py` → `out/kutu_taze_20261216`, M1 09-03 → 12-16.
  - Birleşik dosya `data_cube.build_or_load_unified_mt5_m1(force=True)` ile yeniden kuruldu. Eski hâli
    `..._v20261128.parquet` olarak saklandı.
  - Yeni döküm eskisiyle örtüşen 78.223 dakikada birebir aynı; hacim Spearman 0,9999.
  - 11-19 öncesi fiyatlar birebir aynı. 2.488 barın eksik hacmi doldu. Spread 528 barda (%0,02) farklı; nedeni kaynak
    birleştirme sırası. Dosya artık 2026-12-16 03:18'e kadar gidiyor.
- **Yan bulgular:**
  - (a) "Pazar akşamı eksik" bir boşluk değil: `data_cube` hafta sonunu (UTC) bilinçli süzüyor.
  - (b) Broker kaydedicisi günlük arada (17–18 NY) ve Cuma kapanışından sonra da bar yazıyor: 08-01 sonrası 463 bar.
    MT5'te bu dakikalar yok. S1'deki boşluk doldurma bu barları da eklemişti. `data_cube`'un kuyruk eki artık bunları
    ayıklıyor.
  - (c) 2025-06-09 yalnız 120 bar. Kutudaki terminal 2025 M1 geçmişini artık tutmuyor (yalnız son ~100.000 bar), bu
    yüzden MT5'ten doldurulamaz. Başka besleme karıştırılmadı; bilinen boşluk olarak kaldı.
- **Denetim aracı:** `research/_m1_bar_denetimi.py`. Hafta içi gün başı bar sayısını (eşik 1.200) ve kapalı saat
  barlarını raporlar. `data_cube` her kurulumda çalıştırır.
  - Onarılmış dosyada 2025+ için 26 gün eşik altında; 2025-06-09 dışındakilerin hepsi tatil ya da erken kapanış.
  - Kapalı saat barı 0.
- **S1d duyarlılık:** `src/s1d_parite_onarilmis_veri.py`. Onarılmış veriyle, boşluk doldurma olmadan, kesim
  11-27 11:15'te sabit (kasa okunmadı).

  | Dönem | eşleşme | sonuç uyumu | canlı ΣR (eşl.) | motor ΣR (eşl.) | motor-var/canlı-yok |
  |---|---|---|---|---|---|
  | Eyl–Kas | 23/34 | %91 | +1,16 | +4,64 | 33 (12 SL / 21 TP, +3,27R) |

  S1c ile aynı (32 yerine 33 motor-var/canlı-yok işlem) → DSO-01b hükmü boşluk doldurma yönteminden bağımsız.
- **Sınırlılık:** Kasa penceresinde (W-K) broker eki kapalı saat barlarını içeriyordu. Etkisi:
  - DC kararlarında (14:00–19:30 UTC, ATR14 5m ≈ 70 dk geriye bakar) ihmal edilebilir.
  - REENTRY'nin 21–22 UTC işlemlerinde olası.
  - Kasa üçüncü kez açılmadığı için ölçülmedi.
