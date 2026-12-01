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

## EK-2 — çoklu zaman dilimi mum + fitil anatomisi (2026-12-01, kullanıcı: "mumları fitilleriyle, diğer TF'lerde de incele;
SL olacağına dair işaret bul"). Sonuçlara bakılmadan yazıldı.

Önceki kanıt (tekrar etmemek için): IO-17 (işlem içi −0,5R anında 103 özellik, canlı 326 + sentetik, X), AN-14 (1m mum
şekli sınıfı yön için kapandı), SH-02/03 (bu klasör). Yeni olan: 9,5 yıl × 3.351 işlemde **işlem İÇİNDE** birden çok TF'nin
mum/fitil yapısı, martingal tabanına karşı, kronolojik kör dönemle.

**Kontrol noktaları (işlem açıkken, M1 bar kapanışı):** C0 giriş anı (yalnız girişten önce kapanmış barlar) · C5 girişten
5 dk sonra · C15 15 dk sonra · D3 kapanışla ilk s ≤ −0,3R · D5 ilk s ≤ −0,5R.

**TF:** 1m, 3m, 5m, 15m, 30m, 60m (saat eksenine hizalı, yalnız tamamlanmış barlar). Her TF'nin son tamamlanmış barı için
(yön işaretli; "aleyhte" = BUY için aşağı): gövde/aralık (işaretli), **aleyhte fitil/aralık** (BUY: üst fitil = yukarıda
reddedilme), **lehte fitil/aralık** (BUY: alt fitil = aşağıda savunma), kapanış konumu (0 aleyhte uç…1 lehte uç), aralık/ATR14(TF),
tik hacmi/20 bar ortalaması; son 3 barda aleyhte renk sayısı; aleyhte yutan (son bar gövdesi öncekini aleyhte yutar).

**Ön kayıtlı tekil işaretler (TF başına):**
W1 lehte fitil ≥ %50 aralık (savunma) → daha az SL · W2 kapanış konumu ≤ 0,15 (aleyhte uçta kapanış, fitilsiz) → daha çok SL ·
W3 aleyhte fitil ≥ %50 (lehte hareket reddedildi) → daha çok SL · W4 aleyhte yutan → daha çok SL · W5 son 3 barın 3'ü aleyhte
→ daha çok SL · W6 aralık ≥ 2 ATR(TF) ∧ aleyhte gövde → daha çok SL.
6 işaret × 6 TF × 5 nokta = 180 hücre.

