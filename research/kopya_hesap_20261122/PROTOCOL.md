# Başkalarının bot / algoritma hesapları — ters mühendislik (KH) — ÖN KAYIT

## Kullanıcı isteği (2026-11-22)
"Diğer traderlerin kullandığı bot / algoritma / strateji hesaplarını bul, işlem verilerini indirip stratejilerini derin araştırmayla keşfet;
önce geri test edip en çok ve en iyi kazananları tespit et, sonra onlarla eş zamanlı işlem aç."

## Veri kaynağı ve hukuk
- MQL5 Signals (MT5). Şartlar §3.7 siteye otomatik erişimi, FX Blue §8.2(n) bot/script ile veri toplamayı yasaklıyor → **toplama yok**.
  İşlem geçmişlerini kullanıcı tarayıcıda, kendi hesabıyla, elle indirir. Biz yalnız indirilen dosyaları çözümleriz.
- Ham dosyalar `data/raw/` altında, **gitignore'da** (başkalarının verisi; push edilmez, paylaşılmaz).

## Defter kontrolü (3. KURAL) — tekrar edilmeyecekler / yeni olan
- §2.22 RH-01…07 (DBG 303733, tek altın ızgara botu): kural %95 birebir çözüldü, **giriş kenarı YOK** (gösterge AUC 0,495–0,506),
  kâr = ızgara + lot büyütme + dayanma sermayesi (kuyruk primi; kesicisiz klonda tek sepet −4,47M USC). Bu hesabı yeniden SINAMAYIZ.
- HM-01 (§2): repo DCA/ızgara kontrolcüleri X; BE/kilit çıkışları X (be-lock).
- **Yeni olan:** (1) tek hesap değil, ön kayıtlı seçimle **çok hesap**; (2) "liderlik tablosu üstü" ile "listenin ortası" kıyası
  (seçim kenarı var mı?); (3) önce **mekanik parmak izi** ile ızgara/martingale'i eleyip yalnız yönlü hesaplarda giriş kenarı aramak.

## Toplama (kullanıcı, sonuçlara bakmadan donduruldu)
Liste: `https://www.mql5.com/en/signals/mt5/list`, "Using robots" hazır filtresi.
- **Uygunluk:** Expert Advisors ≥ %90 · Weeks ≥ 52 · Trades ≥ 300 · enstrümanlardan en az biri XAUUSD, NAS100/USTEC/US100, GER40/DE40,
  USOIL/WTI/SpotCrude ya da majör FX (sinyal sayfasında görülür).
- **Grup T (tepe):** uygun olanlar Growth'a göre sıralı, ilk 20.
- **Grup O (orta, kontrol):** aynı sıralamada uygun olanların ortanca sırasından başlayarak ardışık 10.
- Her hesap için işlem geçmişi dosyası (CSV ya da MT5 HTML raporu) → `data/raw/<sinyal_id>_<T|O>.<csv|html>`.
- Listede o gün görülen satır değerleri (growth, drawdown, weeks, trades, EA %, leverage, subscribers) `data/raw/manifest.csv`'ye
  (kolonlar: `sinyal_id,grup,isim,growth_pct,drawdown_pct,weeks,trades,ea_pct,leverage,subscribers,indirme_tarihi`). Manifest yoksa yalnız dosyadan hesaplanan değerler kullanılır.

### Seçim uygulaması (2026-11-22, VERİ GÖRÜLMEDEN — işlem geçmişi henüz yok)
Kullanıcının isteğiyle seçimi Claude tarayıcıda yaptı (giriş yapılmadan, yalnız liste sayfaları, 10 sayfa).
- Yol: MT5 tablo görünümü → "Using robots" (preset 7) → Filtre: Trading Time in Weeks 52–200 (200 = sitenin tavanı; 287–321 haftalık
  hesaplar listede göründüğü için tavan dışlamıyor) → Growth'a göre azalan. **444 sinyal**; EA ≥ %90 ∧ Trades ≥ 300 → **330 uygun**.
- **Değişiklik (gerekçe: enstrüman yalnız sinyal sayfasında görünüyor, 330 sayfa açmak gerekirdi):** enstrüman şartı seçimden
  ÇIKARILDI; KH-01/02 enstrümandan bağımsız, KH-03 zaten yalnız bizim barlarımızın olduğu enstrümanlarda koşar.
