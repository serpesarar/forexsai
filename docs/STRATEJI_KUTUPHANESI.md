# Strateji Kütüphanesi — Çözülmüş Trader Taktikleri (bilgi notu)

> Tersine mühendislikle çözülen HER hesabın stratejisi burada kalıcı olarak tarif edilir — **sistemimize alınmasa,
> hükmü X olsa bile.** Amaç: ileride bir kapı, filtre, çıkış ya da yeni strateji ararken bu taktikleri **parça olarak**
> (saat penceresi, tetik, yönetim kuralı, davranış) yeniden kullanabilmek ve aynı tarzı ikinci kez sıfırdan çözmemek.
>
> Kanıt ve sayıların asıl yeri `docs/KAPI_KAYIT_DEFTERI.md` (§2 satırları); burası "bu adam ne yapıyordu,
> neyi bizde nasıl kullanabiliriz" notudur. Hesap listesi ve öğrenme sayaçları: `research/trader_tersine/HESAP_KUTUGU.md`.
> Yazan: `trader-tersine` skill'i AŞAMA 10 (zorunlu).

## Biçim (her hesap için)

```
### K-nn <ad> (<site> <id>) — <tek cümle tarz>     hüküm: X/C/B/LIVE · defter §2.xxx
- Kaynak / dönem / n / sembol / broker / saat ekseni
- Sınıf
- GİRİŞ — ne zaman (saat), ne olunca (tetik, sayısal), nerede (seviye/konum), teyit
- YÖNETİM — TP, SL, zarar kesme, iz/başabaş, tutuş, ekleme, lot
- DAVRANIŞ — kayıp/kazanç sonrası, sıra, yoğunlaşma
- KAZANAN ≠ KAYBEDEN — betimleyici fark (sınanmadı ise belirt)
- NE SINANDI — kopya, mekanik kural, bağımsız dönem (tek satır sonuç)
- İLERİDE KULLANIM — hangi parçası hangi araştırmada aday (kapı/filtre/çıkış/saat), neden
- YENİDEN AÇMA KOŞULU — hangi yeni veri/tanım bu hükmü değiştirir
```

---

## K-01 rafapace "NASDAQ intraday" (Myfxbook 11606415) — açılış sonrası 15 dk momentum kovalama scalper'ı     hüküm: X · defter §2.120

- **Kaynak:** Myfxbook CSV (kullanıcı indirdi, 2026-11-26). 2025-06-16 → 07-09, 15 gün, 121 NAS100 işlemi.
  Pepperstone, manuel, MT5, 1:200. Saat ekseni UTC+3 (sunucu = NY+7). Duka ile gün bazlı taban farkı 10–15 puan.
