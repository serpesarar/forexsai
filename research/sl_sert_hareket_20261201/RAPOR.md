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