- **T:** uygun listenin ilk 20'si. **O:** uygun listenin 165. sırasından (ortanca, 0 tabanlı) başlayan 10.
- T: 2304847, 1754340, 2242816, 2271402, 2394758, 2375343, 2360068, 2272654, 2300694, 2313754, 1521998, 2378552, 2339732, 2269966,
  2395832, 2231030, 1544821, 1059619, 2368945, 2268766
- O: 2326342, 2347514, 2280124, 2103795, 2111391, 2342700, 2361794, 2361877, 2400405, 2020754
- Liste değerleri `data/raw/manifest.csv`'de. İşlem geçmişi sekmesi **giriş yapmadan görünmüyor** ("To see trades in realtime, please log in").
- Gözlem (hüküm değil): 1. sıradaki hesabın yorumlarında "no sl, dca", kopyalayıcı kayması şikâyeti ve sitenin "A large drawdown may occur
  on the account again" uyarısı var; T'nin 20'sinden 11'inde listedeki drawdown ≥ %50.

## Saat ekseni (§1 tuzakları)
MQL5/MT5 zamanları **broker sunucu saati**dir, broker bilinmez. Her hesap için ofset, giriş fiyatlarını kendi barlarımıza (Duka/MT5 1m)
hizalayarak ölçülür (RH-01 `align.py` yöntemi: −4…+4 saat taranır, giriş fiyatının bar [low, high] içinde kalma oranı en yüksek ofset).
Hizalama oranı < %90 olan hesap KH-03'e girmez (fiyat tabanı / sembol farkı şüphesi).

## KH-01 — mekanik parmak izi (betimleyici, her hesap)
Konum = (hesap, sembol, yön). Sepet = aynı konumda zaman olarak çakışan pozisyonlar zinciri.
- `izgara_payi`: başka aynı yönlü pozisyon açıkken ve son girişten **daha kötü** fiyattan açılan pozisyonların payı.
- `lot_orani`: derinliği ≥ 3 olan sepetlerde medyan (3. pozisyon lotu / 1. pozisyon lotu).
- `maks_derinlik`, `sl_payi` (SL > 0 olan pozisyon payı; kolon yoksa NA), isabet, `odeme_orani` = ort. kazanç / |ort. kayıp|,
  `kuyruk_orani` = en kötü sepet zararı / medyan sepet kârı, tutuş süresi dağılımı, saat/gün dağılımı, sembol payları.
- **Sınıf (donduruldu):**
  - `IZGARA_MARTINGALE`: izgara_payi ≥ 0,20 ∧ (lot_orani ≥ 1,5 ∨ maks_derinlik ≥ 5)
  - `IZGARA`: izgara_payi ≥ 0,20 (yukarıdaki değilse)
  - `GIZLI_KUYRUK`: sl_payi < 0,20 ∧ isabet ≥ 0,75 ∧ odeme_orani < 0,5
  - `YONLU`: diğerleri
- Hipotez H1 (ön kayıt): Grup T'de ızgara/martingale/gizli kuyruk payı Grup O'dan yüksektir (tepe = henüz patlamamış kuyruk).
  Fisher tek yönlü p < 0,10 ise "tepe seçimi kuyruk seçimidir" B.

## KH-02 — seçim kenarı (liderlik tablosu kuralı)
Her hesap için kronolojik ilk %60 (KEŞİF) ve son %40 (İLERİ) ayrılır. KEŞİF'teki işlem başı ortalamaya göre sıralanan hesapların
üst yarısı İLERİ'de alt yarıdan iyi mi? Ölçü: işlem başı net / hesabın KEŞİF medyan |kâr| (ölçekten bağımsız). Spearman ρ(KEŞİF, İLERİ) > 0
∧ permütasyon p < 0,10 → B; aksi X ("geçmiş sıralama geleceği taşımıyor").

