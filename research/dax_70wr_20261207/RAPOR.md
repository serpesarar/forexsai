# DAX 40 (`GDAXI.INDX` / `GER40`) — Nihai Araştırma, 8-Aşamalı Sıfır-Kaçak Cephaneliği (`12× 6/6` Şampiyon `DX-01..12` + `3× 5/6` Sniper `DX-S1..S3` + `1` Yedek `RES-TGA`) ve `UPGRADE-V2` TP/SL Otopsisi

**Tarih:** 2026-12-07 / 2026-12-08  
**Ön Kayıt Protokolü:** `research/dax_70wr_20261207/PROTOCOL.md` (Ana + `EK-1` .. `EK-13` + `UPGRADE-V2`)  
**8-Aşamalı Sıfır-Kaçak Denetimler & Otopsi:**  
- `src/29_zero_leakage_audit_dx9.py` · `src/34_zero_leakage_audit_final.py` · `src/35_verify_dx09_and_full12.py` · `src/38_audit_ek13_winners.py`  
- `src/39_tp_sl_autopsy_all_dx.py` (`results/tp_sl_autopsy_all_dx.json`) · `src/40_level_up_sl_reduction_v2.py` (`results/level_up_sl_reduction_v2.json`)

**Canlıya Alma Kartları (16/16 TAMAMI `SHADOW` — canlı kararı kullanıcıda; `yeni deneme/` ve `main` değiştirilmedi):**
- **Çekirdek `6/6` Çift-Broker Şampiyonları (`12` Strateji — `CORE-12`, ort. `|ρ_9y|=0,124`, max `0,299`):**
  - **0 Dış Veri (`7` strateji — saf MT5 1m OHLC):** `DX-01` (`dax_h8_bbz_prevh.json`), `DX-02` (`dax_rb35_cci_2s.json`), `DX-03` (`dax_h6x_tsoup_prevh.json`), `DX-04` (`dax_rb50_pwl_hh7.json`), `DX-05` (`dax_h6x_stoch_h2.json`), `DX-06` (`dax_h6x_bbre_rsi70.json`), **`DX-11`** (`dax_rb40_monwed_rej_hh5.json`, **EK-13 YENİ!**)
  - **Tek-Dosya Makro/FRED/CFTC (`5` strateji — `+24s/+72s` gecikme onaylı):** `DX-07` (`dax_xetra_bond_2sm.json`, `IBGL/TLT`), `DX-08` (`dax_xetra2b_curve_prevh.json`, FRED `T10Y2Y`), `DX-09` (`dax_xetra3b_nfci_hh5.json`, FRED `NFCI`), **`DX-10`** (`dax_h4x_c30y5y_rej_2s.json`, `30Y-5Y` `TYX-FVX`, **EK-13 YENİ!**), **`DX-12`** (`dax_rb40_cftc_osc_hh7.json`, `CFTC TFF` Varlık Yöneticisi, **EK-13 YENİ!**)
- **Sınıf-B `5/6` Sniper Mücevherleri (`3` Strateji — yalnız `9y n < 120` hacimden `5/6`):**
  - `DX-S1` (`dax_rb75_tsoup20_ema5.json`, 0 dış), `DX-S2` (`dax_rb65_ult35_prevh.json`, 0 dış), `DX-S3` (`dax_h8_icsa_rej_rsi70.json`, FRED `ICSA`, *`ρ(DX-01)=0,318` uyarı*)
- **4. `EK-13` Şeffaf `5/6` Yedek (Kartlı, `6/6` sayısına karıştırılmaz):**
  - `RES-TGA` (`dax_rb40_tga_osc_2sm.json` — `RB40` + FRED `WTREGEN` TGA nakit boşalması `+7g` lag + `TWOSTAGE_M`; yalnız `P=0,863 < 0,90`, KASA `%83,3 +8,94R PF 2,43`!)

---

## 1. Nihai 15+1 Strateji & Birleşik Portföy Özeti

