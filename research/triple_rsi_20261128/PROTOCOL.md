# Üçlü RSI (QuantifiedStrategies "Triple RSI") — ön kayıt

Tarih: 2026-11-28 · Kaynak: kullanıcının gönderdiği Instagram reel'i (quantifiedstrategies), Substack başlıkları "%90,36 / %91,03".
Sonuçlara bakmadan yazıldı. Defter taraması: yakın akraba **TR-C3 / C3b** (RSI2<10 → ilk yükselen kapanış, canlı),
KD-04 (Connors kümülatif RSI2), KS-01a (C3b × EMA200 üstü, Holm geçmedi). RSI5 + üç gün düşüş + SMA200 tanımı defterde **yok** → yeni tanım.

## Kural (videodan birebir)
- Piyasa: SPY günlük.
- Giriş (gün t kapanışında hepsi): RSI5_t < 30; RSI5 üç gün üst üste düştü (RSI5_t < RSI5_{t-1} < RSI5_{t-2} < RSI5_{t-3});
  RSI5_{t-3} < 60; Close_t > SMA200_t.
- Çıkış: RSI5 > 50 olan ilk kapanış. Stop yok. Tek pozisyon (açıkken yeni sinyal yok sayılır).
- RSI: Wilder (AmiBroker'ın RSI'ı). Duyarlılık: Cutler (SMA) RSI.
- Birincil fiyat: temettü ayarlı SPY (auto_adjust). Duyarlılık: yalnız fiyat.

## Belirsizlikler (hepsi raporlanır, birincil seçim önceden sabit)
- "down for the third day in a row" → birincil 3 ardışık düşüş; alternatif 2 düşüş (bugün dahil üç günlük dizi).
- İcra: birincil QS varsayımı (sinyal kapanışı → çıkış kapanışı). Gerçekçi: **sonraki gün açılışında gir / çık** (kart ölçütü 5).

## Yeniden üretim toleransı (iddia: 1993→ 78 işlem, %91 isabet, ort +%1,4, ~6 gün)
Geçer sayılır: n 78 ± %15 (66–90), isabet %91 ± 5 pp, ort getiri %1,4 ± 0,3 pp, ort süre 6 ± 2 gün.
Sapma bir varsayımdan (veri bitiş tarihi, RSI tipi, "üç gün" yorumu) geliyorsa o varsayım adıyla yazılır.

## Sağlamlık (geçme ölçütleri)
1. **Maliyet:** 2 bp gidiş-dönüş taban; ×5 (10 bp) stres → hâlâ artı.
2. **İcra:** sonraki açılış girişi/çıkışı ile iyimser arasındaki fark ort getirinin yarısını aşmamalı.
3. **Plasebo:** aynı dönemlerde (Close > SMA200 günleri) rastgele giriş + aynı tutuş süresi dağılımı, 5.000 tekrar;
   gerçek ort getiri plasebonun ≥ %95 yüzdeliğinde. (Yükselen piyasada uzun taban yüksektir — E13.)
4. **Kararlılık:** 1993–2009 ve 2010–2026 iki yarı da > 0.
5. **Yayın sonrası:** 2023-01-01 → bugün (kural kamuya açık) > 0; n küçükse yalnız işaret raporlanır.
6. **Kuyruk:** en iyi 5 işlem hariç hâlâ artı; en kötü işlem ve en büyük düşüş raporlanır.
7. **Parametre platosu ("ufak sapma payı"):** RSI eşiği 25/30/35, ön koşul 55/60/65, SMA 150/200/250, RSI periyodu 4/5/6
   → 81 hücrenin ≥ %80'i artı ve isabet ≥ %75 olmalı; birincil hücre platonun tepesinde tek başına durmamalı.
8. **Bağımsız veri (kör):** ^GSPC 1960–1992 (SPY öncesi, fiyat endeksi), QQQ, DIA, IWM, ^NDX 1986→, ^GDAXI. Ölçüt: kör setlerin ≥ 2/3'ü artı.
9. **C3b ile örtüşme:** aynı SPY verisinde C3b (RSI2<10 → ilk yükselen kapanış ≤5 g). Ortak giriş günü oranı, ortak olmayan Üçlü RSI
   işlemlerinin ort getirisi. Örtüşme yüksek ve kalan kısım ≈0 ise "yeni bilgi yok".

## Hüküm sınıfları (defter)
A: hepsi geçer + kör ≥ 2/3 + C3b'ye ek değer. B: 1–6 geçer, kör kısmi. C: yalnız iyimser icrada/örneklem içinde. X: plasebo ya da yarılardan biri ✗.
Canlıya alma kartı ölçütü 1 (≥150 olay) SPY tek başına sağlayamaz (~2 işlem/yıl) — havuzla raporlanır; tek sembolde LIVE önerilmez.

---

# EK-2 — Üçlü RSI'dan türev stratejiler (2026-11-28, sonuçlar görülmeden)