## KH-03 — giriş kenarı (yalnız `YONLU`, hizalanmış, ≥ 150 kapalı pozisyon, bizim enstrümanlarımızda)
Kendi barlarımızla, hesabın **kendi tutuş süresi** korunarak:
- Gerçek: giriş = hesabın giriş zamanından sonraki 1m açılışı + gerçek spread (kart ölçütü 5: kopya gecikmesi), çıkış = hesabın çıkış zamanı.
- Plasebo: aynı sembol, aynı yön, aynı tutuş, giriş zamanı aynı haftanın aynı saatinde rastgele (200 tekrar).
- Ters: aynı zamanlar, ters yön.
- Ölçü bp (ve ATR14-1m birimi). **B:** gerçek − plasebo ortalaması > 0, gün bloklu bootstrap P ≥ 1 − 0,10/N_test (Bonferroni),
  iki kronolojik yarı da > 0, spread ×1,5'te > 0. Aksi X.
- B olan hesapta kural çıkarımı: giriş anı özellikleri (saat, önceki bar yönleri, RSI, EMA uzaklığı, kırılım, ATR) ile sığ ağaç KEŞİF'te,
  İLERİ'de kesinlik; klon kural canlıya alma kartına (6 ölçüt) girer. Kart 6/6 değilse eş zamanlı kopya yok.

## Kopyalama kararı
Eş zamanlı işlem yalnız: KH-03 B + klon/kopya kartı 6/6 → önce kutuda **demo GÖLGE** (≥ 100 işlem), sonra karar kullanıcıda.
"En çok kazanan" tek başına kopyalama gerekçesi değildir (KH-02 ölçer).

## Sonuçlar
(yukarısı değiştirilmez)

### KH-01 — 2026-11-22 (RAPOR.md)
- Veri yolu: kullanıcı MQL5'e giriş yaptı. Claude, 30 hesabın `export/positions` + `export/history` CSV'lerini sayfa içinde okudu
  ve diske dosya indirmeden yalnız özet çıkardı. Ham dosyalar yerelde YOK, KH-02/03 için ayrıca indirilmeli.
- Vekil: `sl_payi` export'ta ölçülemiyor. Onun yerine zararlı pozisyonların `[sl …]` işaretiyle kapanan payı kullanıldı (veri görülmeden,
  sınıflama kodu yazılırken tanımlandı; yalnız ilk hesabın kapanış-tipi dağılımı biçim çözülürken görülmüştü).
- **H1: B** — kuyruk sınıfı T 16/20 vs O 4/10, Fisher tek yönlü p = 0,039.

### KH-02 / KH-03 — 2026-11-22 (RAPOR.md)
- KH-02 veri yolu: 30 positions export'u sayfa içinde okundu (indirme yok). KH-03 için Katman 1'in 6 hesabının positions + history
  CSV'leri kullanıcı onayıyla indirildi (`data/raw/`, gitignore).
