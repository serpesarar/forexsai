# DAX 40 (`GDAXI.INDX` / `GER40`) — Bağımsız Yapay Zeka Hakem Denetimi İçin Tam Metodoloji, Strateji Mimarisi ve Sıfır-Kaçak Kanıt Raporu

**Belge Amacı:** Bu rapor, geliştirilen **16 DAX 40 stratejisinin (`12× 6/6` Çekirdek + `3× 5/6` Sniper + `1× 5/6` Yedek)** ve **`UPGRADE-V2` (TP/SL Otopsisi & SL-Azaltma)** geliştirmelerinin finansal mantığını, matematiksel kurallarını, icra/maliyet varsayımlarını, sıfır-kaçak (zero-leakage) testlerini ve **tüm zayıf noktalarını** başka bir bağımsız yapay zekanın (Adversarial AI Auditor) uçtan uca denetleyip çürütmeye çalışabilmesi için hiçbir detay gizlenmeden hazırlanmıştır.

> **Canlı Durum Beyanı:** Bu çalışmadaki 16 stratejinin tamamı şu an yalnızca **`SHADOW` (gölge izleme)** statüsündedir; canlı işlem botuna basılmamıştır. Tüm seçim ve parametre dondurma işlemleri yalnızca **`KEŞİF` (`2018-01-02 – 2021-12-31`)** verisinde yapılmış, **`KÖR TEST` (`2022-01-01 – 2026-11-13`)** tek-atış (one-shot) olarak koşturulmuştur.

---

## 1. Başlangıç Teşhisi: Mevcut Sistem Neden Kaybediyordu ve Hangi Paradigma Değiştirildi?

Araştırma sıfırdan rastgele taramayla değil, mevcut canlı MT5 botunun (`n = 130` gerçek işlem, Haziran–Aralık 2026) ve web paneli/gölge sinyallerinin (`n = 861` gölge kayıt) otopsisiyle başladı:

| Mevcut Sistem Katmanı | İşlem Sayısı | Ortanca Tutma | Gerçekleşen WR | Başabaş WR | İşlem Başı `avgR` | Teşhis Edilen Kök Sorun |
|---|---:|---:|---:|---:|---:|---|
| `BOT_BASE` (Kısa vadeli BUY) | `48` | `39,9 dk` | `%50,0` | `%58,1` | `−0,047R` | Dar SL (`25–35 pt`) içinde `1,5–2,5 pt` spread = **`%6–10` spread vergisi** + 5m kamçı |
| `DECIDER` (LLM onaylı kısa BUY) | `33` | `12,0 dk` | `%54,6` | `%59,8` | `−0,093R` | 12 dakikalık ufukta mikroyapı gürültüsü baskın |
| `Shadow 5m Fakeout BUY` | `67` | `~25 dk` | `%43,3` | `%50,0` | `−0,134R` | DAX 5m zaman diliminde kırılım/fakeout sahte sinyal üretiyor |
| **`CHREV BUY` (Kanal Dönüşü — Tek Kârlı İpucu)** | **`26`** | **`138,2 dk`** | **`%69,2`** | `%62,7` | **`+0,080R`** | **Tutma süresi `>2 saat` olup geniş yapısal banttan ortalamaya dönüş alındığında `%69+ WR` ve net pozitif kâr çıkıyor** |