Kullanıcı: "bu kuralı baz alıp farklı yollarla bakarak yeni strateji üret." Bilgi C3b'nin alt kümesi (TR3-04); türev ancak
C3b'nin **sınamadığı** bir boyutta yeni bir şey getirirse anlamlı. Defter taraması sonucu **açılmayanlar** (aynı veriyle tekrar olur):
derinlik/hız kapıları (KD-01…06), ≥3 düşüş ve EMA200 kesişimi (KS-01a), haftalık bağlam (KD-05, BG-01…03), korku genişliği (GN-03),
kademeli ekleme (KT-01 A4), limit giriş (KT-01 A3), stop (C3b notu: stop kenarı siler), çıkış sonrası tutma (KT-01 A5).

## Veri bölmesi
- **KEŞİF:** Yahoo günlük 1993–2009 — SPY, QQQ, DIA, IWM, ^NDX (temettü ayarlı; ^NDX fiyat). Kapanışta gir/çık; maliyet 4 bp
  gidiş-dönüş + 2 bp/gece (CFD finansmanı).
- **TEST:** aynı piyasalar 2010–2017.
- **KÖR:** broker MT5 M30, 15:30 ET fiyatı, 2018-05 → 2026-11 — NAS100, US500, US30, US2000 (spread medyan × 1,5 + 2 bp/gece).
  GER40 yalnız T5'te. Bu set türevlerin hiçbirinde görülmedi.

## Türevler (açı → kural → kıyas tabanı → ölçü)
| ID | açı | kural | taban | birincil ölçü |
|---|---|---|---|---|
| T1a | çıkış | C3b girişi (RSI2<10), çıkış RSI5>50 (≤15 g) | C3b (ilk yükselen ≤5 g) | günlük seri Sharpe farkı |
| T1b | çıkış | C3b girişi, çıkış: ilk yükselen kapanış **ve** RSI5 ≥ 40 (≤10 g) | C3b | Sharpe farkı |
| T2 | doz | C3b; girişte Üçlü RSI koşulu (RSI5<30 ∧ 3 gün düşüş ∧ RSI5[t−3]<60 ∧ S>SMA200) varsa lot 1,5, yoksa 1,0 | C3b sabit lot | Sharpe farkı |
| T3a | trend süzgeci | Üçlü RSI, SMA200 koşulu yok | Üçlü RSI | işlem başı net + plasebo |
| T3b | trend süzgeci | Üçlü RSI yalnız S < SMA200 (ayıda korku) | taban 0 + plasebo | işlem başı net |
| T4a | gece/gün | Üçlü RSI pozisyonunu yalnız geceleri tut (kapanış→açılış, her gece yeniden gir) | Üçlü RSI tam tutuş | Sharpe farkı |
| T4b | gece/gün | yalnız gün seansları (açılış→kapanış) | Üçlü RSI | Sharpe farkı |
| T5 | piyasalar arası | ABD (SPY / US500) Üçlü RSI sinyali → ertesi sabah DAX açılışında AL; ABD çıkış sinyalinin ertesi DAX açılışında SAT | DAX'ın kendi Üçlü RSI'ı + plasebo | işlem başı net |
| T6 | ayna | RSI5>70 ∧ 3 gün yükseliş ∧ RSI5[t−3]>40 ∧ S<SMA200 → KISA, RSI5<50 çık | taban 0 | işlem başı net — **öngörü X** ("coşku dönmez") |

T4 dilimleri yalnız dilim başında açık pozisyonla etiketlenir (E153). T4'te her gece ayrı işlem: gece başına 4 bp gidiş-dönüş.

## Geçme ölçütleri (önceden)
Bir türev **geçti**: KEŞİF, TEST ve KÖR'ün üçünde de ölçü tabana göre aynı yönde artı; KÖR'de ay-kümeli bootstrap P ≥ 0,90;
KÖR'de mutlak net > 0. Yedi birincil KÖR sınaması için Holm (α 0,10). Sharpe farkları için ay blok bootstrap (5.000).
Geçenler B adayı; tek bölmede geçen C; hiçbiri X. Plato: geçen türevin eşiği ±1 adım (RSI5 40↔35/45, lot 1,5↔1,25/2,0) aynı işaretli olmalı.

---

# EK-3 — "ABD dışında Üçlü RSI > C3b" kör sınaması (2026-11-28, EK-2 sonuçları görüldükten SONRA, sonradan doğan fikir)

Gözlem (görülmüş veri, kanıt sayılmaz): DAX'ta Üçlü RSI işlem başı +%0,66 (Yahoo 1988→) ve GER40 broker 2019-26 +95 bp (n 23),
aynı veride C3b +%0,08 (P 0,86). Yani ABD'de C3b'nin alt kümesi olan kural DAX'ta C3b'den iyi olabilir (SMA200 + RSI5 çıkışı).
**Kural değiştirilmeden** hiç bakılmamış endekslerde: ^FCHI, ^STOXX50E, ^FTSE, ^AEX, ^IBEX, ^SSMI, ^N225 (Yahoo günlük, mevcut tüm geçmiş,
4 bp + 2 bp/gece). Ölçütler: (1) havuz işlem başı net > 0, ay-kümeli P ≥ 0,90; (2) ≥ 5/7 endeks artı; (3) eşit ağırlıklı portföyde
Üçlü RSI Sharpe > C3b Sharpe (ay blok P ≥ 0,80); (4) 2010 öncesi ve sonrası ikisi de artı. Hepsi → B aday (DAX kolu), (1)+(2) → C+, aksi X.