**Ölçüm:** hücrede fazla SL = ort(SL − P0) bayraklı − bayraksız (P0 = martingal (TP_R − s)/(TP_R + 1); C0'da s = 0), ve
"bayrakta kes" ΔR (sonraki M1 açılışında çık; C0'da = girişi engelle, ΔR = −R). Dönemler TRAIN ≤2022 / VAL 2023–24 / OOS 2025–26.
**Geçme:** fazla SL aynı işaretle ve |·| ≥ 3 puan TRAIN, VAL, OOS'ta; "kes" ΔR > 0 üç dönemde; TRAIN'de seçim yok (tüm 180 hücre
raporlanır), kör dönemde Holm (180). Ayrıca **model:** her kontrol noktasında tüm TF özellikleri + s ile lojistik (standardize,
L2) ve LightGBM, TRAIN'de eğitilir; VAL/OOS'ta AUC(model) − AUC(yalnız s) farkı; politika "P̂(SL) − P0 > e kes" eşiği TRAIN'de
seçilir, VAL/OOS ΔR ölçülür. Geçme: AUC farkı ≥ 0,02 ve politika ΔR > 0 VAL ve OOS'ta.
**Canlı:** aynı 180 hücre canlı havuzda ve SL zararı sırasıyla ilk 4 stratejide (VIXREG SELL, DAYCOMBO BUY, USOIL MOMSR BUY,
REENTRY BUY) + XAU DECIDER BUY; TRAIN modelinin canlıya taşınması (yalnız NDX BUY'da anlamlı) betimleyici.

### EK-2b (s04'ü gördükten SONRA — sonradan): (1) şans kontrolü: 180 hücrenin her birinde aynı sayıda RASTGELE bayrak, 200 tekrar →
"geçen hücre sayısı"nın şans dağılımı; (2) öne çıkan iki aile için plato: D3 ret fitili (TF 1/3/5/15 × eşik 0,4/0,5/0,6) ve
giriş öncesi aleyhte 1m mum(lar) (C0 W2_1 / W5_1) replay DC, RE, canlı strateji strateji.

## EK-3 — Klasik mum formasyonları SL habercisi mi? (2026-12-01, kullanıcı: "çekiç vb. 100–200 formasyon, oluşumuyla SL gelir mi")
Sonuçlara bakılmadan yazıldı. Önceki kanıt: MK-01/MK-05 (20 formasyon yön sinyali olarak X), AN-14 (1m şekil sınıfı X), SH-05.
Yeni olan: formasyonun **açık bir işlemin** SL'sini haber verip vermediği.
- Formasyonlar: TA-Lib 0.6.4'ün 61 CDL fonksiyonunun hepsi (çekiç, ters çekiç, asılı adam, kayan yıldız, yutan, harami, doji
  türleri, sabah/akşam yıldızı, üç beyaz asker / üç kara karga, delen, kara bulut, marubozu, kicking, tasuki, …), varsayılan ayarlar.
- TF: 1m, 5m, 15m, 30m, 60m (saate hizalı, yalnız tamamlanmış bar). Bayrak = son tamamlanmış barda formasyon ≠ 0; işlem yönüne göre
  **aleyhte** (BUY'da ayı formasyonu) / **lehte**. 61 × 5 × 2 = 610 bayrak × 5 karar anı (C0 giriş, C5, C15, D3 −0,3R, D5 −0,5R).
- Ana veri: NDX DAYCOMBO+REENTRY 9,5 yıl replay. İkinci: canlı tüm işlemler (4 sembol, iki yarı). Üçüncü (yalnız ana veride
  geçen olursa): Dukascopy DAX sentetik braket (HV-02 kurgusu).
- Ölçü: bayraklı − bayraksız fazla SL (gözlenen − martingal P0), "kes" ΔR (C0'da girmemek = −R).
- Geçme: n_bayrak ≥ 10 her dönemde; fazla SL aynı işaret ve ≥ 3 puan TRAIN/VAL/OOS; SL artıran işaret için kes ΔR > 0 üç
  dönemde; canlıda iki yarı aynı işaret; kör dönem bootstrap p Holm (test edilebilir hücre sayısı) < 0,05.
- Şans kontrolü: her hücrede aynı sayıda rastgele bayrak, 200 tekrar → geçen hücre sayısının dağılımı.

### EK-3b (s06'yı gördükten SONRA): 900 hücrede üç dönem tutarlı 36 vs şans 32 (%95 41) → şans düzeyi; Holm 0. Tek çapraz tutarlı
iz BELTHOLD|30 aleyhte (C0/C5 replay üç dönem + canlı 5 noktanın 5'i iki yarı). Bağımsız sınama (sonradan, tek hipotez, eşik yok):
uzun geçmiş sentetik braket (HV-02 kurgusu: saat başı iki yön, canlı medyan SL/ATR5 ve RR) MT5 NAS100, MT5 GER40, Duka DAX,
Duka XAU, MT5 SpotCrude; C0'da son tamamlanmış 30m bar aleyhte belt-hold → girmemek ΔR, dönemler TRAIN/VAL/OOS.
Geçme: kaynakların ≥ 4/5'inde ΔR > 0 ve havuz P ≥ 0,95.

## EK-4 — Yeşil / kırmızı 1m mum sayıları, TP vs SL, strateji bazında (2026-12-01, kullanıcı isteği). Sonuçlara bakılmadan yazıldı.
Her işlemde girişten çıkışa (çıkış barı hariç) 1m mumlar sayılır: yeşil (c > o), kırmızı (c < o), doji (c = o); yöne göre lehte /
aleyhte (BUY'da yeşil lehte). Ölçüler: lehte, aleyhte, doji sayısı; lehte payı; en uzun aleyhte seri; en uzun lehte seri;
renk değişimi / dk (testere); dk başına net hareket / ATR1.
**A — betimleme (geriye bakan):** canlı işlemler strateji strateji (SL $ sırası) + NDX replay DC/RE; TP ve SL medyanları, AUC.
⚠ Lehte payı ve seriler, fiyat yolu SL'ye/TP'ye gittiği için TANIM GEREĞİ ayırır (IO-03). Bu yüzden **mekanik taban** da hesaplanır:
aynı ölçü, aynı işlemlerin mum sırası rastgele karıştırılmış hâliyle değil, **rastgele yürüyüş eşdeğeriyle**: her işlemin gerçek
mum gövdeleri işaretleri korunarak rastgele sıraya dizilip (permütasyon, 200) aynı SL/TP braketiyle yeniden çözülür → "mum
sayıları sırasından bağımsız olarak ne kadar ayırırdı". Gerçek AUC − permütasyon AUC = **sıra bilgisi**.
**B — kullanılabilir:** ilk 3, 5, 10, 15 mumdaki lehte sayısı / en uzun aleyhte seri / renk değişimi; martingal P0(s_k) tabanına göre
fazla SL (tertil), kes ΔR; replay TRAIN/VAL/OOS + canlı iki yarı; geçme ölçütü EK-2 ile aynı (üç dönem aynı işaret ≥ 3 puan,
kes ΔR > 0, canlı iki yarı aynı işaret, Holm).