- **Sınıf:** manuel dakika scalper'ı, SL'siz (zarar elle kesilir). Izgara/martingale yok.
- **GİRİŞ**
  - Saat: NY 09:30 sonrası ilk 2–4 saat (medyan açılıştan 161 dk sonra); az sayıda akşam (NY 16 sonrası) işlemi.
  - Ne olunca: son 15 dk'da yönde güçlü itki — r15 medyan +1,36 × ATR14(1m) (rastgele an −0,12; AUC 0,65); r5 +0,73 ATR.
  - Nerede: 15 dk aralığın yön ucunda (konum15 0,71; rastgele 0,48) — geri çekilme beklemez, itkinin ucundan biner.
  - Teyit: fiyat EMA20'nin yön tarafında (+0,65 ATR), EMA20 eğimi yönde, RSI14 yönde ~56.
  - Ortam: oynak anlar — ATR14(1m) 10,2 vs rastgele 7,1 puan.
  - Seviyeler (dün H/L, gün H/L, 50'lik yuvarlak sayı) belirleyici DEĞİL — seviye değil momentum oyuncusu.
- **YÖNETİM**
  - TP ~15 puan (medyan 15, CV 0,51 — sabit değil; %34 işlemde TP emri), kazananda MFE'nin %76'sını alır.
  - SL emri %3; zarar elle ~15 puanda kesilir → kayıp/kazanç 1,00, başabaş isabet %50, gerçekleşen %61,5.
  - Tutuş medyanı 6 dk (p10 1 dk, p90 28 dk). Lot 0,4–2,0, sonuçla zayıf ilişkili (0,26).
- **DAVRANIŞ**
  - Kayıptan sonra 15 dk içinde %58 yön çevirir (kazançtan sonra %32); çevirmenin isabeti %50.
  - Kaybedenlerin %74'ü önce ≥3 puan kâra geçip sonra zararla kapanmış (başabaş taşıma yok).
  - Aynı günde kümelenir; 15 günün 13'ü artı; en iyi %5 işlem (6) kârın %62'si.
- **KAZANAN ≠ KAYBEDEN (betimleyici, sınanmadı):** kazananlarda 15 dk itki 60 dk trendle aynı yönde
  (r60 +1,5 ATR vs kaybeden −0,1; EMA50 5m'nin yön tarafı vs karşı tarafı; açılış fiyatının yön tarafı +11 vs −15 puan).
- **NE SINANDI:** kopya +1 dk +1,30 p / +5 dk +0,90 p (hesap +1,84); mekanik kural RP1 (NY 09:30–14:30, r15 ≥ 1 ATR,
  konum15 ≥ 0,7, EMA20/EMA50 yönde, TP/SL 1,5 ATR, 30 dk) bağımsız 2018–24 n 38.375 **−0,070R, 7/7 yıl eksi**;
  rastgeleden +0,02R iyi (P 0,999) → momentum bilgisi gerçek, spread'in altında.
- **İLERİDE KULLANIM**
  - *Çok-ölçek hiza filtresi* adayı: "15 dk itki ∧ 60 dk trend aynı yön" ayrımı kazanan/kaybedeni ayırıyordu —
    mevcut kısa vadeli girişlerimizde (ORB×VIX, ÇEKİÇ, C3b giriş anı) GÖLGE filtre olarak denenebilir; tek başına giriş değil.
  - *Kayıptan sonra yön çevirme* = yazı-tura (%50) → bizim botlarda "flip" mantığına kanıt DEĞİL; karşı kanıt.
  - *Başabaşa taşıma* sorusu: kaybedenlerin %74'ü önce kârdaydı, ama defterde BE/kilit kuralları reddedildi
    (be-lock-exit-rules-rejected) — bu hesap o hükmü değiştirmez, dakika ölçeğinde ayrıca ölçülmedi.
  - Saat penceresi (açılış +0,5…+4 sa, yüksek ATR) mevcut NDX saat bulgularıyla tutarlı; yeni bilgi değil.
- **YENİDEN AÇMA KOŞULU:** hesabın ≥ 6 aylık yeni geçmişi (seçim kuralının kalıcı olup olmadığı) ya da tick verisiyle
  saniye ölçeğinde giriş anı; mekanik RP1'in kendisi yeniden denenmez.

## K-11 EnomisTrading "Enomis Nasdaq" (Myfxbook 12000460) — 60 dk tepesine kovalama; V1 saniye scalp, V2 stopsuz başabaş bekleme     hüküm: X · defter §2.121

- **Kaynak:** Myfxbook CSV (kullanıcı indirdi, 2026-11-26; bu dışa aktarımda SL/TP/Comment sütunu yok). 2025-10-30 → 2026-04-13,
  941 NAS100 (0,1 lot) + 48 EURUSD (0,01 lot). JM Financial, bot, MT5, 1:500. 10.000 € hesapta +118 € (+%1,2). Saat ekseni UTC+0.
- **Sınıf:** iki sürüm — V1 saniye scalper'ı (+ eşzamanlı aynı yön yığılma), V2 gizli kuyruk (yüksek isabet, stopsuz).
- **GİRİŞ (iki sürümde aynı çekirdek)**
  - Ne olunca: fiyat son 60 dk aralığının yön ucunda — konum60 medyan 0,95 (rastgele 0,49; AUC 0,89), son 60 dk +4,2…4,7 × ATR14(1m),
    son 15 dk +2,5…2,9 ATR; RSI14 64–67; EMA20'den +1,6…2,1 ATR, EMA50'den +2,5…3,2 ATR; son mum yönde, gövde ~%50–60.
  - Saat: 24 saat (Asya, Avrupa, NY, akşam); saat başı (:00, :30) hafif yığılma.
  - V2 ayrıca: yalnız AL, gün içi düşen günlerde (gün kapanış−açılış medyan −70 p; giriş NY açılışının ~195 p altında, dünkü dibin altında)
    → "düşen günde 60 dk'lık toparlanmanın tepesine al".
- **YÖNETİM**
  - V1: tutuş medyanı 11 sn (p90 15 dk), kazanç/kayıp ~±3,7 p, SL yok; nadiren pozisyon günlerce taşınır (en kötü −431 p, 13 gün).
    Aynı yönde eşzamanlı açık %51; kaybedenlerin %52'si kârlı eşle aynı dakika kapanır (sepet kapanışı).
  - V2: TP ~10 p (kazananların medyanı 9,7 p), **stop yok**; ters giden işlem başabaşa dönene kadar tutulur ve −0,1…−2 p'de kapatılır
    (bu işlemlerde MAE 9–39 p); dönmeyen bir işlem −58,7 p (MAE 300 p). Kazananlarda bile MAE medyanı 14,6 p > alınan kâr.
- **DAVRANIŞ:** ay ay sürüm değişimi — 11/2025'te 535 işlem/18 gün (saniye), 03/2026'da 38 işlem/19 gün (dakika–saat, yalnız AL).
- **KAZANAN ≠ KAYBEDEN (betimleyici):** fark küçük; V2 kaybedenleri son 1 dk'da daha sert (r1 +0,68 vs +0,44 ATR) — tepeye son anda atlama.
- **NE SINANDI:** EN1 (konum60 ≥ 0,9 ∧ r60 ≥ 2 ATR ∧ RSI ≥ 60 → AL, TP 4 bp, stopsuz başabaş, 5 gün emniyet) bağımsız 2018–24
  n 17.642 **−0,61 bp**, isabet %72,6, en kötü 10 işlem −9.500 bp; rastgele dakika AL aynı çıkışla −0,67 bp → girişin katkısı yok.
  Stoplu hâli (SL 6 bp) −1,38 bp. Hesabın kendi V2 döneminde bile EN1 −1,37 bp.
- **İLERİDE KULLANIM**
  - *Gizli kuyruk dedektörü* örneği: sayfada "ort kazanç ≈ ort kayıp ∧ isabet > %60 ∧ en kötü işlem ≫ ort kazanç" → hesabı ilk turda
    kuyruk sınıfına al, MAE'ye bak (kütük ders satırı). Bizim botlarda "zarardaysa başabaşa dönmesini bekle" türü yönetim fikirleri için
    karşı kanıt: isabeti %72'ye çıkarır, beklentiyi değiştirmez, kuyruğu büyütür.
  - *60 dk tepe kovalama* girişi rastgele AL'dan ayırt edilemedi (P 0,58) → "yeni 60 dk tepesi" tek başına giriş/kapı adayı DEĞİL.
  - "Düşen günde toparlanmanın tepesinde AL" gözlemi korku-dönüşü ailemize (C3b, KSG, korku gecesi) benziyor ama zaman ölçeği
    dakika ve çıkışı kuyruklu; gün ölçeğindeki kanıtlı kurallarımıza yeni bilgi eklemez.
- **GELİŞTİRME DENENDİ (EN-05/06, 2026-11-26):** girişi kanıtlı taşıma çıkışıyla (ertesi 16:00) birleştirmek — sert düşen günde
  60 dk toparlanma teyidini beklemek hemen almaktan 12–18 bp kötü (3/3 dönem, P ≤ 0,004); "teyit gelmezse kapanışta çık" iki bağımsız
  sette eksi (gece toparlanmasını kaçırır = K1). Ders: korku günlerinde **teyit bekleme, hemen ya da kapanışta al**.
- **YENİDEN AÇMA KOŞULU:** V2'nin ≥ 12 aylık ileri geçmişi (kuyruk geldi mi) ya da bot sürümünün açıkladığı bir giriş kuralı; EN1 yeniden denenmez.

## K-12 David1r33333 "Trader Nasdaq" (Myfxbook 11254271) — sabahları AL, zarara 1,5× ekle, sepet kârda kapat (yatırımcı havuzu)     hüküm: X · defter §2.122

- **Kaynak:** Myfxbook CSV (kullanıcı indirdi, 2026-11-26; dosyada yatırımcı kişisel verisi var, kullanılmaz). 2024-05 → 2025-06,
  142 işlem / 12 sembol; NDX (.USTEC + NAS100) 106 bacak = 57 karar. MFX broker, manuel, 1:100, MT5. Sunucu saati NY+7.
  Yatırımcı parasıyla işlem (2025-01'de ~111 bin $ giriş), aylık "kâr çekimi + komisyon".
- **Sınıf:** manuel yönlü + ortalama düşürme sepeti (ızgara ailesinin manuel hâli).
- **GİRİŞ**
  - Saat: NY ~10:30–11:00 (medyan 10:52, açılıştan ~80 dk sonra); 2024 ortasında akşam/gece işlemleri de var.
  - Ne olunca: ölçülebilir teknik tetik YOK — trend, momentum, konum, RSI, EMA, dün/gün H/L, yuvarlak sayı hepsi rastgele anla aynı (AUC 0,44–0,56).
  - Yön: %81 AL. Kazananlar hafif "EMA altında / günün açılışının altında" alımlar (betimleyici).
  - Bir kararı aynı dakikada 2–3 bacağa böler (ör. 3 × 10 lot) — tek karar, çok emir.
- **YÖNETİM**
  - SL emri nadir (%6), TP emri yok; çıkış elle, sepet toplu (aynı dakikada).
  - **Zarara ekleme:** fiyat ilk girişten ~41 puan aleyhte gidince ~1,5× lotla ekler (ör. 3 × 3 lot → −205 p'de +10 lot);
    toparlanmada hepsi birlikte kârla kapanır. Kaybedenlerde MAE medyanı 144 p, gerçekleşen kayıp −32 p.
  - Kazananlarda MFE'nin %75'i alınır; tutuş 30 dk – 3 gün (bacak medyanı 1,7 sa).
- **DAVRANIŞ:** kayıptan sonra nadiren yön çevirir (%22); kâr dönemselliği güçlü — 2024 Ç4 +3,3 bin $, 2025 Ç1 +29,5 bin $ (büyük lotlar).
- **KAZANAN ≠ KAYBEDEN (betimleyici):** kaybedenler daha geç saatte, günün açılışının üstünde ve dünkü tepenin üstünde açılmış (+34 vs −94 p).
- **NE SINANDI:** kopya +1 dk +20,5 p/karar vs aynı gün/yön/çıkış sabah rastgele dakika +26,6 → zamanlama becerisi yok.
  Yapı DV1 (her gün 10:50 AL, −%0,20'de 1,5× ekle ≤3, sepet +%0,17'de kapat, 5 gün emniyet) 2018–24: +6,9 bp/sepet, isabet %98,5,
  en kötü 5 sepet −23.855 bp > 6 yıllık toplam +9.533; 2018 ve 2022 eksi. Eklemesiz hâli +2,2 bp (NDX AL sürüklenmesi).
- **İLERİDE KULLANIM**
  - *Hesap sınıflandırma ipucu:* sayfada PF ≥ 10 ∧ kayıp/kazanç ≤ 0,2 → zarar gerçekleşmiyor; önce ekleme/sepet kontrolü (ED-2, 4. örnek).
  - *Ekleme etkisinin ölçüsü:* bu yapı NDX'te ortalamayı ~3× artırıp en kötü sepeti ~8× büyütüyor — bizim kurallara "zarardayken ekle"
    önerisi gelirse (ör. C3b kademe, KT-01 C+) referans sayı. Defterde C3b kademe ekleme C+ idi; fark: orada ekleme kanıtlı korku
    koşuluna bağlı, burada koşulsuz.
  - *Kopya-ticaret uyarısı:* yatırımcı havuzlu hesaplarda kâr bileşiklemesi + dönem rejimi sayfayı şişirir; eşit lot karar bazında ölç.
- **YENİDEN AÇMA KOŞULU:** hesabın 2025-06 sonrası geçmişi (2025 Nisan çöküşünü nasıl geçtiği — bu export'ta Nisan'da işlem yok) ya da
  ekleme kuralını açıklayan bir tanım; DV1 yeniden denenmez.

## K-13 FXF_Copytrading "FXF Nasdaq" (Myfxbook 7921453) — TREND/COUNTER geometrik ızgara EA'sı     hüküm: X · defter §2.123

- **Kaynak:** Myfxbook CSV (kullanıcı indirdi, 2026-11-26; lot sütunu yok, Profit/puan'dan türetildi). 2021-02-08 → 03-25 (7 hafta),
  1.280 $; 233 .USTEC + 73 EURUSD bacak = 209 sepet. RoboForex, EA, MT4, 1:500.
- **Sınıf:** geometrik ızgara (martingale-benzeri), stopsuz.
- **GİRİŞ:** robot her emre mod + kademe etiketi yazıyor: "BUY|SELL TREND|COUNTER-Lvl-n". COUNTER (trende karşı) baskın (.USTEC 119/145 sepet).
  Lvl-0 açılışının teknik tetiği ayrıca çözülmedi (ED-2 kısayolu: ızgarada giriş kenarı aranmaz).
- **YÖNETİM:** .USTEC'te her ~25,5 puan aleyhte yeni kademe, lot ×~1,4 (1 → 1,33 → 1,83 → 2,41 → 3,87 → 5,04 → 7,3 → 10,5), en çok Lvl-7 (182 p);
  Lvl-0 hedefi ~8 p; sepet ortalaması kâra dönünce toplu kapanış; "[sl]" kârdaki sepeti kilitlemek için (127 sepet, +138 $).
  EURUSD'de aynı yapı 25 pip aralıkla.
- **DAVRANIŞ:** Lvl-0 işlemleri tek başına eksi (.USTEC COUNTER Lvl-0 −17,7 $), kâr Lvl-3+ kurtarmalarından; sepet isabeti %96.
- **NE SINANDI:** aynı ızgara NDX 1m 2018–26 (19,6 bp aralık, 6,2 bp TP, ×1,4, ≤7 kademe, 1.280 $ / 0,07 lot): isabet %99,8 ama
  **13 sıfırlanma / 9 yıl** (COUNTER ve TREND aynı); hesabın 7 haftası sıfırlanmasız döneme denk geliyor.
- **İLERİDE KULLANIM**
  - *Hızlı tanı:* yorumda "Lvl-n", "Level", "Grid", "Step" etiketi veya lot oranı merdiveni → ızgara; tek işlem analizi yapma, doğrudan
    uzun geçmiş oynatması (sıfırlanma sayısı) — bu hesapta 20 dakikada hüküm verdirdi.
  - Izgara parametre seti (aralık 0,2 %, ×1,4, 7 kademe) referans: başka ızgara hesaplarında aynı motorla karşılaştırma için hazır
    (`research/trader_tersine/src/fxf_izgara.py`).
- **YENİDEN AÇMA KOŞULU:** yok (sınıf hükmü 5/5); yalnız kademe sonrası stop/sepet kesici kuralı açıklayan bir tanım gelirse.

## K-14 ETFTIMER "Futures NQ Trader" (Collective2 #120355485, arşiv) — açılış sonrası dip alımı, ~5 p hedef / ~20 p stop     hüküm: X · defter §2.124

- **Kaynak:** Collective2 ABD sitesi, üye girişiyle sitenin "Download CSV"si (kullanıcı indirdi, 2026-11-26). 2018-10 → 2020-06, @NQ vadeli 428 + @VX 20 işlem.
  Saatler ET; CSV her işlemin ortalama giriş/çıkışını, **işlem içi en kötü fiyatı (MAE)** ve DD $'ı verir. Kayıt "hypothetical" (C2 sinyal simülasyonu);
  sayfada ayrıca "564 işlem gerçek aracı hesaplarda" ikinci kayıt var (indirilmedi). Sayfa etiketi "Trend-following" — yanlış.
- **Sınıf:** gün içi dip alımı scalp'ı, asimetrik sabit geometri (stoplu).
- **GİRİŞ**
  - Saat: NY açılışından medyan 28 dk sonra (girişlerin %71'i 09:00–10:59 ET); az sayıda gece (18:00 ET) işlemi.
  - Ne olunca: son 60 dk'da sert düşüş (r60 −3,7 × ATR14 1m), son 15 dk −2,5 ATR; fiyat 60 dk aralığın dibinde (konum60 0,12), EMA20'nin 1,6 ATR,
    EMA50'nin 2,5 ATR altında, RSI14 36; günün açılışının ~16 p altında. Son mum kırmızı. Ayırt gücü güçlü (AUC 0,18–0,22 → tersinden ~0,8).
  - Yön %77 AL (AL +3,5 p/kontrat, SAT −0,2). SAT'lar aynı mantığın aynası (tepede sat).
- **YÖNETİM:** hedef ~5 p (kazanan medyanı 4,8 p), stop ~20 p (kaybeden medyanı 20,2 p, kapanış ≈ MAE → gerçek stop emri), başabaş isabet %80,
  gerçekleşen %84. 58 işlemde 2–4 kontrat (eklemeli ortalama). Tutuş medyanı 10 dk, p90 1,8 sa; birkaç işlem günlerce (en kötü MAE 486 p, 4 gün).
- **DAVRANIŞ:** 2019 Ç3 (ticaret savaşı düşüşü) −13,3 bin $, 2020 Ç1 (Covid oynaklığı) +17,5 bin $ — dip alımı oynaklıkta parlıyor, yavaş düşüşte kanıyor.
- **KAZANAN ≠ KAYBEDEN (betimleyici):** kaybedenlerde 60 dk düşüş daha derin (r60 −4,7 vs −3,6 ATR) ve fiyat dünkü tepeye daha yakın — "çok sert düşen dip" tutmuyor.
- **NE SINANDI:** hesabın girişleri aynı geometriyle (Duka, spread'li) −1,85 bp ≈ aynı gün×yön rastgele sabah −1,90 → zamanlama yok (C2N-02).
  Koşulsuz 09:35 AL (Y1) −1,94 / −0,90 bp. Dip kuralı M1 (konum60 ≤ 0,15 ∧ r60 ≤ −2 ATR ∧ RSI ≤ 40, 09:35–11:00) −2,85 / −1,33 bp, 7/7 yıl eksi,
  **ama rastgele sabah AL'dan +1,3…+2,6 bp iyi (P 1,00, üç dönemde)**.
- **İLERİDE KULLANIM**
  - *Açılış sonrası dip bilgisi gerçek* (C): NDX'te 09:35–11:00 arası "60 dk dibinde, RSI ≤ 40" anı, aynı günün rastgele anından ~2 bp daha iyi giriş.
    Tek başına maliyetin altında; ama zaten AL açan kanıtlı kurallarımızın (ORB×VIX, C3b'nin gün içi girişi, korku günleri) **giriş zamanlaması süzgeci**
    olarak ön kayıtla denenebilir (KT-01 türevleri özgün girişi geçemedi — o uyarıyla).
  - *Geometri dersi:* TP 6 bp / SL 26 bp gibi asimetrik küçük hedef, %80+ isabeti "beceri" gibi gösterir; ölçü her zaman beklenti R + başabaş.
  - *Collective2 kaynağı:* CSV'de MAE hazır geliyor — "stopsuz bekleme mi, sabit stop mu" ayrımı tek bakışta (kaybeden kapanışı ≈ MAE ise stop var).
- **YENİDEN AÇMA KOŞULU:** "564 işlem gerçek aracı hesaplarda" kaydı (gerçek dolum) indirilirse yalnız icra karşılaştırması; M1 yeniden denenmez,
  ama dip süzgeci başka bir kanıtlı kurala zamanlama olarak ön kayıtla eklenebilir.

## K-15 "NQ Alpha Engine" (Collective2 #154954998, MNQ) — iki yönlü gün içi momentum, değişken stop + başabaş + iz süren çıkış     hüküm: X (kural) · C (zamanlama) · defter §2.125

- **Kaynak:** Collective2 üye CSV'si (kullanıcı indirdi, 2026-11-26). 2026-03-10 → 11-25, 343 @MNQ işlem (+1 mikro ham petrol). C2 simülasyon kaydı (TT-E4).
  Grid: yıllık %187, Sharpe 2,46, maks DD %14. Saatler ET.
- **Sınıf:** yönlü gün içi momentum (trend takibi), iki yön; gizli kuyruk ya da ızgara değil.
- **GİRİŞ**
  - Saat: 24 saat; yoğunluk NY sabahı (09–11 ET), akşam 18–21 ET ikinci küme.
  - Ne olunca: son 15 dk'da yönde itki (r15 +1,3 × ATR14 1m), fiyat 15 dk aralığın yön ucunda (konum15 0,77), EMA20'nin +0,9 ATR yön tarafında,
    EMA20 eğimi yönde, RSI 58; oynaklık yüksek anlar (ATR14 1m 14,8 vs rastgele 11,6). AUC ~0,65 (rafapace ile aynı imza).
  - %42 AL / %58 SAT — 2026'nın yükselen NDX'inde bile SAT'lar artı (+12 p) → yön sürüklenmesine bağlı değil.
- **YÖNETİM**
  - Stop var (kaybedenler MAE'ye yakın kapanır) ama boyu değişken: 7–188 p (medyan 53), saatlik ATR ile zayıf ilişkili → yapısal/takdirî.
  - İşlemlerin %21'i ±10 p'de kapanır → kâra geçince stop girişe çekiliyor.
  - Kazananlar ikiye ayrılır: küçük (≤ 10 p, medyan 21 dk tutuş, 51 işlem) ve koşanlar (> 50 p, medyan 96 dk, 73 işlem; p90 kazanç 230 p).
    Kâr koşanlardan; kazananlar MFE'nin yalnız %36'sını alır (kâr bırakıyor). 2–3 kontrat nadir (17 işlem).
- **DAVRANIŞ:** günde ~2,4 işlem (en çok 12); kayıptan sonra %41 yön çevirir, çevirmenin isabeti %64 (rafapace'te %50). Aylık: Mart, Nisan, Haziran güçlü;
  Mayıs, Temmuz–Eylül yatay; Kasım eksi — oynak aylarda kazanıyor.
- **KAZANAN ≠ KAYBEDEN (betimleyici):** büyük kazananlarda 15 dk itki küçük (r15 +0,36 vs kaybeden +1,25) ama saatlik trend güçlü (r60 +1,93 vs +0,78),
  EMA200 yön tarafında, giriş günün açılışının yön tersinde (−25 vs +22 p) → "saatlik trend yönünde geri çekilmeden sonra" giren işlemler koşuyor;
  "itkinin ucundan kovalayan" işlemler kaybediyor. **Aynı ayrım rafapace'te (K-01) de var — iki bağımsız hesap.**
- **NE SINANDI:** N1 (genel giriş + hesabın çıkış ölçüleri) 2018–25 ≈ 0R. N2 (saatlik trend yönünde geri çekilme) +0,008R, rastgeleden +0,029R (P 0,982)
  ama 2022–25 ve 2026 eksi → X. Hesabın kendi zamanlaması: +1 dk kopya +12,7 p vs aynı yön/çıkış rastgele giriş +0,2 (P 0,93) → zamanlama izi.
- **İLERİDE KULLANIM**
  - *Hizalı geri çekilme* (N2) iki hesapta betimleyici olarak tekrar etti ama mekanik hâli 2022 sonrası sönük; tek başına kural değil.
    Mevcut momentum/kırılım girişlerimizde (ORB×VIX gibi) "itki ucunda değil, saatlik trend yönünde geri çekilmede gir" zamanlama süzgeci olarak
    ön kayıtla denenebilir (K-14 dip süzgeci ile birlikte, aynı backlog maddesi).
  - *İleri gölge adayı:* hesap aktif — aylık CSV ile yeni işlemler biriktirilir; n ≥ 100 yeni işlemde kopya − plasebo yeniden ölçülür
    (Soma'da bu yol E2X3'e götürdü).
  - *Kâr bırakma:* kazananlar MFE'nin %36'sını alıyor; ama defterde BE/kilit/iz çıkış iyileştirmeleri çoğunlukla X (be-lock-exit-rules-rejected) — dikkat.
- **YENİDEN AÇMA KOŞULU:** ileri dönemde ≥ 100 yeni işlem (gölge izleme); N1/N2 yeniden denenmez.

## K-16 "ES NQ Day Trades" (Collective2 #146006468, QuantifiedSolutions) — açılış mumu yönünde gir, seans kapanışında çık     hüküm: X (kural) · C+ (zamanlama, EQ-04) · defter §2.126

- **Kaynak:** Collective2 üye CSV'si (2026-11-26). 2023-10 → 2026-11, 1.273 işlem: ES 98 + NQ 129 (2023–24, tam kontrat, yalnız AL),
  MES 540 + MNQ 506 (2024–26, 8–10 mikro kontrat, iki yön). Aynı yöneticinin "NQ Positional" stratejisi de var (C2 128871252). Simülasyon kaydı.
- **Sınıf:** açılış yönü gün içi (GS-01 "T" / Zarattini–Aziz ailesi), stoplu, seans kapanışında zaman çıkışı.
- **GİRİŞ:** 09:35 ET (ilk 5 dk mumu kapanışı) en sık; sonra 09:40, 09:45 ve gün içine yayılan ikinci girişler (09–14 ET). Açılış girişlerinin %59'u
  ilk 5 dk mumunun yönünde, %75'i açılış aralığının içinden (kırılım beklemiyor).
- **YÖNETİM:** stop var (MNQ kaybedenleri MAE'ye yakın, medyan −90 p); hedef yok gibi — %55 işlem 15:50–16:00'da kapanıyor; kazanan ort 148 p.
  İsabet %44, kazanç/kayıp 1,45.
- **DAVRANIŞ:** 2024'te tam kontrattan mikroya ve tek yönden iki yöne geçiş; kâr 2026'ya yığılmış (MNQ +44,8 bin $ / 63,2).
- **KAZANAN ≠ KAYBEDEN:** mum yönündeki açılış girişleri +28,4 p, ters yöndekiler −14,5 p.
- **NE SINANDI:** +1 dk kopya, aynı gün/yön/çıkışla rastgele girişten +6,7 p iyi (P 0,974) ama yıl yıl 2023 +0,9, 2024 +3,0, 2025 −1,5, 2026 +20,4 →
  seçim değil 2026 rejimi. Mekanik hâli (açılış yönü T) defterde GS-01: NDX +0,071R, X — tekrar edilmedi.
- **İLERİDE KULLANIM:** GS-01/GS-02'nin dışarıdan bağımsız bir örneği: profesyonel görünen bir C2 stratejisi de aynı aileyi oynuyor ve kârı
  tek yıldan alıyor → "açılış yönü" fikri tekrar gelirse bu hesap + GS-01 birlikte okunur. Canlıdaki ORB×VIX'ten farkı: VIX koşulu yok, kırılım beklemiyor.
- **YENİDEN AÇMA KOŞULU:** 2027'de 2026'nın tersine bir yıl geçerse (rejim testi) ya da GS-02'nin "günü tanıma" sorusuna yeni bilgi sınıfı gelirse.

## K-17 "ares NQ" (Collective2 #150373429, ares_Systemtrading) — 5 dk açılış aralığı (OR5) kırılımı, iki yön, stop karşı uç     hüküm: X (kural) · C+ (zamanlama) · defter §2.127

- **Kaynak:** Collective2 üye CSV'si (2026-11-26). 2024-12-27 → 2026-11-18, 335 bacak / 209 karar (NQ + MNQ aynı anda). Simülasyon kaydı.
  Grid: yıllık %15, Sharpe 0,85, maks DD %10,8.
- **Sınıf:** açılış aralığı kırılımı (ORB), 5 dakikalık aralık, iki yön; gün içi, stoplu.
- **GİRİŞ**
  - Saat: 09:34–09:48 ET (açılıştan 4–18 dk sonra) yoğun; bütün girişler 09:30–12:00.
  - Ne olunca: ilk 5 dk mumunun yönünde (%78) ve o yönde OR5 kırılmışken (%73; ters kırılımda hiç giriş yok). Açılış boşluğu yönüyle %75 aynı,
    ama boşluğa KARŞI açtığı işlemler daha iyi (+65 vs +11 p).
  - Günde çoğunlukla 1 karar (160/209 gün ilk karar); ikinci kararlar daha zayıf (+17 vs +26 p).
- **YÖNETİM:** stop ≈ OR5'in karşı ucu (kayıp med 0,85 × OR5 genişliği); kazanç med 1,7 × OR5 (p90 382 p); çıkış iki kümede: ~10:00 (hızlı hedef/stop)
  ve 15:00–16:00 (gün sonu). İsabet %37, kazanç/kayıp 2,7.
- **DAVRANIŞ:** SAT tarafı taşıyor (2025 +25, 2026 +62 p/karar; AL ≈ 0 ve +9). 2025 Ç1–Ç2 eksi, sonrası artı.
- **KAZANAN ≠ KAYBEDEN:** mum yönüne karşı girişler −6 p; boşluğa karşı girişler daha iyi.
- **NE SINANDI:** hesabın zamanlaması: kopya +24 p vs aynı gün/yön/çıkış rastgele +6 p (P 0,999), **2025 ve 2026'da ayrı ayrı +16/+19 p**.
  Mekanik A1 (OR5 mum yönü kırılımı, karşı uç stop, gün sonu) 2016–24 +0,072R, iki yarı ve 7/9 yıl artı, kısa taraf da artı — ama rastgele yön
  aynı yapıyla +0,043R → yön payı +0,029R (P 0,70). 2 × OR5 hedefi kötü.
- **İLERİDE KULLANIM**
  - *Yapı bulgusu (C):* "OR5 karşı ucunda stop + gün sonuna kadar tut" iki yönde de artı (trend günü asimetrisi) — GS-01 T ile aynı aile; kısa ORB'nin
    DTS-02'deki eksiliği tanıma (OR15/30, stop OR ortası, 1–3R hedef) bağlı. Canlı ORB×VIX'in **kısa aynası** sorusu yeniden açılırsa bu tanım
    (OR5, karşı uç stop, hedefsiz) aday; ön kayıt + plasebo (rastgele yön) şart.
  - *İleri gölge (en güçlü aday):* hesap aktif; aylık CSV ile yeni kararlar biriktirilip kopya − plasebo ölçülür; n ≥ 100 yeni kararda kart.
    Seçim kuralı göstergelerle yakalanmıyor → kopya izleme tek yol.
  - Hedef koymak (2 × OR5) bu yapıda kötü — trend gününün kuyruğunu kesiyor.
- **GELİŞTİRME SONUCU (2026-11-26, §2.128):** A1X1 kendi başına kart 6/6 (2016–26 +0,094R), MT5 NAS100 bağımsız +0,080R, plato 18/18 → **LIVE adayı (B)**, kart `ndx_or5_iki_yon.json`. Bu kütüphanenin ilk sisteme aday çıkardığı tersine mühendislik türevi.
- **YENİDEN AÇMA KOŞULU:** ileri dönemde ≥ 100 yeni karar; A1/A2 aynı veriyle yeniden denenmez.

- **EK (2026-11-26, EQ-04):** düzeltilmiş plasebo + ikinci kaynak (Duka 1m / Pepperstone MT5 2m): kopya +2…+3 bp (P 0,75–0,84) ama zamanlama kaydırma **+11 bp, 2023–26 dört yılın dördü artı, iki kaynakta aynı** — hesabın giriş dakikası seçimi gerçek; mekanik kural (açılış yönü) bunu taşımıyor. İleri izleme adayı (ares gibi, aylık CSV).
---

## K-18 "ares" MNQ 6 yıl (Collective2 #131145247, ares_Systemtrading) — OR5 kırılımı, yalnız gece/boşluk hizalı günlerde     hüküm: B (Y1a dış teyidi) · C+ (zamanlama) · defter §2.131

- **Kaynak:** C2 üye CSV'si (2026-11-26), 782 işlem / 618 gün, MNQ, 2020-09 → 2026-11, simülasyon kaydı. Kayıt ↔ Duka aynı anda kor 0,985.
- **Sınıf:** açılış aralığı kırılımı (K-17'nin aynı yöneticinin uzun kaydı), gün içi, stoplu, iki yön.
- **GİRİŞ:** 09:35–10:00 ET yoğun (%55), ilk kararın %84'ü R0 (OR5 mum yönü kırılımı) tetik gününde, %69 aynı yönde, R0'dan medyan 4 dk sonra.
  Gün seçimi: gece (d−1 18:00 → 09:29) ve açılış boşluğu R0 yönüyle hizalı günler (AUC 0,63–0,67); OR5 genişliği, VIX, hafta günü seçmiyor.
- **YÖNETİM:** stop OR5 karşı ucu; çıkış ~10:00–11:00 ya da 15–16 ET; günde çoğunlukla 1 karar (481/618 gün).
- **DAVRANIŞ:** iki yön dengeli (AL 377 / SAT 405), zamanlama izi AL +17 / SAT +14 bp.
- **KAZANAN ≠ KAYBEDEN:** sınanmadı (gün seçimi düzeyinde ölçüldü).
- **NE SINANDI:** kopya +7,8 bp (P 1,0); zamanlama (girişten sonra rastgele / kaydırma) +18,0 / +15,8 bp, **7/7 yıl artı**. R0 ares günlerinde +0,259R,
  diğer günlerde +0,012R. ares öncesi 2016–20: gece hizası +0,227R, boşluk hizası +0,105R → boşluk ek bilgi katmıyor.
- **İLERİDE KULLANIM:** T-02 (Y1a) için bağımsız insan/sistem teyidi — kartın dış kanıtı. Kalan seçimi göstergeler tanımıyor (AUC ≤ 0,61):
  kopya izleme (aylık CSV) tek yol. "Aynı yöneticinin eski/uzun sistemi" aramak türetilmiş kuralı bağımsız sınamanın ucuz yolu.
- **YENİDEN AÇMA KOŞULU:** aylık CSV ile ≥ 100 yeni karar; boşluk/gece hizası aynı veriyle yeniden denenmez.

---

## K-19 "SmartFutures" (Collective2 #132148218, MES) — gün sonu dur-ve-çevir, AL ağırlıklı     hüküm: X · defter §2.132

- **Kaynak:** C2 CSV, 552 satır 2020-11 → 2026-11 (MES ağırlıklı, ara sıra hisse/FX). Kayıt ↔ veri kor 0,78 (30m) / 0,87 (M5); dolumlar ~6,6 bp iyimser.
- **Sınıf:** swing, gün sonu karar; açıklamada "oynaklık göstergeleri + takdir".
- **GİRİŞ:** 16:xx (324) ve 18:xx (149) ET, %68'i yön çevirme; girişte r5/r20/SMA yönde (hafif trend takibi, AUC 0,52–0,54); VIX farksız.
- **YÖNETİM:** stop görünmüyor; tutuş günler, > 5 gün tutulanlarda kayıt +36,6 / bizim −5,8 (kayıt güvenilmez).
- **DAVRANIŞ:** AL %56; AL +28,6 / SAT −2,0 bp; 2022 eksi.
- **NE SINANDI:** kopya +15,7 bp (P 0,994); zamanlama **−14,9 bp (P 0,004)** — rastgele sonraki giriş daha iyi.
- **İLERİDE KULLANIM:** yok; "PF yüksek endeks hesabı = AL ağırlığı + boğa" kısayolunun (ED-3) bir örneği daha.
- **YENİDEN AÇMA KOŞULU:** yok (boğa dışı uzun kayıt gelirse).

---

## K-20 "FOREX VIX-3" (Collective2 #134962085) — 60 günlük aralığın ucunda ters yöne swing, 35 çift     hüküm: X (kopya) · C (M1 türevi) · defter §2.133

- **Kaynak:** C2 CSV, 272 işlem 2021-04 → 2026-11, 35 çift. fx_secim H1 (NY+7 → UTC düzeltmeli), kor 0,82. **Kayıt dolumlarının %44'ü piyasa aralığı dışında** (medyan 82 bp lehte).
- **Sınıf:** yavaş ortalamaya dönüş swing'i (adındaki VIX'e bağ yok: VIXREG-FX uyumu 0,52).
- **GİRİŞ:** çiftin 60 günlük aralığının işlem yönündeki ucunda (konum medyan 0,02), RSI14 ~34, r20 ~−205 bp / r60 ~−331 bp yönde → düşmüş çifti AL, yükselmişi SAT.
  Trendle hizalı işlem %5 (−93 bp), karşı %95 (+72,5 bp). Saat önemsiz (tepe 08 ET).
- **YÖNETİM:** tutuş medyan 26,5 gün (p90 93), isabet %69, en kötü −911 bp (stop izi yok), risk-on/off karışık (102/155).
- **DAVRANIŞ:** erken giriyor — girişten sonraki rastgele an +88 bp, kopya +64 (zamanlama −24 bp).
- **NE SINANDI:** kopya +63,7 bp (P 1,0, 5/6 yıl). **M1** (60 g alt %5 ∧ RSI14 < 35 → AL / simetrik, 26 gün): 2015–26 +21,4 bp, ay-kümeli P 0,994;
  swap'lı net +13,6, hesap öncesi net +3,2 (P 0,62); G10 iki yönde +30…+36, EM −3,6, JPY'de taşıma izi.
- **İLERİDE KULLANIM:** FX'te ufuk farkı dersi — 10 günlük z20 dönüşü (FX-01 H5) X iken 26 günlük 60 g uç dönüşü brüt artı. G10 iki yönlü alt küme +
  tarihsel swap serisiyle ön kayıtlı yeniden sınama adayı; korku ailesiyle (endeks) değil, FX sepeti olarak düşünülmeli.
- **YENİDEN AÇMA KOŞULU:** tarihsel faiz farkı/swap serisi + ikinci FX veri kaynağı.

---

## K-21 "Galaxy Gold B" (Collective2 #153185729, QMGC) — 4 saatlik tepede momentum, ~50 bp stop, başabaşa çekme, kayıpta lot büyütme     hüküm: X (kural) · C (zamanlama) · defter §2.134

- **Kaynak:** C2 CSV, 168 satır 2025-10 → 2026-11 (QMGC 139, MNQ 19). XAU Duka 1m kor 0,944. Galaxy Gold A CSV'si yok.
- **Sınıf:** altın gün içi/kısa swing momentum, iki yön (AL 74 / SAT 64).
- **GİRİŞ:** son 15–240 dk o yönde (r60 medyan +25 bp, AUC 0,72), fiyat 4 sa aralığının yön ucunda (konum 0,91, AUC 0,75), RSI15 63; seanslar 08–11, 14–15, 18–21 ET.
- **YÖNETİM:** kayıp kümesi −20…−31 puan (~−50 bp), çok sayıda 0/±1–2 puan başabaş çıkışı; tutuş medyan 6 sa; isabet %43, kazanç/kayıp 1,6.
- **DAVRANIŞ:** lot 1,83'ün katları; ardışık 0/1/2/3 kayıptan sonra ort lot 4,98 / 5,49 / 6,18 / 6,82 (yumuşak martingal). Dolar kârı 20 bin $, eşit lot +813 bp.
- **KAZANAN ≠ KAYBEDEN:** hiçbir giriş özelliği ayırmıyor (AUC 0,44–0,53).
- **NE SINANDI:** kopya +7,3 bp (P 0,79); zamanlama +17 bp (P 0,975, 13 ay). G-M1 (konum240 ≥ 0,9 ∧ r60 ≥ 20 bp, 6 sa) 2018–26 −3,0 bp, 9/9 yıl eksi, brüt ≈ 0.
- **İLERİDE KULLANIM:** XAU gün içi "tepede momentum" girişinin maliyet altı olduğunun bir kanıtı daha; kayıp serisinde lot büyütme bayrağı (sayfa beyanına güvenme).
- **YENİDEN AÇMA KOŞULU:** ≥ 1 yıl daha kayıt + zamanlama P ≥ 0,99 sürerse kopya izleme.

---

## K-30 "EMA Pullback Fibo Pro" (cTrader bot açıklaması, kullanıcı yapıştırdı) — EMA trendinde Fib geri çekilmesine RSI-zayıflığıyla gir, ATR 1:2 braket     hüküm: X · iz C (XAU H1) · defter §2.141

- **Kaynak:** yalnız bot açıklaması (işlem geçmişi yok, parametre değeri yok) → kural varsayılanlarla Python'a döküldü ve Duka 1m 2018–26 NDX/DAX/XAU'da geçmişte yeni işlem açar gibi oynatıldı.
- **Sınıf:** trend takipli geri çekilme (pullback) botu, iki yön, M5/M15/H1.
- **GİRİŞ:** hızlı EMA > yavaş EMA (AL) / < (SAT); son swing yüksek–düşüğünden Fib 0,382–0,618 bölgesinde kapanış; RSI AL için eşik altında / SAT için üstünde; 96 dilimlik 15 dk UTC saat filtresi; "dinamik Fib" kapalıysa referans geri çekilme EMA'sı.
- **YÖNETİM:** SL = ATR × çarpan (asgari mesafeli), TP = SL × RR (1:2); azami açık pozisyon.
- **NE SINANDI:** EMA 50/200, swing 100, RSI14 40/60, 1,5 ATR, 2R, tek pozisyon; 18 birincil + 18 saat filtreli hücre (KEŞİF'te dilim seç, TEST tek atış), plasebo + trend-yalnız kontrol. 0/36 geçti; NDX/DAX 12/12 eksi; XAU H1 fib saat maskeli TEST +0,18R P 0,976 (Pepperstone H1 +0,20 P 0,988, aynı dönem), KEŞİF eksi.
- **İLERİDE KULLANIM:** "EMA trendi + Fib + RSI + ATR braketi" sınıfı cTrader/MT5 pazar botlarının hazır cevabı X — yeniden çözme. Saat filtresinin KEŞİF'te seçip TEST'te tek atış sınanması (EP-02) bu tür "96 dilim" parametreli botlar için yöntem şablonu. XAU'da trend yönlü alım + geri çekilme izi trend-yalnız alımdan çok az farklı (alt kümeyi değil altın boğasını ölçüyor).
- **YENİDEN AÇMA KOŞULU:** gerçek işlem geçmişi (bot sahibinin hesabı) ya da 2026-11-14 sonrası ≥ 150 XAU H1 sinyalinde dondurulmuş maskeyle P ≥ 0,99.

---

## K-31 srlcarlg cTrader indikatörleri (GitHub `srlcarlg/srl-ctrader-indicators`) — VWAP yüzdelik bantları, hacim profili HVN/LVN, tick-kuralı order flow, Weis/Wyckoff dalgaları, Renko     hüküm: X · iz C (NDX Renko %0,20 büyük EvsR dönüşü, CT-11) · defter §2.142

- **Kaynak:** açık kaynak C# (9 dosya, 36k satır), trader hesabı değil indikatör paketi; tarifler `research/ctrader_srl_20261127/INDIKATORLER.md`, sadık Python portu `src/srl_ind.py` (yeniden kullanılabilir: `vwap_bands`, `vol_profile_ohlc` + `gaussian_smooth` + `nodes_local_minmax`, `bar_delta` + `bubble_strength`, `zigzag_waves`, `renko_waves`).
- **Sınıf:** gösterge (yön kuralı yok; sinyali kullanıcı yorumlar). "Hacim" = CFD tick sayısı, "delta" = tick kuralı vekili.
- **GİRİŞ (sınanan yorumlar)** — VWAP %100 bandı dışında kapanış (fade/devam); önceki gün HVN'ye ilk temas + ret, LVN geçişi; |delta|/EMA20 ≥ 2,01 ultra bubble; Weis dalgası büyük EvsR (çaba ≫ sonuç) bitişi → yeni yön; Renko %0,10 kutu dönüşünde büyük EvsR.
- **YÖNETİM** — yok (indikatör); sınamada 60 dk zaman çıkışı.
- **NE SINANDI** — 42 hücre (NDX MT5 2m, DAX, XAU 1m), 0 geçti; NDX derin ayrıştırma 18 aday 0 geçti. Ayna hücreler ±aynı brüt → yön bilgisi yok, kalan maliyet. HVN/LVN hayalet profilden iyi değil.
- **İLERİDE KULLANIM** — (1) port fonksiyonları başka araştırmaların özellik üreticisi olarak (profil düğümleri, dalga EvsR, bubble gücü) — tek başına sinyal değil; (2) "büyük EvsR dalgası" oynak günlerde kümelenir → korku/oynaklık kapılarının (CAPREV, korku gecesi) içinde zamanlama aracı adayı; (3) Salı ∧ yüksek ATR ∧ Renko EvsR izi yalnız gölge (Turnaround Tuesday + korku mekanizması adayı).
- **YENİDEN AÇMA KOŞULU** — gerçek borsa vadeli tick'i (NQ/FDAX/GC, bid/ask ayrımlı, kademe hacmi) ile footprint/gerçek delta; ya da korku rejimi içinde ön kayıtlı alt sınama.
- **Mevcut kurallara ekleme (CT-13…15, §2.143)** — ORB×VIX TP3 / KSG / çekiç kapıları, VIX altı ORB ve Y1a hizasız günlerine ek giriş, indikatör çıkışları: 0/50. İndikatör çıkışları "daha az SL" verir ama kârı keser (kazananı erken kapatır). Kullanılabilir tek parça: **çekiç alımında fiyat günün VWAP'ının üstünde olsun** (C, iki kaynakta aynı yön) — çekiç kuralının gölge filtresi adayı.
- **NDX derin turlar (CT-07…12, 2026-11-28)** — 82 ek deneme (rejim, Y1a/korku gecesi içinde kapı, zaman dilimi, EMA200/boşluk/önceki gün/eğim): yalnız **Renko kutu %0,20 + büyük EvsR dönüşü → yeni yön, 60 dk** çıtayı geçti (TEST +8,0 bp n 421; kart 6/6; Duka +4,1); EvsR filtresi dönüşleri gerçekten ayırıyor ama aynı gün sonraki rastgele giriş de +4,3 bp → bilgi "günün kalanının yönü"; gün sonuna tutmak ikinci kaynakta tutmadı. Kullanım: Renko %0,20 EvsR dönüşü bir **gün yönü göstergesi** adayı — giriş tetiği değil; B kenarlarında (Y1a) yön teyidi olarak ön kayıtlı sınanabilir.

## K-33 QuantifiedStrategies "Üçlü RSI" (Instagram reel, SPY günlük) — 1990 sonrası endeks korkusunu stopsuz al, RSI5 toparlanınca sat     hüküm: B (kural) · sisteme ek X (C3b alt kümesi) · defter §2.145

- **Kaynak:** yayımlanmış kural (video slaytı), işlem geçmişi yok; iddia 1993→ 78 işlem %91 +%1,4 — birebir yeniden üretildi (77 / %92,2 / +%1,51).
- **Sınıf:** günlük kısa vadeli geri dönüş (mean reversion), yalnız uzun, trend süzgeçli.
- **GİRİŞ:** RSI5 < 30 ∧ RSI5 üç gün üst üste düştü ∧ RSI5 üç gün önce < 60 ∧ kapanış > SMA200, kapanışta.
- **YÖNETİM:** stop yok; RSI5 > 50 kapanışında çık (ort 4,7 gün); tek pozisyon.
- **NE SINANDI:** maliyet ×5, açılış icrası, plasebo, yarılar, 81 hücre plato (81/81 artı), 6 kör set; 1960–92 ^GSPC eksi, 2023→ SPY plaseboyu ayırt etmiyor; girişlerin %96'sı C3b içinde, Sharpe C3b'nin altında.
- **İLERİDE KULLANIM:** yüksek isabetli "RSI dönüş" reel/makalelerinin hazır cevabı: isabet stopsuz bekleme çıkışından gelir; bilgi C3b'de (korku döner, §3.2). Yeni bir RSI/Connors varyantı gelirse önce C3b'yle örtüşme oranına bak. Parça: RSI5>50 çıkışı NDX günlükte C3b Sharpe'ını 0,56 → 0,65 yapıyor (C−, broker M30'da sınanmadı).
- **YENİDEN AÇMA KOŞULU:** broker M30 NAS100'de C3b + RSI5>50 çıkışı ön kayıtlı sınama ya da C3b'nin ölçmediği bir piyasada (ör. tek hisse) kullanım.
- **TÜREVLER (2026-11-28, TR3-05…12):** çıkış, doz, SMA200 süzgeci, gece/gün, ABD→DAX, ayna kısa: 0/9 geçti. İzler: ayıda korku alımı (T3b, C) ve **ABD dışında Üçlü RSI biçimi** (7 görülmemiş endeks havuzu +29,5 bp P 0,944, 6/7; C+). Avrupa'da C3b'nin hızlı çıkışı yetmiyor, RSI5 toparlanmasını beklemek gerekiyor. Ancak canlı NAS100 C3b ile aynı korku günlerine bağlı (0,93); portföye eklemek Sharpe'ı düşürüyor.

---

## K-34 QuantifiedStrategies reel "NQ ilk saati" — günün tepe ya da dibi ilk saatte, "yön verir giriş vermez"     hüküm: A (istatistik) · X (yön/kural) · defter §2.147

- **Kaynak:** Instagram reel metni (Üçlü RSI K-33 ile aynı gönderi akışı), işlem geçmişi yok; iddia "NQ günlerinin %77'sinde tepe ya da dip ilk saatte", "%72 günde seansın ucu 09:30–10:25 mumlarında".
- **Sınıf:** gün içi seans yapısı istatistiği (açılış aralığı / initial balance).
- **GİRİŞ:** tanımsız (reel giriş vermediğini söylüyor; "DX ile konum, order flow ile teyit"). Ön kayıtlı vekil: ilk saat aralığının 10:30 sonrası kırılımı, stop karşı uç.
- **YÖNETİM:** vekilde 16:00 çıkışı; ikincil stop orta / 2R.
- **NE SINANDI:** 3 besleme (MT5 1m, Duka 1m, NQ 5m), rastgele yürüyüş ve mum karıştırma tabanı, KEŞİF/TEST, eşleşmiş plasebo, spread ×1,5. İstatistik %77–78 birebir (taban %51–52); kırılım kuralı plaseboyu geçmiyor, 2025–26 sıfır.
- **İLERİDE KULLANIM:** "günün ucu ilk X dakikada" türü reel istatistiklerinin hazır cevabı: doğru ama saat/oynaklık yapısı, yön değil (E169). Parça: ilk saatin karşı ucu kırılım yönündeki işlemde %78 kalan stop referansı; AL kolu ORB uzun ailesinin izi (C−).
- **YENİDEN AÇMA KOŞULU:** gerçek order flow verisiyle (footprint/delta) teyit ya da ORB×VIX'te ilk saat karşı ucu stop kıyası.

---

## K-35 bpt.nq reel "GEX'i yarım veriyle okuyorsun" — GEX duvarı + gamma flip + net drift     hüküm: X (rejim × vekil duvar) · açık (gerçek duvar + drift, canlı gölge) · defter §2.148

- **Kaynak:** Instagram reel (5 kare + seslendirme), işlem geçmişi yok.
- **Sınıf:** opsiyon konumlanması (dealer gamma) + opsiyon prim akışı teyidi, gün içi endeks (NQ/QQQ).
- **GİRİŞ:** fiyat put wall'da ∧ call drift tırmanıyor → AL ("A"); put wall'da put drift patlıyor → alma (kırılır); drift düz → bekle. Call wall'da simetrik. Gamma flip üstü "duvar tutar", altı "kırılır".
- **YÖNETİM:** tanımsız; vekilde ±%0,25 yarış / 120 dk.
- **NE SINANDI:** GX-01 geçmiş vekil (QQQ $10 strike + günlük S&P GEX rejimi, NDX 1m 2018–26): rejim tutmayı değiştirmiyor, işlem eksi. GX-02 tam sistem canlı gölgede (Yahoo zinciri, 5 dk).
- **İLERİDE KULLANIM:** `/api/gex-drift/latest` günlük call/put wall + flip'i verir (bilgi; yön değil). Flip altı günlerde geniş hedefte strike kırılımı biraz daha sık (ikincil iz). Opsiyon akışı gerektiren her reel fikri için hazır toplayıcı.
- **YENİDEN AÇMA KOŞULU:** GX-02 ≥150 olay (A_HOLD − BREAK tutma farkı, 6 ölçüt) veya ücretli strike-OI/OPRA geçmişi.

---

## Önceki hesaplar — kısa kayıt (ayrıntı defterde; zamanla K-biçimine genişletilir)

| K | hesap | tarz (giriş → yönetim) | hüküm | ileride kullanım | defter |
|---|---|---|---|---|---|
| K-02 | Soma PureGold (MQL5 2268766) | trend yönünde günün yeni ucu + H4 20 kanal sınırı + güçlü 1m mum → çıkış kanala dönüş | kopya X → **E2X3 LIVE** (NDX/XAU); **11-26 yeniden: XAU kopya kartı LIVE + zamanlama C+, NDX zamanlama C** | zaten canlı; XAU kopyası ileri gölge izleme adayı — an seçimi kopyada var, mekanik kural (SC-03) maliyet altı | §2.112, §2.119, §2.138 |
| K-03 | My AI Gold (MQL5 2389616) | H1 kapanışı, 12–24 sa trend + 4 sa duraklama; TP +25 $ / SL −40 $ / +16 $ kilit | kopya X → **MG-4 G0 LIVE** (11-26 yeniden: kopya X değişmedi, zamanlama −10 bp) | "trend + duraklama" girişi başka sembolde taşınmadı (AR-05) | AR-03…06 |
| K-04 | CWDT (MQL5 2347514) | NY 15–18 60 dk aralık ucunda son 15 dk'ya ters (FX), rollover'a yığılma; TP 4,5–6,5 / SL 80–200 pip | X · **11-26 yeniden: XAU kolu zamanlama C+** (+3,4 bp P 1,0, iki kaynak) | rollover spread'i (17:00 NY 2,5–30 pip) her FX gece fikrinde maliyet uyarısı | §2.111, §2.115 |
| K-05 | TirolRisk Der Swinger (MQL5 2111391) | konum60 > 0,87 ∧ EMA1440 üstü; kârda iz | X | kâr yönden (rastgele aynı hafta +19,8) — "sayfa başarısı ≠ kural" örneği | §2.116 |
| K-06 | BreakZone XAU / AI Wall Street (MQL5) | saniye scalper, 60 dk uç + günlük trend; sabit $ stop | X | kenar < 1 sn icrada; tick yoksa bu sınıfı açma | KH-10 |
| K-32 | Bitcoin Scalp Pro (MQL5 2103795) | BTCUSD, ~14 dk tutuş, gerçek SL (zararların %95'i SL ile), isabet %41, kazanç/kayıp 1,49, PF 1,03 | X (ölçülemedi: Binance ↔ broker hizalaması %57–69) | PF ≈ 1 → kenar yok; BTC için broker beslemesi olmadan kopya/tersine mühendislik yapılamaz | §2.111 KH-01/11 |
| K-07 | 2385027 / 2365400 (MQL5, aynı robot) | 5 sn'de +1,5 $ itki sonrası, 14 sn tutuş, −3,1 $ sabit kayıp | X | aynı robot tespiti için parmak izi kütükte | AR-07…09 |
| K-08 | Market Anomalies EA (MQL5 2342700) | 03–16 UTC ≈ hep AL USDJPY | X (kural) · **C (zamanlama, 11-26)** | "anomali" kural olarak dönem yönü; ama giriş saati kaydırmaya göre +3,45 bp (P 1,0) — saat seçimi bilgi taşıyor | AR-02, §2.138 YG-13 |
| K-09 | 2362349 gece FX carry ızgarası | swap pozitif yön, NY 16:54–17:20 giriş, dipte 1,5× ekleme, sepet başabaş | X | 15 yılın 12'sinde sıfırlanır — ızgara sınıfı uyarısı | §2.118 |
| K-10 | DBG (303733) | ızgara, düzeltme sıklığı rastgele | X (11-26: kart 6/6 LIVE ama 7. ölçüt ✗, MAE 12,8 yıllık kâr) | dayanma sermayesi = kâr; 6 ölçüt ızgarayı LIVE geçiriyor (E164) | §2.22, §2.138 |
| K-29 | MSC SuperGold Pro (MQL5 2304847) | eşit lotlu XAU DCA, M3/M15 kapanışında trend uzaması momentumu, iz süren stop | kural X · kopya C → **X (11-26)** | giriş dakikası kaydırmaya göre −3,5 bp; iz süren çıkış (MS-07) dışında bilgi yok | §2.120, §2.138 YG-18 |
| K-22 | Bfs trade robo (MQL5 1754340) | AUDCAD 4 sa düşüşünü al (r4 −12 bp, konum24 0,24), ~13 pip adım sabit lot, TP 13–17, 42 bacak | X | yeniden oynatmada en kötü sepet ilk sermayenin 65 katı — "sabit lot ızgara da patlar" | §2.135 IZ7-01 |
| K-23 | Star Ribbean (MQL5 2242816) | AUDCAD rastgele giriş, tam 20 pip adım, lot 1-2-2-2-3-4, TP 17,5 | X | giriş rastgele olsa da sayfa %99,8 kazanır → kazanma oranı ızgarada bilgi taşımaz | §2.135 IZ7-02 |
| K-24 | Deux ex machina (MQL5 2271402) | AUDCAD/AUDNZD/NZDCAD 4 sa düşüşü al, adım 21→36 pip genişleyen, TP 10 | X | aynı motorun çiftleri çok farklı kuyruk taşır (AUDCAD 1,7 / AUDNZD 143 yıllık kâr) — ızgarada çift seçimi riskin kendisi | §2.135 IZ7-03 |
| K-25 | Firefly MT5 (MQL5 2272654) | EURUSD + 3 çapraz, 4 sa düşüşü al, ~11 pip sabit lot, TP 6–10, 63 bacak | X | gerçek −4,7 bin $ sepetler oynatmanın beklediği büyüklükte; oynatma aracı doğrulandı | §2.135 IZ7-04 |
| K-26 | Harmonizer Extreme / High Risk (MQL5 2360068 / 2394758, ikiz) | AUDCAD/NZDCAD 4 sa düşüşü al, ~35 pip adım, ×2 martingal, TP 25 | X | aşımlar hesap öncesi yıllarda → genç ızgara hesabı sakin dönemin ürünü (hayatta kalma) | §2.135 IZ7-05/06 |
| K-27 | Multi EA Trading (MQL5 2375343) | XAU + 10 FX, %82 tek bacak, hafif ters dönüş, 4 sa tutuş | X | kopya +4,6 bp ama kaydırma plasebosu +7,1 → kâr yön/dönem | §2.135 IZ7-07 |
| K-28 | Galaxy Gold A (Collective2 #153432780, QMGC) | 4 sa tepesinde momentum (konum240 0,92, RSI15 67), scalp TP ~7 / kayıp ~14 puan, 30 dk, kayıpta lot büyütme; B'den ayrı motor | X (kural) · C (zamanlama, 13 ay) | yüksek isabetli altın momentum scalp'inin isabeti mekanik olarak üretilebiliyor ama beklenti spread altında — isabet ≠ kenar | §2.136 |

---

## Türetilmiş stratejiler (çözülen hesaplardan, 2026-11-26)

| T | ad | nereden türedi | kural | hüküm | kart |
|---|---|---|---|---|---|
| T-01 | OR5 iki yön | K-17 ares NQ | ilk 5 dk mum yönünde OR5 kırılımı, stop karşı uç, 15:59, iki yön | B (§2.128) | `ndx_or5_iki_yon.json` |
| T-02 | OR5 + gece hizası (Y1a) | T-01 + K-01/K-15 "kazananlar üst TF yönünde"; **dış teyit K-18** (ares 6 y aynı günleri seçiyor, §2.131) | T-01 yalnız gece (d−1 18:00 → 09:29) yönü = m iken | B (§2.129) | `ndx_or5_gece_hiza.json` |
| T-03 | ORB×VIX + gece hizası (Y5) | T-02'deki bilginin canlı kurala taşınması | canlı ORB×VIX TP3 yalnız gece yönü yukarıyken | B (§2.129) | `ndx_orb_vix_gece_hiza.json` |
| T-04 | Trend günü geri çekilmesi (Y2) | K-14 + K-15 + K-17 | OR5 kırılımı sonrası OR5 içine dönüşte gir | X | — |
| T-05 | Başarısız kırılım çıkışı (Y3) | Y2 yan bulgusu | OR5 içine kapanışta çık | X (DAX kör) | — |
| T-11 | FX 60 g uç ters dönüş (M1) | K-20 FOREX VIX-3 | 60 g aralığın alt/üst %5'i ∧ RSI14 <35 / >65 → ters yön, 26 gün | C (§2.133 FV-07/08/10; swap sonrası hesap öncesi ≈ 0; kart 5/6 SHADOW, P 0,874; kutu MT5 bağımsız teyidi aynı: +13,2 bp, P 0,875) | `fx_60g_ters_donus_m1.json` |
| T-13 | XAU 4 sa tepede momentum scalp'i (G-A1/A2) | K-28 Galaxy Gold A | konum240 ≥ 0,9 ∧ r240 ≥ 40 bp ∧ RSI15 ≥ 65, TP 15 / SL 35 bp ya da 30 dk | X (§2.136 GA-05, 9/9 yıl eksi) | — |
| T-16 | Y1a DAX uyarlaması | T-02 + K-17/K-18 | OR5 09:00–09:04 mum yönü kırılımı ∧ gece (d−1 17:35 → 08:59) hizalı, stop karşı uç, 17:29 | **B** (§2.140 AV-01, kart LIVE 6/6) | `dax_y1a.json` |
| T-14 | Altın taklit motoru (zaman modeli, Soma+CWDT+Galaxy A) | K-02, K-04, K-28 | p_kurulum × p_zaman, günde 3, T60 | C+ (§2.139 TK-01: +1,14 bp @0,5, P 0,969; doz/çıkış iyileştirmeleri X) | — |
| T-15 | NASDAQ taklit motoru + R0 kapısı | K-15, K-16, K-17, Soma NDX | aynı motor; R0'da skor üst üçte bir | C+ / kapı X (§2.139 TK-04…06) | — |
| T-12 | XAU 4 sa tepede momentum (G-M1) | K-21 Galaxy Gold B | konum240 ≥ 0,9 ∧ r60 ≥ 20 bp → o yönde, 6 sa | X (§2.134 GG-06, 9/9 yıl eksi; kart 1/6) | `xau_4sa_tepe_momentum_gm1.json` |
| T-06…10 | Y1a/Y5 iyileştirmeleri (doz, gece taşıma, VIX altı, kısa ayna, üçlü hiza) | T-02/T-03 | §2.130 | 5/5 X | — |

**Portföy notu (§2.130 IY-P):** T-03 (Y5) + 0,5 lot T-02 (Y1a) → canlı ORB×VIX'in maks. DD'sinde (−15,7R) yıllık R 14,6 → 24,3, Sharpe 0,99 → 1,48. Kâr artışı kural değil dağıtım.
