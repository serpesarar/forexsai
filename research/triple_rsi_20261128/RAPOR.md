# Üçlü RSI (QuantifiedStrategies) — backtest raporu · 2026-11-28

Ön kayıt: `PROTOCOL.md`. Kod: `src/` (s01 yeniden üretim, s02 sağlamlık, s03 kör + C3b örtüşmesi, s04/s05 EK-1 çıkış kıyası).
Sonuçlar: `results/*.json`, `results/spy_islemler.csv`, `results/plato.csv`. Veri: yfinance günlük (git dışı, `src/veri.py` yeniden indirir).

## Kural
SPY günlük · RSI5 (Wilder) < 30 ∧ RSI5 üç gün üst üste düştü ∧ RSI5 üç gün önce < 60 ∧ Kapanış > SMA200 → kapanışta AL;
RSI5 > 50 olan ilk kapanışta SAT. Stop yok, tek pozisyon.

## 1. İddia yeniden üretildi (tolerans içinde)
| | işlem | isabet | ort getiri | ort süre |
|---|---|---|---|---|
| İddia (1993→, ~2022/23 kesimi) | 78 | %91 | +%1,4 | 6 gün |
| Bizim, 1993 → 2022 sonu | 77 | %92,2 | +%1,51 | 4,4 gün (+giriş günü ≈ 5,4) |
| Bizim, 1993 → 2026-11-27 | 92 | %89,1 | +%1,36 | 4,7 gün |

