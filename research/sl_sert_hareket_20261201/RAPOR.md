# SH-01 — SL'yi sert hareketten önceden anlayabilir miyiz? (2026-12-01)

Ön kayıt `PROTOCOL.md` (+ EK-1, sonradan). Kod `src/` (s00 replay dökümü, s01 ana sınama, s02 zorlama). Tablolar `results/`.
Veri: canlı 1.074 TP/SL işlemi (06-29→12-01, kendi 1m yolumla yeniden çözüm uyumu %97,7) + DAYCOMBO/REENTRY BUY 9,5 yıl
MT5 NAS100 M1 yeniden oynatma 3.351 işlem (uyum %100).

## Kısa hüküm
1. **SL'ler çoğunlukla büyük bir kırılımla olmuyor, yavaş aşınmayla oluyor.** 9,5 yıllık DAYCOMBO'da SL'yi vuran 1m mumun
   medyanı 1,5 × ATR(1m); SL'lerin yalnız %19,5'i ≥3 ATR'lik bir mumla vuruluyor, %74'ü öncesinde hiç ≥3 ATR'lik aleyhte mum
   görmüyor. Canlı havuzda SL mumu medyanı 1,09 ATR, ≥3 ATR yalnız %7.
2. **Sert hareket SL'yi yalnız fiyatın geldiği derinlik kadar haber veriyor.** Olaydan sonra SL payı, rastgele yürüyüşün o
   noktadan verdiği olasılıkla neredeyse aynı (replay 8 hücrede fark −2,6…+4,4 puan; canlı havuz −3,4…+10,9). Aynı derinliğe
   yavaş gelen işlemlere göre büyük mumla gelenler biraz daha sık SL (replay +2,5…+6,5 puan, canlı +10…+12) — gerçek ama küçük.
3. **Bu bilgi paraya çevrilmiyor.** Olay anında kesmek kurtardığı SL kadar TP öldürüyor. Birikimli hareket tetikleri
   (1–5 dk'da 0,3–0,5R aleyhte) her yerde eksi: replay `0,3R/3 dk` 1.862 olay, kurtarılan +653R, kaybedilen TP −737R → −0,045R/olay.
   Tek büyük mum tetikleri sıfır civarı: replay DC+RE K3 +0,025R (P 0,72), K4 +0,020R.
4. **Giriş öncesi kırılım büyüklüğü SL'yi ayırmıyor** (AUC 0,47–0,53 replay ve canlı havuzda; 70 testte tek geçen sinyal
   strateji karışımı artefaktı). Defterdeki IO-26 / SL-06 / SY-02'nin 5. teyidi.

## Strateji strateji (SL $ zararı sırasıyla)
| # | Strateji | SL / işlem | SL zararı | Giriş öncesi kırılım | İşlem içi sert hareket | Hüküm |
|---|---|---|---|---|---|---|
| 1 | NDX VIXREG SELL | 92 / 212 | −48.295 $ | AUC 0,47–0,54; düşük giriş öncesi hacim SL %52 vs %37, iki yarıda aynı, ama permütasyon p 0,10 | büyük mum seyrek (SL'lerin %9'u); K2'de kes +0,043R P 0,66; birikimli tetikler −0,02…−0,09R | X |
| 2 | NDX DAYCOMBO BUY | 14 / 50 (replay 749 / 1.859) | −27.210 $ | replay AUC 0,47–0,54 | replay K4 kes +0,061R (P 0,85), TRAIN/VAL/OOS üçü artı ama k=3,5 ve 5'te bir dönem eksi, 2018 −9,1R, RE'de K4 −0,058R | **C** (izleme) |
| 3 | USOIL MOMSR BUY | 37 / 94 | −19.351 $ | P1 +20 puan ama yarılar +41 / +2 | büyük aleyhte mum sonrası kesmek **zararlı** (K3–K6 −0,10…−0,47R): petrolde sert mum geri dönüyor | X |
| 4 | NDX REENTRY BUY | 5 / 24 (replay 559 / 1.492) | −16.491 $ | replay ≈0 | replay K3 +0,043R, K4 −0,058R, birikimli −0,04…−0,08R | X |
| 5 | GDAXI CHREV BUY | 8 / 24 | −6.700 $ | n küçük | tüm tetiklerde kesmek eksi | X (n küçük) |
| 6 | GDAXI MOMSR BUY | 20 / 43 | −6.496 $ | yarılar tutarsız | K3: 3 olay, üçü SL (n=3) | kanıt yok |
| 7 | USOIL MOMSR SELL | 26 / 42 | −5.845 $ | — | K2 +0,336R P 0,967 ama n=12 (< 30); strateji 08-05'ten beri açmıyor | kanıt yok |
| 8–11 | GDAXI CHREV SELL, NDX CHREV SELL/BUY, NDX MOMSR BUY | 6–8 / 13–16 | −1,8…−3,4 bin $ | n küçük | çoğu tetikte eksi | X (n küçük) |
| 12 | XAU DECIDER BUY (SL sayısında 1.) | 166 / 382 | −1.613 $ | 15 dk düşüşten sonra alım SL %50 vs %37 (p 0,044, Holm geçmez) — decider XAU BUY zaten canlıda değil | büyük mum hiç yok; SL'ler hızlı (medyan 13,5 dk) ve normal mumla; kesmek ≈ 0 | X |