- KH-03 uygulama ayrıntıları (veri görülmeden kodda sabitlendi):
  - Çıkış, çıkış zamanındaki ilk bar açılışı; en az 1 bar tutuş.
  - Giriş barı istenen dakikadan > 10 dk uzaksa pozisyon atıldı.
  - Fiyat tabanı farkı, hizalamada medyan fark olarak çıkarıldı.
  - "Spread ×1,5" ölçütü fark için değil kopya getirisi için uygulandı (plasebo da aynı spread'i ödediği için fark değişmezdi).
  - ATR birimi raporlanmadı.
- **KH-02: B** (ρ 0,518, p 0,0017), ama yönlü hesaplarda ρ −0,12 ve örnek hayatta kalanlardan oluşuyor.
- **KH-03: 5/5 X.**

## KH-10 — scalper'lar tick verisiyle (ÖN KAYIT, 2026-11-22, sonuçlardan ÖNCE)
Hesaplar: BreakZone Scalper (2269966, XAUUSD, saat modeli EET) ve AI Wall Street (2361794, USTEC→Dukascopy USATECHIDXUSD, ny7).
Veri: Dukascopy saatlik tick (bid+ask), yalnız işlemlerin kapsadığı saatler. Giriş-çıkış aralığı > 6 saat olan işlemler dışarıda (sayısı raporlanır).
- t0 **birebir:** giriş = sağlayıcının giriş saniyesinden sonraki ilk tick (alışta ask, satışta bid), çıkış = çıkış saniyesinden sonraki ilk tick
  (alış bid'den, satış ask'tan kapanır). Veri uyumu ölçüsü: t0 ort. ile sağlayıcının kendi bp'si (c0) arasındaki fark ve işlem bazında korelasyon.
- **Gecikme eğrisi:** giriş ve çıkış birlikte d saniye geç, d ∈ {1, 2, 5, 10, 30, 60}. Betimleyici.
- **B (kopyalanabilir, en iyi durum):** d = 1 sn'de ort. > 0 ∧ gün bloklu bootstrap P ≥ 1 − 0,05/2 = 0,975 ∧ iki kronolojik yarı > 0.
- **Gerçekçi kopya:** aynı ölçüt d = 5 sn'de (kendi köprümüzün yoklama gecikmesi). İkisi de geçerse "kopyalanabilir B", yalnız d = 1 sn geçerse "C".
- Tutarlılık kontrolü: t0, KH-09'daki 1m "aynı dakika" sonucundan (c1/c2) farklı mı; scalper'ın 1m'de ölçülemediği iddiasını doğrular ya da çürütür.

## KH-11 — 6 hesabın sistemini tersine mühendislik (ÖN KAYIT, 2026-11-22, sonuçlardan ÖNCE)
Kullanıcı: "6 hesabın tüm işlem geçmişleriyle açma mantıklarını ve sistemlerini tersine mühendislikle çöz, bunlara bakarak strateji oluştur."
Veri: Katman 1'in 6 hesabının positions + history export'ları (tam geçmiş, `data/raw/`). Bitcoin Scalp Pro: Binance 1m (betimleyici; hizalama düşükse yalnız profil).
- **Olay:** aynı dakika + aynı yönde açılan pozisyonlar tek giriş olayı. Aday: hesabın aktif dönemindeki her (dakika, yön) çifti.
- **Özellikler** (yalnız k−1 ve öncesi barlardan): kırılım N ∈ {5, 15, 30, 60, 240} (kapanış önceki N bar tepesinin üstünde / dibinin altında, yöne hizalı),
  trend (kapanış − EMA 60/240/1440 işareti, yöne hizalı), getiri 5/15/60 dk (ATR14 biriminde, yöne hizalı), ATR14 / 1 gün medyanı, 60 dk aralık konumu, UTC saati, haftanın günü.
- **Giriş kuralı:** karar ağacı (derinlik 4, yaprak ≥ 200, sınıf dengeli) KEŞİF = olayların kronolojik ilk %60'ı; TEST = son %40.
  TEST AUC ≥ 0,85 → "çözüldü", 0,70–0,85 → "kısmen", < 0,70 → "çözülemedi". Ayrıca tek-özellik kaldıraç tablosu.
- **Çıkış:** zararlı SL çıkışlarının stop mesafesi ($ ve ATR14 biriminde; hangisi daha sabitse (düşük CV) birim odur), TP mesafesi,
  kârda SL payı (iz süren stop), tutuş dağılımı, sinyal başına pozisyon ve lot yapısı.

## KH-12 — klon strateji "AKK" (altın kırılım kopyası) (ÖN KAYIT, sonuçlardan ÖNCE)
Gerekçe: 4 hesabın 3'ünün altın kârı 4 sa trend yönünde kırılımla açıklanıyor (KH-09). Defterde aynı aile MK-04 (H1 yeni tepe, SHADOW) ve
MK-07 (48 bar kırılım + D1/H4 trend, braketliler taban altı) var. **Yeni olan:** 1m kırılım + 4 sa EMA filtresi + hesaplardan TERSİNE ÇIKARILMIŞ
çıkış geometrisi + seans, 2018–2026 Dukascopy 1m.
- Sinyal (k−1 kapanışında bilinir): N = KH-11'de kaldıracı en yüksek kırılım penceresi (5/15/30/60 arasından; KH-11'in KEŞİF verisinden seçilir),
  kapanış > EMA240 → AL; ayna SAT. Giriş k barının açılışı + gerçek spread. Aynı anda tek pozisyon.