Varsayım duyarlılığı: Cutler RSI 79 işlem %84,8 +%0,92 · "iki gün düşüş" yorumu 160 işlem %82,5 +%0,98 · temettüsüz fiyat
91 işlem %89 +%1,28. **İddiaya en yakın: Wilder RSI + 3 ardışık düşüş + temettü ayarlı** (QS'nin muhtemel kurulumu).

## 2. Sağlamlık (SPY, 2 bp gidiş-dönüş)
| ölçüt | sonuç | durum |
|---|---|---|
| Maliyet ×5 (10 bp) | +%1,26 / işlem, isabet %88 | ✓ |
| Gerçekçi icra (sonraki açılışta gir/çık) | +%1,26, isabet %82,4; fark 0,08 pp ≪ ort/2 | ✓ |
| Plasebo (SMA200 üstü rastgele gün + aynı tutuş, 5.000) | plasebo ort +%0,21, p95 +%0,51; gerçek **%100. yüzdelik** | ✓ |
| Yarılar | 1993–2009 +%1,76 (n 38, %92) · 2010–26 +%1,05 (n 54, %87); ikisi de plasebo %100 | ✓ |
| Yayın sonrası 2023→ | n 15, +%0,58, %73, en iyi 5 hariç −%0,23; **plasebo yüzdeliği %69,8** | ✗ (artı ama ayırt edilemiyor) |
| Kuyruk | en kötü −%7,4 (2011-08, işlem içi −%15,3); en iyi 5 hariç +%1,15 | ✓ |
| Parametre platosu (RSI eşiği 25/30/35 × ön koşul 55/60/65 × SMA 150/200/250 × RSI 4/5/6) | **81/81 hücre artı**, 81/81 isabet ≥ %75, medyan +%1,28, en kötü +%1,03; birincil hücre 27. sırada (tepede değil) | ✓ |
| Portföy | maruziyet %5,1, yıllık %3,7, Sharpe 0,73, maxDD −%13,8 · al-tut %10,6 / 0,64 / −%55 | — |

## 3. Kör veri
| set | işlem | ort | isabet | plasebo yüzd. | 2023→ |
|---|---|---|---|---|---|
| **^GSPC 1960–1992 (gerçek bağımsız dönem)** | 105 | **−%0,11** | %70,5 | **%4,7** | — |
| QQQ 1999→ | 78 | +%1,11 | %80,8 | %99,8 | +%1,58 (14) |
| DIA 1998→ | 83 | +%0,57 | %69,9 | %97,7 | −%0,13 (14) |
| IWM 2000→ | 78 | +%1,13 | %79,5 | %99,9 | +%0,91 (15) |
| ^NDX 1986→ | 131 | +%0,91 | %76,3 | %98,6 | +%1,60 (13) |
| ^GDAXI 1988→ | 113 | +%0,66 | %77,9 | %96,5 | +%0,54 (13) |

^GSPC 1960'lar −%0,63, 1970'ler −%0,26, 1980'ler +%0,35 (1987 Ekim tek işlemi −%19,1, işlem içi −%30). Kural **1990 sonrası çağa
özgü**: ABD endekslerinde kısa vadeli geri dönüş ~1990'dan önce yoktu (önceki dönemde 1–5 günlük getiri kendini sürdürüyordu).
QQQ/DIA/IWM/NDX aynı çağın aynı piyasası → SPY'den bağımsız kanıt sayılmaz; GDAXI kısmen bağımsız ve artı.

## 4. C3b ile ilişki (sistem için asıl soru)
- Üçlü RSI girişlerinin **%95,7'si (88/92) açık bir C3b (RSI2<10) pozisyonunun içinde** düşüyor. Giriş bilgisi C3b'nin alt kümesi (E117).
- Aynı girişlerde çıkış: RSI5>50 +%1,34 (4,7 g) vs C3b ilk yükselen kapanış +%0,64 (1,4 g) vs sabit 5 g +%1,01.
- Günlük seri Sharpe (maruziyet farkı eşitlenmiş):

| | SPY 1993→ | QQQ 1999→ | NDX 1986→ | SPY 2018→ | ^GSPC 1960–92 |
|---|---|---|---|---|---|
| Üçlü RSI | 0,73 | 0,48 | 0,36 | 0,44 | −0,04 |
| C3b (canlıdaki kural) | **0,80** | **0,66** | 0,56 | **0,95** | −0,59 |
| C3b girişi + RSI5>50 çıkışı | 0,72 | 0,59 | **0,65** | 0,58 | −0,22 |
| al-tut | 0,64 | 0,50 | 0,63 | 0,76 | 0,50 |

Üçlü RSI her sette C3b'nin altında; RSI5>50 çıkışı C3b'nin çıkışını yalnız NDX 1986→'de geçiyor, SPY 2018→'de belirgin geride
(defter KT-01 A5 "1 gün daha tut" broker'da eksiydi — tutarlı).

## Hüküm
**Kural olarak B (iddia doğru, sağlam ama çağa özgü) · sisteme ek değer X.**
- %91 isabet gerçek ve parametreye dayanıklı; ama isabeti yapan çıkış tasarımı (stop yok, RSI toparlanana kadar bekle). Ölçü
  beklentidir: işlem başı +%1,3, yılda ~2,7 işlem, zamanın %5'i piyasada → yıllık ~%3,7.
- Yayın sonrası SPY'de plaseboyu ayırt edemiyor (n 15); 1960–92 bağımsız döneminde eksi.
- Canlıdaki C3b aynı fiyat hareketini daha sık ve daha yüksek Sharpe'la zaten alıyor; Üçlü RSI eklenirse aynı günlerde ikinci uzun
  pozisyon olur (korku sepeti çakışması, §2.113) — **ekleme önerilmez**.
- Canlıya alma kartı: ölçüt 1 (≥150) SPY'de ✗ (92); 2–6 ✓. Kart çıkarılmadı (C3b'ye göre domine).

## İz (gölge değil, not)
C3b girişi + RSI5>50 çıkışı NDX günlükte Sharpe 0,56 → 0,65, ama SPY 2018→ 0,95 → 0,58 ve broker A5 eksi → C−. Yeniden açma
koşulu: broker M30 NAS100 2018-26'da 15:30 ölçeğinde ön kayıtlı sınama.

---

# EK-2 / EK-3 — Üçlü RSI'dan türev stratejiler (2026-11-28)

Kod: `src/turev.py` (motor), `s06_turevler.py` (T1–T4, T6), `s07_t5_dax.py` (T5), `s08_ek3_kor.py` (EK-3), `s09_portfoy.py`.
Bölme: KEŞİF Yahoo 1993–2009 (SPY, QQQ, DIA, IWM, ^NDX) · TEST 2010–2017 · KÖR broker MT5 15:30 ET 2018-26 (NAS100, US500, US30, US2000).
Maliyet Yahoo 4 bp + 2 bp/gece, broker spread medyan × 1,5 + 2 bp/gece. Sharpe = eşit ağırlıklı piyasa portföyünün günlük serisi.

## Sonuç tablosu
| ID | açı | KEŞİF | TEST | KÖR | hüküm |
|---|---|---|---|---|---|
| T1a | C3b girişi + RSI5>50 çıkışı | ΔSharpe −0,21 | **+0,60** (P 1,0) | −0,47 (P 0,08) | X |
| T1b | ilk yükselen ∧ RSI5≥40 çıkışı | −0,05 | +0,19 | −0,58 | X |
| T2 | Üçlü koşulda C3b lot 1,5 (1,25 / 2,0) | −0,01 | +0,04 | −0,03 | X |
| T3a | SMA200 süzgeci yok | −0,31 | +0,29 | −0,12 | X (süzgeç 2/3 bölmede yardımcı) |
| T3b | yalnız SMA200 altı (ayıda korku) | +76 bp | +148 bp | +68 bp (P 0,83; plasebo yüzd. 0,11–0,95) | C |
| T4a | yalnız gece tut | −0,15 | −0,08 | −0,12 | X |
| T4b | yalnız gün seansı | −0,40 | −0,45 | −0,28 | X |
| T5 | ABD sinyali → ertesi DAX açılışı | +80 bp (plasebo 0,92) | +88 (0,97) | US500 +60 (0,86) | X — DAX'ın kendi Üçlü RSI'ı her bölmede daha iyi (108 / 133 / 95 bp) |
| T6 | ayna: ayı rallisinde KISA | +65 bp (P 0,91) | +5 | −22 | X (öngörülen; "coşku dönmez") |

Holm: hiçbir KÖR sınaması P ≥ 0,90 artı yönde değil → birincil türevlerden **geçen yok**.

Yan olgular: (1) Uzun tutuş (T1a) yalnız C3b'nin zayıf olduğu 2010–17'de yardım ediyor; C3b güçlüyken (1993–2009, 2018–26) kısa
çıkış açık ara iyi. (2) Üçlü RSI getirisi gece ve gün arasında bölünmüş; ikisini ayırmak her bölmede Sharpe kaybettiriyor (C3D-04 ile tutarlı).
(3) T6 2000–09 ayısında çalışmış, sonra sönmüş (GN-07 ölü kedi ile aynı örüntü).

## EK-3 — ABD dışında Üçlü RSI (sonradan doğan fikir, görülmemiş 7 endekste donmuş kural)
| endeks | Üçlü RSI n / bp / isabet | C3b bp | Sharpe Üçlü / C3b |
|---|---|---|---|
| CAC 40 | 100 / **+90,7** / %75 | +15,2 | 0,48 / 0,27 |
| Euro Stoxx 50 | 42 / +19,4 / %76 | +20,7 | 0,06 / 0,32 |
| FTSE 100 | 127 / +33,8 / %72 | +2,7 | 0,26 / 0,06 |
| AEX | 99 / +18,8 / %66 | +3,6 | 0,10 / 0,07 |
| IBEX 35 | 82 / **+73,5** / %81 | +6,5 | 0,35 / 0,12 |
| SMI | 86 / +1,3 / %74 | +3,1 | 0,02 / 0,08 |
| Nikkei 225 | 138 / −16,4 / %65 | −1,7 | −0,07 / −0,02 |
| **havuz** | 674 / **+29,5** (P 0,944) / %72 · 2010 öncesi +24,8, sonrası +34,4, 2023→ +50 (n 103) | | portföy 0,04 / 0,00 (P 0,64) |

Ölçüt (1) ✓ (2) 6/7 ✓ (3) ✗ (4) ✓ → **C+**. Avrupa'da kısa vadeli korku dönüşü C3b'nin 1–2 günlük çıkışına yetmiyor,
RSI5 toparlanmasını bekleyen çıkış işlem başına 5–10 kat daha iyi. Ama kuyruk ağır: 2020-02-25 girişleri −%17…−%24 (stop yok).

## Portföy (betimsel, görülmüş veri)
Broker 2019-09 → 2026-11, eşit oynaklık: yalnız NAS100 C3b Sharpe 1,33 · + GER40 Üçlü RSI 1,23 (P 0,36) · + GER40 C3b 1,12 ·
+ NAS100 Üçlü RSI 1,13. GER40 Üçlü RSI ortak aktif günlerde NAS100 C3b ile **0,93 korelasyonlu** (E118) → aynı korku bahsi; eklenmez.

## Genel hüküm
Üçlü RSI'dan türetilen dokuz stratejinin hiçbiri ön-kayıtlı ölçütleri geçmedi. İki iz: **T3b ayıda korku alımı (C)** ve
**ABD dışında Üçlü RSI biçimi (C+)**. Bilgi, ABD'de C3b'nin korku bahsiyle aynı; C3b'yi geliştiren bir çıkış, doz ya da seans ayrımı yok.
Avrupa izi canlı NAS100 C3b'ye eklenince Sharpe'ı düşürüyor (ortak gün korelasyonu 0,93).

---

# EK-4 — "Rastgele giriş" plasebosu ne ölçüyor? (kullanıcı sorusu, 2026-11-28; `s10_rejim.py`, `s11_tetik_payi.py`)

T3b (ayıda korku alımı) için önceki plasebo "SMA200 altında rastgele gün al" idi; rejimi bildiği için yalnız tetiğin katkısını ölçüyordu.
Üç katmana ayrıldı (işlem başı bp, aynı tutuş süreleri, maliyet sonrası):

| bölme | T3b | rastgele her gün | rastgele rejim içinde | rejim payı | **tetik payı** (P) |
|---|---|---|---|---|---|
| KEŞİF 1993–2009 | +75,8 | +0,5 | −21,6 | −22,1 | **+97,5** (0,959) |
| TEST 2010–17 | +148,4 | +17,1 | +81,4 | +64,3 | **+67,0** (0,972) |
| KÖR broker 2018–26 | +67,8 | +18,7 | +34,7 | +16,0 | **+33,2** (0,687; Russell hariç +99, 0,912) |

Rejim tek başına ("SMA200 altındayken uzun", bp/gün): ^GSPC 1951–69 −2,6 · 1970–89 −1,5 · 1990–2009 −0,5 · 2010–26 +8,7.
Yabancı 7 endeks: 2010 öncesi eksi ya da sıfır, sonrası artı. → "Kötü dönemde al" yalnız 2010 sonrası çağda çalışıyor (çağ bahsi).
Sistemdeki rejim tanıyıcı VIX ≥ 18,4: SMA200-altı günlerin %90'ını kapsıyor; o rejimde uzun 4,3 bp/gün, sakin rejimde 0,65.
T3b'nin %93'ü zaten açık C3b pozisyonunun içinde.

**Sonuç:** T3b'nin parası çoğunlukla tetikten (üç bölmede artı) → C → C+. Rejimin kendisi çağa bağlı → X. Sisteme ek yine yok.
Yöntem düzeltmesi (defter E169): her sınamada mutlak net + rejim payı + tetik payı ayrı verilir.

---

# EK-5 — Sistem rejimi tanıyorsa neden o dönemde işlem açmıyoruz? (`s12_rejim_tutus.py`, `s13_rejim_portfoy.py`)

V1: dünkü VIX ≥ 18,4 → uzun, değilse düz. Gün başı getiri (maruz günlerde), bp:

| | 1951–69 (RV vekili) | 1970–89 (vekil) | 1990–2009 | 2010–2026 | broker 2018-26 |
|---|---|---|---|---|---|
| S&P 500 — rejimde uzun | 3,2 | 0,8 | 1,2 | **7,9** | US500 6,8 |
| S&P 500 — al-tut | 1,4 | 1,1 | 0,9 | 3,0 | 3,8 |
| NASDAQ 100 — rejimde uzun | — | — | 5,5 (maxDD −%85) | **11,1** | NAS100 12,2 |
| NASDAQ 100 — al-tut | — | — | 4,0 (−%86) | 5,1 | 5,4 |

- 2010 sonrası: rejimde uzun durmak gün başına al-tutun 2–3 katı, zamanın ~%40'ında piyasada, Sharpe al-tutla eşit ya da üstün.
- 1990–2009: al-tuttan farksız; 2000–02 ve 2008'de VIX aylarca 18,4 üstünde kaldı, fiyat yarıya indi.
- Oynaklık hedefi (V2) 2010+ düşüşü −%36'dan −%20'ye indiriyor, ama 1990–2009'da −%45…−%66.
- "Korku geriliyorken al" (V3) 1990–2009'da eksi; "korku tırmanırken al" (V4) o çağda artı, sonra eşit → sıra çağa göre dönüyor.
- Canlı C3b'ye eklemek: 2010–26 Sharpe 0,47 → 0,71 (V2), 1999–2009 0,62 → 0,32; broker 2018-26 1,27 → 1,25.

**Hüküm:** rejim tutuşu çağ bahsi (X). Tetikli kurallar iki çağda da yaşadı; sistemin rejimi tetikle kullanması bu yüzden.
Canlıya ancak bilinçli bir çağ kararıyla, gölgede ve çağ kırılma freniyle girebilir — karar kullanıcıda.

---

# EK-6 — GÖLGE kurulumu (kullanıcı: "Gölgede kur")

`yeni deneme/vix_rejim_shadow.py` (EMİR YOK), testi `test_vix_rejim_shadow.py`, başlangıç geçmişi `vix_rejim_seed.json`, bot ana döngüsüne
C3b gölgesinin hemen arkasına bağlandı. Kollar: V1 (VIX ≥ 18,4 → 1 birim), **V2 (oynaklık hedefli, ana)**, V2F (çağ freni).
Fren betimsel sınaması (`s14_fren.py`): 1990–2009'da en büyük düşüşü yaklaşık yarıya indiriyor (SPY −%53 → −%20), 2010 sonrası
küçük maliyet; şu an açık (son 504 gün +2.225 bp). Karne: `python vix_rejim_shadow.py --karne`. Kapatma: `VIX_REJIM_SHADOW_ENABLED = False`.
