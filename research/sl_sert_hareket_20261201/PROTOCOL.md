# SH-01 — SL'yi sert hareketten önceden anlayabilir miyiz? (ön kayıt, 2026-12-01, sonuçlara bakılmadan)

Kullanıcı sorusu: "en çok SL ile zarar veren stratejiden başlayarak tüm SL işlemlerinin 1 dk mumlarını incele; belirli
büyüklükte bir kırılım olduğu için mi SL oluyorlar, SL olacağını sert hareketlerden anlayabilir miyiz? Zorla."

Defter ön okuması: IO-26 / SL-06 / SY-02 (SL girişte tanınmıyor, SL-engel ↔ TP-kayıp r 0,98–0,996), U3 dev mum engeli X
(SLD-19), DX-04/05/06 (işlem içi 5. dk durumu SL'yi AUC 0,82 ayırıyor ama erken kesme gerçek icrada ΔR −3,6), Y3 / M9 / BE
kilidi X. Yani "işlem içi durum SL'yi haber verir" mekanik olarak bilinen bir olgu; açık soru **sert hareketin, ulaşılan
derinliğin ötesinde bilgi taşıyıp taşımadığı** ve bu bilginin **çıkışla paraya çevrilip çevrilemeyeceği**.

## Veri
- **Canlı:** `scripts.islem_otopsi` 2026-12-01 koşusu (`output/islem_otopsi/2026-12-01_2215_all/islemler.csv`), 1.132 gerçek
  MT5 kapanışı 06-29→12-01, saat ekseni ALIGNED %95,8. Yalnız `outcome ∈ {TP, SL}` ve `sl0, tp0` dolu işlemler. 1m mumlar
  `indicator_snapshots` (broker, tik hacmi; motorun normalize ettiği UTC eksen).
- **Uzun geçmiş:** Tur 6 kilitli motoru M1 tabanı (`run_seq_u_model(cfg={})`), MT5 NAS100 M1 2017-06→2026-11 (VERİ KURALI:
  hacim doğrulanmış MT5 beslemesi), DAYCOMBO + REENTRY BUY, SL-08 oynaklık braketi, lag 1. Dönemler TRAIN ≤2022 / VAL
  2023–24 / OOS 2025–26.
- Sıralama (SL $ zararı, canlı): 1 NDX VIXREG SELL · 2 NDX DAYCOMBO BUY · 3 USOIL MOMSR BUY · 4 NDX REENTRY BUY ·
  5 GDAXI CHREV BUY · 6 GDAXI MOMSR BUY · 7 USOIL MOMSR SELL · 8 GDAXI CHREV SELL · 9 NDX CHREV SELL · 10 NDX CHREV BUY ·
  11 NDX MOMSR BUY · 12 XAU DECIDER BUY (SL sayısında 1.) · kalanlar havuz.

## Birimler
R = giriş–SL mesafesi. TP_R = TP mesafesi / SL mesafesi. ATR1 = girişten ÖNCEKİ 14 adet 1m barın ortalama gerçek aralığı
(dondurulmuş). Aleyhte = BUY için aşağı, SELL için yukarı.

## H-PRE — giriş öncesi kırılım büyüklüğü (yalnız girişten önce kapanmış barlar)
P1 girişten önceki 15 dk'nın en büyük 1m aralığı / ATR60 (60 bar önceki ortalama aralık) · P2 son 15 dk lehte net hareket /
ATR1 · P3 son 5 dk lehte net hareket / ATR1 · P4 son 1m bar aralığı / ATR1 · P5 son 15 dk tik hacmi / önceki 60 dk ortalaması.
Ölçüm: strateji başına SL-vs-TP AUC; tertil SL oranları; kronolojik iki yarı. **İşaret sayılma şartı:** üst-alt tertil SL
oranı farkı ≥ 10 puan VE iki yarıda aynı yönde VE "en kötü tertili engelle" ΔR > 0 iki yarıda da. Aksi hâlde X.

## H-IN — işlem içi sert aleyhte hareket (asıl soru)
Olaylar (işlem açıkken, kapanmış bar sonunda; TP/SL o bar içinde değmemişse; ilk tetiklenme):
- **K(k):** tek 1m barın aleyhte gövdesi ≥ k × ATR1, k ∈ {2, 3, 4}
- **H(x, w):** son w dk kapanıştan kapanışa aleyhte hareket ≥ x R, (x, w) ∈ {(0,3, 1), (0,3, 3), (0,5, 3), (0,5, 5)}
- **KV(3):** K(3) ∧ o barın tik hacmi ≥ 2 × girişten önceki 60 bar medyanı
Toplam 8 hücre.

Olay anında s = o barın kapanışındaki R (lehte +). İki karşılaştırma:
1. **Bilgi testi (martingal tabanı):** rastgele yürüyüşte o noktadan SL olasılığı P₀ = (TP_R − s)/(TP_R + 1). Gözlenen SL payı −
   ortalama P₀ = **fazla SL**. Ayrıca **derinlik eşli plasebo:** aynı stratejide sert olay görmeyen işlemlerin aynı s
   derinliğine (±0,05R) ilk kez kapanışla ulaştığı an; SL payı farkı = hızın derinlik ötesi bilgisi.
2. **Para testi:** olaydan sonraki barın açılışında çık → R_kes = (açılış − giriş)/R − maliyet (NDX/DAX 1,5 p, USOIL 0,03,
   XAU 0,3; replay'de gerçek spread). Δ = R_kes − R_gerçek (tuttuğunda). Ortalama Δ, gün kümeli bootstrap P(Δ>0).

**Geçme (bir hücre "SL sert hareketten anlaşılır VE kesmek kazandırır" sayılır):**
replay'de (n büyük) TRAIN, VAL, OOS üçünde de ortalama Δ > 0 VE havuz P(Δ>0) ≥ 0,95 VE fazla SL > 0 (bilgi, mekanik
olmayan). 8 hücre için Holm düzeltmesi (havuz P). Canlı stratejilerde n küçük: hücre başına Δ, P ve iki yarı tutarlılığı
betimleyici; canlı bir strateji için "aday" demek için n_olay ≥ 30, iki yarıda Δ > 0, P ≥ 0,95.

Yorum kuralı: P(SL | olay) yüksek olması tek başına kanıt değildir (mekanik). Fazla SL ≈ 0 ve Δ ≤ 0 → "sert hareket SL'yi
haber verir gibi görünür ama bu yalnız derinliktir; kesmek kurtardığından çok TP öldürür."

## Doğrulama
Kendi 1m yolumla yeniden çözdüğüm sonuç (TP/SL hangisi önce) kaydedilen sonuçla ≥ %90 uyuşmalı; uyuşmayan işlemler ayrı sayılır
ve dışlanır (aynı barda iki seviye → SL kabul).

## EK-1 (s01 sonuçlarını gördükten SONRA yazıldı — bulguları "sonradan" sayılır)
s01'de birikimli hareket hücreleri (H) her yerde ΔR ≤ 0, tek büyük aleyhte mum hücreleri (K3/K4/KV3) küçük artı gösterdi
(replay DC K4 +0,076R P 0,905, üç dönem artı). Ayrıca s01'in derinlik plasebosu geleceğe bakıyordu (olaysız işlemler tüm ömrü
boyunca olaysız → TP'ye eğilimli seçilmiş küme); yerine **o ana kadar olay yok** koşullu düzeltilmiş plasebo kullanılır.
Zorlama: K platosu k ∈ {2,5; 3; 3,5; 4; 5; 6; 8} × çıkış gecikmesi {1, 2, 5} bar, DC/RE ayrı, yıl yıl; SL anatomisi (SL'yi vuran
mum büyüklüğü, TP'lerde büyük mum sıklığı); H-PRE'de ölçütü geçen 3 hücreye (VIXREG P5, XAU DECIDER P2, havuz P3) etiket
permütasyonu + Holm (70 test). **K için geçme:** bir k komşuluğunda (en az 3 ardışık k) DC'de üç dönem ΔR > 0, gecikme 2'de de
> 0, RE'de işaret aynı; aksi C/X.