- Çıkış geometrileri (KH-11 çıktısından, Soma + CWDT XAU medyanları; strateji sonucu görülmeden sabitlenir):
  G1 SL + TP (medyan zarar-SL ve TP mesafesi, KH-11'de seçilen birimde); G2 yalnız zaman çıkışı (medyan tutuş); G3 SL + zaman çıkışı.
  Aynı barda SL ve TP → SL (kötümser).
- Dönemler: KEŞİF 2018–2021, TEST 2022–2023, KASA 2024-01 → 2026-11-13 (hesapların dönemi; seçimin olduğu dönem, bağımsız değil).
- Tabanlar: (a) trend-yalnız: aynı sayıda rastgele dakika, yön = EMA240, aynı geometri; (b) hep AL, aynı geometri.
- **B:** TEST'te ort. > 0 (spread dahil) ∧ (a)'dan büyük ∧ gün bloklu P ≥ 0,95 ∧ TEST'in iki yarısı > 0 ∧ KEŞİF ort. > 0 ∧ spread × 1,5'te TEST > 0.
  Geometri sayısı 3 → P eşiği 1 − 0,05/3 = 0,983. Geçen yoksa X. B çıkarsa kart (2. KURAL) için kutuda `go_live_gate` gerekir; canlıya alınmaz.

### KH-10 sonucu (değiştirilmez): **X / X**
BreakZone: 0 sn +2,67 bp → 1 sn −0,40 (P 0,21). AI Wall Street: 1 sn +0,77 (P 0,87), 5 sn +0,71 (P 0,85), 30 sn +0,03. Veri uyumu korelasyon 0,91 / 0,97.

### KH-11 sonucu (değiştirilmez)
Altın: 4 hesabın 4'ü "çözüldü" (TEST AUC 0,92–0,96). Kural: 60 dk aralık ucu (yöne göre) ∧ günlük trend; çıkış sabit $ (CV $ < ATR).
DAX (Soma) 0,89 çözüldü; NDX (AI Wall Street) 0,83 kısmen; CWDT FX: AUDUSD 0,92 (20–22 UTC, geri dönüş), EURUSD 0,70; BTC ölçülemedi.
KH-12 için sabitlenen: N = 60 (KEŞİF dahil tüm veride 5/15/30/60 arasında kaldıraç en yüksek: 9,9–12,4×; not: kaldıraç tüm veriden hesaplandı,
yalnız KEŞİF'ten değil — ön kayıttan küçük sapma; dört hesapta da sıralama 5<15<30<60 monoton, KEŞİF-only seçim ayrıca doğrulanmadı).
Geometri: Soma + CWDT birleşik medyanı ($), `kh12_akk.geometri()`.

### KH-12 sonucu (değiştirilmez): **X** (G1/G2/G3)
Geometri SL 11,62 $ / TP 14,82 $ / 30 dk. G1 TEST −2,71 bp (P 0,08), KEŞİF −4,35, KASA −1,41; G2/G3 her dönemde −2…−4 bp. Duyarlılıklar da eksi.

### KH-13 (betimleyici, sonuç gördükten sonra eklendi)
KASA'da AKK sinyallerinin yalnız %0,3–1,9'u hesap girişiyle (±120 sn, aynı yön) eşleşiyor; eşleşenler G1'de +4,4…+11,2 bp, eşleşmeyenler −0,7…−1,2 bp.
→ Sır seçimde (hangi kırılımın alındığı). Not: ±120 sn penceresi hesap girişinden sonraki sinyalleri de içerir; tanımlayıcıdır, strateji değildir.

## KH-14 — seçim filtresi "AKK-S" (ÖN KAYIT, sonuçlardan ÖNCE)
- Evren: AKK sinyalleri (XAU, 60 bar kırılım ∧ EMA240), her sinyal bağımsız değerlendirilir; strateji koşusunda tek pozisyon.
- Etiket: sinyal Soma VEYA CWDT girişiyle eşleşiyor (aynı yön, giriş sinyal barının açılışından −120…+60 sn).
- Özellikler (yalnız k−1 ve öncesi): KH-11 kümesi + 1440 dk aralık konumu + gün içi tepe/dibe uzaklık (ATR) + son 60 dk'daki sinyal sayısı.
- Model: HistGradientBoosting (max_depth 3, 200 iterasyon, öğrenme 0,05, sınıf ağırlığı dengeli). EĞİTİM: hesap dönemi 2024-01 → 2025-06-30.
  Eşik: eğitimde tahmin olasılığının üst %2'si (eşleşme oranı kadar).
- Sınama 1 (hesap dönemi, ileri): 2025-07 → 2026-11-13. AUC ve filtreli G1 ort.
- **Sınama 2 (BAĞIMSIZ, hükmü belirler):** 2018-01 → 2023-12 (hesaplar yok). Filtreli AKK-S, G1 geometri, tek pozisyon, spread dahil.
  **B:** ort. > 0 ∧ gün bloklu P ≥ 0,95 ∧ 2018–2020 ve 2021–2023 yarılarının ikisi > 0 ∧ spread × 1,5 > 0 ∧ filtresiz AKK'den büyük.
  Aksi X. B ise kart için kutuda `go_live_gate` gerekir; canlıya alınmaz.

### KH-14 sonucu (değiştirilmez): **X**
Eğitim 32.987 sinyal, eşleşme %0,71. İleri 2025-07→2026-11: AUC 0,885, seçili sinyallerde eşleşme %8,2 (11×), ama AKK-S G1 −0,89 bp (P 0,32),
filtresiz −1,12. Bağımsız 2018–2023: AKK-S n 510, −4,49 bp (P 0,04), 2018–20 −5,38 / 2021–23 −3,70, altı yılın altısı eksi; filtresiz −3,80.

## KH-16 — "Diğer tüm hesaplar: sisteme eklenebilir potansiyel" taraması + otomatik test hattı (ÖN KAYIT, 2026-11-25)
Kullanıcı: "diğer tüm hesapları araştır, potansiyeli olanları indirip teste başla". **Toplama kuralı değişmedi:** MQL5 §3.7 otomatik erişimi
yasaklıyor → indirmeyi kullanıcı kendi hesabıyla yapar; dosyalar `data/raw/`a düşünce test hattı (`src/kh16_otomatik.py`, izleyici
`src/kh16_izle.sh`) kendiliğinden koşar.
**Ön eleme (KH-01 özetinden, KH-15 dersleri; yeni veri görülmeden):** (E1) mekanizma yönlü: ızgara payı < 0,20 ∧ maks. derinlik ≤ 5 ∧
gizli kuyruk değil (isabet ≥ 0,75 ∧ kazanç/kayıp < 0,5 değil); (E2) bizim enstrüman/veri kapsamı; (E3) medyan tutuş ≥ 15 dk (1 dk gecikmeli
kopya mümkün); (E4) n ≥ 200. 24 test edilmemiş hesaptan geçen: **My Darwin (2400405, XAU)**, **Market Anomalies EA (2342700, USDJPY)**,
**Chiroptera Global Prime (2339732, 27 FX; zararlar stopsuz → kuyruk uyarısı)**. Diğer 21'i ızgara/martingale/gizli kuyruk, kripto veya B3.
**Hat (hesap başına, sonuç görülmeden donduruldu):** A) işlem kanıtı — eşit lot bp P(>0) ≥ 0,95 (gün bloklu), en iyi %5 işlemin net payı
< %150, ızgara/derinlik yeniden ölçümü; B) kopya — KH-09 yöntemi (saat ekseni seçimi, hizalama ≥ %90, +1 dk giriş, gerçek spread, aynı
hafta × saat × yön plasebo, Bonferroni N = test edilen hesap sayısı). Hüküm: A ∧ B → **ADAY** (C aşaması: kural çözümü + hesaptan önceki
bağımsız dönem, ayrı ön kayıtla); yalnız A → ZAYIF; A ✗ → ELENDİ.
**KH-16 düzeltme (yeni hesap verisi görülmeden, bilinen 6 hesapta kalibrasyon):** iki eleme ölçütü bilinen tek gerçek kenarı (Soma: eşit lot
P 0,9995, E2X3 canlı) da eliyordu → (1) derinlik ve ızgara payı SİNYAL düzeyinde (aynı yönde ≤ 5 dk arayla açılan bacaklar tek sinyal; KH-01 tanımı:
ızgara ⇔ ızgara payı ≥ 0,20); (2) "en iyi %5 işlem < %150" eleyici değil UYARI (trend takipçisinde kâr doğal olarak birkaç işlemde; anlamlılığı
eşit lot P ölçer). Diğer ölçütler aynı.