| Kod & Kart (`SHADOW`) | Saat & Mekanizma | Çıkış & SL | Duka Kör TEST (`2022–26`) | Pepperstone `GER40` (`22–25`) | Canlı `2026 H2` | `EU` / `FR` (`18–25`) | KASA (`1990–2017`) | Plato | `+60sn` / Makro Stres |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| **`DX-01`** (`6/6`) | `H8` · `bb_z<-1,2 ∧ IBS>0,45` *(0 dış)* | `PREVH` · `1,8×` | `n=92` %73,9 `+6,38R` PF 1,63 | %72,2 `+0,071R` | `+0,066R` | `+0,119`/`+0,089` | `+7,3R` | **9/9** | `+60sn +7,29R` |
| **`DX-02`** (`6/6`) | `RB35` · `CCI20<-100↑` *(0 dış)* | `TWOSTAGE` · `1,4×` | `n=134` %73,9 `+8,89R` PF 1,31 | %73,6 `+0,060R` | `+0,172R` | `+0,044`/`+0,025` | `+6,4R` | **9/9** | `+60sn +10,91R` |
| **`DX-03`** (`6/6`) | `H6X` · `10-Bar Turtle-Soup` *(0 dış)* | `PREVH` · `1,8×` | `n=140` %75,0 `+5,26R` PF 1,39 | %69,3 `+0,016R` | *`−0,116R`* | `+0,017`/`+0,083` | **`+18,7R`** *(3/3)* | **9/9** | `+60sn +2,94R` |
| **`DX-04`** (`6/6`) | `RB50` · `PWL Süpürme` *(0 dış)* | `HH_C(7)` · `2,0×` | `n=83` %77,1 `+8,78R` PF 1,90 *(5/5y+)* | %73,0 `+0,065R` | **%90 `+0,247R`** | `+0,036`/`+0,008` | `+13,7R` | **18/18** | `+60sn +7,06R` |
| **`DX-05`** (`6/6`) | `H6X` · `Stoch<25 ∧ K>D` *(0 dış)* | `HIGH2` · `1,8×` | `n=96` %72,9 `+5,31R` PF 1,47 | %70,8 `+0,055R` | **%82 `+0,113R`** | `+0,062`/`+0,075` | **`+15,9R`** *(3/3)* | **9/9** | `+60sn +7,16R` |
| **`DX-06`** (`6/6`) | `H6X` · `bb_z -1,8↑` *(0 dış)* | `RSI2>70` · `1,8×` | `n=81` %74,1 `+4,16R` PF 1,52 | %76,1 `+0,045R` | *`−0,058R`* | `+0,036`/`+0,093` | **`+11,4R`** *(3/3)* | **18/18** | `+60sn +4,67R` |
| **`DX-07`** (`6/6`) | `XETRA_D1` · `IBGL/TLT 5g↑ ∧ Dip` | `TWOSTAGE_M` · `1,6×` | `n=72` %75,0 `+7,70R` PF 1,50 | %75,4 `+0,087R` | **%100 `+0,577R`** | `+0,107`/`+0,029` | `+4,3R` *(03–17)* | **18/18** | `+24s +0,071R` |
| **`DX-08`** (`6/6`) | `XETRA_2B` · `FRED T10Y2Y 10g>+0,03` | `PREVH` · `1,8×` | `n=79` %72,2 `+6,11R` PF 1,50 | %74,6 `+0,086R` | *`−0,017R`* | `+0,093`/`+0,041` | *`−1,9R` (10s +12,7)* | **18/18** | `+24s/+72s +` |
| **`DX-09`** (`6/6`) | `XETRA_3B` · `FRED NFCI 4h<-0,015` | `HH_C(5)` · `1,8×` | `n=117` %70,1 **`+9,19R`** PF 1,47 | %68,8 `+0,065R` | **%83 `+0,209R`** | `+0,052`/`+0,064` *(UK+)* | **`+28,0R`** *(3/3)* | **18/18** | **`+72s +0,058R`** |
| **`DX-10`** (`6/6`) **★EK13** | **`H4X`** · `30Y-5Y (TYX-FVX) 10g>+0,03 ∧ bb_z<-0,9 ∧ IBS>0,45` | `TWOSTAGE` · `1,4×` | `n=75` **%73,3 `+7,39R`** PF 1,51 `P=0,939` | **`+0,090R`** *(str +0,071)* | *`−0,081R`* | **`+0,103`/`+0,101`** | *`−2,6R` (D1 vek.)* | **18/18** | `+60sn +0,102R` · `+72s +0,052R` |
| **`DX-11`** (`6/6`) **★EK13** | **`RB40`** · **0 Dış Veri!** `Pzt-Çar ∧ bb_z<-0,9 ∧ IBS>0,45` | `HH_C(5)` · `1,8×` | `n=104` **%80,8 `+7,27R`** PF 1,74 `P=0,986` | **`+0,093R`** *(str +0,089)* | *`−0,158R`* | `+0,041`/`+0,031` | **`+8,8R`** *(PF 1,27)* | **18/18** | `+60sn %80,7 +0,071R` |
| **`DX-12`** (`6/6`) **★EK13** | **`RB40`** · `CFTC AssetMgr>EMA12h [+7g] ∧ (Stoch∨CCI)` | `HH_C(7)` · `2,0×` | `n=98` **%74,5 `+6,94R`** PF 1,74 `P=0,979` | **`+0,078R`** *(str +0,071)* | **`+0,210R`** | `+0,031`/`+0,061` | **`+5,3R`** *(06–17)* | **18/18** | `+60sn %76,1` · **`+72s %75 +0,065R`** |
| **`DX-S1`** (`5/6` Sniper) | `RB75` · `20-Bar Turtle-Soup` *(0 dış)* | `EMA(5)` · `1,8×` | `n=55` %83,6 `+6,36R` PF 2,45 | %78,1 `+0,149R` | **%100 `+0,255R`** | `+0,108`/`+0,034` | `+10,4R` *(3/3)* | **9/9** | `+60sn +6,56R` |
| **`DX-S2`** (`5/6` Sniper) | `RB65` · `UltOsc<35↑` *(0 dış)* | `PREVH` · `1,8×` | `n=53` %79,2 `+3,99R` PF 1,89 | %83,3 `+0,121R` | %83 `+0,186R` | `+0,080`/`+0,042` | `+8,5R` | **9/9** | `+60sn +3,61R` |
| **`DX-S3`** (`5/6` Sniper) | `H8` · `FRED ICSA<EMA10h ∧ bb_z<-0,9 ∧ IBS>0,45` | `RSI2>70` · `1,8×` | `n=51` **%84,3 `+9,93R`** **PF 5,01** *(5/5y+)* | **%81,5 `+0,191R`** *(4/4y+)* | **%100 `+0,345R`** | `+0,102`/`+0,087` *(UK+)* | `+4,3R` | **18/18** | **`+72s %83 +0,173R`** |
| **`RES-TGA`** (`5/6` Yedek) | `RB40` · `FRED TGA<EMA10h [+7g] ∧ (Stoch∨CCI)` | `TWOSTAGE_M` · `1,6×` | `n=76` %73,7 `+6,10R` PF 1,35 (`P=0,863`) | `+0,066R` *(str +0,052)* | **`+0,269R`** | `+0,059`/`+0,057` | **`+8,9R`** *(%83,3 PF 2,43)* | **18/18** | **`+72s %73,6 +0,075R`** |
| **`CORE-12`** (`12× 6/6`) | `DX-01..12` (`ort \|ρ\|=0,124`, max `0,299`) | Eşit 1R | **`n=1.171` %74,4 `+83,38R` PF 1,51 Sh `1,50`** | **`+59,02R`** *(21–25 `+98,9R`)* | `+8,83R` PF 1,59 | `+93,9R`/`+71,9R` | **`+115,3R`** (`10/12 +`) | **`180/180`** | `t=5,46 DSR(129)=%75,4` |
| **`FULL-15`** (`12+3`) | `DX-01..12 + S1..S3` (`ort \|ρ\|=0,113`) | Eşit 1R | **`n=1.330` %75,3 `+103,66R` PF 1,60 Sh `1,70`** | **`+76,05R`** *(21–25 **`+126,7R` Sh 2,06**)* | **`+13,54R` PF 1,89** | **`+114,2R`/`+82,3R`** | **`+138,5R`** (`13/15 +`) | **`216/216`** | **`t=6,54 p=4e-11 DSR(129)=%85,8`** |
| **`FULL-16`** (`+RES-TGA`) | `FULL-15 + RES-TGA` | Eşit 1R | `n=1.406` %75,2 `+109,76R` PF 1,57 Sh `1,62` | `+80,11R` *(21–25 `+135,9R`)* | **`+15,69R` PF 1,97** | `+121,1R`/`+88,0R` | `+147,4R` | `234/234` | `t=6,55 DSR(129)=%81,6` |

