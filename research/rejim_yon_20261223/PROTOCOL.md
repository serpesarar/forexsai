# RJ-01 — Piyasa rejiminde "güçlü trend" yönü: yapı mı, +DI/−DI mı? (ön kayıt, 2026-12-23)

**Durum:** sonuçlara bakılmadan yazıldı. Canlı kod değişmez; yalnız ölçüm.
**Neden:** grafik denetiminde `market_regime_service` DAX'ı EMA20>50>200 iken STRONG_TREND_DOWN etiketledi; son ~400 saatte
etiket ile +DI/−DI çelişkisi DAX 18/33, USOIL 18/100, NDX 7/25, XAU 3/34. Etiket pulse/ML sinyallerinde karşı yönü BLOKLAR.
**Defter taraması:** bu kapının kendisi daha önce ölçülmemiş. İlgili meta-ders: trend/ADX/EMA koşulları gün içinde yön kenarı vermedi
(GC-01/04, FS-02, SC-08) → ön beklenti: iki tanımın da yön değeri ≈ 0.

## Tanımlar (1h, son 100 kapanmış mum; ADX(14) Wilder; yapı = 30 mum, 3-bar pivot — servis fonksiyonları birebir)
- **ESKİ:** ADX≥30 ∧ yapı boğa/ayı → YUKARI/AŞAĞI; + tepe istisnası (fiyat ≥ 60 gün zirvesi×0,985 ∧ yapı ayı değil ∧ ADX≥22 → YUKARI).
- **Y1 (uyum şartı):** ESKİ, ama yön +DI/−DI ile çelişiyorsa TRANSITION (iki yön serbest).
- **Y2 (DI yönü):** ADX≥30 → yön = işaret(+DI − −DI); tepe istisnası yalnız +DI>−DI iken.
- **Y0 (blok yok):** kıyas tabanı.

## Ölçü
Blok bir işlemi engeller: YUKARI → SELL, AŞAĞI → BUY. Blok ancak engellediği işlemler tabandan KÖTÜYSE değerlidir.
İşlem: 1h mum kapanışından sonraki 1m açılışında, SL=TP=1×ATR14(1h), 4 saat zaman çıkışı, aynı 1m mumda SL önce, spread düşülür.
İkinci geometri (sağlamlık): zaman çıkışı 4 s, TP/SL yok, R=getiri/ATR.
**Δ = engellenen işlemlerin ort. R'si − aynı sembol × yıl × yön × saat (UTC) tabanının ort. R'si.** Δ<0 → blok faydalı.
Kümeler: `UYUM` (ESKİ etiketli, DI aynı yönde) · `ÇELİŞKİ` (ESKİ etiketli, DI ters) · `EK` (yalnız Y2'nin yeni blokladıkları).
Plasebo: etiket dizisi sembol içinde dairesel kaydırılır (500 kez, ≥200 saat); p = P(plasebo Δ ≤ gerçek Δ). Örtüşen işlemler kaydırmada korunur.

## Veri
NDX MT5 NAS100 1m 2017-06→2026-11 · DAX MT5 GER40 2020-06→2025 · USOIL MT5 SpotCrude 2017→2025 · XAU Dukascopy 1m 2018→2026.
Hacim kullanılmaz; karne yine de `results/hacim.csv`ye yazılır. VIX/DIX/COT/FRED kullanılmadı: soru tanım tutarlılığı, yeni kural araması değil.
Yarılar: ≤2021-12-31 / ≥2022-01-01. Eşik taraması YOK.

## Hüküm (önceden)
1. **ESKİ'nin çelişkili bloğu haksız** ↔ havuz Δ(ÇELİŞKİ) ≥ 0 ya da p > 0,10 (blok değeri kanıtlanamaz) → **Y1 önerilir** (daha az müdahale).
   Δ(ÇELİŞKİ)<0, p≤0,05, iki yarıda ve ≥3/4 sembolde negatifse → ESKİ korunur.
2. **Y2 önerilir** ↔ Δ(EK)<0, p≤0,05, iki yarıda ve ≥3/4 sembolde negatif. Aksi hâlde Y2 X.
3. **Bloğun kendisi değerli** ↔ Δ(UYUM)<0, p≤0,05, iki yarı, ≥3/4 sembol. Aksi hâlde blokun kendisi kanıtsız sayılır ve kullanıcıya bildirilir.
4. Gerçek sinyaller (prediction_logs 2026-06-22→; saat başına model×yön tek kayıt; giriş = kayıttan sonraki 5m açılışı, aynı ATR geometrisi,
   E124 gereği kayıtlı giriş fiyatı kullanılmaz): aynı kümelerde ort. R. **Sınır:** pulse/ML'de ESKİ'nin engellediği sinyal kaydedilmemiştir;
   engellenen taraf yalnız filtresiz modellerde (smc, emel, meta) görülebilir. Yalnız destekleyici kanıt; hükmü tek başına değiştirmez.
Kâr artışı iddiası edilmez; yayın yine kullanıcı kararıdır.