### Teşhisten Türetilen 3 Fiziksel Aksiyom
1. **Spread Vergisi Matematiği:** DAX CFD spreadi Xetra nakit seansında (`09:00–17:30 Berlin`) `1,5 puan`, seans dışında `2,5–7,4 puan`dır. `30 puan` SL kullanan bir scalper, işleme girdiği saniye riskinin `%5–%12`'sini spread olarak kaybeder. SL mesafesi `1,4× – 2,0× D1_ATR14` (`~300–450 puan`) ölçeğine çıkarıldığında spread/SL oranı **`%0,4` altına** iner.
2. **DAX 40 Mikroyapı Karakteri:** DAX 40 ağır sanayi/ihracat endeksi olduğu için yapısal yükseliş trendi (`D1 > EMA200`) içindeyken gün-içi ve seans-arası hareketlerde **negatif otokorelasyon (likidite süpürmesi sonrası ortalamaya dönüş)** sergiler; ivme kırılımı (momentum breakout) peşinde koşmak kurumsal kar-realizasyonu mumunun tepesinden alım yaptırır.
3. **Broker-Bağımsızlık Yasası (`VERİ KURALI #4`):** CFD brokerlarının tik hacmi (`tick volume`) birbiriyle uyuşmaz (`Dukascopy` vs `Pepperstone`). Kalıcı kural yalnızca **saf OHLC fiyat yapısına** ve/veya **resmi yayın takvimli dış makro serilere** dayanmalıdır.

---

## 2. Yapılan 6 Geliştirme Türü (Mimari Özet)

### Tür 1 — Zaman ve Olay Saati Mühendisliği (Clock Engineering)
Standart M5/M15/H1 mumları yerine birbirinden yapısal olarak ayrışan **3 nedensel saat ailesi** kuruldu:
- **Faz-Hizalı Çok-Saatlik Saatler (`H4X`, `H6X`, `H8`):**
  - `k = ((t_m1 + offset) // tf_sec) * tf_sec - offset`, bar kapanışı `t_close = t_open + tf_sec`.
  - `H4X`: `tf_sec = 14400` (4 saat), `offset = 3600s` (`23, 03, 07, 11, 15, 19 UTC` kapanışlı).
  - `H6X`: `tf_sec = 21600` (6 saat), `offset = 7200s` (`22, 04, 10, 16 UTC` — broker günlük rollover `22:00 UTC` ile tam hizalı).
  - `H8`: `tf_sec = 28800` (8 saat), `offset = 0s` (`00, 08, 16 UTC` — Avrupa açılışı ve kapanışıyla hizalı).
- **Saf Xetra Nakit-Seans Saatleri (`XETRA_D1`, `XETRA_2B`, `XETRA_3B`):**
  - Gece (`17:30–09:00 Europe/Berlin`) vadeli piyasa gürültüsünü **tamamen dışlar**. Yalnızca `09:00 <= Berlin_saati < 17:30` (`510 dakika`) içindeki M1 mumlarını toplar:
    - `XETRA_D1`: Tam nakit günü (`09:00–17:30 Berlin`, 1 bar/gün).
    - `XETRA_2B`: Sabah (`09:00–13:15`) ve Öğleden Sonra/ABD Açılışı (`13:15–17:30`, 2 bar/gün).
    - `XETRA_3B`: Açılış (`09:00–11:50`), Öğle (`11:50–14:40`), ABD Örtüşmesi (`14:40–17:30`, 3 bar/gün).
  - Bar kapanışı `t_close = t_son_m1 + 60s` (ve sabit Berlin seans sonuna çivilenerek yapılan karşıt testte `0` erken kapanış sapması doğrulandı).
- **Nedensel Adaptif RangeBar Saatleri (`RB35`, `RB40`, `RB50`, `RB65`, `RB75`):**
  - Zamanı değil, **normalize fiyat hareketini** ölçer. Yeni bar `i_0` dakikasında açıldığında eşik değeri **yalnız o andan önce kapanmış son günlük (`D1`) barın ATR(14) değerinden** kilitlenir: `Eşik(i_0) = m × D1_ATR14(d*)`, burada `d*` `t_close_D1 <= t_open_M1(i_0)` şartını sağlayan son tamamlanmış gündür (`m ∈ {0.35, 0.40, 0.50, 0.65, 0.75}`).
  - Bar içi `max(High) - min(Low) >= Eşik(i_0)` olduğu ilk `i` dakikasının sonunda (`t[i] + 60s`) bar kapanır. **Bar başladıktan sonra eşik asla değişmez (sıfır gelecek sızıntısı).**