- **Toplam 8-Aşamalı Sıfır-Kaçak Kanıtı (`16/16`):** 5-tarihli fiziksel kesim **`100/100` PASS (`0,00e+00`)**, işlem-bazlı zaman damgası **`2.919/2.919` işlemde `0` ihlal**, C99↔Saf-Python `RB35/40/50/65/75` bar + 1m simülatör **`0,00e+00`**, `+60sn` giriş gecikmesinde **`16/16` net artı**, tüm makro/FRED/CFTC stratejileri `+24s` ve `+72s` ekstra gecikmede pozitif! Kümülatif çoklu sınama (`R1..EK-13: M_kesif=60.607, M_test=129`): `FULL-15` `t=6,54 p=4,3×10⁻¹¹ DSR(129)=%85,8` (`DSR(60.607)=%33,6` şeffaf uyarı).

---

## 2. `UPGRADE-V2`: TP vs SL Otopsisi & Sıfır-Kaçak SL-Azaltma Bulguları (`39_*.py` & `40_*.py`)

### A. TP (Kazanan) vs SL (Kaybeden) Arasındaki Gerçek Farklar (Yalnız `< 2022` KEŞİF, `N=963` İşlem: `768` TP, `195` Kayıp, `91` Tam SL [%9,4])
1. **Kazanan `MAE` & Kamçı Otopsisi:** Kazananların **%90'ı `−0,482R`'nin**, **%95'i `−0,631R`'nin** üstünde kalır; tam SL olan işlemlerin yalnız **%3,3'ü** 48 saat içinde geri döner (%96,7'si gerçek yön hatasıdır!) ve yalnız **%1,1'i** SL öncesi `+0,50R` görür (yani sıkı BE/kilit SL'leri kurtarmaz — defter M9 teyit edildi!).
2. **Hacim Sorusu (`islem-otopsi`):** İşlem içi göreli hacim medyanı TP'lerde `0,755`, tam SL'lerde `0,838` → **DAX'ta SL olurken hacim düşmüyor**, tersine panik satışta hafif yükseliyor!
3. **4/4 Yıl Tutarlı Karar-Anı Ayırt Edici — Aşırı Şişkinlik (`dist_e50` & `d1_slope20`):** Fiyat `D1_EMA50`'nin aşırı üstündeyken (üst %20 kuyruk) alınan sığ diplerde beklenti **`+0,137R → +0,004R`**'ye çöküyor (`4/4` yıl tutarlı!).
4. **Sıkışık Düşük ATR, Zayıf Mum & Tahvil Stresi:** En düşük %20 `d1_atr_pct`, en zayıf %20 `IBS/body_ratio/lwick_frac` (TP medyan `body +0,296` yeşil vs SL `−0,093` kırmızı!) ve en yüksek %20 `MOVE` / `VIX/VIX3M` dilimlerinde tam SL oranı **`~%7,8 → %15,5–%16,1` (2×)**'e çıkıyor!
5. **İşlem-İçi Ayrışma:** İlk 24s'de giriş barı dibinin kırılması TP'lerde `%35,9` iken tam SL'lerde **`%81,3`**; 24s sonunda `< −0,25R` su altında kalan işlemlerde tam SL oranı `%9,4 → %32,1` (3,4×)!

