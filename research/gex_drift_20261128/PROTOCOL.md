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

---

## EK-1 (2026-11-28, sonuçlara bakmadan) — GX-03: GERÇEK duvarlarla geçmiş sınama

Yeni veri: kullanıcının bulduğu QQQ gün sonu opsiyon zinciri arşivi (Dubach, MIT; ayna `anahatsingh-ui/options-dataset-hist`,
SHA-1 doğrulamalı), 2023–2025, kontrat×gün: OI, IV, gamma, bid/ask/last/mark, hacim. 16:00 ET anlık görüntü.

**Duvarlar (gün d için, yalnız d−1 kapanış zinciri):** vade > d−1 ve ≤ 35 gün; GEX canlı servisle AYNI fonksiyon
(`gex_drift_service.compute_profile`, BS gamma, veri IV'si, T = d−1 16:00'dan vadeye). Spot = QQQ kapanış(d−1).
call wall / put wall / gamma flip / rejim (spot ≥ flip → above_flip).
**Gün içi fiyat:** NDX Duka 1m; seviye NDX'e k = QQQ kapanış(d−1)/NDX 16:00(d−1) ile çevrilir (GX-01 ile aynı).
**Olay/yarış/işlem:** GX-01 ile birebir (09:45–15:30 ilk dokunuş, ±%0,25, 120 dk, sonraki 1m açılışı + spread).
**Hayalet:** aynı günün duvarı ±$3 kaydırılmış (iki hayalet, ortalaması).

**Hipotezler:** H1 above_flip'te tutma gerçek − hayalet > 0; H2 below_flip'te < 0;
**H3 (birincil) etkileşim > 0, gün-kümeli bootstrap P ≥ 0,95.** İşlem: above_flip'te duvarı sönümle
(put wall AL, call wall SAT) ort. R > 0, P(EV>0) ≥ 0,95, iki yarı ≥ 0, hayaletten iyi. below_flip'te aynı kural < 0 beklenir.

**İkincil — dünün drift vekili (videodaki gün-içi drift DEĞİL):** d−1 için kontrat başına hacim × mark × 100,
işaret = sign(last − mark) (0 → sayılmaz); call ve put toplamı. Put wall'da call akışı > put akışı → `A_HOLD`,
tersi → `BREAK`. A_HOLD − BREAK tutma farkı raporlanır; seçim için kullanılmaz.

Geçerse: 2018–2022 arşivi (aynı kaynak) bağımsız dönem olarak indirilir ve aynı kod koşulur (kullanıcı onayıyla).

---

## EK-2 (2026-11-28, GX-03 sonucu görüldükten SONRA, 2018–2022 verisi görülmeden ÖNCE) — GX-04 ters hipotezin bağımsız sınaması

GX-03 (2023–2025) videonun iddiasının tersini gösterdi: flip ALTINDA gerçek duvar hayaletten sık tutuyor (+4,8 pp)
ve sönümleme işlemi +0,118R (P 0,93, iki yarı +); flip ÜSTÜNDE −0,144R. Bu sonradan görülmüş bir kesim; tek başına kanıt değil.
**Ön kayıtlı ters hipotez (GX-04):** aynı kod, aynı parametreler, değişiklik YOK; veri QQQ zinciri 2018-01 → 2022-12
(aynı ayna, SHA-1 doğrulamalı) + NDX Duka 1m.
- T1: below_flip'te gerçek − hayalet tutma > 0, P ≥ 0,95.
- T2: below_flip sönümleme işlemi (put wall AL + call wall SAT) ort. R > 0, P(EV>0) ≥ 0,95, iki yarı ≥ 0, hayaletten iyi.
- T3: etkileşim (above − below) < 0.
Hepsi geçerse sınıf B (2 dönem), canlı gölgede `regime=below_flip` olayları ayrıca izlenir; geçmezse GX-03 tersi tesadüf → X.