---

# EK-5 — "Sistem rejimi tanıyorsa neden işlem açmıyoruz?" Rejim tutuş stratejileri (2026-11-28, sonuçlar görülmeden)

Kullanıcı: rejim (kötü dönem) tanınıyorsa o dönemde işlem açan bir strateji kur. Defter: VIX rejimi canlıda yalnız tetikli kurallarda
(VIXREG gün içi yön, CAPREV, ORB×VIX, KSG VIX25) ve FX'te tutuş olarak (VIXREG-FX H12) var; endekste "rejimde tut" sınanmadı.
C3b seçici/boyutu olarak VIX X (CA-02, CA-06) — burada bağımsız tutuş stratejisi olarak sınanıyor. SMA200-altı tutuş EK-4'te çağa bağlı çıktı.

## Kurallar (karar t−1 VIX kapanışıyla, pozisyon S_t → S_{t+1}; Yahoo kapanış / broker 15:30)
- **V1 rejim tutuşu:** VIX_{t−1} ≥ 18,4 → uzun, değilse düz.
- **V2 oynaklık hedefli V1:** boyut = min(1,5; 0,15 / RV20_ann) (kuyruk freni; NA-01 vekil formülü).
- **V3 korku geriliyor:** VIX_{t−1} ≥ 18,4 ∧ VIX_{t−1} < VIX_{t−6} → uzun.
- **V4 korku tırmanıyor (ayna kontrol):** VIX_{t−1} ≥ 18,4 ∧ VIX_{t−1} ≥ VIX_{t−6} → uzun. (öngörü: V3 > V4)
- Kontroller: al-tut; VIX_{t−1} < 18,4 iken uzun.
- Maliyet: rejim geçişinde yarım gidiş-dönüş (Yahoo 4 bp RT, broker spread), açık her gece 2 bp finansman.

## Veri / dönemler
- VIX dönemi: ^GSPC, ^NDX 1990→; SPY, QQQ, DIA, IWM; ^GDAXI (küresel korku) — çağ 1990–2009 / 2010–2026.
- **Bağımsız 1951–1989:** VIX yok → vekil RV20_ann ≥ θ; θ, 1990–2026'da RV20 rejim gün oranı VIX ≥ 18,4 oranına eşit olacak şekilde
  kalibre edilir (yalnız eşik; yön/getiri bilgisi kullanılmaz). ^GSPC 1951–1989.
- KÖR broker M30 2018-26: NAS100, US500, US30, US2000 (VIX t−1 tarih eşlemesi).

## Geçme ölçütleri
1. Rejimde maruz gün başı getiri > al-tut gün başı getiri, her çağda (1951–89 vekil, 1990–2009, 2010–26), ay blok P ≥ 0,90 (havuz).
2. Sharpe ≥ al-tut Sharpe, iki VIX çağında.
3. Broker 2018-26 net > 0, 4 sembolün ≥ 3'ü.
4. Portföy: canlı NAS100 C3b vekiline eşit oynaklıkla eklenince Sharpe artar (P ≥ 0,80).
Hepsi → B adayı (kart gerekir); 1–3 → C+; aksi X. V3 − V4 farkı ayrıca raporlanır.

---

# EK-6 — VIX rejim tutuşu GÖLGE kurulumu + çağ freni (2026-11-28, kullanıcı: "Gölgede kur")

Gölge modülü `yeni deneme/vix_rejim_shadow.py` — **EMİR GÖNDERMEZ**. NAS100, her işlem günü 15:30 ET (C3b ile aynı S/E serisi).
- **V2 (ana kol):** boyut_t = [VIX_{t−1} ≥ 18,4] × min(1,5; 0,15 / RV20_t), RV20 = S serisinin 20 günlük getiri std × √252.
  P&L_{t→t+1} = boyut_t × (E_{t+1}/E_t − 1) − |Δboyut| × spread/2 − boyut_t × 2 bp.
- **V1 (kıyas):** boyut = [VIX_{t−1} ≥ 18,4].
- **V2F (çağ freni):** V2'nin t−1'e kadar son 504 işlem gününün kümülatif P&L'i < 0 ise boyut 0, değilse V2. Fren V2'nin kendi
  (frensiz) P&L'iyle hesaplanır (kendini kapatıp ölçümü kaybetmesin diye). Başlangıç geçmişi broker NAS100 + Yahoo VIX'ten
  araştırmadaki kuralla üretilir (`vix_rejim_seed.json`); gölge her gün kendi satırını ekler.
- Freni araştırma verisinde sınama (betimsel, karar ölçütü değil): Yahoo ^NDX, SPY, QQQ 1990→ V2 vs V2F, çağ bazında.
- Gölge karnesi: günlük P&L, maruz gün, fren durumu; ≥ 250 işlem günü sonra V2 gün başı getiri vs al-tut ve C3b ile portföy.
  Canlıya geçiş ancak 2. KURAL kartı + kullanıcı kararıyla.
