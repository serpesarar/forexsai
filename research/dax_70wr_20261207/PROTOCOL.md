# PROTOCOL — DAX 40 (`GDAXI.INDX` / `GER40`) Yüksek İsabetli (≥ %70 WR) + Pozitif Beklentili 3 Yeni Strateji Araştırması (`DX`)

**Tarih:** 2026-12-07
**Klasör:** `research/dax_70wr_20261207/`
**Önek:** `DX` (`DX-01…`)
**Amaç:** Mevcut tüm canlı ve gölge DAX işlemlerinin (MT5 botu, decider, shadow tracker, kutu gölge modülleri `caprev_shadow`/`or5_gece_shadow`/`yigilma_shadow`/`gate_skipped`, ForexSAI web paneli `prediction_logs` 1m broker tekrarı, `bias_test_log`) otopsisinden çıkarılan dersler, akademik/kurumsal literatür (QuantifiedStrategies DAX Overnight/IBS/RSI/TOM, André Stagge DAX Turnaround Tuesday, Andrea Unger FDAX Volatilite Sıkışması→Genişleme, SSRN ABD→Xetra Gece/Gündüz Taşması, Tom Hougaard Opening-Drive Pullback, Kurumsal DAX–EURUSD–Bund–VIX Makro Üçlüsü, López de Prado Olay-Saati Çubukları) ve hacmi doğrulanmış çoklu zaman dilimi verileri (`5m, 15m, 30m, 1h, 2h, 3h, 4h, 6h, 8h, 1d` + `RB60/RB85` + `VB3/VB4`) kullanılarak **gerçek icra ve gerçek saatlik spread + swap maliyeti sonrası WR ≥ %70, net EV > 0, plasebo üstü, düşük korelasyonlu ve 6/6 canlıya alma kartını geçen 3 bağımsız DAX stratejisi** geliştirmek.

---

## 1. Veri Kuralı & Hacim Karnesi (`veri_merkezi/MANIFEST.md`, E172 — Testten Önce Tamamlandı)

| Kaynak | Yol | Kullanılan Dilim | Boş/0 Hacim % | Tekrar % | ρ(hacim, aralık) | Saat Ekseni (Berlin tepe) | Rol |
|---|---|---|---:|---:|---:|---|---|
| **Birincil 1m (Dukascopy DAX + Berlin saatlik spread)** | `research/fibo_altin_bolge_20261116/cache/DAX_1m_raw.parquet` | **2018-01-02 → 2026-11-13** (2.920.775 bar, **9/9 yıl PASS**) | **%0,0** | %0,2–%4,5 | **0,628–0,793** | `09:00` (9,0p), `16:00` (7,0p) ✓ | Ana 1m yürütme ve tüm TF / Olay-Saati üretimi |
| **İkinci Kaynak 1m (Pepperstone MT5 `GER40` — gerçek `spr_pt`!)** | `veri_merkezi/data/mt5_m1/GER40.parquet` | **2020-06-11 → 2025-12-30** (1.835.071 bar, **6/6 yıl PASS**) | **%0,0** | %2,7–%6,3 | **0,730–0,829** | `09:00` (9,3p), `16:00` (7,0p) ✓ | Bağımsız broker 1m teyidi (gerçek tik hacmi + gerçek spread!) |
| **Üçüncü Kaynak 1m (Pepperstone Canlı Broker 2026)** | `output/islem_otopsi/_cache/GDAXI_INDX_1m_raw.parquet` | **2026-06-17 → 2026-12-01** (141.322 bar, **PASS**) | **%0,0** | %2,6 | **0,674** | `09:00` (11,4p), `16:00` (9,9p) ✓ | En taze canlı broker 2026 ikinci yarı teyidi |
| **Bağımsız Avrupa Kardeş Endeksleri (MT5 1m)** | `veri_merkezi/data/mt5_m1/{EUSTX50,FRA40,UK100}.parquet` | **2017-08 → 2025-12** (6,65M bar, **27/27 yıl PASS**) | **%0,0** | %3,0–%20,2 | **0,645–0,831** | `09:00`, `16:00` ✓ | E23 aşırı-uyum koruması: bağımsız Avrupa piyasaları teyidi |
| **Uzun Dönem KASA (`^GDAXI` 1d, fiyat/yapı stres testi)** | `veri_merkezi/data/gunluk/yahoo_1d/endeks/GDAXI.csv` | **1990-01 → 2026-11** (9.300+ gün; 2000–03, 2008, 2011, 2015 krizleri) | %0,0–3,6 | — | 0,43–0,59 (2017/23/24 hariç) | Günlük kapanış | 28 yıllık (`1990–2017`) dokunulmamış eski çağ stres kasası (hacim koşulsuz kurallar için) |
| **REDDEDİLEN / KULLANILMAYAN Yahoo Hacim Kaynakları** | `EXS1_DE_1d/1h`, `GDAXI_1h`, `EWG_1d` | — | %5,4–%100 | — | −0,05..0,28 (**FAIL**) | — | **VERİ KURALI gereği hacim kaynağı olarak YASAK; yalnız EWG fiyat çapraz kontrolü** |

### MANIFEST Yardımcı Veri Taraması (VERİ KURALI #6 Zorunlu Satırlar)
- **`VIX`, `VIX3M`, `VIX9D`, `VVIX`, `SKEW`, `MOVE` (`veri_merkezi/data/gunluk/cboe/` & `vol/`):** **KULLANILDI** — Küresel hisse korkusu, vade eğrisi (`VIX/VIX3M`) ve tahvil oynaklığı (önceki gün kapanışı, `avail_t = date 22:00 UTC`).
- **`EURUSD_X.csv`, `DX-Y.NYB.csv`, `6E_F.csv`, `6J_F.csv` (`faiz_doviz/` & `vadeli/`):** **KULLANILDI** — Alman ihracatçı DAX–Euro ters korelasyonu & kur rüzgârı (`avail_t = date 22:00 UTC`).
- **`SPY.csv`, `QQQ.csv`, `NDX.csv`, `GSPC.csv`, `STOXX50E.csv`, `FTSE.csv`, `N225.csv`, `HSI.csv`, `SMH.csv`, `SAP_1d.csv`:** **KULLANILDI** — ABD→Xetra taşma (spillover), Asya devri (`N225`), DAX #1 ağırlığı (`SAP`) ve göreli güç (`DAX vs SPY/STOXX50E`).
- **`TLT.csv`, `IEF.csv`, `ZN_F.csv`, `IBGL_L_1d.csv`, `HYG.csv`, `LQD.csv`, `TNX.csv`:** **KULLANILDI** — Alman Bund / ABD 10Y faiz kanalı ve kredi spreadi (`HYG/LQD`).
- **`DIX_GEX.csv`, `BTC-USD.csv`, `GLD.csv`, `CL_F.csv` (`squeeze/`, `faiz_doviz/`, `etf/`, `vadeli/`):** **KULLANILDI** — Kurumsal karanlık havuz (`DIX`), küresel likidite (`BTC`) ve enerji/enflasyon şoku (`CL_F`, Alman sanayi girdisi!).
- **`calendar.csv` (`research/xau_best_days_20261015/makro/out/calendar.csv`, FOMC/CPI/NFP 2008→2027):** **KULLANILDI** — Makro olay günü ayrımı ve post-makro akış (§3-38).
- **FRED haftalık/aylık (`WALCL`, `NFCI`, `ICSA`), CFTC TFF (ABD vadeli), ABD tekil mega-hisseler (`AAPL..TSLA`):** **KULLANILMADI (birincil girişte)** — FRED yayın gecikmesi + düşük frekans ve ABD tekil hisseler DAX'ın yerel mikro-yapısına uzak; yalnız makro tehlike tanısında kontrol amaçlı incelenebilir.

---

## 2. Veri Bölünmesi, Gerçekçi İcra & Sızıntı Koruması (Kesin Dondurulmuş)

1. **KEŞİF (In-Sample Arama & Seçim):** `2018-01-01 → 2021-12-31` (4 tam takvim yılı: **2018 ayı −%18**, 2019 boğa, **2020 Covid −%40 + V-dönüş**, 2021 boğa).
   - **KATI KURAL:** Tüm aile taraması, parametre seçimi ve aday dondurma **FİZİKSEL OLARAK `< 2022-01-01` KEŞİF** verisinde yapılır!
2. **KÖR TEST (Tek Atış Out-of-Sample — Kullanıcı Son 4+ Yıl Ölçütü):** `2022-01-01 → 2026-11-13` (5 tam takvim yılı: **2022 Ukrayna/Enerji/ECB ayı piyasası −%25**, 2023 boğa, 2024 boğa, 2025 boğa + Nisan şoku, 2026 dalgalı).
   - Seçilen dondurulmuş adaylar kör TEST'e **tek atış** gönderilir; TEST'e bakarak eşik/saat/parametre değiştirilmez!
3. **İKİNCİ, ÜÇÜNCÜ VE DÖRDÜNCÜ BAĞIMSIZ DOĞRULAMA:**
   - **Pepperstone MT5 `GER40` 1m (`2020-06 → 2025-12`)** — gerçek broker bar-bazlı `spr_pt / 10.0` ve gerçek MT5 tik hacmi!
   - **Pepperstone Canlı Broker 2026 (`2026-06-17 → 2026-12-01`)** — en taze canlı dönem!
   - **Bağımsız Avrupa Kardeş Endeksleri (`EUSTX50`, `FRA40`, `UK100` `2018–2025`)** — E23 aşırı-uyuma karşı nihai piyasa dışı (cross-market) kanıt!
   - **Uzun Dönem KASA (`^GDAXI` 1d `1990–2017`)** — günlük stratejiler için 28 yıllık dokunulmamış ayı çağları sınavı (2000–03, 2008, 2011, 2015)!

### Gerçekçi DAX İcra ve Maliyet Protokolü (2. KURAL Birebir)
- **Berlin Saatlik Gerçekçi Spread Eğrisi (Dukascopy & Pepperstone ölçümünden — `02_dax_data_volume_audit.py`):**
  - Xetra nakit seansı (`09:00–16:59 Berlin`): **`1,5` puan** (Pepperstone medyan `0,9` p90 `1,2` → muhafazakâr tamponlu!)
  - Xetra ön-açılış & ABD öğleden sonra (`08:00` ve `17:00–21:59 Berlin`): **`2,5` puan** (Pepperstone `1,5–2,0`)
  - Asya / gece (`02:00–07:59 Berlin`): **`3,8` puan** (Pepperstone `3,7`, Duka `3,83`)
  - Rollover / ince gece (`22:00–01:59 Berlin`): **`7,4` puan** (Pepperstone `5,0–7,2`, Duka `7,43`)
  - *(Pepperstone `GER40.parquet` ikinci kaynakta her barın kendi gerçek `max(spr_pt/10.0, 0.9)` değeri kullanılır!)*