## KH-17 — liste değerlerinden aday ön süzgeci (2026-11-25; KANIT DEĞİL)
30 hesapta (KH-01 sınıfı bilinen) yalnız liste sayfası değerleri: **isabet ≤ %72 ∧ PF < 1,5** (+ hafta ≥ 52, işlem ≥ 300, robot ≥ %90,
düşüş ≤ %60, bizim enstrüman, ort. tutuş ≥ 15 dk) → yönlü 8/10 geçer, ızgara/gizli kuyruk 1/20 geçer (Multi EA). Izgaralar yüksek isabet
+ yüksek PF gösterip kuyruğu saklıyor; yönlü sistemlerin PF'i 1,0–1,46. Sıralama büyümeye göre değil (lotla şişer). Araç
`src/kh17_aday_puan.py`, şablon `data/raw/aday_sablon.csv`; izleyici `src/kh16_izle.sh` aday listesi ve yeni hesap dosyalarını kendiliğinden işler.

## KH-18 — Market Anomalies EA (2342700, USDJPY) — ÖN KAYIT (2026-11-25, hesabın işlem dosyası GELMEDEN)
Bilinen (KH-01 özeti): 2025-11-10 → 2026-11-20, 762 poz / 521 sepet, isabet %49,5, kazanç/kayıp 1,27, PF 1,24, tutuş medyan 316 dk, ızgara %3,
derinlik 3, TP ile kapanış 0, SL ile %13,5 (SL ≈ 23 bp), kayıpların %73'ü bot/elle kapanıyor; eşit lot. Mekanizma ("anomali") bilinmiyor.
**Veri:** Duka USDJPY bu IP'de kısıtlı → Pepperstone M5 (kutudan, 2025-07 → 2026-11, sunucu NY+7 → UTC, ham bar spread'i) — 5 dk çözünürlük,
kopyada giriş +1 M5 bar (KH-09'dan sıkı). Bağımsız dönem: Pepperstone M15 2022-11 → 2025-10 ve H1 2010-10 → 2025-10 (hesaptan önce).
**Aşamalar:** (A/B) KH-16 hattı kendiliğinden (M5 kaynağıyla). (C, A ∧ B'den bağımsız olarak koşulur — kullanıcı "dene" dedi):
giriş zamanlarından ön-kayıtlı takvim/saat özellikleri — JST saati, gotobi (5/10/15/20/25/30 ve ay sonu), Tokyo fiks penceresi (09:55 JST),
haftanın günü, ay sonu ±2 iş günü, ABD veri günü (NFP/CPI), son 1/4/24 sa getiri z, H1 EMA trendi; karar ağacı derinlik ≤ 3 (giriş vs aynı
dönemin rastgele M5 barları; yön ayrı ağaç). Çözülen kural + hesabın medyan çıkışı (SL 23 bp, 316 dk zaman) hesaptan ÖNCEKİ 2022-11 → 2025-10
M15'te tek atış; geçme DH-4/AR-1 ölçütleri + son 3 tam yıl (2023, 2024, 2025) her yıl R > 0 (hesap dönemi dahil değil).

### KH-18 sonucu (değiştirilmez) — `results/kh16_2342700.json`, `results/kh18_cozum.json`
A/B: 765 poz, ızgara %2,6, YÖNLÜ, tutuş 316 dk; eşit lot +1,83 bp P 0,949 (yarılar −0,17 / +3,82); en iyi %5 işlem net kârın %227'si.
Hizalama ny7 (IC Markets) %99,5. Kopya (+1 M5 bar, gerçek spread) +1,56 bp (sağlayıcı +1,87), aynı hafta × saat × yön rastgele +1,54 →
zamanlama +0,02 bp (P 0,51) → **ELENDİ**. Profil: %79 AL, trend uyumu %78, girişler 03 UTC (12:00 JST) ve 04–08 / 15–16 UTC; gotobi payı
%20 (rastgele ile aynı, fiks anomalisi değil); Cuma eksi.
C (kural çözümü): giriş ağacı = UTC 03–16 saat penceresi (iç AUC 0,77), yön ağacı ≈ hep AL (iç %93). **Bağımsız 2022-11 → 2025-10 (M15,
SL 23 bp, 316 dk, ham spread + 0,35 bp): n 984, −0,20 bp, P 0,41, yarılar +0,61 / −1,02, yıllar 2023 −0,24 / 2024 +1,52 / 2025 −1,60;
aynı saatlerde rastgele giriş +0,19** → X. Hesap döneminde aynı kural +1,11 bp (P 0,84): kâr, 2025–26 USDJPY yükselişinde gün içi
saatlerde uzun durmaktan geliyor; "anomali" bağımsız dönemde yok. **Hüküm: X.**