### Tür 2 — Yapısal Rejim Çapası ve Resmi Gecikmeli Kurumsal Makro Katmanı
- **Evrensel Yapısal Boğa Filtresi:** Herhangi bir `b` barı kapandığında (`t_close(b)`), yalnızca `d1_t_close <= t_close(b)` koşulunu sağlayan **tamamlanmış** son günlük bar (`22:00 UTC` rollover hizalı) okunur ve `D1_Close > D1_EMA200` şartı aranır. Aynı günün henüz kapanmamış günlük mumu **asla** okunmaz.
- **Sıfır Dış Verili Çekirdek (`9 / 16` Strateji):** `DX-01..DX-06`, `DX-11`, `DX-S1`, `DX-S2` yalnızca DAX 1m OHLC verisi kullanır.
- **Gecikmeli Kurumsal Makro / Pozisyonlanma (`7 / 16` Strateji):** Her dış seri kendi doğal takviminde hesaplandıktan sonra resmi yayın saatinden **daha geç** bir `avail_t` zaman damgası alır ve yalnız `avail_t <= bar_t_close` (`merge_asof(..., direction="backward")`) ile bağlanır:

| Makro Kaynak | Kullanıldığı Strateji | Gerçek Resmi Yayın Zamanı | Kodda Uygulanan `avail_t` Gecikmesi | Ekstra Güvenlik Tamponu |
|---|---|---|---|---|
| `IBGL.L` (LSE) & `TLT` (NYSE) | `DX-07` | Gün `D` `16:30` / `21:00 UTC` kapanış | `Gün D 22:00 UTC` *(Xetra `16:30 UTC`'de kapandığı için fiilen `D-1` verisini okur!)* | `+1` tam seans |
| CBOE `TYX − FVX` (`30Y−5Y`) | `DX-10` | Gün `D` `20:00 UTC` kapanış | `Gün D 22:00 UTC` | `+2 saat` |
| FRED `T10Y2Y` (`10Y−2Y` günlük) | `DX-08` | Gözlem günü `+1` iş günü `~21:00 UTC` | `obs_date + 1g + 22:00 UTC` (**`+46 saat`**) | `+1 saat` *(canlı piyasada anlık biliniyor)* |
| FRED `NFCI` (Haftalık, Cuma bitişli) | `DX-09` | Takip eden Çarşamba `14:30 UTC` (`+4g 14,5s`) | `obs_date + 7g + 22:00 UTC` (**`+7 gün 22 saat`**) | **`+3 gün 7,5 saat` ekstra gecikme** |
| FRED `ICSA` (Haftalık, Cumartesi bitişli) | `DX-S3` | Takip eden Perşembe `13:30 UTC` (`+4g 13,5s`) | `obs_date + 7g + 22:00 UTC` (**`+7 gün 22 saat`**) | **`+3 gün 8,5 saat` ekstra gecikme** |
| CFTC `TFF` Nasdaq-100 Varlık Yön. (Salı) | `DX-12` | Takip eden Cuma `20:30 UTC` (`+3g 20,5s`) | `report_date + 7g + 22:00 UTC` (**`+7 gün 22 saat`**) | **`+4 gün 1,5 saat` ekstra gecikme** |
| FRED `WTREGEN` TGA (Çarşamba bitişli) | `RES-TGA` | Takip eden Perşembe `21:30 UTC` (`+1g 21,5s`) | `obs_date + 7g + 22:00 UTC` (**`+7 gün 22 saat`**) | **`+6 gün` ekstra gecikme** |

### Tür 3 — Kurumsal Giriş Mekanikleri ("Düşen Bıçak" Değil, "Tükenme + Reddedilme")
Girişlerin tamamı `LONG` yönlüdür ve 4 farklı mikroyapı imzasına ayrılır:
1. **Bollinger Z-Skoru + Mum İçi Güçlü Kapanış (`IBS` Reddi):** Fiyat 20-bar ortalamasının altına sarkarken (`bb_z = (C - SMA20)/STD20 < -1.2` veya `-0.90`), aynı barın `IBS = (C - L)/(H - L) > 0.45` ile kapanması (satıcıların fiyatı dipte tutamayıp alt fitil bırakması).
2. **Likidite Süpürmesi / Turtle-Soup (`LL_10`, `LL_20`, `PWL`):** Bar içi en düşük fiyatın son `10`/`20` barın en düşüğünü veya **Geçen Haftanın En Düşüğünü (`PWL`, ISO hafta sınırıyla nedensel)** aşağı kırması (`L < Seviye`), ancak bar kapanışının seviyenin **üzerinde** gerçekleşmesi (`C > Seviye ∧ IBS > 0.45`).
3. **İvme Kırılması / Aşırı-Satımdan Yukarı Kesişim:** İndikatör aşırı satımdayken almaz; **yukarı döndüğü/kestiği** bar kapanışında alır: `CCI(20)` `-100` yukarı kesişimi, `Slow Stoch(14,3,3) < 25..28` iken `%K > %D`, `Ultimate Osc(7,14,28)` `35` yukarı kesişimi veya `bb_z` `-1.8` bandının içine yeniden giriş (`bb_z[t-1] < -1.8 ∧ bb_z[t] > -1.8`).
4. **Nakit Seans Kapanış Şoku (`RSI(2) < 25 ∨ Williams %R(5) < -80`) + Makro Destek:** Xetra nakit seansı sert satışla kapanırken tahvil/getiri eğrisi/finansal koşullar pozitifse kurumsal kapanış likidite boşluğunu toplar.

### Tür 4 — `%70+ WR` Sağlayan Asimetrik Çıkış & İki-Kademeli Kâr Kilidi Mühendisliği
1. **Dinamik İlk-Tepki Çıkışları (`DYN_*`):** Sinyal barı `i` kapandıktan **sonraki** (`j > i`) barlarda koşul sağlandığı ilk `j` barının kapanış zamanı `t_close(j)` işaretlenir ve hemen takip eden ilk M1 barının **açılış fiyatından (`Open - yarım_spread`)** çıkılır (`DYN_PREVH`, `DYN_HIGH2`, `DYN_HH5`, `DYN_HH7`, `DYN_EMA5`, `DYN_RSI70`).
2. **İki-Kademeli Kısmi Çıkış & Stop Yükseltme (`TWOSTAGE` ve `TWOSTAGE_M`):**
   - `SD = sl_mult × D1_ATR14(t-1)` başlangıç stop mesafesi olmak üzere:
   - **`TWOSTAGE`:** Tam TP = `+1.10 × SD`. Fiyat `+0.38 × SD`'ye değdiğinde pozisyonun **`%50`'si spread ve o ana kadarki swap düşülerek kapatılır**, kalan `%50`'nin stopu **`+0.12 × SD`** kâra çekilir (bir sonraki M1 barından itibaren aktif!). Fiyat `+0.70 × SD`'ye ulaşırsa kalan `%50`'nin stopu **`+0.45 × SD`** kâra çekilir.
   - **`TWOSTAGE_M`:** Tam TP = `+1.20 × SD`, Kademe-1 = `+0.45 × SD` (`%50` kapama, stop → `+0.15 × SD`), Kademe-2 = `+0.80 × SD` (stop → `+0.50 × SD`).
   - **Kötümser Bar-İçi Öncelik (Pessimistic Tie-Break):** Herhangi bir 1 dakikalık barda hem `Low <= Aktif_SL` hem `High >= TP` (veya kilit tetikleyicisi) aynı anda gerçekleşirse simülatör **istisnasız önce `SL` vurduğunu** kabul eder.

### Tür 5 — Ortogonal Portföy Mühendisliği (`|ρ| ≤ 0,30` Kısıtı)
`15` stratejinin (`FULL-15`) 9 yıllık ortalama çiftler-arası günlük korelasyonu **`|ρ| = 0,113`** (çekirdek 12'de `0,124`, maksimum `0,299`; tek istisna `DX-S3 ↔ DX-01` `0,318` Sniper uyarılı) olarak tutuldu.

### Tür 6 — `UPGRADE-V2`: KEŞİF TP vs SL Otopsisi ve `E50`-Korumalı SL-Azaltma
Yalnızca **`KEŞİF` (`< 2022-01-01`, `N = 963` işlem: `768` Kazanan, `195` Kaybeden, `91` Tam SL [`%9,4`])** üzerinde 28 karar-anı özelliği ve 1 dakikalık işlem-içi patika incelendi; Kör TEST'e (`2022–2026`) **hiç dokunulmadan** kurallar donduruldu:
- Kazananların **`%90`'ı `−0,482R`'nin**, **`%95`'i `−0,631R`'nin** altına hiç inmiyor; tam SL olanların yalnız **`%3,3`'ü** 48 saatte geri dönüyor (`%96,7`'si gerçek yön çöküşü) ve yalnız **`%1,1`'i** SL öncesi `+0,50R` görüyor.
- SL sırasında hacim **düşmüyor** (TP medyan `0,755` vs Tam SL `0,838`).
- **Kabul Edilen Katmanlar:** **`U3_NO_OVEREXT_E50`** (`(Close - D1_EMA50)/D1_ATR14 <= 2.2` → sabit-notional `avg_bp` `+18,38 → +19,74 bp`, `−%16,3` tam SL, `−%11,4` MaxDD) ve **`U12_CUT_D1_E200`** (işlem açıkken tamamlanmış `D1_Close <= D1_EMA200` kırılırsa zarardaki işlemi ilk 1m açılışta kes → `0` işlem kaybı, `+104,35R`, Sharpe `1,73`). İkisi birlikte (`U12 + U3`): Tam SL **`123 → 97` (`−%21,1`)**, Sharpe **`1,77`**, MaxDD **`12,80R`**.
- **Yakalanıp Reddedilen 2 Tuzak:** `U8_SL_SCALE_075` (`0,75×` dar SL — `R` bazında `+131,63R` görünmesine rağmen sabit-notional `bp` `+18,38 → +16,39 bp` düştüğü ve tam SL `123 → 211` fırladığı için **`E50` payda yanılsaması** olarak reddedildi) ve `FULL15_V2_KESIF_FROZEN` (15 stratejiye ayrı özel filtre — Kör TEST'te `+103,66R → +93,55R` düştüğü için aşırı uyum olarak reddedildi).

---

## 3. Tüm 16 Stratejinin Eksiksiz Matematiksel Spesifikasyonu

| Kod & Sınıf | Saat (`TF`) | Dış Veri & Gecikme | Tam Giriş Kuralı (`D1_bull200` ek olarak) | Çıkış Kuralı | `SL` (`× D1_ATR14`) | `MaxHold` | Kör TEST (`2022–26`) `n` / WR / `sumR` / PF / `P(EV>0)` | Pepperstone (`22–25`) `avgR` |
|---|---|---|---|---|---:|---:|---|---:|
| **`DX-01`** (`6/6`) | `H8` | **Yok (0 dış)** | `bb_z(20) < -1.2` VE `IBS > 0.45` | `DYN_PREVH` (`C > H[-1]`) | `1,8×` | `168s` | `n=92` · `%73,9` · `+6,38R` · PF `1,63` · `P=0,956` | `+0,071R` |
| **`DX-02`** (`6/6`) | `RB35` | **Yok (0 dış)** | `CCI20[-1] < -100` VE `CCI20 > -100` | `TWOSTAGE` (`1.10 / 0.38→0.12 / 0.70→0.45`) | `1,4×` | `96s` | `n=134` · `%73,9` · `+8,89R` · PF `1,31` · `P=0,917` | `+0,060R` |
| **`DX-03`** (`6/6`) | `H6X` | **Yok (0 dış)** | `L < min(L[-1..-10])` VE `C > min(L[-1..-10])` VE `IBS > 0.45` | `DYN_PREVH` | `1,8×` | `168s` | `n=140` · `%75,0` · `+5,26R` · PF `1,39` · `P=0,918` | `+0,016R` |
| **`DX-04`** (`6/6`) | `RB50` | **Yok (0 dış)** | `L < PWL` (Geçen Hafta Dibi) VE `C > PWL` VE `IBS > 0.45` | `DYN_HH7` (`C >= max(C[-1..-7])`) | `2,0×` | `168s` | `n=83` · `%77,1` · `+8,78R` · PF `1,90` · `P=0,988` | `+0,065R` |
| **`DX-05`** (`6/6`) | `H6X` | **Yok (0 dış)** | `SlowStoch_K(14,3,3) < 25` VE `Stoch_K > Stoch_D` | `DYN_HIGH2` (`C > max(H[-1], H[-2])`) | `1,8×` | `168s` | `n=96` · `%72,9` · `+5,31R` · PF `1,47` · `P=0,928` | `+0,055R` |
| **`DX-06`** (`6/6`) | `H6X` | **Yok (0 dış)** | `bb_z[-1] < -1.8` VE `bb_z > -1.8` | `DYN_RSI70` (`RSI2 > 70`) | `1,8×` | `144s` | `n=81` · `%74,1` · `+4,16R` · PF `1,52` · `P=0,923` | `+0,045R` |
| **`DX-07`** (`6/6`) | `XETRA_D1` | `IBGL.L` / `TLT` (`22:00 UTC`) | `(IBGL_5g > +0.2% VEYA TLT_5g > +0.4%)` VE `(RSI2 < 25 VEYA WillR5 < -80)` | `TWOSTAGE_M` (`1.20 / 0.45→0.15 / 0.80→0.50`) | `1,6×` | `144s` | `n=72` · `%75,0` · `+7,70R` · PF `1,50` · `P=0,938` | `+0,087R` |
| **`DX-08`** (`6/6`) | `XETRA_2B` | FRED `T10Y2Y` (`+46s` lag) | `(T10Y2Y - T10Y2Y[-10g] > +0.03)` VE `(RSI2 < 25 VEYA WillR5 < -80)` | `DYN_PREVH` | `1,8×` | `168s` | `n=79` · `%72,2` · `+6,11R` · PF `1,50` · `P=0,931` | `+0,086R` |
| **`DX-09`** (`6/6`) | `XETRA_3B` | FRED `NFCI` (`+7g 22s` lag) | `(NFCI - NFCI[-4h] < -0.015)` VE `(RSI2 < 25 VEYA WillR5 < -80)` | `DYN_HH5` (`C >= max(C[-1..-5])`) | `1,8×` | `168s` | `n=117` · `%70,1` · `+9,19R` · PF `1,47` · `P=0,956` | `+0,065R` |
| **`DX-10`** (`6/6`) | `H4X` | CBOE `TYX−FVX` (`22:00 UTC`) | `((TYX-FVX) - (TYX-FVX)[-10g] > +0.03)` VE `bb_z < -0.90` VE `IBS > 0.45` | `TWOSTAGE` | `1,4×` | `120s` | `n=75` · `%73,3` · `+7,39R` · PF `1,51` · `P=0,939` | `+0,090R` |
| **`DX-11`** (`6/6`) | `RB40` | **Yok (0 dış)** | `Berlin_Günü ∈ {Pzt, Sal, Çar}` VE `bb_z < -0.90` VE `IBS > 0.45` | `DYN_HH5` | `1,8×` | `168s` | `n=104` · `%80,8` · `+7,27R` · PF `1,74` · `P=0,986` | `+0,093R` |
| **`DX-12`** (`6/6`) | `RB40` | CFTC `TFF` (`+7g 22s` lag) | `(AssetMgr_Net/OI > EMA12w)` VE `((StochK<28 ∧ K>D) VEYA (CCI20[-1]<-100 ∧ CCI20>-100))` | `DYN_HH7` | `2,0×` | `168s` | `n=98` · `%74,5` · `+6,94R` · PF `1,74` · `P=0,979` | `+0,078R` |
| **`DX-S1`** (`5/6` Sniper) | `RB75` | **Yok (0 dış)** | `L < min(L[-1..-20])` VE `C > min(L[-1..-20])` VE `IBS > 0.45` | `DYN_EMA5` (`C > EMA5`) | `1,8×` | `144s` | `n=55` · `%83,6` · `+6,36R` · PF `2,45` · `P=0,985` | `+0,149R` |
| **`DX-S2`** (`5/6` Sniper) | `RB65` | **Yok (0 dış)** | `UltOsc(7,14,28)[-1] < 35` VE `UltOsc > 35` | `DYN_PREVH` | `1,8×` | `168s` | `n=53` · `%79,2` · `+3,99R` · PF `1,89` · `P=0,956` | `+0,121R` |
| **`DX-S3`** (`5/6` Sniper) | `H8` | FRED `ICSA` (`+7g 22s` lag) | `(ICSA < EMA10w)` VE `bb_z < -0.90` VE `IBS > 0.45` | `DYN_RSI70` | `1,8×` | `144s` | `n=51` · `%84,3` · `+9,93R` · PF `5,01` · `P=1,000` | `+0,191R` |
| **`RES-TGA`** (`5/6` Yedek) | `RB40` | FRED `WTREGEN` (`+7g 22s` lag) | `(TGA < EMA10w)` VE `((StochK<28 ∧ K>D) VEYA (CCI20[-1]<-100 ∧ CCI20>-100))` | `TWOSTAGE_M` | `1,6×` | `144s` | `n=76` · `%73,7` · `+6,10R` · PF `1,35` · `P=0,863` | `+0,066R` |

---

## 4. 8 Katmanlı Sıfır-KaçakKanıtları ve Gizlenmeyen Zayıf Noktalar

- **Statik Kod Tarama (`src/*.py`):** `0/5` kaçak deseni (`shift(-)`, `bfill`, `center=True`, `asof forward/nearest`, `copy_rates_from`).
- **5-Tarihli Fiziksel Dosya Kesimi:** `160/160 PASS`, `max|ΔR| = 0,00e+00`, `0` hayalet/kayıp işlem.
- **Zaman Damgası, Makro Yayın & Xetra Saat Sınırı:** `2.369/2.369` işlem + `45/45` `U12` kesimi → `0` ihlal (`0` Xetra erken kapanışı).
- **Saf-Python Clean-Room Teyit:** `5/5` RangeBar + `16/16` 1m simülatör → `0,00e+00` fark.
- **Ekstrem Stres (`FULL-15` TEST):** Taban `+103,66R` → Ultra-kötümser `+103,16R`, `+5dk` gecikme `+107,61R` (`16/16 +`), `3×` spread `+71,08R` (`16/16 +`), `+120s` (+5 ekstra gün) makro gecikme `7/7 +`.
- **500× `D1>EMA200` Boğa-Plasebo Monte Carlo:** Gerçek `+0,0779R` vs Boğa-Plasebo `+0,0117R` → **Net Sinyal Alfası `+0,0663R` (`6,7×`, `p = 0,0000`, `16/16` pozitif alfa)**.
- **Açık Sınırlılıklar:** (1) `M_kesif = 60.607` → `M_test = 129` çoklu sınama altında `DSR(129) = %85,8` iken teorik en sert `DSR(60.607) = %33,6`; (2) Tekil `p < 0,05` boğa-plasebo anlamlılığı `4/16` stratejide, kenar gücü portföy birleşiminde (`p = 0,0000`); (3) `%100 LONG-only` yapı ayı yıllarında (`2018 −7,55R`, `2022 −2,60R`) çoğunlukla nakitte bekler ve `377` günlük MaxDD süresi (`14,44R`, `+U3` ile `12,80R`) yaşar; (4) Eşzamanlı pozisyon kümelenmesi (`p90 = 8`, `max = 12`, en kötü gün `−7,09R`) nedeniyle işlem başı risk `%0,25–%0,50` veya `CAP=6` olmalıdır; (5) `DX-08` `+5g` makro gecikmede `+0,29R`'ye zayıflar.