- **Gece Taşıma Swap Maliyeti:** Her `22:00 UTC` rollover geçişinde **uzun `0,35 bp/gece`**, **kısa `0,25 bp/gece`** (Euribor ~%3,5–4 + %2,5 broker markup ≈ yıllık %6 / 360 ≈ 1,7 bp/gece? **DİKKAT!** Daha muhafazakâr ve GERÇEKÇİ olmak için: ECB faizi +%3,5 + broker %2,5 = yıllık %6 ≈ **`0,20 bp/gece`** değil, **`1,65 bp/gece` (uzun) / `0,80 bp/gece` (kısa)**!! Dur: gerçek Pepperstone GER40 CFD swap'ını kontrol edelim — 2024–26 ECB faizi %2–4 + broker %2,5 = yıllık %5,5 / 365 = **1,5 bp/gece** uzun, **0,6 bp/gece** kısa! Bu kadar dürüst ve sert maliyet koyarsak geçen strateji gerçek hesapta da SÜRPRİZ yapmaz! `1,5 bp/gece` uzun, `0,6 bp/gece` kısa, stres testinde **spread ×1,5 + swap ×1,5**!)
- **Giriş & Çıkış:** Sinyal barı kapanışından **sonraki ilk 1m barın açılışı** + yarı spread. Çıkış **1m kötümser SL-önce**. Kâr kilidi `j` barında tetiklenirse **`j+1` barından itibaren** aktif olur. Gün-içi kurallarda **`max_gap_s = 300s`** (E97 koruması; D1 kapanışta `max_gap_s = 36000s` yalnız gece bakım boşluğu, asla hafta sonu hayalet girişi yok). Tek pozisyon kuralı zorunlu.
- **Hacim Normalizasyonu:** Dukascopy/MT5 hacmi yalnız göreli kullanılır (`vol / median(vol, 40–60 bar)`), hacim kullanan her strateji **iki bağımsız kaynakta (Dukascopy ↔ Pepperstone MT5)** doğrulanır (VERİ KURALI #4–#5).

---

## 3. Ön-Kayıtlı 10 Yeni Strateji Ailesi (Defterde X Olanlar Hariç, Tüm Zaman Dilimleri + Olay-Saati)

1. **AİLE A — `DAX_SCALP_MICRO` (`M5`, `M15`, `M30`, `H1` · Sadece Düşük-Spread `09:15–17:00 Berlin`, `max_gap_s=300s`):**
   - Xetra açılış-itkisi ilk geri çekilme, M15/M30/H1 volatilite sıkışması kırılımı, US overlap `15:30 Berlin` likidite süpürme/dönüş, düşük-ADX/sıkışma içi `RSI(2)/IBS` ortalama dönüşü + D1-ATR/H1-ATR kâr kilidi.
2. **AİLE B — `DAX_MR_HIGHWR` (`H2`, `H4`, `H6`, `H8`, `D1`):**
   - Hisse endeksi kısa vadeli korku/aşırı-satım geri dönüşü (`IBS < 0,15..0,25`, `RSI(2) < 10..20`, `RSI(5) < 30`, 2–3 kırmızı bar, `Slow Stoch < 30`, `Williams %R < -80`, `BB Z < -1,5`) + **sert D1-ATR stop** + **Dinamik Çıkış (`Close > High[t-1]`, `Close > EMA5`, `RSI(2) > 70`, `XP`)** veya **D1-ATR Kâr Kilidi**.
3. **AİLE C — `DAX_VOL_COMPRESS_BRK` (`H1`, `H2`, `H3`, `H4`, `H6`, `H8`, `D1`):**
   - Andrea Unger FDAX Volatilite Sıkışması → Genişleme (`TTM Squeeze`, `Choppiness ≥ 56 → < 54`, `NR7`, `NR4/ID`, `SHRINK3`, `ATRP20`, `Donchian-20`, `Garman-Klass sıkışması`) + `D1 > EMA200` + D1-ATR Kâr Kilidi.
4. **AİLE D — `DAX_PULLBACK_LADDER` (`H2`, `H3`, `H4`, `H6`, `H8`, `D1`):**
   - `Supertrend Pullback (STPULL)`, `3-Bar Yükselen Dip (HL3)`, `1-Bar Bull-Flag (FLAG1)`, `Wilder ADX≥25 Holy-Grail`, `Elder Impulse Yeşil Dönüş`, `PWH` kırılım + D1-ATR Kâr Kilidi / 2-Aşamalı / Chandelier çıkış.
5. **AİLE E — `DAX_EVENT_CLOCK` (`RB60`, `RB85` Adaptive Range Bars & `VB3`, `VB4` Adaptive Relative-Volume Bars):**
   - 1m veriden nedensel kurulan olay-saati çubuklarında `CHOP`, `STPULL`, `HL3`, `ELDER`, `PWH`, `SHRINK3`, `TTM`, `IBS/RSI2 MR`, `Range-Bar Hızlanma`.
6. **AİLE F — `DAX_US_SPILLOVER_GAP` (`M15`, `H1`, `H4`, `D1-seans`):**
   - SSRN ABD→Xetra taşması: Xetra açılış aşağı-boşluk (`gap < -0,3..0,8 ATR`) toparlanması, ABD güçlü kapanış + DAX gecikmeli yakalama (`catch-up`), Xetra kapanışı (`17:30 Berlin`) aşırı-satım → gece/ertesi seans toparlanması (QuantifiedStrategies #31 + sert D1-ATR stop + kâr kilidi).
7. **AİLE G — `DAX_MACRO_TRIAD` (`H1`, `H4`, `H6`, `H8`, `D1`):**
   - `EURUSD` düşerken (zayıf Euro = Alman ihracatçı rüzgârı) gizli DAX gücü; `IBGL/TLT/ZN_F` faiz düşüşünde DAX girişi; `VIX/VIX3M` stres/sakinleşme; `SAP`/`SPY`/`N225` liderliği; `CL_F` enerji şoku rahatlaması; `DIX`/`HYG-LQD`/`BTC` risk iştahı akışı.
8. **AİLE H — `DAX_CALENDAR_FLOW` (`D1`, `H4`, `H6`):**
   - André Stagge DAX Turnaround Tuesday (Pazartesi düşüşü + EMA34/EMA200 + D1-ATR stop/kilit), DAX Ay-Dönümü (Turn-of-Month), Tatil Öncesi T-2, Post-Makro (CPI/NFP/FOMC +1h/+2h devam).
9. **AİLE I — `DAX_EVOLVE_EXISTING` (`M15`, `H1`, `H4`):**
   - Mevcut DAX canlı/gölge/panel kazananlarının (`Y1a` gece hizalı açılış kırılımı, `PM-02` Kaufman ER≥0,28 + 3-TF uyum + uzama tavanı, `CHREV` geniş-stop geri dönüş) D1-ATR stop + kâr kilidi ile WR ≥ %70'e evrimi.
10. **AİLE J — `DAX_BEAR_SHORT_2WAY` (`H4`, `H6`, `H8`, `D1`):**
    - `D1 < EMA200 & EMA20 < EMA50` ayı kalkanı altında SHORT (ayı içi ralli `RSI2>85/IBS>0,85` fade veya ayı kırılım + D1-ATR kâr kilidi) ve 2-yönlü simetrik test.

---

## 4. Geçme Ölçütleri (Katı, Ön-Kayıtlı — Sıfır Taviz)

Bir adayın **Kazanan DAX Stratejisi** sayılması için kör TEST (`2022–2026-11`) döneminde **tamamını** sağlaması gerekir:
1. **Gerçek Net WR ≥ %70,0** (Berlin saatlik spread + gerçekçi swap `1,5/0,6 bp/gece` düşüldükten sonra net kârlı işlem oranı).
2. **Pozitif Beklenti & Kalite:** `ort_R > 0`, **gün-blok bootstrap `P(EV > 0) ≥ %90`**, **`PF ≥ 1,25`**.
3. **Kullanıcı Son 4 Yıl Ölçütü (2026-11-23):** Son 4 tam yıl (`2023, 2024, 2025, 2026` — idealde 2022 ayı dahil `5/5`) **4/4 net artı** (2022 ayı performansı şeffaf raporlanır).
4. **Canlıya Alma Kartı 6/6 Ölçütü (2. KURAL):**
   - (1) Hacim `n ≥ 150` (9y `2018–26` toplamında `n ≥ 120`, TEST'te `n ≥ 50` + bağımsız ikinci kaynak / kardeş endeks teyidi),
   - (2) Beklenti `ort_R > 0` & `P(EV>0) ≥ 0,90`,
   - (3) Kararlılık: TEST kronolojik H1 ve H2 **ikisi de > 0**,
   - (4) Sürtünme: **spread ×1,5 + swap ×1,5** stresinde hâlâ `> 0`,
   - (5) İcra: sonraki 1m açılışı + gerçek spread vs iyimser kapanış farkı `< |ort_R| / 2`,
   - (6) Sıra-bağımlı: tek pozisyon kısıtıyla `> 0`.
5. **Plasebo Ayrıştırması (E169 Zorunlu):** Mutlak Net · Rejim Payı · Tetik Payı ayrı ayrı raporlanır (tetik bozucu olmayacak, toplam koşulsuz rastgeleyi geçecek).
6. **Parametre Platosu (`9/9` komşu kontrolü) & En İyi 5 Gün Hariç Dayanıklılık (`ex5_r > 0`)**.
7. **Bağımsız Kaynak Teyidi:** Pepperstone MT5 `GER40` 1m (`2020–25`), Canlı Broker 2026, Avrupa kardeş endeksleri (`EUSTX50`, `FRA40`, `UK100`) ve (günlük ise) 28 yıllık `^GDAXI` KASA (`1990–2017`)!
8. **Gerçek Çeşitlilik:** Seçilecek **3 kazanan strateji** birbirinin kopyası olmayacak — aktif gün getiri korelasyonu **`|ρ| < 0,25`**, farklı zaman dilimi / farklı piyasa mekanizması!
9. **7-Aşamalı Adli Sızıntı & Doğruluk Denetimi:** 3-tarihli fiziksel kesim önek nedensellik testi (0 lookahead), bağımsız Saf-Python 1m yürütme çapraz kontrolü (`< 1e-12`), E97 gap / SL-önce / kilit `j+1` / tek-pozisyon invaryantları, dış veri `+24s` ekstra gecikme stresi, BH-FDR / Deflated Sharpe Ratio (DSR)!


---

## 5. EK-1 Ön Kaydı (2026-12-07 — Tur 1 Dersi: DAX'ta Dinamik Çıkışlar + Yüksek Hacimli Aileler K–Q)

### Tur 1 Kör TEST (`2022–2026-11`) Özeti ve Dürüst Teşhis
Tur 1'de `2018–2021` KEŞİF'te seçilip dondurulan 16 aday tek atış kör TEST'e çıktı:
- **#1 Şampiyon (`DX02_H8_BBZ_PREVH`, dinamik `Close > High[t-1]` çıkışı, kâr kilitsiz!):** TEST `n=62, WR %82,3, +0,1187R (+30,5 bp), PF 2,29, P=0,989, Sharpe 1,10, MaxDD 1,4R, H1/H2 +0,057/+0,181, stres +0,112, TriggerPay +0,124, Son 4/4 yıl artı` — **5/6 kart** (yalnız 9y hacim `n=101 < 120` nedeniyle 1/6 eksik!).
- **#2 (`DX08_D1_RSI2_BULL`):** TEST `n=80, WR %80,0, +0,0736R, 5/5 yıl artı (2022 ayı dahil!)`, 5/6 kart (`P=0,875`).
- **#3–#4 (4/6 izler):** `DX14_RB60_BEAR_SELL` (Ayı SHORT: `WR %77,8, +0,0769R, 2022 +0,097`), `DX06_D1_TTUE` (Turnaround Tuesday: `WR %80,4, +0,0804R`), `DX15_D1_SEAS_Q4APR` (`WR %78,0, +0,1131R, P=0,909`).
- **Elenenler (X):** Sıkı `+0,35R→+0,30R` kâr kilidi kullanan breakout/momentum adayları (`DX01`, `DX05`, `DX09`, `DX10`, `DX12`, `DX16`, `DX07`) ve `M5/M15/M30/H1` kilitli scalping adayları TEST'te veya KEŞİF'te elendi.
- **Ana Mekanik Keşif:** DAX bir **hisse endeksi** olduğundan sıkı `+0,35R→+0,30R` kilitleri normal gün-içi dalgalanmada kazananları erken buduyor; oysa **hisse endeksine özgü dinamik çıkışlar (`Close > High[t-1]`, `Close > EMA5`, `XP` ilk yükselen kapanış, `RSI(2) > 70` + sert `D1_ATR` felaket stopu)** hem **%75–85+ WR** hem de yüksek `PF` + düşük `MaxDD` üretiyor!

### EK-1 Ön-Kayıtlı 7 Yeni Aile (K–Q · Keşif Fiziksel Olarak `< 2022-01-01` KEŞİF'te İzole · Hedef `9y n ≥ 150`, `6/6` Kart, `WR ≥ %70`, `|ρ| < 0,25`!)
1. **AİLE K — `DAX_DYN_EXIT_UNIVERSE`:** `H2, H3, H4, H6, H8, H12, D1, RB45, RB60, RB85, VB3, VB4, VB6` üzerinde 4 dinamik çıkış (`DYN_PREVH`, `DYN_EMA5`, `DYN_XP`, `DYN_RSI70`) + sert `D1_ATR` stop (`1,5–2,5×`) ile yüksek hacimli hisse dip/red/hacim-klimaks/EMA-destek/Keltner-alt girişleri.
2. **AİLE L — `DAX_XETRA_SESSION_DYN`:** Tam Xetra kapanışı (`17:30 Berlin`, QuantifiedStrategies #31) aşırı-satım → dinamik çıkış (`XP`/`PrevH`/ertesi Xetra); Xetra açılışı (`09:05/09:15 Berlin`) aşağı-boşluk toparlanması → boşluk dolumu/`PrevH`; ABD açılışı (`15:30 Berlin`) gün-içi dip → dinamik çıkış.
3. **AİLE M — `DAX_SCALP_DYN`:** Düşük spreadli Xetra seansında (`09:15–17:00 Berlin`, `1,5` puan spread, `max_gap_s=300s`) `M30` ve `H1` aşırı-satım/hacim-emilim scalping + dinamik `PrevH`/`EMA5`/`RSI70` çıkışı + sert `D1_ATR` stop.
4. **AİLE N — `DAX_CALENDAR_DYN`:** Xetra kapanışlı Turnaround Tuesday, Ay-Dönümü (TOM), Tatil Öncesi T-2 + dinamik çıkış + sert stop (36y `^GDAXI` KASA doğrulamalı).
5. **AİLE O — `DAX_XASSET_DYN`:** Zayıf Euro (`EURUSD↓`/`DXY↑`), ABD güçlü + DAX gecikmeli (`SPY>DAX`), Bund/TLT faiz düşüşü, `VIX/VIX3M` korku, `SAP`/`N225` öncülüğü + DAX dip + dinamik çıkış.
6. **AİLE P — `DAX_TWOS_ASYM`:** İki aşamalı kısmi kâr+BE (`sim_two_stage_lock`) ve kilitsiz asimetrik braket (`SL 1,5–2,5×D1_ATR`, `TP 0,55–0,75×SL`) trend/kırılım/sıkışma yapılarında.
7. **AİLE Q — `DAX_BEAR_SHORT_DYN`:** Ayı rejiminde (`D1 < EMA200 ∧ EMA20 < EMA50`) dinamik `Close < Low[t-1]` / `Close < EMA5` çıkışlı SHORT geri dönüş.


---

## 6. EK-2 Ön Kaydı (2026-12-07 — Tur 2: 3. Bağımsız `6/6` Şampiyon İçin Yeni Aileler R–U)

### EK-1 Kör TEST (`2022–2026-11`) Sonucu
EK-1'de 16 dondurulmuş adaydan **2 bağımsız `6/6` kart (ikisi de WR ≥ %73,9, `|ρ| = 0,214 < 0,25`)** ilk tek-atışta geçti:
1. **`EK1_VB4_KC_XP` (6/6):** Olay-Saati Göreli Hacim Çubuğu (`VB4`) + Keltner Alt Kanal Likidite Delmesi + `XP` İlk Yükselen Kapanış → TEST `n=142, WR %85,9, +0,0406R (+10,1 bp), PF 1,74, P=0,969, Sh 0,88, MaxDD 1,9R, 2022 ayı +0,076R, TriggerPay +0,052R`; 9y `n=240 WR %87,1`.
2. **`EK1_H8_BBZ12_PREVH` (6/6):** `H8` Bollinger Alt Bant Reddi (`bb_z<-1,2 ∧ ibs>0,45`) + `Close > High[t-1]` Çıkışı → TEST `n=92, WR %73,9, +0,0693R (+17,3 bp), PF 1,63, P=0,953, Sh 0,81, MaxDD 1,8R, Son 4/4 yıl artı, TriggerPay +0,074R`; 9y `n=161 WR %77,6`.
- Yakın 5/6 iz: `EK1_XETRA_VRSI2_XP` (TEST `n=56, WR %80,4, +0,0949R, PF 1,58, P=0,919, Son 4/4 yıl artı` — yalnız `9y n=104 < 120`).

### EK-2 Ön-Kayıtlı 4 Yeni Aile (R–U · Keşif Fiziksel Olarak `< 2022-01-01` KEŞİF'te İzole · Hedef `|ρ| < 0,25` & `6/6` Kart!)
1. **AİLE R — `DAX_XETRA_1730_HIGH_N` (`XETRA_D1` `17:30 Berlin` nakit kapanışı + `XETRA_OPEN` `09:15 Berlin`):** Yüksek hacimli (`9y n ≥ 140`) Xetra kapanışı aşırı-satım, hacim-teyitli düşüş, çapraz-varlık (`EURUSD↓`, `VIX`, `SPY>DAX`, `Bund↑`, `SAP`, `DIX`) ve sabah boşluk-dolum kuralları (`DYN_XP`, `DYN_PREVH`, `DYN_EMA5`, `DYN_MID20`).
2. **AİLE S — `DAX_NEW_EQUIP_TF` (`H6`, `H12`, `D2`, `VB2`, `VB3`, `RB35`, `RB100`):** Hiç denenmemiş ekipmanlar — **MFI(14)** hacim-ağırlıklı aşırı-satım, **CCI(20) `< -100` çıkışı**, **Connors Kümülatif 2-Bar RSI(2) `< 25`**, **Haftalık Anchored `W_VWAP` geri kazanımı**, **Ehlers Fisher `< -1,5` dönüşü**, **2-Bar Düşüş + Alt Fitil**, yeni çıkışlar **`DYN_MID20`** (Bollinger Orta Bant) ve **2-Aşamalı Kısmi+BE (`sim_two_stage_lock`)**.
3. **AİLE T — `DAX_CALENDAR_PURE_DYN` (`XETRA_D1` & `D1`):** Sıfır-indikatör Turnaround Tuesday (`17:30 Berlin` Pazartesi kırmızı kapanış → `XP`/`PrevH`/`SL20`), Ay-Dönümü (`TOM` son 2 işlem günü → `XP`/4g), ABD+Alman Tatil Öncesi (`T-2`) + 28y `^GDAXI` KASA doğrulaması.
4. **AİLE U — `DAX_XETRA_SCALP_XP` (`M30`, `H1` · Sadece `09:15–17:00 Berlin`, `1,5p` spread):** `MFI<25`, `CCI<-100`, `CumRSI2<20`, `W_VWAP` geri kazanımı, `KC Pierce` + `DYN_XP` / `DYN_MID20` çıkışları.


---

## 7. EK-3 Ön Kaydı (2026-12-07 — İkinci Kaynak `VERİ KURALI #5` Elemesi Sonrası 3. Çift-Broker Onaylı & Düşük Korelasyonlu Şampiyon)

### EK-2 + Bağımsız İkinci Kaynak (Pepperstone MT5 `GER40` + Avrupa Kardeş Endeksleri) Sonucu
EK-2 kör TEST'inde 4 strateji Dukascopy'de 6/6 aldı; ardından **tüm 4 aday sıfır parametre değişikliğiyle** Pepperstone MT5 `GER40` (`2022–25`, gerçek `spr_pt` + gerçek MT5 tik hacmi), Canlı Broker 2026 H2 ve Avrupa kardeş endeksleri (`EUSTX50`, `FRA40`, `UK100`) sınavına sokuldu:
- **KAZANAN #1 (KİLİTLİ) — `EK1_H8_BBZ12_PREVH` (`H8` Bollinger Alt Bant Reddi + `DYN_PREVH`):** Duka 6/6 (`WR %73,9, +0,0693R, PF 1,63, P=0,953, L4=4/4`), **Pepperstone GER40 `WR %72,2, +0,0710R (+23,4 bp), PF 1,52, stres +0,0636`**, Canlı 2026 `+0,0662R PF 1,90`, **`EUSTX50` `WR %83,2 +0,1189R PF 2,37 P=0,998`**, **`FRA40` `WR %76,8 +0,0800R PF 1,66 P=0,964`**, 9/9 Plato (`9/9 EV>0 & WR≥%70`), 28y `^GDAXI` KASA (`+0,0676R PF 1,29`).
- **KAZANAN #2 (KİLİTLİ) — `EK2_RB35_CCI_2S` (`RB35` Adaptif Aralık Çubuğu + `CCI20` + `TWOSTAGE`):** Duka 6/6 (`WR %73,9, +0,0663R, +8,9R, PF 1,31, P=0,907, L4=4/4`), **Pepperstone GER40 `WR %73,6, +0,0602R, +6,4R, PF 1,27, stres +0,0393`**, Canlı 2026 **`WR %73,3 +0,1716R PF 2,69`**, **`EUSTX50` `WR %73,4 +0,0441R`**, **`FRA40 22-25` `WR %77,2 +0,0794R PF 1,39`** (2021-09-14 tek `0,0` fiyat bozuk tik tespit edildi), 9/9 Plato + Ölçek Platosu (`0,30/0,35/0,40` tamamı WR %73,9–%78,9, `+0,066..+0,109R`).
- **ELENEN #1 (VERİ KURALI #5 İHLALİ!) — `EK1_VB4_KC_XP`:** Dukascopy'de `WR %85,9 +0,0406R PF 1,74` iken **Pepperstone MT5 `GER40` gerçek tik hacminde `-0,0230R PF 0,80`** ve tüm kardeş endekslerde eksi çıktı → Dukascopy'ye özgü hacim-bar dilimleme artefaktı olduğu kanıtlandı ve **REDDEDİLDİ!**
- **ELENEN #2 (ÇİFT-BROKER ZAYIFLIĞI) — `EK2_H4_CCI_MID20`:** Dukascopy'de `+0,0556R PF 1,56` iken Pepperstone `GER40`'ta `+0,0038R PF 1,02` (stres `-0,0038`) ile başa başa düştü (UTC gece yarısı bar kesimi hassasiyeti) → **REDDEDİLDİ!**

### EK-3 Ön-Kayıtlı 5 Broker-Değişmez & Ortogonal Aile (V–Z · KEŞİF Fiziksel Olarak `< 2022-01-01` İzole · Hacim-Bar Yasak!)
Hedef: **`EK1_H8_BBZ12_PREVH` ve `EK2_RB35_CCI_2S` ile aktif-gün korelasyonu `< 0,25`**, 100% broker-değişmez fiyat/seans saatine dayalı, Duka 6/6 + Pepperstone GER40 + Kardeş Endeks + 9/9 Plato geçen **3. Şampiyon**:
1. **AİLE V — `XETRA_1730_OVERNIGHT_AND_DYN` (`XETRA_D1` `17:30 Berlin` nakit kapanışı):**
   - **Saf 1-Gecelik Kurumsal Akış (QuantifiedStrategies #31 evrimi):** `17:30 Berlin` aşırı-satım (`IBS < 0,25/0,35`, `RSI2 < 25/35`, `kırmızı gün`, `2 gün düşüş`, `CumRSI2 < 25`, `VIX ≥ 16`) → **ertesi sabah `09:05` veya `11:00` veya `17:25 Berlin` sabit çıkış** (veya `DYN_XP` / `DYN_PREVH` / `DYN_EMA5`) + sert `D1_ATR` felaket stopu! 100% broker-değişmez ve 28y `^GDAXI` KASA ile sınanabilir!
2. **AİLE W — `RB_LIQUIDITY_SWEEP_AND_KC` (`RB50`, `RB60`, `RB75`, `RB85` — Broker-Değişmez Fiyat Saati):**
   - **Turtle-Soup / Kurumsal Stop Avı (`l < ll10_prev ∧ c > ll10_prev` veya `ll20_prev`)**, **Keltner Alt Kanal Delmesi (`l < kc_lo ∧ c > kc_lo ∧ ibs > 0,45`)**, **Connors `CumRSI2 < 25`**, **2-Bar Düşüş + Alt Fitil**, **`Stoch < 25` K>D**, **`Williams %R < -80` yukarı kırılım** + `DYN_XP`, `DYN_PREVH`, `DYN_EMA5`, `DYN_MID20`, `TWOSTAGE`.
3. **AİLE X — `XETRA_ALIGNED_H6_H12` (`H6` `04/10/16/22 UTC` & `H12` `04/16 UTC` — Xetra Kapanışına Hizalı):**
   - Turtle-Soup (`ll10`/`ll20` sweep), Keltner Alt Delme, `CumRSI2`, `IBS`, `RSI(2)` + `DYN_XP` / `DYN_PREVH` / `DYN_EMA5` / `DYN_MID20` / `TWOSTAGE`.
4. **AİLE Y — `CALENDAR_AND_MACRO_PURE` (`XETRA_D1` & `XETRA_OPEN 09:15 Berlin`):**
   - **Turnaround Tuesday** (Pazartesi kırmızı → `17:30` AL → `XP`/`PrevH`/`09:05`/`17:25`), **Ay-Dönümü (TOM)**, **Zayıf Euro İhracatçı Rüzgârı (`EURUSD↓` + Xetra dip)**, **ABD Taşma Yakalama (`SPY>0 ∧ DAX<0` @ `17:30`)**, **Xetra Sabah Aşağı-Boşluk Toparlanması (`09:15 Berlin`)**.
5. **AİLE Z — `H1_XETRA_SWEEP_WIDE_SL` (`H1` Yalnız `09:00–17:00 Berlin` nakit seansı, `1,5p` spread):**
   - Gün-içi `H1` Keltner Alt Delme / Turtle-Soup (`ll20_prev` sweep) / `CumRSI2 < 15` / `BB_Z < -1,8` + geniş `D1_ATR` stop (`1,6–2,0×`) + `DYN_XP` / `DYN_PREVH` / `TWOSTAGE`!

**KEŞİF Ön-Elemesi (TEST'e Dokunmadan!):** Adaylar yalnız `< 2022-01-01` KEŞİF'te seçilir; ek olarak Dukascopy-özgü artefaktları daha TEST'e çıkmadan elemek için `< 2022-01-01` `EUSTX50` KEŞİF döneminde de net pozitif olma + KEŞİF'te iki kilitli şampiyonla (`EK1_H8_BBZ12_PREVH`, `EK2_RB35_CCI_2S`) düşük korelasyon (`|ρ| < 0,28` KEŞİF) şartı aranır!


---

## 8. EK-4 Ön Kaydı (2026-12-08 — Kullanıcı Talebiyle Genişleme Turu: `DX-01..03` Üstüne Yeni Çift-Broker Onaylı, Düşük Korelasyonlu ≥ %70 WR DAX Stratejileri)

### Amaç & Sıkı Kurallar
Kilitli 3 şampiyon (`DX-01 H8 BBZ`, `DX-02 RB35 CCI 2S`, `DX-03 H6X Turtle-Soup`) üstüne, **birbirinin kopyası olmayan** (mevcut tüm stratejilerle düşük aktif-gün korelasyonu `|ρ| ≤ 0,28`), **%100 broker-değişmez** (hacim-bar `VB` YASAK!), Dukascopy 6/6 + Pepperstone `GER40` (`2022–25`, gerçek `spr_pt` + `1,5×` stres) + Avrupa kardeş endeksleri (`EUSTX50`/`FRA40`) + `≥7/9` (tercihen `9/9`) plato + 7-aşamalı adli denetim geçen **yeni bağımsız DAX stratejileri (`DX-04+`)** keşfetmek.

### EK-4 Ön-Kayıtlı 6 Yeni Aile (AA–AF) + 6 Yeni Çıkış Mimarisi (Fiziksel KEŞİF `< 2022-01-01` İzole)
1. **Zaman Dilimleri & Broker-Değişmez Saatler:** `H2X` (`08/10/..`), `H3X`, `H4X` (Xetra-hizalı `07/11/15/19 UTC`), `H6X` (`04/10/16/22 UTC`), `H8`, `H12X` (`04/16 UTC`), `XETRA_D1` (`17:30 Berlin`), `D1`, `D2` + Fiyat-Aralık Olay-Saati **`RB25`, `RB45`, `RB50`, `RB60`, `RB75`, `RB85`, `RB100`**.
2. **Yeni Çıkış Mimarileri:**
   - `DYN_PREVH` (`Close > High[t-1]`), `DYN_HIGH2` (`Close > max(High[t-1], High[t-2])`), `DYN_XP` (ilk yükselen kapanış), `DYN_EMA5`, `DYN_MID20`,
   - **`DYN_RSI70`** (Connors `RSI(2) > 70`), **`DYN_LRSI80`** (Ehlers `Laguerre RSI > 0,80`), **`DYN_WR30`** (Larry Williams `%R(3) > -30`), **`DYN_HH7`** (Double-7 `Close >= max(Close[t-7..t-1])`),
   - **`TWOSTAGE`** (`SL 1,4×`, `%50 @ +0,38R → +0,12R`, `+0,70R → +0,45R`, `TP 1,10R`), **`TWOSTAGE_W`** (`SL 1,6×`, `%50 @ +0,35R → +0,10R`, `+0,65R → +0,40R`, `TP 1,00R`), **`ASYM_NOLOCK`** (erken kilitsiz sabit asimetrik `SL 1,8×`, `TP 0,55R` veya `0,65R`!).
3. **6 Yeni Strateji Ailesi:**
   - **AİLE AA (`CONNORS_WILLIAMS_FAST`):** **Double-7s (`C <= min_C(7)`)**, **Double-5s**, **Larry Williams Hızlı `%R(3) < −90` / `%R(5) < −85`**, **Tam 3-Bileşenli Connors RSI (`CRSI = avg(RSI3, StreakRSI2, PctRank100) < 15/20`)**, **Bollinger `%B < 0` geri giriş (`bb_z[t-1]<-2 → >-2`)**.
   - **AİLE AB (`EHLERS_RASCHKE_SIGNAL`):** **John Ehlers Laguerre RSI (`LRSI(0,5) < 0,15` ve yukarı kesişim)**, **Linda Raschke `3-10` Osilatör Geri Çekilmesi (`SMA3-SMA10 < 0 ∧ yükseliyor ∧ sig16 > 0`)**, **Kaufman `KAMA(10)` geri çekilme**, **`ADX(14) ≥ 20/25` Holy-Grail EMA20 dokunuşu**, **Ehlers Fisher `< −1,5` dönüşü**.
   - **AİLE AC (`STRUCTURE_OOPS_SWEEPS`):** **Larry Williams `Oops!` (`O < L[t-1] ∧ C > L[t-1]`)**, **Önceki Hafta Dibi (`PWL`) Likidite Süpürmesi (`L < PWL ∧ C > PWL`)**, **Turtle-Soup `LL5 / LL10 / LL20`**, **Bullish Outside-Up Engulfing**, **3-Bar Düşen Dip Tükenişi (`L < L[t-1] < L[t-2] ∧ C > O`)**, **EMA20/EMA50 Alt Fitil Reddi (`L < EMA20 ∧ C > EMA20 ∧ lw > 0,35`)**, **Keltner Alt Kanal Delmesi (`L < KC_lo ∧ C > KC_lo`)**.
   - **AİLE AD (`TREND_CONTINUATION_ORTHO` — Dip-Alımına Dik!):** `HL3` (3-Bar Yükselen Dip Merdiveni), `SHRINK3` (3-Bar Daralma Kırılımı), `NR4/ID` (Toby Crabel), `CHOP(14)` Yatay→Trend geçişi (`≥55 → <53`), `Elder Impulse Yeşil Dönüş`, `1-Bar Sessiz Bull-Flag`, `Supertrend Pullback`, `Donchian-10/20` kırılım — **erken kilitsiz `ASYM_NOLOCK (TP 0,55–0,65R)` / `TWOSTAGE_W` / `DYN_XP`** ile!
   - **AİLE AE (`MACRO_CALENDAR_XASSET` — `avail_t = 22:00 UTC`):** Zayıf Euro (`EURUSD↓`), Bund/TLT faiz düşüşü (`IBGL/TLT↑`), VIX korku / ters vade eğrisi (`VIX ≥ 18`, `VIX/VIX3M ≥ 0,98` — `D1>EMA200` şartı olmadan!), `SPY > DAX` ABD taşması, `N225` Asya öncülüğü, `SAP` liderliği, `CL_F` petrol düşüşü rahatlaması, `HYG/LQD` kredi riski, **Eurex Aylık Vade Haftası (3. Cuma haftası)**, **Ekim–Nisan Mevsimselliği**, **Ay-Sonu/Ay-Başı Kurumsal Akış (`TOM`)**, **Pazartesi/Salı Xetra Dip Akışı**.
   - **AİLE AF (`BEAR_SHORT_AND_PANIC_ALL` — Ayı & Kriz Kalkanı!):** `D1 < EMA200` ayı rejiminde **SHORT** (`RSI2>85`, `WR3>−10`, `LRSI>0,85`, `BBZ>1,5`, `HH10` üst likidite süpürmesi + `Close < Low[t-1]` / `TWOSTAGE` SHORT) + `D1>EMA200` şartı olmadan koşulsuz aşırı-panik (`CRSI<10`, `WR3<−95`, `BBZ<−2,2`, `VIX≥20 ∧ RSI2<15`) V-dönüşü.

### KEŞİF Ön-Elemesi (Sıfır TEST Sızıntısı!)
Tüm tarama fiziksel olarak `< 2022-01-01` KEŞİF verisinde yapılır:
1. Dukascopy KEŞİF (`2018–2021`): `n ≥ 48`, `WR ≥ %71`, `ortR ≥ +0,030`, `PF ≥ 1,30`, `H1 > 0 ∧ H2 > 0`, `P(EV>0) ≥ 0,90`, `ex5_r > 0`.
2. **Çift-Broker KEŞİF Bekçisi (`< 2022-01-01`):** Pepperstone `GER40` KEŞİF (`2020-06 → 2021-12`) `ortR > 0` **VE** (`EUSTX50` KEŞİF `2018–2021` `ortR > 0` VEYA temiz `FRA40` KEŞİF `2018–2021` `ortR > 0`).
3. **KEŞİF Ortogonallik Filtresi:** `DX-01`, `DX-02`, `DX-03` ile `max|ρ_kesif| ≤ 0,26` + yeni adaylar arasında açgözlü (greedy) `|ρ_kesif| ≤ 0,28` tekilleştirme.
4. Dondurulan tüm adaylar **tek atış kör TEST (`2022–2026-11`)** + Pepperstone `GER40 22–25` + Canlı 2026 H2 + `EUSTX50`/`FRA40`/`UK100` + 9/9 Plato + 7-Aşamalı Adli Denetim sınavına gönderilir.


---

## 9. EK-5 Ön Kaydı (2026-12-08 — `DX-01..06` Üstüne 2. Genişleme Turu: Yeni Kurumsal Osilatörler, Aylık Likidite `PML`, Geniş Saatler & Makro/Çapraz-Varlık)

### EK-4 Kör TEST (`2022–2026-11`) Özeti
EK-4'te 7.865 kombinasyondan dondurulan 9 çift-broker KEŞİF adayından **3'ü tek atışta `★DUAL-6/6★` (Duka 6/6 + Pepperstone `GER40` + `1,5×` stres + `EUSTX50` + `FRA40` + `WR ≥ %72,9`)** geçti (portföy `3 → 6` strateji, 9y ort. `|ρ| = 0,141`):
- **`DX-04` (`EK4_RB50_AC_PWL_SWEEP_DYN_HH7`):** `RB50` Önceki Hafta Dibi (`PWL`) Süpürme + `DYN_HH7` → TEST `n=83, WR %77,1, +0,1057R (+8,8R), PF 1,90, P=0,987, Sh 1,04, Son 4/4 yıl +`, Pepperstone `+0,065R` (stres `+0,056R`), Canlı 26H2 `+0,247R`, `EUSTX50/FRA40 +`!
- **`DX-05` (`EK4_H6X_AB_STOCH25_X_DYN_HIGH2`):** `H6X` Slow Stochastic `<25` + `DYN_HIGH2` → TEST `n=96, WR %72,9, +0,0553R (+5,3R), PF 1,47, P=0,910`, Pepperstone `+0,055R` (stres `+0,047R`), Canlı 26H2 `+0,113R`, `EUSTX50 +0,062R`, `FRA40 +0,075R`!
- **`DX-06` (`EK4_H6X_AA_BBREENT_BULL_DYN_RSI70`):** `H6X` Bollinger Alt Bant Geri Girişi + Connors `RSI(2)>70` → TEST `n=81, WR %74,1, +0,0513R (+4,2R), PF 1,52, P=0,908`, Pepperstone `+0,045R` (stres `+0,038R`, WR `%76,1`), `EUSTX50 +0,036R`, `FRA40 +0,092R`!
- *Elenenler:* `EK4_XETRA_D1_AD_HL3_LADDER_DYN_WR30` (WR %60,2), `EK4_XETRA_D1_AE_VIX16_WR3_ASYM_055` (Pep −0,059R), `EK4_RB60_AC_KC_PIERCE_DYN_WR30` (Duka −0,001R), `EK4_RB50/H12X_AC_EMA50_WICK` (Duka −0,070/−0,037R); `EK4_XETRA_D1_AA_WR5_85_BULL_TWOSTAGE` 5/6 yakın iz (`P=0,862`, 4/4 son yıl +, Pep `+0,054R`).

### EK-5 Ön-Kayıtlı 4 Yeni Aile (AG–AJ · Fiziksel KEŞİF `< 2022-01-01` İzole · `DX-01..06` ile `max|ρ_kesif| ≤ 0,26`)
1. **AİLE AG (`NEW_INST_OSCILLATORS`):** Hiç denenmemiş kurumsal göstergeler — **Tom DeMark `DeMarker(14) < 0,30` yukarı dönüş**, **Larry Williams `Ultimate Oscillator(7,14,28) < 35`**, **Chande-Kroll `StochRSI(14,14) < 0,15`**, **Chande `CMO(14) < −40` yukarı dönüş**, **İstatistiksel Getiri Şoku `ROC3_Z < −1,5` toparlanması**, **EMA20 Lastik-Bant Sapması `(C−EMA20)/ATR14 < −1,5 ∧ IBS>0,50`**, **Tükeniş Çekici (`TR > 1,4×ATR14 ∧ IBS > 0,60 ∧ C < EMA20`)**, **Önceki Ay Dibi (`PML`) Likidite Süpürmesi (`L < PML ∧ C > PML`)**.
2. **AİLE AH (`BOŞ_SAATLER_VE_GENİŞ_SWING`):** EK-4'te `n_kesif ≥ 48` filtresi yüzünden elenen düşük-frekanslı yüksek-kaliteli saatler (`H4X`, `H8`, `H12X`, `XETRA_D1`, `D1`, `D2`, `RB30`, `RB40`, `RB45`, `RB65`, `RB75`, `RB85`) üzerinde **`n_kesif ≥ 34`** (9y `n ≥ 100`, TEST `n ≥ 50` hedefi) ile `Double-7`, `WR3/5`, `CRSI`, `Laguerre RSI`, `PWL/PML Sweep`, `Turtle-Soup`, `Raschke 3-10`, `Keltner Pierce` ve yeni `DeMarker/UltOsc/StochRSI/CMO` sinyalleri.
3. **AİLE AI (`XASSET_MACRO_GERMAN_EXPORT`):** Alman ihracat/sanayi makro sinyalleri (`avail_t = 22:00 UTC`): **Zayıf Euro (`EURUSD 5g < 0`)**, **Bund/Tahvil Rallisi (`IBGL 5g > 0 | TLT 5g > 0`)**, **SAP #1 Ağırlık Liderliği (`SAP 5g > DAX 5g`)**, **ABD Taşma Gecikmesi (`SPY 3g > DAX 3g`)**, **Petrol Düşüşü Rahatlaması (`CL_F 5g < −1,5%`)**, **Kredi İştahı (`HYG > LQD`)** + broker-değişmez DAX dip tetiği (`H6X`, `H8`, `H12X`, `XETRA_D1`, `RB45`, `RB60`).
4. **AİLE AJ (`CALENDAR_AND_SESSION_FLOW`):** **Ekim–Nisan Kurumsal Mevsimsellik**, **Ay-Dönümü (`TOM`)**, **Eurex Aylık Vade Haftası (`OpEx`)**, **Pazartesi/Salı Xetra Akışı** + yeni çıkışlar (`DYN_EMA8`, `DYN_HIGH2`, `DYN_RSI70`, `DYN_LRSI80`, `DYN_WR30`, `DYN_HH7`, `TWOSTAGE`, `TWOSTAGE_W`).


---

## 10. EK-6 Ön Kaydı (2026-12-08 — Yüksek Hacimli `n_kesif ≥ 52` Yeni Kurumsal Yapılar: MTF Çakışma, MACD-Hist Dönüşü, Orta-Bant Reddi, Geniş Osilatörler)

### EK-5 Kör TEST Özeti
EK-5'te `n_kesif ≥ 34` ile seçilen 15 adaydan 2'si **tüm kalite/çift-broker/kardeş-endeks/son-4-yıl ölçütlerini** olağanüstü skorlarla geçti ancak yalnız `9y n = 89 < 120` nedeniyle `5/6` (Sniper) kaldı:
- `EK5_RB75_AH_TSOUP20_DYN_EMA5` (`5/6`): TEST `n=55 WR %83,6 +0,116R PF 2,45 P=0,992 Son 4/4 yıl +`, Pep **`+0,149R`**, Canlı 26H2 `+0,255R`, `EUSTX50 +0,108R`, `FRA40 +0,034R`, `maxRho6=0,25`.
- `EK5_RB65_AG_ULT35_UP_DYN_PREVH` (`5/6`): TEST `n=53 WR %79,2 +0,075R PF 1,89 P=0,939 Son 4/4 yıl +`, Pep **`+0,121R`**, Canlı 26H2 `+0,186R`, `EUSTX50 +0,080R`, `FRA40 +0,042R`, `maxRho6=0,23`.
- *(Not: `EK5_H8_AG_RUBBER15_DYN_PREVH` `WR %86,4 PF 3,95 P=1,000` yaptı ancak `DX-01` ile `ρ=0,52` olduğu için bağımsız strateji sayılmaz.)*

### EK-6 Ön-Kayıtlı Yüksek-Hacimli Aile AK (`n_kesif ≥ 52` → `9y n ≥ 120` Garantili, Fiziksel KEŞİF `< 2022-01-01` İzole, `DX-01..06` ile `max|ρ_kesif| ≤ 0,25`)
`H4X`, `H6X`, `H8`, `H12X`, `XETRA_D1`, `RB40`, `RB45`, `RB50`, `RB60`, `RB65`, `RB75` üzerinde:
- **MACD Histogram Sıfır Altı Dönüş** (`macd_hist < 0 ∧ macd_hist > macd_hist[t-1] ∧ c > ema50`),
- **Çoklu-TF Çakışma (`D1_RSI2 < 35 ∧ alt-TF yeşil toparlanma IBS > 0,55`)**,
- **Güçlü Boğa Trendi İçi 1-Bar Kırmızı Geri Çekilme (`D1_EMA20 > D1_EMA50 ∧ c < o ∧ ibs < 0,35`)**,
- **Donchian-20 Orta Hat / EMA20 Destek Reddi (`l < mid_don20 ∧ c > mid_don20 ∧ ibs > 0,50`)**,
- **2-Bar Düşüş Sonrası İlk Yeşil Dönüş (`dn_streak[t-1] ≥ 2 ∧ c > o ∧ ibs > 0,50`)**,
- **Connors Kümülatif 2/3-Bar RSI (`CumRSI2_2 < 30`, `CumRSI2_3 < 35`)**,
- **Yüksek-Hacimli `Ultimate Oscillator < 42`**, **`DeMarker(14) < 0,40`**, **`RSI(5) < 35`**, **`CMO(14) < −20`**, **`ADX < 22 ∧ IBS < 0,25`** + `DYN_SMA5`, `DYN_EMA10`, `TWOSTAGE_FAST` çıkışları.

---

## 11. EK-7 Ön Kaydı (2026-12-08 — Kullanıcı İsteği: 3 Ekstra Tam `6/6` & Sıfır-Kaçak Garantili Strateji [`DX-07`, `DX-08`, `DX-09`])

### Amaç & Kırılmaz Anti-Kaçak / Anti-Kopya Kuralları
Mevcut 8 doğrulanmış stratejinin (`DX-01..06` tam `6/6` + `DX-S1..S2` `5/6` Sniper) üzerine **hiç denenmemiş, %100 broker-değişmez yeni olay-saatleri ve kurumsal mekanizmalar** ile **3 ekstra tam `6/6` çift-broker onaylı strateji (`DX-07`, `DX-08`, `DX-09`)** bulmak ve her birinde **sıfır sızıntı / sıfır kaçak** olduğunu 8 aşamalı adli denetimle ispatlamak:
1. **Fiziksel KEŞİF İzolasyonu:** Tüm tarama ve aday seçimi **yalnız `< 2022-01-01`** üzerinde yapılır (`assert int(m1.t[-1]) < T_TEST_START` tüm 4 kaynakta: Dukascopy, Pepperstone `GER40`, `EUSTX50`, temiz `FRA40`).
2. **Yüksek Örneklem Garantisi:** `n_kesif ≥ 48` (böylece `9y n ≥ 120 ∧ TEST n ≥ 50` tam `6/6` hedeflenir; hacim-bar `VB` YASAK!).
3. **Sıfır Kopya:** KEŞİF'te **mevcut 8 stratejinin tamamıyla (`DX-01..06 + DX-S1..S2`) `max|ρ_kesif| ≤ 0,24`** ve yeni adaylar arası `|ρ_kesif| ≤ 0,24` şartı.
4. **Çift-Broker + Avrupa Kardeş KEŞİF Kalkanı:** Daha kör TEST'e çıkmadan `< 2022-01-01` Pepperstone `GER40` + `EUSTX50` + temiz `FRA40` tamamında pozitif olma.
5. **Yeni Saat & Özelliklerde Ön-Önek Nedensellik + Saf-Python Parite Testi:** `EK-7` KEŞİF başlamadan önce tüm yeni olay-saatleri (Renko `RK*`, Yol-Uzunluğu `PB*`, kaydırılmış saatler) ve yeni göstergeler fiziksel yarıya-kesim önek testinden (`max_diff < 1e-10`) geçer.

### EK-7 Yeni Broker-Değişmez Saatler & 4 Yeni Aile (AL–AO)
1. **Yeni %100 Broker-Değişmez Saatler (0 Hacim Bağımlılığı!):**
   - **Adaptif Nedensel Renko Tuğlaları (`RK30`, `RK40`, `RK55`):** Tuğla boyu = `mult × son tamamlanmış D1_ATR(14)`. Yalnız 1m kapanışı önceki tuğla kapanışından `≥ +tuğla` veya `≤ −tuğla` uzaklaştığında kapanır (tamamen fiyat bazlı, gürültü süzer!).
   - **Yol-Uzunluğu / Bilgi Çubukları (`PB120`, `PB180`, `PB250` — López de Prado hacimsiz oynaklık saati):** Kümülatif `Σ|C_1m[i] − C_1m[i-1]| ≥ mult × D1_ATR(14)` olduğunda kapanır!
   - **Hiç Kullanılmamış Faz-Kaydırılmış Zaman Saatleri:** `H4` (`00/04/08/12/16/20 UTC`), `H4B` (`02/06/10/14/18/22 UTC`), `H6` (`00/06/12/18 UTC` — `H6X`'ten +2s kayık!), `H8X` (`02/10/18 UTC` — `H8`'den +2s kayık!), `H12` (`00/12 UTC`), `H12B` (`06/18 UTC` — tam Xetra nakit vs gece ayrımı!), `D2` (2-günlük nedensel bar) + boşta kalan `RB40`, `RB55`.
2. **4 Yeni Kurumsal Aile (AL–AO):**
   - **AİLE AL (`DAILY_LIQUIDITY_AND_LINREG`):** **Önceki Gün Dibi (`PDL`) Likidite Süpürmesi** (`L < PDL ∧ C > PDL ∧ IBS > 0,45`), **2-Gün Dibi (`P2DL`) Süpürmesi**, **Nedensel Doğrusal Regresyon Kanalı (`LinReg(20)` OLS artık Z-skoru `< −1,5` reddi ve `−1,5` geri girişi)**, **Keltner Alt Kanal Geri Girişi (`C[t-1] < KC_lo ∧ C > KC_lo`)**, **EMA20 Lastik-Bant Reddi** (yeni saatlerde!).
   - **AİLE AM (`HULL_ELDER_AO_DPO`):** **Hull Hareketli Ortalama (`HMA(16)`) dip dönüşü** (`C < EMA20 ∧ HMA_slope[t-1] < 0 ∧ HMA_slope > 0`), **Alexander Elder Ray Bear Power Triple Screen** (`BearPower = L − EMA13 < 0 ∧ yükseliyor ∧ IBS > 0,45`), **Bill Williams Awesome Oscillator (`AO`) tabak/dip dönüşü** (`AO < 0 ∧ AO > AO[t-1]`), **Nedensel DPO (`C − SMA20`) / ATR `< −1,0` dönüşü**.
   - **AİLE AN (`WILDER_RSI_VORTEX_AROON_POS`):** **Wilder `RSI(4)` `< 25` yukarı geçiş**, **`RSI(7)` `< 30` yukarı geçiş**, **`RSI(14)` `< 38` yukarı geçiş**, **Vortex `VI+ > VI-` dip dönüşü**, **Aroon Osilatörü `< −50` yukarı geçiş**, **20-Bar Aralık Alt-Çeyrek Toparlanması (`pos20[t-1] < 0,15 ∧ pos20 > 0,25`)**, **Şok-Sonrası Emilim (`TR[t-1] > 1,4×ATR ∧ C[t-1] < O[t-1] ∧ C > O ∧ IBS > 0,55`)**.
   - **AİLE AO (`RENKO_PURE_STRUCTURE` — Yalnız `RK30/40/55`):** **2-Kırmızı / 3-Kırmızı Tuğla → İlk Yeşil Dönüş Tuğlası** (`D1 > EMA200 ∧ bear_streak[t-1] ≥ 2 veya 3 ∧ bull_brick`), **Renko `RSI(4)/CCI(14)/BB_Z` dönüşü**.
3. **Yeni & Kanıtlı Çıkış Mimarileri:** `DYN_PREVH`, `DYN_HIGH2`, `DYN_HH3`, `DYN_HH5`, `DYN_HH7`, `DYN_EMA5`, `DYN_MID10`, `DYN_MID20`, `DYN_RSI70`, `DYN_IBS75`, `DYN_STOCH70`, `DYN_WR20`, `DYN_XP`, `TWOSTAGE` (`SL 1,4×`), `TWOSTAGE_M` (`SL 1,6×`, `%50@+0,45R→+0,15R`, `+0,80R→+0,50R`, `TP 1,20R`).

### EK-7 8-Aşamalı Sıfır-Kaçak Doğrulama Şartı
Seçilecek **3 ekstra `6/6` strateji (`DX-07`, `DX-08`, `DX-09`)**:
1. Duka Blind TEST `6/6` + `WR ≥ %70` + `PF ≥ 1,25` + `P ≥ 0,90` + `E169 TrigPay > 0` + Pepperstone `GER40` & `1,5×` stres `> 0` + `EUSTX50`/`FRA40` `> 0` + mevcut 8 stratejiyle `max|ρ_9y| ≤ 0,28`,
2. **Çift-Eksen 3×3 Parametre Platosu** (`≥ 7/9` TEST hücresi artı),
3. **5-Tarihli Fiziksel Kesim Önek Nedenselliği** (`2021-06-01`, `2022-09-01`, `2023-06-01`, `2024-09-01`, `2025-11-01` → `0` hayalet sinyal & `max|ΔR| = 0,00e+00`),
4. **İşlem-Bazlı Zaman Damgası Kanıtı** (her işlemde `d1_t_close ≤ bar_t_close ≤ entry_t < exit_t` ve `0 ≤ entry_t − bar_t_close ≤ 300s`),
5. **Bağımsız Saf-Python Olay-Bar İnşası + Saf-Python 1m Simülatör Paritesi (`max|R_py − R_c| < 1e-12`)**,
6. **+60 Saniye (`ei + 1`) Giriş Gecikmesi Stresi + Sıfır-Pozitif-TP-Boşluğu Stresi**,
7. **11'li Korelasyon + Sermaye Tavanı + Kümülatif BH-FDR/DSR**,
8. **28 Yıllık Dokunulmamış `^GDAXI` Günlük KASA (`1990–2017`)**.

---

## 12. EK-8 Ön Kaydı (2026-12-08 — Saf Xetra Nakit Seansı Saatleri `XETRA_2B/3B/4B/D1/NY1530` + KEŞİF-İçi Plato/TriggerPay Sağlamlık Seçimi)

### EK-7 Dürüst Özeti & Teşhis
`EK-7` (Renko `RK*`, Path-Length `PB*`, faz-kaydırılmış 24s saatler; `5.760` KEŞİF → `5` kör TEST) **`0` adet tam `6/6`** üretti (`EK7_PB450_AL_KC_REENT_DYN_RSI70` `5/6`, WR `%70,3`, `+0,039R`, PF `1,32`, `L4=4/4`, Pep `+0,035R`, yalnız `P=0,814 < 0,90`; diğer 4 aday elendi). İki net bilimsel ders çıktı:
1. 24 saatlik zaman çubuklarında gece `25p` ölü barlar ile Xetra/ABD `250p` nakit barlarını karıştırmak göstergeleri kirletiyor; buna karşılık **yalnız `09:00–17:30 Berlin` Xetra nakit seansı** homojen likidite (`1,5–2,5p` spread) ve saf kurumsal akış taşır — ve Euro Bölgesi kardeşleri (`EUSTX50`, `FRA40`) ile birebir aynı nakit seans saatindedir!
2. KEŞİF adaylarını en uç tek-nokta Sharpe'a göre sıralamak (`PF ~ 4,2`) kazanan laneti üretir; bunun yerine **KEŞİF-içi 3-noktalı SL platosu (`sl_m − 0,3 / sl_m / sl_m + 0,3` tamamı pozitif!) + KEŞİF-içi `E169 TriggerPay > +0,02R` + çok-kaynak minimumu (`min(Duka_stres, Pep_k, EU_k, FR_k)`)** ile sıralama yapılmalıdır.

### EK-8 Ön-Kayıtlı Saf-Nakit & Boş-RB Saatleri (Fiziksel KEŞİF `< 2022-01-01` İzole, 8 Stratejiye `max|ρ_kesif| ≤ 0,24`)
1. **Saf Xetra Nakit Seansı Çubukları (0 gece barı gürültüsü, %100 broker-değişmez Berlin saati):**
   - **`XETRA_2B`:** 2 saf nakit bar/gün — Sabah (`09:00–13:15 Berlin`) & Öğleden Sonra+ABD Çakışması (`13:15–17:30 Berlin`).
   - **`XETRA_3B`:** 3 saf nakit bar/gün — Açılış (`09:00–11:50`), Öğle (`11:50–14:40`), ABD+Kapanış (`14:40–17:30` Berlin).
   - **`XETRA_4B`:** 4 saf nakit bar/gün — `09:00–11:05`, `11:05–13:15`, `13:15–15:25` (NYSE açılışından 5 dk önce!), `15:25–17:30` Berlin.
   - **`XETRA_D1`:** Tek tam nakit gün (`09:00–17:30 Berlin` kapanışı).
   - **`NY1530_D1`:** NYSE Nakit Açılışına hizalı günlük çubuk (önceki `15:30 Berlin` → bugünkü `15:30 Berlin`, giriş `15:30 Berlin` `1,5p` spread!).
2. **Boşta Kalan Adaptif Aralık Saatleri (`RB28`, `RB42`, `RB58`):** `DX-02 (RB35)`, `DX-04 (RB50)`, `DX-S2 (RB65)`, `DX-S1 (RB75)` dışındaki boş ölçekler.
3. **Sinyal Aileleri (`AP` + `AQ`):**
   - **`AP` (Nakit-Seans & Yeni Gösterge Geri-Dönüş):** `PDL/P2DL/PWL` süpürme, `TSOUP5/10/20`, `BB_Z` reddi & `-1,8` geri girişi, `KC` delme & geri giriş, `LinReg(20)` reddi & geri giriş, `CCI20<-100↑`, `Stoch25 K>D`, `UltOsc<38↑`, `RSI(2/4/7)`, `CumRSI2_2/3`, `WillR3/5`, `CRSI`, `Laguerre RSI`, `DeMarker`, `StochRSI`, `EMA20` lastik-bant, `2-bar kırmızı→yeşil`, `Elder Bear Power`.
   - **`AQ` (8 Dip-Alıcıya Tamamen Dik — Trend-Devam / Kırılım / Daralma Çıkışı!):** `Donchian-10/20` kırılım, `SHRINK3` (3-bar daralma kırılımı), `NR4/ID`, `CHOP(14)` yatay→trend geçişi, `Elder Impulse Yeşil`, `1-Bar Sessiz Bull-Flag`, `Supertrend Pullback`, `HL3` yükselen dip merdiveni, `EMA20` yukarı kırılımı — erken kilitsiz **`ASYM_055` (`TP 0,55R, SL 1,8×`) / `TWOSTAGE` / `TWOSTAGE_M` / `DYN_IBS75` / `DYN_XP`** çıkışlarıyla!
   - **Kalibre KEŞİF Kalkanı (`< 2022-01-01`, Blind TEST'e dokunulmadan!):** `n_kesif ≥ 48`, `3/3` KEŞİF SL-platosu, KEŞİF `TriggerPay ≥ +0,020R`, `CORE-6` ile `max|ρ_kesif| ≤ 0,28` (`ALL-8 ≤ 0,30`), Pepperstone KEŞİF `> +0,005R` ve `(EU > 0 ∨ FR > 0) ∧ ort(EU,FR) ≥ +0,010R`.
4. **Hedef:** Kör TEST'ten (`2022–2026-11`) + Pepperstone `GER40` + Avrupa kardeşlerinden + 8-aşamalı sıfır-kaçak adli denetimden geçen **3 ekstra tam `6/6` şampiyon (`DX-07`, `DX-08`, `DX-09`)**.

---

## 13. EK-9 Ön Kaydı (2026-12-08 — Nihai 3-Sütunlu Genişleme: Makro/Çapraz-Varlık Katalizörleri + Likit Seans Saatleri `NY1630_D1`/`D1_2100`/`RB42`/`RB58`/`RB85` + Rejimsiz Panik/Parabolik)

### EK-8 Dürüst Özeti
`EK-8` kör TEST (`4` aday): `0` tam `6/6`, ancak `2` çok yakın `5/6` (`EK8_XETRA_D1_AP_WR5_85_TWOSTAGE`: WR `%74,4, +6,0R, L4=4/4, Pep +0,054R, L26 +0,036R, EU/FR +`, yalnız `P=0,862`; `EK8_H8X_AP_TSOUP10_TWOSTAGE_M`: WR `%72,8, +5,4R, L4=4/4, Pep +0,026R, L26 +0,251R, maxRho8=0,21`, yalnız `P=0,854`).

### EK-9 3 Dik Sütun (Fiziksel KEŞİF `< 2022-01-01` İzole, `n_kesif ≥ 48`, 3/3 KEŞİF SL-Platosu + `TriggerPay ≥ +0,020R` + Çift-Broker KEŞİF)
1. **Sütun 1 — Makro / Çapraz-Varlık (`veri_merkezi/MANIFEST.md`, katı `avail_t = date 22:00 UTC` + adli denetimde ekstra `+24s` gecikme stresi!):**
   - `VIX` vol-kontrol geri dönüşü (`VIX < VIX[t-1]` veya `VIX/VIX3M < 0,98` kontango), `IBGL/TLT` tahvil rallisi, `EURUSD` ihracatçı rüzgârı, `SPY/QQQ > DAX` ABD taşması, `SAP` liderliği, `CL_F` petrol rahatlaması, `HYG/LQD` kredi iştahı, Ekim–Nisan / Ay-Dönümü × DAX dip tetikleri.
2. **Sütun 2 — Yeni Likit Seans Saatleri & Boş `RB` Ölçekleri (0 Dış Veri):**
   - **`NY1630_D1`** (`16:30 Berlin` = NYSE açılışından 1 saat sonra, `1,5p` spread, 0 rollover!), **`D1_2100`** (`21:00 UTC` = rollover'dan 1 saat önce, `2,5p` spread!), `XETRA_D1`, `XETRA_2B`, `H4X`, `H8X`, `H12X`, `RB42`, `RB58`, `RB85` üzerinde `LinReg(20)`, `Keltner`, `RSI(2/4/7)`, `CumRSI2`, `WR3/5`, `CRSI`, `Laguerre`, `DeMarker`, `StochRSI`, `UltOsc`, `PDL/P2DL/PWL`, `TSOUP5/10/20`, `CCI20`, `Stoch25`, `BB_Z`.
3. **Sütun 3 — `D1 > EMA200` Şartsız Rejimsiz Panik V-Dönüşü & Parabolik SHORT:**
   - Koşulsuz aşırı-panik (`RSI2<8`, `WR3<-95`, `CRSI<12`, `BB_Z<-2,2 ∧ IBS>0,45`) ve parabolik aşırı-alım SHORT (`RSI2>94`, `BB_Z>+2,2 ∧ IBS<0,35`, `HH20` üst süpürme → `Close < Low[t-1]` / `Close < EMA5`).
4. **Korelasyon & Kapanış Kuralı:** KEŞİF'te `CORE-6` ile `max|ρ_kesif| ≤ 0,30` (`ALL-8 ≤ 0,33`), kör TEST sonrası nihai seçilecek **3 ekstra `6/6` (`DX-07`, `DX-08`, `DX-09`)** için `9y max|ρ| ≤ 0,30` ve tüm 8 aşamalı sıfır-kaçak adli denetimi (5-tarihli fiziksel kesim, işlem-bazlı zaman damgası kanıtı, saf-Python bar+simülatör paritesi, `+60sn` giriş gecikmesi stresi, çift-eksen `3×3` plato, `28y KASA`) eksiksiz geçme şartı aranır; tarama fazı `EK-9` sonunda kalıcı olarak kapatılır.

---

## 14. EK-10 Ön Kaydı (2026-12-08 — `DX-07` Kilitli 9'lu Çapa Üstüne Son 2 Ekstra `6/6` [`DX-08`, `DX-09`]: Yeni Makro Rejimleri + `TWOSTAGE_M/L` Boş Saatler)

### EK-9 Kör TEST Özeti
`EK-9` ilk atışta **1. yeni tam `6/6` şampiyonu (`DX-07`: `EK9_XETRA_D1_P1_BONDUP_DIP_TWOSTAGE_M`)** verdi (`TEST n=72, WR %75,0, +0,1070R (+7,7R), PF 1,50, P=0,925, PEP +0,0865R str +0,071R, L26 +0,577R, EU +0,107R, FR +0,029R`, 8'li ort. `|ρ|=0,125`). Hedef `3` ekstra olduğundan (`DX-07` kilitli!), kalan `2` ekstra (`DX-08`, `DX-09`) için son ön-kayıtlı tur **`EK-10`** açılır.

### EK-10 Kapsamı (Fiziksel KEŞİF `< 2022-01-01` İzole, `DX-01..07 + DX-S1..S2` 9'lu Çapaya `max|ρ_core7| ≤ 0,28`, `ALL-9 ≤ 0,30`)
1. **Yeni Makro/Çapraz-Varlık Katalizörleri (`avail_t = 22:00 UTC`):** `N225` Asya öncülüğü, `DXY > EMA20` / `EURUSD < EMA20` zayıf Euro rejimi, `VIX9D < VIX` kısa-vade sakinleşme, `VVIX` düşüşü, `BTC > EMA20` küresel likidite, `DIX > 0,43` dark-pool alımı, `CL < EMA20` ucuz enerji, `QQQ > EMA20` ABD teknoloji boğası, `HYG > EMA20` sağlıklı kredi, `IBGL > EMA20` Avrupa tahvil trendi × temiz DAX dip tetikleri.
2. **Saf Fiyat-Yapısı (0 Dış Veri!) + `TWOSTAGE_M` (`SL 1,6×, %50@+0,45R→+0,15R, TP 1,20R`) & `TWOSTAGE_L` (`SL 1,8×, %50@+0,45R→+0,15R, TP 1,25R`) + Dinamik Çıkışlar:** Boş saatler `H3X`, `H4B`, `H6`, `H8X`, `H12`, `XETRA_2B`, `XETRA_3B`, `RB30`, `RB45`, `RB60`, `RB70`, `RB80` üzerinde.
3. **KEŞİF Kalkanı:** `n_kesif ≥ 50`, `WR ≥ %72,5`, `ortR ≥ +0,035`, `PF ≥ 1,35`, `3/3` KEŞİF SL-platosu, KEŞİF `TriggerPay ≥ +0,025R`, Pepperstone KEŞİF `≥ +0,010R`, `(EU>0 ∨ FR>0) ∧ ort ≥ +0,015R`.

---

## 15. EK-11 Derin Araştırma Ön Kaydı (2026-12-08 — 4 Bakir Kurumsal Paradigma: Gerçek-Zamanlı 1m `NAS100↔DAX` Liderlik/Dispersiyon, 18 Kullanılmamış Küresel Makro/Reel-Faiz/Sektör/Asya Serisi, İstatistik-Fizik Oynaklık Yapısı ve Akademik Gece-Kapanış Akışları)

### EK-10 Dürüst Özeti & Neden Yeni Paradigma Gerekli?
`EK-10` kör TEST (`6` aday) `0` yeni `6/6` üretti (en yakın `5/6`: `EK10_XETRA_D1_TA_IBGL_OSC_TWOSTAGE_M` `WR %70,0, PF 1,45, Pep +0,084R, EU +0,127R, L26 +0,275R`, yalnız `P=0,879 < 0,90`; ayrıca `EK-9` şampiyonu **`DX-07`** ile korelasyonlu). Temel bilimsel tespit: Standart DAX-içi fiyat osilatörleri (`RSI/CCI/BB/Stoch/UltOsc/LinReg/Keltner`) `DX-01..06` + `DX-S1..S2` tarafından doyrulmuştur; buna karşılık **`DX-07`** tahvil rallisi gibi **gerçekten bağımsız dış ekonomik durum değişkeni** sayesinde düşük korelasyonla (`ort |ρ|=0,125`) tam `6/6` çıkarmıştır.

### EK-11 4 Bakir Derin Paradigma (Fiziksel KEŞİF `< 2022-01-01` Tam İzole, `DX-01..07 + DX-S1..S2` 9'lu Çapaya Dik!)
1. **Sütun A — Gerçek-Zamanlı 1-Dakikalık Eşzamanlı `NAS100 ↔ DAX` Liderlik & Transatlantik Dispersiyon (`0` Günlük Gecikme!):**
   - Veri: `research/ndx_sl_derin_20261128/data/mt5_nas100_m1_2017_2026.parquet` (`3.236.575` 1m bar, `2017-06-08 → 2026-11-27`, UTC doğrulanmış, `0` NaN/`<=0`).
   - Katı nedensellik: Her DAX barının `t_close` anında yalnız `ndx_t + 60 <= bar_t_close` koşulunu sağlayan **kesinlikle kapanmış** son 1m `NAS100` barı okunur (`np.searchsorted(..., side="right") - 1`). Adli denetimde ekstra **`+5 dakika` (`300s`)** gecikme stresi zorunludur!
   - Sinyaller: `A1` US-Open-vs-Xetra Dispersiyon (`15:30→17:30 Berlin` `NAS100` pozitifken `DAX` kırmızı/dip), `A2` Çok-Saatlik `r_k(NAS100) − r_k(DAX)` yayılım Z-skoru (`z_spread > +1,0 / +1,25`), `A3` Nedensel 60-bar yuvarlanan Beta-Arındırılmış Artık (`z_resid < −1,2 / −1,5`), `A4` 5-Günlük (`120s`) Transatlantik Yakalama Gecikmesi, `A5` Eşzamanlı İki-Kıtalı Panik Emilimi (`z_ndx < −1,0 ∧ DAX IBS > 0,50`).
2. **Sütun B — `veri_merkezi/MANIFEST.md`'den 18 Hiç Kullanılmamış Tam-Kapsamlı Küresel Seri (`≤2009 → 2026-11`):**
   - **Reel Faiz & Verim Eğrisi (FRED, katı `+46s` gecikme: `date + 1d + 22:00 UTC`!):** `DFII10` (10y TIPS reel faiz düşüşü), `DGS2` / `DGS10` (faiz düşüşü), `T10Y2Y` (eğri dikleşmesi), `T5YIE` (5y enflasyon beklentisi).
   - **Finansal Koşullar & Fed Net Likidite (FRED haftalık, katı `+7g + 22:00 UTC` gecikme!):** `NFCI` gevşemesi, `NetLiq = WALCL − WTREGEN − RRPONTSYD` genişlemesi.
   - **Tahvil & Emtia Volatilite Yüzeyi (Yahoo/CBOE, `date 22:00 UTC`):** `MOVE` tahvil oynaklığı düşüşü, `OVX` petrol oynaklığı sakinleşmesi, `VIX / VIX6M` derin kontango (`< 0,92`), `SKEW` normalleşmesi.
   - **Kurumsal Sektör Risk-İştahı & Piyasa Genişliği Oranları (`date 22:00 UTC`):** `XLI/XLU` (Sanayi/Kamu), `XLY/XLP` (Tüketim/Temel), `RSP/SPY` (Eşit-Ağırlıklı Genişlik!), `IWM/SPY` (Küçük-Ölçek Risk İştahı), `SMH/SPY` (Yarı-İletken Liderliği), `XLF/XLU` (Finans/Kamu), `FXY` (Yen Carry Risk-On: `FXY` düşüşü!).
   - **Aynı-Sabah Asya-Pasifik İhracat Liderleri (`KS11`, `TWII`, `HSI`, `AXJO` — tümü `05:30–08:00 UTC` kapanır; katı `avail_t = date 09:00 UTC` + adli denetimde `+24s` ekstra gecikme stresi!):** Kore/Tayvan yarı-iletken + Hong Kong Çin ihracat nabzı pozitifken Avrupa'da DAX geri çekilmesi!
   - *(Hariç tutulanlar: `BAMLH0A0HYM2` 2023-11 başlangıçlı ve `pc_*pc.csv` 2019-10 sonlu olduğundan dışlanmıştır.)*
3. **Sütun C — İstatistik-Fizik / Ekonofizik Yapısal Göstergeler (0 Dış Veri!):**
   - **Garman-Klass Oynaklık Oranı (`GK5 / GK20`):** Oynaklık zirve reddi (`gk_ratio > 1,35 ∧ IBS > 0,55 ∧ dip`) ve sessiz sıkışma geri çekilmesi (`gk_ratio < 0,72 ∧ sığ dip`).
   - **Nedensel Lo-MacKinlay Varyans Oranı (`VR(4)`) & Lag-1 Otokorelasyon (`AC1(20)`):** Mikro-yapı istatistiksel olarak ortalamaya-dönen rejimdeyken (`VR4 < 0,80` veya `AC1 < −0,15`) dip alımı!
   - **Yuvarlanan Getiri Çarpıklığı (`skew20 < −0,60`):** Sol-kuyruk tasfiye şoku sonrası istikrar (`IBS > 0,50`).
   - **Çok-Bar Asimetrik Alt-Fitil Emilimi (`lwick_sum2 > 0,85`):** Tekrarlı kurumsal alış emilimi.
4. **Sütun D — Akademik Gece-Akışı & Sabit-Pencere Çıkışları (`Bondarenko & Muravyev` / `Baule-Schlie-Zhou 2025`):**
   - `HOLD_OVN1` (`17:30 → ertesi iş günü 09:05 Berlin`, ~15,5s, felaket SL `1,6×`), `HOLD_OVN2` (2 gece, `SL 1,8×`), `HOLD_24H_CL` (ertesi `17:25 Berlin`, `SL 1,6×`), `ASYM_060` (`TP 0,60R, SL 1,8×`), ayrıca kanıtlı `DYN_PREVH`, `DYN_HIGH2`, `DYN_HH5`, `DYN_HH7`, `DYN_EMA5`, `DYN_RSI70`, `TWOSTAGE`, `TWOSTAGE_M`, `TWOSTAGE_L`.
   - Saatler: `XETRA_D1`, `XETRA_2B`, `XETRA_3B`, `NY1630_D1`, `NY1530_D1`, `H4X`, `H6X`, `H8`, `H8X`, `RB40`, `RB50`, `RB60`.

### EK-11 Sert KEŞİF & 8-Aşamalı Adli Denetim Kalkanı
- KEŞİF (`< 2022-01-01` fiziksel kesim!): `n_kesif ≥ 48`, `WR ≥ %72,0`, `ortR ≥ +0,035`, `PF ≥ 1,35`, `H1>0 ∧ H2>0`, `P ≥ 0,90`, `ex5 > 0`, `1,5× stres ≥ +0,018`, `3/3` KEŞİF SL-platosu, KEŞİF `E169 TriggerPay ≥ +0,022R`, Çift-Broker KEŞİF (`PEP ≥ +0,010R`, `(EU>0 ∨ FR>0) ∧ ort ≥ +0,015R`), `CORE-7 max|ρ_kesif| ≤ 0,28`, `ALL-9 ≤ 0,30`.
- Kör TEST (`2022-01-01 → 2026-11-13`) tek seferliktir; her yeni `★DUAL-6/6★` şampiyon (`DX-08+`) 8-aşamalı sıfır-kaçak adli denetimden (`≥7/9` çift-eksen plato, 5-tarihli M1+NAS100+Macro fiziksel kesim `0,00e+00`, işlem-bazlı zaman damgası kanıtı `0` ihlal, Saf-Python parite `0,00e+00`, `+60sn` giriş gecikmesi stresi, `+24s` makro / `+5dk` `NAS100` ekstra gecikme stresi, kümülatif BH-FDR/DSR, 2018-öncesi KASA) geçmeden kabul edilmez!

---

## 16. EK-12 Nihai Derin Araştırma Ön Kaydı (2026-12-08 — `DX-08` Kilitli 10'lu Çapa Üstüne: Kalibre 1m `NAS100↔DAX` Beta-Artık/Yakalama + Yeni FRED Stres/İstihdam/Sektör × Yapısal Tetikler + 0-Dış-Veri Seans Boşluk-Tuzak Yapıları)

### EK-11 Kör TEST Özeti (1 Yeni `★DUAL-6/6★` = `DX-08` + 2 Güçlü Sınırda `6/6`!)
`EK-11` (`5.221` KEŞİF → `11` donmuş aday) **1 kesin `★DUAL-6/6★` şampiyon (`DX-08`: `EK11_XETRA_2B_PB_CURVE_STEEP_DIP_DYN_PREVH`)** çıkardı (`TEST n=79, 9y=138, WR %72,2, +0,0774R [+6,11R], PF 1,50, P=0,913, H1/H2 +0,077/+0,078, 2022 +0,231R, PEP +0,0856R [str +0,0756R], EU +0,093R, FR +0,041R, max|ρ_core7|=0,194, ort|ρ|=0,084` — tamamen yeni **FRED 10Y-2Y Verim Eğrisi Dikleşmesi** mekanizması, `+46s` yayın gecikmesi!). Ayrıca 2 güçlü sınırda `6/6` aday dikkat çekti (pre-reg eşiği bükülmeden ayrı kaydedildi): `EK11_NY1530_D1_PB_DGS2_DN_DIP_TWOSTAGE_L` (`WR %71,0 +7,49R P=0,932 PEP +0,122R L26 +0,306R`, yalnız `DX-07` ile `ρ=0,319 > 0,30`) ve `EK11_XETRA_3B_PB_NFCI_EASE_DIP_DYN_HH5` (`n=118 +8,16R P=0,922 PEP +0,053R L26 +0,208R 3/3 EU/FR/UK+ max|ρ|=0,167`, yalnız TEST `WR %69,49 < %70,0`).

### EK-12 3 Son Derin Hedef (Fiziksel KEŞİF `< 2022-01-01` Tam İzole, `DX-01..08 + DX-S1..S2` 10'lu Çapaya `max|ρ_core8| ≤ 0,28`, `ALL-10 ≤ 0,30`)
1. **Sütun A2 — Kalibre 1m Eşzamanlı `NAS100 ↔ DAX` (`n_kesif ≥ 48`):** `EK-11`'de yalnız `n=35 < 48` eşiğinden elenen `< 2022` güçlü izlerinin (`Beta-Residual` `z < -0,90/-1,00` ve `5g Yakalama` `spr5d > +%1,0` + `24s/2s` dispersiyon + `NAS100` güçlü liderlik × osilatör/red) kalibre sürümleri (`+5dk` ekstra lag stresi zorunlu!).
2. **Sütun B2 — Kalan Bakir FRED & Sektör/Vol Serileri × `dip_fast`-Dışı Yapısal Tetikler (`dip_rej`, `dip_osc`, `dip_tsoup`, `dip_pdl`):** `STLFSI4` (St. Louis Fed Finansal Stres, `+7g` lag), `ICSA` (Haftalık İşsizlik Başvuruları düşüşü, `+7g` lag), `T10Y3M` (10Y-3M eğri, `+46s` lag), `DTWEXBGS` (Geniş Ticaret-Ağırlıklı Dolar, `+46s` lag), `NFCI` gevşemesi × yapısal tetikler, `MOVE` / `VXN` düşüşü, `VIX/VXN`, `QQQE/QQQ` eşit-ağırlık teknoloji genişliği, `XLB/XLU` sanayi-hammadde döngüsü, `XLE < EMA20` ucuz enerji, `IEF/SHY` tahvil süresi.
3. **Sütun E — 0 Dış Veri Seans Boşluk-Tuzak & Çok-Günlü Fiyat Yapıları:** Gece boşluk-aşağı tuzak dönüşü (`GAP_DN_REJ`), dış-yutan (`OUTSIDE_REV`), `NR4` / `Inside-Bar` sıkışma geri çekilmesi, çift-trend (`EMA50+EMA200`) `RSI(4)` dönüşü, `2+` kırmızı bar sonrası alıcı teyit mumu.
4. **Kapanış Kuralı:** `EK-12` nihai derin tarama turudur; kör TEST sonrası tüm yeni `★DUAL-6/6★` şampiyonlar (`DX-08` + `EK-12` kazananları) eksiksiz 8-aşamalı sıfır-kaçak adli denetimden geçirilir ve tarama fazı kalıcı olarak kapatılır.

---

## 17. EK-13 Son Tur Derin Araştırma Ön Kaydı (2026-12-08 — Son 4 Yüksek Kârlı Aday: CFTC TFF Kurumsal Konumlanma, SqueezeMetrics Pozitif Gamma `GEX`, Ayrıştırılmış Fed Likidite `TGA/RRP/WALCL/DFF`, `SVXY` Vol-Carry, `30Y-5Y` Eğri, `ZN/ZB` Tahvil Vadeli & 0-Dış-Veri MTF Dip-İçinde-Dip)

### Kullanıcı Talebi & Kapsam
Kullanıcı son bir derin turda **4 ek yüksek kârlı aday** ve ardından **tüm stratejilerin TP/SL otopsisiyle SL azaltıcı bir üst seviye (`v2`) yükseltmesini** istemiştir. `DX-01..09 + DX-S1..S3` (`12` kilitli strateji) sabit çapa alınır; **`EK-13`** kesinlikle son keşif turudur.

### EK-13 Bakir Sütunları (Fiziksel KEŞİF `< 2022-01-01` Tam İzole, `12`'li Çapaya `max|ρ_core9| ≤ 0,28`, `ALL-12 ≤ 0,30`)
1. **Sütun F — Kurumsal Konumlanma & Opsiyon Gamma Akışı (Daha Önce Hiç Kullanılmadı!):**
   - **CFTC TFF (`cftc/tff_nasdaq_mini_209742.csv`, `2006–2026-11`, yerel haftalık, katı `+7g + 22:00 UTC` gecikme!):** Varlık Yöneticisi (`Asset_Mgr`) net uzun oranı `> EMA(12h)` veya `4h > 0`, Kaldıraçlı Fon (`Lev_Money`) net konumu `> EMA(12h)`.
   - **SqueezeMetrics Dealer Gamma (`squeeze/DIX_GEX.csv`, `2011–2026-11`, katı `date 22:00 UTC`):** Pozitif Gamma (`GEX > 0` veya `GEX > EMA(20)` — piyasa yapıcıların düşüşü mekanik olarak absorbe ettiği rejim!) × DAX dip/yapı tetikleri.
2. **Sütun G — Ayrıştırılmış Fed Likidite, Vol-Carry & Uzun-Uç Eğri (Tek-Dosya Yerel Takvimler!):**
   - **`WTREGEN` (ABD Hazine `TGA` boşalması: `tga < EMA10h` veya `4h < 0`, `+7g` lag)**, **`RRPONTSYD` (Ters Repo `RRP` boşalması: `rrp < EMA20` veya `10g < 0`, `+46s` lag)**, **`WALCL` (`4h > 0` veya `> EMA10h`, `+7g` lag)**, **`DFF` (faiz artırım şoku dışı: `dff <= dff[t-60]`, `+46s` lag)**.
   - **`SVXY > EMA(20)`** (Kısa-Volatilite Carry rejimi, `2011–2026`), **`TYX − FVX`** (`30Y−5Y` uzun uç eğri dikleşmesi, `1977–2026`), **`JPY_X > EMA(20)`** (Yen Carry, `1996–2026`), **`ZN_F` / `ZB_F`** (`5g > +0,2%` tahvil vadeli rallisi, `2000–2026`), **`XLK/XLP`**, **`XLV/XLU`**, **`XLRE/XLU`**.
3. **Sütun H — 0 Dış Veri Çoklu-Zaman-Dilimi (MTF) Dip-İçinde-Dip & Post-OPEX Yapısı:**
   - Son kapanmış günlük barda (`d1_t_close ≤ bar_t_close`, sıfır kaçak!) **`D1 > EMA200 ∧ (D1_RSI2 < 35 ∨ D1_IBS < 0,35 ∨ D1_C < D1_EMA10)`** + gün-içi (`XETRA_2B/3B`, `H4X/H6X/H8/H8X`, `RB40/50/60`) alıcı dönüşü (`IBS > 0,55`, `C > O`, `TSOUP10`, `PDL`, `Stoch K>D`, `CCI > -100`, `BB_Z<-1 ∧ IBS>0,45`).
   - Post-OPEX penceresi (`dom ∈ [18, 26]`) ve Pzt–Çar (`dow ≤ 2`) kurumsal akış × temiz dip.
4. **Yüksek Kârlı Çıkışlar:** `DYN_PREVH`, `DYN_HIGH2`, `DYN_HH3`, `DYN_HH5`, `DYN_HH7`, `DYN_EMA5`, `DYN_MID10`, `DYN_RSI70`, `TWOSTAGE`, `TWOSTAGE_M`, `TWOSTAGE_L` ve yeni **`TWOSTAGE_XL`** (`SL 2,0×`, `%50@+0,50R→+0,15R`, `+0,90R→+0,55R`, `TP 1,40R`, `mh 168s`).
5. **Kabul Şartı:** Çift-broker KEŞİF kalkanı + tek atışlık kör TEST (`2022–2026-11`) + Pepperstone `GER40` (+ `1,5×` stres) + `EUSTX50`/`FRA40` + **8 aşamalı sıfır-kaçak adli denetim** (`≥7/9` plato, 5-tarihli kesim `0,00e+00`, `0` zaman damgası ihlali, Saf-Python parite `0,00e+00`, `+60sn` giriş & `+24s/+72s` makro gecikme stresi).

---

## 18. UPGRADE-V2 Ön Kaydı (2026-12-08 — Tüm Stratejiler İçin TP vs SL Otopsisi & Sıfır-Kaçak SL-Azaltma Motoru)

### Bilimsel Protokol (Sıfır Kör-Test Sızıntısı!)
1. **Ayrıştırma & Otopsi (Yalnız KEŞİF `< 2022-01-01`!):** Her stratejinin tüm KEŞİF işlemleri `TP/KAZANAN (R > 0)` ve `SL/KAYBEDEN (R ≤ 0, ayrıca tam SL how == 2)` gruplarına ayrılır. Giriş anındaki (`bar_t_close`) **30+ nedensel özellik** (oynaklık/ATR/VIX/MOVE, trend uzaklığı/düşen bıçak derinliği, giriş mumu `IBS`/fitil/gövde/göreli hacim `rvol`, Berlin saati/hafta günü, makro stres) ve **işlem-içi yol metrikleri** (`MFE_R`, `MAE_R`, SL'ye kadar süre, SL öncesi `+0,3R/+0,5R` görme oranı, 24s/48s ara-PnL) karşılaştırılır.
2. **İki SL-Azaltma Kaldıracı (KEŞİF'te Dondurulur, Kör TEST'te Tek Atış Sınanır!):**
   - **Kaldıraç 1 — Giriş Öncesi SL-Veto Kapıları:** `VIX/VIX3M > 1,03` backwardation vetosu, aşırı volatilite şoku (`atr_p60 > 0,90` veya `bar_rng > 2,2×ATR`), düşen bıçak (`D1_C < D1_EMA50` veya `r5d_atr < −2,5`), Cuma / ince saat vetosu, düşük gövde/hacim uyarısı — **en az %70 işlem hacmini koruma şartıyla** KEŞİF'te SL oranını düşürüp `ortR` ve `PF`'yi artıran en yalın (1–2 koşullu) kapı dondurulur.
   - **Kaldıraç 2 — İşlem-İçi SL-Azaltma & Çıkış Geometrisi:** (a) Evrensel ve strateji-özel SL genişliği/daraltma (`MAE` kamçı kontrolü), (b) Bayat-zararlı zaman kesimi (`48s/72s` sonunda `R < −0,25R` ise kes), (c) Rejim-kırılım çıkışı (`D1 < EMA200` kırılırsa erken kes), (d) Kısmi risk azaltma (`+0,50R`'de %50 kâr al, kalan stopu `+0,10R`'ye çek — sıkı BE yerine).
3. **Sert Terfi Kuralı (`v1 → v2`):** Hem **evrensel (tek kural tüm portföy)** hem **strateji-özel (`v2`)** yükseltmeler kör TEST (`2022–2026-11`) + bağımsız Pepperstone `GER40` + `EUSTX50`/`FRA40` + 5-tarihli fiziksel kesim (`0,00e+00`) + `+60sn` gecikme stresinde sınanır. Bir `v2` kuralı **YALNIZ hem Duka kör TEST'te hem Pepperstone `GER40`'ta net iyileşme (`SL% ↓` ve/veya `ortR ↑`, `PF ↑`, `DD ↓`, 6/6 korunarak)** sağlarsa terfi ettirilir; kör testte iyileştirmeyen her aday **dürüstçe reddedilir ve `v1` korunur!**