Havuz (kalan 171 işlem) giriş öncesi `son 5 dk lehte hareket` ayrımı permütasyonu geçiyor (p < 0,0002) ama bu **karışım**:
USOIL_BRK (19 işlem, hepsi üst dilimde, tasarımı gereği kırılım kovalıyor, 08-11'den beri gölgede) ve NDX DECIDER SELL içi eğim
(alt dilim SL %23, üst %52, n 93). Kovalama fikri defterde IO-18/IO-20'de C'ye düşmüştü; yeni veri tek strateji içinde 93 işlem.

## Neden "sert hareket = SL" sezgisi yanıltıcı
- SL olan işlemlerde büyük aleyhte mum daha sık (DC %26 vs TP %11). Bu doğru, ama nedeni büyük mumun fiyatı SL'ye
  yaklaştırması; aynı noktaya gelen her işlem için SL olasılığı zaten yüksek (rastgele yürüyüşte −0,5R'de %71).
- Kesme kararı için gereken soru "SL olur mu" değil, "buradan tutmak çıkmaktan kötü mü". Cevap: hemen hemen eşit.
  Büyük mumun taşıdığı +2…+6 puanlık fazla SL bilgisi, çıkış barındaki kayma ve spread ile yaklaşık sıfırlanıyor.
- Petrolde (USOIL MOMSR BUY) tersi: sert aleyhte mumdan sonra işlem daha sık TP oluyor; kesmek −0,1…−0,5R.

## Yöntem notu (E177)
s01'in ön kayıtlı derinlik plasebosu geleceğe bakıyordu: "olay görmeyen işlemler" tüm ömrü boyunca olaysız tanımlandı →
sonradan sert düşen (SL'ye giden) işlemler kontrol grubundan dışlandı, kontrol TP'ye eğildi ve fark şişti (+12 puan).
EK-1'de "o ana kadar olay yok" koşuluyla düzeltildi (+2,5…+6,5 puan). Hüküm martingal tabanına ve kesme/tutma farkına dayanır.

## Ne yapılmalı
- **Kanıtlı ve uygulanabilir:** yok. Sert harekette kesme, birikimli hareket stopu, giriş öncesi büyük mum engeli: X.
- **İzleme (C):** DAYCOMBO'da tek 1m mum ≥ 4 × ATR(1m) aleyhte → bir sonraki açılışta kes. 9,5 yılda 188 olay, +11,4R,
  P 0,85; plato ve REENTRY'de tutmuyor. Canlıya değil; istenirse yalnız gölgede "would_cut" kaydı.
- **Denenmiş, yapma:** U3 dev mum engeli (SLD-19 X), erken kesme (DX-05/06), BE/kilit (M9), başarısız kırılım çıkışı (Y3).

---

# EK-2 — Mumlar fitilleriyle, çoklu zaman diliminde (2026-12-01, ikinci tur)

Soru: 1m / 3m / 5m / 15m / 30m / 60m mumlarının gövde, fitil, kapanış konumu, aralık ve hacim yapısında SL'yi haber veren bir
işaret var mı? Beş karar anı: giriş (C0), girişten 5 ve 15 dk sonra (C5, C15), fiyat ilk kez −0,3R ve −0,5R'de kapandığında
(D3, D5). 9,5 yıl replay'de 13.612, canlıda 3.853 karar anı. Kod `src/s03_mtf_fitil.py`, `s04_analiz.py`, `s05_sans.py`.

## Hüküm
1. **Mum ve fitil yapısı, fiyatın SL'ye ne kadar yaklaştığına anlamlı bilgi eklemiyor.** 48 mum özelliği + derinlikle kurulan
   model (2017–22'de eğitildi) kör dönemde yalnız derinlikten daha iyi ayırmıyor: 15 dk'da AUC 0,665 / 0,687 vs yalnız derinlik
   0,678 / 0,695 (VAL / OOS); 5 dk'da 0,588 / 0,617 vs 0,607 / 0,638. Modelin "kes" politikası kör dönemde 10 hücrenin 7'sinde eksi.
   LightGBM eğitimde AUC 0,97–0,99 = ezber.
2. **180 ön kayıtlı tekil işaretten 11'i üç dönemde tutarlı; şansla beklenen 4 (en çok 10).** Toplu olarak biraz bilgi var
   ama hiçbir tekil işaret çoklu test düzeltmesini geçmiyor (Holm en küçük 0,54) ve hiçbiri hem DAYCOMBO'da hem REENTRY'de hem
   canlıda aynı yönde değil.
3. En tutarlı görünen iki aile zorlandı ve dağıldı:
   - **−0,3R'de 3m ret fitili** (fiyat toparlanmaya çalışıp reddedildi): DAYCOMBO'da 2017–24 kesmek +0,15–0,21R, ama 2025–26'da
     −0,03…−0,07R; REENTRY'de çoğu eşikte eksi; canlıda eksi. → X.
   - **Girişten hemen önceki 1m mum aleyhte uçta kapandı** (BUY'da kırmızı mum dibinde kapanıp hemen alım): canlı havuz
     girmemek +0,126R/işlem (n 232, iki yarıda artı), XAU DECIDER BUY +0,17…+0,34R, VIXREG SELL +0,10…+0,17R (yalnız ilk yarı),
     son 3 aleyhte 1m mum varken canlıda +0,144R. **Ama 9,5 yıllık NDX replay'de yok** (DAYCOMBO +0,023, REENTRY −0,034R; 3 aleyhte
     mumda −0,045 / −0,125R) ve canlı REENTRY BUY'da tersi. 828 canlı hücre içinden sonradan seçildi. → **C** (kısa hedefli canlı
     stratejilerde ileri dönem gölge adayı; NDX DAYCOMBO/REENTRY'de değil). Defterdeki 30 dk ölçekli "bıçak yakalama" (IO-25) X'ti.
4. Fitil yönü sezgisi kısmen tutuyor ama paraya dönmüyor: −0,3R'de aleyhte tarafta uzun fitil (alıcı savundu) SL'yi 8–17 puan
   azaltıyor (3m / 30m, üç dönem) — bu "tutmaya devam" demek, mevcut davranışın kendisi; ek kazanç yok.

## Strateji strateji (ilk 4 + XAU)
- **NDX VIXREG SELL:** ret fitili 3m küçük artı (n 30), 5m/15m eksi; giriş öncesi aleyhte uçta kapanış +0,17R (n 40, yalnız ilk
  yarıda veri). Tutarlı işaret yok.
- **NDX DAYCOMBO BUY:** canlıda n küçük (D3'te 8 olay); replay hükmü yukarıda.
- **USOIL MOMSR BUY:** ret fitili her TF'de artı (+0,17…+0,47R) ama n 3–15, yalnız ilk yarı. İz, kanıt değil.
- **NDX REENTRY BUY:** giriş öncesi aleyhte mum işaretleri TERS (−0,29…−0,73R): düşen 1m mumdan sonraki re-entry daha iyi.
- **XAU DECIDER BUY:** giriş öncesi aleyhte 1m mum işaretleri en güçlü yer (+0,11…+0,34R), ama strateji artık canlıda değil.

## Ne yapılmalı
Kanıtlı ve uygulanabilir yok. Tek aday (C): kısa hedefli stratejilerde "son 1m mum aleyhte uçta kapandıysa bir bar bekle" —
yalnız gölgede, ileri dönemle; NDX DAYCOMBO/REENTRY'ye uygulanmaz.

---

# EK-3 — Klasik mum formasyonları SL habercisi mi? (2026-12-01)
Kod `src/s06_formasyon.py` (TA-Lib 0.6.4, 61 formasyonun hepsi; ayrı ortamda çalışır), `src/s07_belthold.py`. Tablolar
`results/s06_formasyon_replay.csv`, `s06_formasyon_canli.csv`, `s07_belthold.csv`.
61 formasyon × 5 TF (1m–60m) × aleyhte/lehte × 5 karar anı (giriş, +5, +15 dk, ilk −0,3R, ilk −0,5R). 9,5 yıl NASDAQ replay'de
13.612, canlıda (4 sembol) 3.853 karar anı.

## Hüküm: X — formasyonlar SL'yi haber vermiyor
- **Test edilebilen 900 hücrenin 36'sı üç dönemde tutarlı; rastgele bayraklarla bu sayı ortalama 32 (%95 sınırı 41).** Yani bulunan
  tutarlılık şanstan ayırt edilemiyor; çoklu test düzeltmesini geçen hücre yok (en küçük düzeltilmiş p 0,9).
- Girişte SL ve TP olan işlemlerde aleyhte formasyon görülme payı aynı (%88,5 vs %88,9), ortalama aleyhte formasyon sayısı aynı
  (3,06 vs 3,08). Formasyonlar her iki tür işlemde de aynı sıklıkta oluşuyor.
- Kullanıcının andığı formasyonlar:
  - **Çekiç / asılı adam / ters çekiç / kayan yıldız:** çoğu hücrede n < 30 ve işaretler TF'den TF'ye değişiyor.
  - **5m çekiç (BUY işleminde 15. dk):** sezginin tersine SL'yi artırıyor (+14 puan, üç dönemde). Sebebi TA-Lib'in çekiç tanımı:
    çekiç ancak düşüşün ardından tanınır, yani işlem zaten aleyhte gitmiştir. Canlıda tekrarlamıyor.
  - **Yutan (engulfing):** ayı yutanı da boğa yutanı da üç dönemde tutarlı bir SL farkı vermiyor.
- **Tek çapraz tutarlı iz:** 30 dakikalık "ayı belt-hold" mumu (aleyhte yönde açılıp güçlü kapanan 30m mum).
  - Bot işlemlerinde tutarlı: NASDAQ replay'de giriş ve 5. dk'da üç dönemde, canlıda 5 karar anının 5'inde iki yarıda aynı yön.
    Canlıda girmemek +0,18R (n 104).
  - **Piyasanın kendisinde yok:** aynı kural 5 uzun geçmiş kaynağında (MT5 NAS100, MT5 GER40, Duka DAX, Duka XAU, MT5 SpotCrude;
    toplam 222 bin sentetik işlem) SL oranını ±1,5 puan bile değiştirmiyor; girmemek ΔR −0,024…+0,013, XAU'da ters.
  - 900 hücreden sonradan seçildi → **C−** (yalnız bot girişlerine özgü bir rastlantı olabilir; kanıt değil).
- Defterdeki önceki sonuçlarla aynı yön: MK-01/MK-05 (20 formasyon yön sinyali olarak X), AN-14 (1m mum şekli sınıfı X).

---

# EK-4 — Yeşil / kırmızı 1m mum sayıları, TP vs SL, strateji bazında (2026-12-01)
Kod `src/s08_renk.py`, tablolar `results/s08_renk_A.csv`, `s08_renk_B.csv`, `s08_tablo.md`. "Lehte" = işlem yönündeki mum
(BUY'da yeşil, SELL'de kırmızı). Girişten çıkışa, çıkış barı hariç. "Rastgele sıra" = aynı işlemin gerçek dakikalık adımları
karıştırılıp aynı SL/TP ile yeniden yürütüldüğünde aynı ölçünün ayırma gücü (mum sırasında bilgi yoksa beklenen değer).

| Strateji | TP / SL işlem | TP: ort. mum → lehte / aleyhte | SL: ort. mum → lehte / aleyhte | lehte payı medyan TP / SL | en uzun aleyhte seri TP / SL | AUC gerçek vs rastgele sıra |
|---|---|---|---|---|---|---|
| NDX VIXREG SELL | 113 / 88 | 76 → 40 lehte / 36 aleyhte | 69 → 31 lehte / 37 aleyhte | %56 / %45 | 3 / 5 | 0.92 vs 0.93 |
| NDX DAYCOMBO BUY | 35 / 14 | 116 → 60 lehte / 55 aleyhte | 158 → 75 lehte / 81 aleyhte | %56 / %47 | 4 / 5.5 | 0.93 vs 0.94 |
| USOIL MOMSR BUY | 55 / 34 | 164 → 77 lehte / 73 aleyhte | 208 → 91 lehte / 99 aleyhte | %52 / %48 | 4 / 5 | 0.78 vs 0.92 |
| NDX REENTRY BUY | 19 / 5 | 120 → 62 lehte / 55 aleyhte | 68 → 30 lehte / 38 aleyhte | %55 / %42 | 4 / 6 | 0.95 vs 0.92 |
| GDAXI CHREV BUY | 16 / 8 | 184 → 90 lehte / 83 aleyhte | 123 → 55 lehte / 62 aleyhte | %55 / %46 | 5 / 5 | 0.93 vs 0.93 |
| GDAXI MOMSR BUY | 23 / 19 | 71 → 34 lehte / 32 aleyhte | 81 → 35 lehte / 39 aleyhte | %59 / %44 | 3 / 5 | 0.86 vs 0.86 |
| USOIL MOMSR SELL | 14 / 25 | 69 → 32 lehte / 27 aleyhte | 201 → 82 lehte / 86 aleyhte | %59 / %45 | 2 / 5 | 0.94 vs 0.93 |
| GDAXI CHREV SELL | 7 / 5 | 218 → 104 lehte / 96 aleyhte | 338 → 149 lehte / 160 aleyhte | %56 / %47 | 5 / 6 | 0.94 vs 0.83 |
| NDX CHREV SELL | 9 / 6 | 191 → 99 lehte / 90 aleyhte | 62 → 28 lehte / 33 aleyhte | %53 / %44 | 5 / 4.5 | 0.78 vs 0.89 |
| NDX CHREV BUY | 7 / 6 | 86 → 45 lehte / 40 aleyhte | 212 → 103 lehte / 107 aleyhte | %52 / %47 | 5 / 7 | 0.76 vs 1.00 |
| NDX MOMSR BUY | 9 / 7 | 15 → 9 lehte / 6 aleyhte | 3 → 1 lehte / 2 aleyhte | %60 / %0 | 1 / 1 | 0.91 vs 0.90 |
| XAUUSD DECIDER BUY | 214 / 162 | 19 → 10 lehte / 9 aleyhte | 25 → 11 lehte / 14 aleyhte | %54 / %40 | 2 / 3 | 0.85 vs 0.95 |
| HAVUZ kalan | 96 / 73 | 35 → 18 lehte / 16 aleyhte | 96 → 41 lehte / 44 aleyhte | %56 / %42 | 2.5 / 4 | 0.89 vs 0.97 |
| CANLI tümü | 617 / 452 | 66 → 33 lehte / 30 aleyhte | 83 → 37 lehte / 41 aleyhte | %55 / %44 | 3 / 4 | 0.87 vs 0.94 |
| REPLAY DC | 1110 / 749 | 227 → 113 lehte / 103 aleyhte | 251 → 116 lehte / 122 aleyhte | %54 / %47 | 5 / 6 | 0.93 vs 0.94 |
| REPLAY RE | 933 / 559 | 248 → 123 lehte / 113 aleyhte | 278 → 131 lehte / 135 aleyhte | %54 / %47 | 5 / 6 | 0.92 vs 0.93 |

## Ne söylüyor
1. **TP ile SL arasındaki fark birkaç mum.** DAYCOMBO'da SL'li işlem ortalama 158 dakika sürüyor: 75 lehte, 81 aleyhte mum.
   TP'li 116 dakika: 60 lehte, 55 aleyhte. 9,5 yıl replay'de lehte payı TP %54, SL %47. Yani SL olan işlem kırmızı mum
   yağmuruyla değil, neredeyse yarı yarıya bir yolun küçük bir dengesizliğiyle oluyor.
2. **Sayıların ayırması tamamen mekanik.** Lehte payı geriye bakınca SL'yi güçlü ayırıyor (AUC 0,87–0,93). Ama aynı adımlar rastgele
   sıraya dizilince de aynı (canlı 0,87 vs 0,94; replay 0,93 vs 0,94). Gerçek değer rastgeleden YÜKSEK değil, çoğu yerde düşük:
   mumların SIRASINDA SL'yi önceden haber veren bir yapı yok. En uzun aleyhte seri için de aynı (gerçek 0,66 vs rastgele 0,72).
3. **Testere (renk değişimi sıklığı) ayırmıyor:** AUC 0,50 (canlı tümü 0,505, replay 0,494–0,498). SL'li işlemler daha "karışık" değil.
4. **İlk 3 / 5 / 10 / 15 mum** (lehte sayısı, en uzun aleyhte seri, renk değişimi), fiyatın SL'ye uzaklığına göre fazla SL:
   9,5 yıl replay'de 12 hücrenin **hiçbiri** üç dönemde aynı yönde değil; o dilimde kesmek her hücrede eksi (−0,04…−0,07R).
   Canlıda iz gibi görünenlerin hepsi tek dönemlik:
   - VIXREG SELL'de ilk 15 mumda uzun aleyhte seri +17 puan; strateji 11-12'den beri açmıyor, ikinci yarı yok.
   - XAU DECIDER BUY'da ilk 3–5 mumda az lehte mum +10…+12 puan; yalnız ikinci yarı, strateji artık canlı değil.

**Hüküm: X.** Yeşil/kırmızı sayıları SL'yi sonradan "açıklıyor" ama bu, fiyatın SL'ye gitmesinin tanımı; önceden haber
vermiyor. IO-03 (toplam yön oranı tanım gereği ayırır) ile aynı.
