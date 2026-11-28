# GEX duvarı + net drift (bpt.nq "you're reading GEX with half the data") — ön kayıt

Tarih: 2026-11-28 · Kaynak: kullanıcının paylaştığı Instagram reels (5 kare + seslendirme metni).

## 0. Stratejinin çözümü (videodan)

1. **GEX = nerede.** Strike başına dealer gamma maruziyeti. En büyük call GEX'li strike = **call wall** (tavan),
   en büyük put GEX'li strike = **put wall** (taban). **Gamma flip** = toplam GEX'in işaret değiştirdiği fiyat.
   *"Flip üstünde duvarlar tutar, altında kırılır."* (pozitif gamma: dealer karşı yönde hedge eder → ortalamaya dönüş;
   negatif gamma: aynı yönde hedge eder → hareket büyür.)
2. **Net drift = eğer.** Seans boyunca her opsiyon priminin, kimin istekli ödediğine göre işaretli toplamı; iki çizgi:
   call çizgisi (alıcı-başlatmalı call primi − satıcı-başlatmalı), put çizgisi (aynısı put için).
   Call yükseliyor → boğalar ödüyor; put yükseliyor → ayılar ödüyor; ikisi düz → kimse umursamıyor.
3. **Karar tablosu (duvarda):**
   | Durum | Video hükmü | Bizim kodumuz |
   |---|---|---|
   | Fiyat put wall'da + call drift tırmanıyor | duvar tutar → AL ("That's an A") | `A_HOLD` |
   | Fiyat put wall'da + put drift patlıyor | duvar kırılır → alma ("Don't catch it") | `BREAK` |
   | Fiyat duvarda + drift düz | bekle | `WAIT` |
   Simetrik olarak call wall'da: put tırmanıyor → SAT (tutar), call patlıyor → kırılır.

## 1. Veri gerçeği (neden iki ayak)

- Geçmiş **strike düzeyi OI** ve **agresör işaretli opsiyon işlem akışı** ücretsiz hiçbir kaynakta yok
  (Yahoo/CBOE yalnız anlık zincir; OPRA geçmişi ücretli). Defter §2.55: "sınanmamış tek sınıf".
- Eldeki: SqueezeMetrics günlük S&P toplam GEX (2011→), NDX Duka 1m 2021-11→2026-11, QQQ günlük kapanış.
- Bu yüzden: **GX-01 (geçmiş, bugün)** yalnız "rejim × duvar" yarısını vekille sınar;
  **GX-02 (ileri, gölge)** tam sistemi (gerçek strike duvarları + net drift vekili) canlı kayıtla toplar.

## 2. GX-01 — gamma rejimi × strike duvarı vekili (geçmiş)

**Duvar vekili:** QQQ $10 katı strike'lar. Gerekçe (sonuca bakmadan, 2026-11-28 zinciri): ±%10 içinde en büyük
toplam-OI 20 strike'ın %100'ü $5 katı, %65'i $10 katı (taban %20). **Hayalet:** aynı ızgara +$3 ve +$7 kaydırılmış
(düşük OI'li strike'lar). NDX → QQQ: k = QQQ kapanış(d−1) / NDX 16:00 açılışı(d−1); seviye NDX'te K/k.

**Rejim:** SqueezeMetrics GEX(d−1) (d−1 kapanışında bilinir). Birincil: işaret (G− = GEX<0). İkincil: GEX(d−1)
252 günlük kayan dağılımın alt üçte biri (G-düşük) vs üst üçte biri.

**Olay:** NY 09:45–15:30, bir 1m barın low'u seviyeye ≤ değerken önceki barın kapanışı seviyenin üstündeyse
**destek dokunuşu** (put wall benzeri); high ≥ ve önceki kapanış altındaysa **direnç dokunuşu** (call wall benzeri).
Gün × seviye × taraf başına yalnız ilk dokunuş.

**Sonuç:** seviyeden ±m yarışı, m = %0,25; ufuk 120 dk (en geç 16:00); zaman dolarsa kapanış işaretine göre.
"Tuttu" = sekme yönündeki +m önce. **İşlem:** dokunuştan sonraki 1m açılışı + spread, TP/SL = giriş ±m, R birimi.

**Hipotezler (yön önceden):**
- H1: G+'da tutma oranı gerçek − hayalet > 0.
- H2: G−'de tutma oranı gerçek − hayalet < 0 (duvar kırılır).
- **H3 (birincil): etkileşim** (gerçek−hayalet)_G+ − (gerçek−hayalet)_G− > 0, gün-kümeli bootstrap P ≥ 0,95.
- İşlem kuralı: G+'da destekte AL + dirençte SAT; ort. R > 0, P(EV>0) ≥ 0,95, iki kronolojik yarı ≥ 0,
  hayaletten iyi (fark P ≥ 0,95). Geçerse go_live_gate tarzı 6 ölçüt.
- Geçmezse sınıf X (vekil sürümü); bu hüküm gerçek strike/drift sürümünü (GX-02) bağlamaz.

İkincil: $5 ızgara (hayalet +$2,5 değil +$1,5/+$3,5), m = %0,15 ve %0,40 duyarlılık. Holm uygulanmaz (tek birincil).

## 3. GX-02 — tam sistem, ileri gölge (gerçek zincir + net drift vekili)

**Toplayıcı** (`backend/services/gex_drift_service.py`, 5 dk, NY 09:30–16:00): Yahoo QQQ zinciri, ≤ 35 gün vadeli
(en çok 15 vade). Strike başına GEX = Γ_BS(IV) × OI × 100 × S² × 0,01, call +, put − (standart dealer varsayımı).
Call wall = spot üstü en büyük call GEX; put wall = spot altı en büyük |put GEX|; flip = toplam GEX'in spot ±%8
ızgarasında sıfırı kestiği nokta (spota en yakın).
**Net drift vekili:** ardışık iki anlık görüntü arasında her kontratın Δhacim × son fiyat × 100; son fiyat ≥ orta
(bid+ask)/2 → alıcı başlatmalı (+), değilse (−). Call ve put çizgileri ayrı birikir (seans başında sıfır).
Sınırlar: Yahoo gecikmesi (~15 dk) ve kotasyon-kuralı işaretlemesi; gerçek agresör verisinden zayıftır.

**Durum etiketi (dokunuştaki son anlık görüntü):** son 30 dk'da drift eğimi; |eğim| < D_FLAT (seans toplam
mutlak priminin %2'si) → düz. Put wall'da: call eğimi > put eğimi ve call > düz → `A_HOLD`; put eğimi > call ve
put > düz → `BREAK`; aksi `WAIT`. Call wall'da simetrik.

**Çözümleyici** (`research/gex_drift_20261128/src/gx02_resolve.py`, gün sonu): QQQ 1m (Yahoo) ile dokunuş ve
±%0,25 yarışı, giriş = anlık görüntü zamanından SONRAKİ ilk dokunuş barının ardından gelen 1m açılışı.
**Hüküm eşiği:** ≥150 çözülmüş olay ve CLAUDE.md 2. Kural 6 ölçüt; `A_HOLD` vs `WAIT` vs `BREAK` ayrışması
(A_HOLD tutma oranı − BREAK tutma oranı > 0, P ≥ 0,95) birincil. O zamana kadar canlıya bağlanmaz.