### B. `v1 → v2` SL-Azaltma Kör TEST (`2022–2026`) + Sabit-Büyüklük (`bp` — `E50` Korumalı!) Hükmü (`55/55` Kesim `0,00e+00`)

| Mod (`FULL-15`) | TEST `n` | Tam SL (`FSL`) | WR | Sabit-Notional `avg_bp` / `sum_bp` / `PF_bp` | R-Bazlı `avgR` / `sumR` / `PF` / `Sharpe` / `DD` | Pepperstone `22–25` | Bilimsel Hüküm |
|---|---:|---:|---:|---:|---:|---:|---|
| **`v1 BASE` (Referans)** | `1.330` | `123` (%9,2) | %75,3 | `+18,38 bp` / `+24.450 bp` / `1,652` | `+0,0779` / **`+103,66R`** / `1,60` / `1,70` / `14,44R` | **`+76,0R`** (`Sh 1,59`) | **Ana Referans** |
| **`U12_CUT_D1_E200` (KEŞİF #1 Evrensel!)** | **`1.330`** (%100) | **`117` (%8,8)** | %75,0 | `+18,27 bp` / `+24.298 bp` / `1,650` | **`+0,0785` / `+104,35R` / `1,61` / `1,73`** / `14,44R` (`DSR %87,1`, `+60sn +106,1R`) | `+75,7R` (`Sh 1,58`) | **KABUL (Evrensel Felaket Kalkanı — 0 işlem kaybı!)** |
| **`U3_NO_OVEREXT_E50` (`dist_e50 ≤ 2,2`)** | `1.143` | **`103` (%9,0, −%16,3 SL!)** | **%75,4** | **`+19,74 bp`** (+%7,4!) / `+22.561 bp` / **`1,700`** | **`+0,0836`** / `+95,54R` / **`1,66` / `1,73` / `12,80R` (−%11,4 DD!)** | `+65,2R` (`Sh 1,45`) | **KABUL (Kalite/DD Kalkanı — `DX-03/04/11/12`'de hem Duka hem Pep artı!)** |
| **`U4_NO_VIX_BACK` (`VIX/VIX3M ≤ 1,00`)** | `1.249` | **`107` (%8,6, −%13,0 SL!)** | %75,3 | `+18,30 bp` / `+22.859 bp` / **`1,701`** | `+0,0781` / `+97,50R` / `1,62` / `1,70` / `16,07R` | `+71,1R` (**`Sh 1,61`**, `EU +123,9R`) | **Opsiyonel Vol-Kriz Vetosu** |
| **`U8_SL_SCALE_075` (`0,75×` dar SL)** | `1.419` | *`211` (%14,9!)* | %75,7 | *`+16,39 bp` / `+23.261 bp` / `1,578` (DÜŞTÜ!)* | `+0,0928` / `+131,63R` / `1,53` / `1,66` / *`16,78R`* | `+106,2R` (`Sh 1,69`) | **X (`E50` PAYDA YANILSAMASI! Sabit `bp` düştü, SL arttı)** |
| **`FULL15_V2_KESIF_FROZEN` (15 özel filtre)** | `1.218` | `120` (%9,9) | %75,4 | — | `+0,0768` / *`+93,55R`* / `1,57` / *`1,60`* | *`+68,2R` (`Sh 1,52`)* | **X (Strateji-başına aşırı uyum — `XU-20` dersi teyit edildi!)** |

- **Strateji Bazında Gerçekten Her İki Brokerda (`Duka TEST + Pepperstone`) Birden Yükselen 6 Aday (Not olarak kartlara işlendi):** `DX-01` (`P4 slope≤0,65`: `FSL 6→4, PF 1,63→1,82, Pep +0,078`), `DX-03` (`U3`: `FSL 7→6, DD 3,99→3,51, Pep +0,026`), `DX-04` (`U3`: `FSL 6→5, +8,8→+9,0R, PF 1,90→2,10, Pep +0,079`), `DX-11` (`U3`: `WR %80,8→%85,6, +7,3→+7,7R, PF 1,74→1,99, DD 1,94→1,54, Pep +0,094`), `DX-12` (`U3`: `FSL 5→3, PF 1,74→1,83, DD 2,04→1,71, Pep +0,081`), `RES-TGA` (`P1 Cuma yok`: `WR %73,7→%75,4, PF 1,35→1,43, Pep +0,066→+0,123`). Kalan 10 stratejide **`v1` korundu**; portföy genelinde en temiz sıfır-aşırı-uyum katmanlar **`U12_CUT_D1_E200`** (sıfır işlem kaybı) ve/veya **`U3_NO_OVEREXT_E50`** (`+7,4%` sabit-notional `bp`, `−%16,3` tam SL, `−%11,4` MaxDD) olarak donduruldu.


---

## 3. Nihai Bağımsız Sıfır-Kaçak, Smoke-Test, Plasebo & Haftalık İşlem Takvimi (`41_master_smoke_leakage_and_cadence_audit.py`)

### A. 7-Katmanlı Bağımsız Sıfır-Kaçak & Smoke-Test Sertifikası (`results/master_smoke_leakage_and_cadence_audit.json`)
1. **Statik Kod Tarama (`src/*.py`):** `0/5` kaçak deseni (`shift(-)`: 0, `bfill`: 0, `center=True`: 0, `merge_asof(forward/nearest)`: 0, `copy_rates_from`: 0).
2. **Uçtan Uca 5-Tarihli Fiziksel Kesim (`2020-06-30`, `2021-12-31`, `2023-06-30`, `2024-12-31`, `2025-10-31`):** Tüm 1m + makro dosyalar fiziksel kesilip bar/indikatör/sinyal/simülasyon sıfırdan kuruldu → `16` strateji + `16×(U12+U3)` = **`160/160 PASS`, `max|ΔR| = 0,00e+00`, `0` hayalet/kayıp işlem**.
3. **İşlem-Bazlı Zaman Damgası, Makro Yayın Takvimi, Xetra Saat Sınırı & `U12` Denetimi:** `9` yılda **`2.369/2.369` işlem → `0` ihlal**. `DX-07/08/09` Xetra erken-kapanış sayısı **`0/0/0`** (sabit Berlin saatine çivilenince TEST `%100` aynı). Tüm makro seriler resmi yayın takviminden `+2,3g .. +6g` ekstra güvenli (`CFTC +7g22s vs +3g20,5s`, `NFCI +7g22s vs +4g14,5s`, `ICSA +7g22s vs +4g13,5s`, `TGA +7g22s vs +1g21,5s`). `U12_CUT_D1_E200`: **`45/45` kesim → `0` ihlal**.
4. **Bağımsız Saf-Python Teyit & Ekstrem İcra Stresi:** `RB35/40/50/65/75` Saf-Python ↔ C99 **`5/5` (`0,00e+00`)**, 1m simülatör **`16/16` (`0,00e+00`)**. `FULL-15` TEST: Taban `+103,66R` | Ultra-Kötümser (`no_pos_tp_gap + same_bar_lock_pess`) **`+103,16R`** | **`+1dk / +2dk / +5dk` gecikme: `+104,90R / +104,65R / +107,61R` (`16/16 +`)** | **`1,5× / 2× / 3×` spread: `+91,57R / +78,64R / +71,08R` (`16/16 +`)** | Makro **`+120s` (+5 ekstra gün!): `7/7 +`** *(şeffaf not: `DX-08` `+6,11R → +0,29R` zayıflar)*.
5. **500× Rastgele-Giriş Plasebo Monte Carlo (Kör TEST `2022–2026`):** `FULL-15` gerçek `+0,0779R/işlem` vs Koşulsuz Plasebo `+0,0109R` (`p=0,0000`) vs **`D1>EMA200` Boğa-Plasebosu `+0,0117R` → Net Sinyal Alfası `+0,0663R` (`6,7×`, `p=0,0000`)**; **`16/16` strateji boğa-plasebosunu yendi** *(tekil `p<0,05`: 4 strateji `DX-04/11/S1/S3`, sınırda `0,05–0,09`: 6 strateji → tek strateji değil portföy olarak güçlüdür)*.
6. **16/16 Kart-Kod Eşleşmesi & Çıplak Kuyruk Riski:** `16/16 SHADOW` kartı taze kodla **`0` uyuşmazlık**. `FULL-15` TEST: MaxDD `14,44R` (`377` takvim günü), en kötü işlem `−1,58R`, en kötü gün `−7,09R`, en kötü ay `−7,29R` (`2024-12`), en kötü çeyrek `−7,37R` (`2025Q2`), pozitif ay **`%70,0`**, en uzun kayıp serisi `11` işlem. 9y yıllık dağılım (`FULL-15`): `2018 −7,55R`, `2019 +30,53R`, `2020 +19,69R`, `2021 +52,97R`, `2022 −2,60R`, `2023 +29,28R`, `2024 +27,46R`, `2025 +20,76R`, `2026 +28,76R` (`7/9` yıl, son `4/4` yıl kesintisiz artı!).
7. **`UPGRADE-V2` Kombo Teyidi (`FULL-15`):** `v1_BASE +103,66R (Sh 1,70, DD 14,44R, Pep +76,0R)` | `+U12 +104,35R (Sh 1,73, FSL 123→117)` | `+U3 +95,54R (avg_bp +19,74, PF 1,66, Sh 1,73, DD 12,80R, L26 +15,28R)` | **`+U12+U3 +96,24R (FSL 123→97 [−%21,1!], PF 1,67, Sh 1,77, DD 12,80R)`**.

### B. Haftalık İşlem Frekansı, Eşzamanlı Pozisyon & Haftalık Beklenti (`2022–2026` TEST: `254` Hafta = `%79,5` Boğa / `%20,5` Ayı-Nakit)

| Paket | Genel Ortalama (`işlem/hafta`) | **Boğa Haftaları (`D1>EMA200`)** | Ayı Haftaları (`Nakit`) | Medyan / `p90` / Max (Boğa) | `0`-İşlem Haftası (Genel / Boğa) | Son `2025–26` Ort. | Eşzamanlı Açık Poz. (Ort / `p90` / Max) | Ortanca Tutma | Haftalık / Aylık Beklenti (`1R`) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **`CORE-12`** (`12× 6/6`) | **`4,61`** | **`5,70`** | `0,38` | `5` / `12` / `21` | %31 / %14 | `5,18 / hf` | `1,2` (açıkken `2,9`) / `7` / `12` | `30s` | **`+0,33R/hf`** (Boğa `+0,42R`, **`+1,43R/ay`**) |
| **`FULL-15 v1`** (`12+3`) | **`5,24`** | **`6,46`** | `0,48` | `5` / `14` / `24` | %31 / %14 | **`5,95 / hf`** | `1,4` (açıkken `3,1`) / `8` / `12` | `29s` | **`+0,41R/hf`** (Boğa `+0,52R`, **`+1,77R/ay`**) |
| **`FULL-15 + U12`** | **`5,24`** | **`6,46`** | `0,48` | `5` / `14` / `24` | %31 / %14 | **`5,95 / hf`** | `1,4` (açıkken `3,1`) / `8` / `12` | `28s` | **`+0,41R/hf`** (Boğa `+0,52R`, **`+1,79R/ay`**) |
| **`FULL-15 + U12 + U3`** | **`4,50`** | **`5,53`** | `0,48` | `3` / `13` / `24` | %43 / %29 | `5,40 / hf` | `1,1` (açıkken `3,2`) / `8` / `12` | `25s` | **`+0,38R/hf`** (Boğa `+0,48R`, **`+1,65R/ay`**) |
| **`FULL-15 (CAP=6)`** | **`4,29`** | **`5,28`** | `0,42` | `5` / `11` / `23` | %31 / %15 | `5,00 / hf` | `1,1` (açıkken `2,7`) / `6` / `6` | `30s` | `+0,31R/hf` (`+1,33R/ay`) |
| **`FULL-15 (CAP=4)`** | **`3,32`** | **`4,10`** | `0,29` | `4` / `8` / `17` | %32 / %15 | `3,92 / hf` | `0,9` (açıkken `2,2`) / `4` / `4` | `32s` | `+0,23R/hf` (`+1,02R/ay`) |
| **`FULL-16`** (`+RES-TGA`) | **`5,54`** | **`6,84`** | `0,48` | `5` / `15` / `28` | %30 / %14 | `6,33 / hf` | `1,5` (açıkken `3,3`) / `9` / `12` | `30s` | **`+0,43R/hf`** (Boğa `+0,55R`, **`+1,88R/ay`**) |
