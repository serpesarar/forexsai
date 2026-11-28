# İS — "NQ günlerinin %77'sinde tepe ya da dip ilk saatte" (Instagram reel) — ÖN KAYIT

Tarih: 2026-11-28 · Kullanıcı: "stratejiyi incele, detaylı ve hatasız backtest yap, ufak sapma payı bırak."
Bu dosya sonuçlara bakmadan yazıldı. Sonradan değişen her şey en alttaki DEĞİŞİKLİK bölümüne yazılır.

## İddia (reel metni)
1. "NQ günlerinin %77'sinde günün tepesi ya da dibi ilk saatin içinde."
2. "İlk saati işaretle: 09:30 → 10:25 mumunun kapanışı. Günlerin %72'sinde seansın tepesi ya da dibi zaten içinde."
3. "Bu istatistikler yön (bias) verir, giriş vermez; konum ve teyit için başka araç gerekir."
İki sayının hangi tanımdan geldiği belli değil → ikisi de aynı ölçümün kabul aralığıyla kıyaslanır.

## Defter kontrolü (3. KURAL)
- İstatistiğin kendisi defterde ölçülmemiş. Yakınları: FC-07 (ilk 30/60 dk aralığın kırılımı, SL orta, 2R: 2019–24 +0,07…+0,12R,
  2025–26 NDX eksi → rejime bağlı), ORB×VIX (OR15 yukarı kırılım × VIX ≥ 18,4, canlı), §2.95 yön lab'ı (gün içi yön tanınmıyor).
- Üçlü RSI (aynı hesabın diğer reel'i) bugün §2.145'te sınandı; TEKRARLANMAZ.

## Veri (üç besleme, karıştırılmaz)
- **MT5** Pepperstone NAS100 1m, UTC (`research/ndx_sl_derin_20261128/data/…parquet`), 2018-03-12 → 2026-11-18 (seg 3).
- **DUKA** Dukascopy USATECHIDXUSD BID 1m, UTC, 2018-01-02 → 2026-11-12.
- **NQ** CME NQ vadeli 5m, UTC (`ndx_tf_yapilandirma_20261117/out/ek/NQ_kalibre.parquet`), 2019-08 → 2024-08 — reel'in kendi enstrümanı.
Saat ekseni: UTC → America/New_York. 13:30 UTC hacim tepesi (EDT) ile doğrulandı.

## Tanımlar
- **Seans** = NY 09:30 ≤ bar açılışı < 16:00 (RTH). Gün geçerli: 1m'de ≥ 370/390 bar, 5m'de ≥ 74/78 bar ve 09:30 barı var
  (yarım günler kendiliğinden düşer).
- **İlk saat (IS)** = 09:30–10:29 barları (5m'de son bar 10:25 → reel'in "10:25 kapanışı").
- **Tepe IS'de** = seansın en yüksek high'ının İLK oluştuğu bar IS içinde (eşitlikte ilk oluşum). Dip için aynısı.
- **S1** = P(tepe IS'de ∨ dip IS'de). **S2** = P(ikisi de IS'de). Ayrıca IS yerine ilk 15/30/90/120 dk eğrisi ve 6,5 saat dilimi
  dağılımı (bilgi).
- Ölçüm 1m beslemelerde 1m ve 5m'e toplanmış barlarla; NQ'da 5m.

## Şans tabanı (iddia "bilgi" mi, saat matematiği mi?)
- **B-RW**: i.i.d. normal adımlı rastgele yürüyüş, 78 adım × 5m, 200.000 gün → P(uç ilk 12 adımda).
- **B-KAR**: her günün kendi 5m getirileri gün içinde 200 kez karıştırılır (günün oynaklığı korunur, zamanlaması bozulur).
  Gerçek S1 − B-KAR farkı "açılış saatinin yapısı"nın katkısıdır; B-RW'ye karşı fark bunun üst sınırı.

## Geçme ölçütleri — istatistik
- **Yeniden üretim**: S1, 72 ya da 77'nin ±5 pp içinde, üç beslemenin en az ikisinde → "iddia doğru".
- **Şanstan ayrışma**: S1 − B-KAR ≥ 10 pp ve binom p < 0,001, üç beslemede de; yılların ≥ %80'inde S1 > B-KAR.

## Yön (bias) sınaması — tek ön kayıtlı işlem kuralı (P1)
İddia "bir uç ilk saatte kalır" diyor. 10:30'dan sonra fiyat IS'nin bir ucunu kırarsa, iddiaya göre DİĞER uç günün ucu olarak kalmalı.
- **Tetik**: 10:30–14:59 arası ilk 1m kapanış IS tepesinin üstünde (AL) ya da IS dibinin altında (SAT). Gün başına tek işlem.
- **Giriş**: tetik barından sonraki 1m açılışı + yarım spread (MT5 gerçek `spr`; DUKA spread modeli/yoksa MT5 medyanı; NQ 1 tik
  = 0,25 puan kayma). NQ'da tetik ve giriş 5m (10:30–14:55).
- **Stop**: IS'nin karşı ucu (iddianın "kalacak" dediği uç). **Çıkış**: 15:59 kapanışı ya da stop (stop barın içinde dokunulursa
  stop fiyatı; açılış boşluğunda açılış). R = net / (giriş − stop).
- **Plasebo**: aynı gün, aynı yön, aynı puan stop mesafesi, giriş tetikten sonraki rastgele 1m (≤ 15:00), aynı çıkış; 50 çekim.
- İkincil (seçim için DEĞİL, bilgi): yalnız AL; stop IS ortası; çıkış 2R; VIX ≥ 18,4 dilimi.

## Geçme ölçütleri — P1
Dönemler: KEŞİF 2018–2021, TEST 2022 → son. Hepsi gerekli:
1. Ort. R > 0 KEŞİF ve TEST'te, MT5 ve DUKA'da; NQ 2019-08–2024-08'de > 0.
2. TEST'te gün-blok bootstrap P(EV > 0) ≥ 0,90 (MT5).
3. Spread ×1,5 stresinde TEST ort. R > 0.
4. Plasebo farkı (P1 − plasebo) TEST'te > 0, P ≥ 0,90.
5. n ≥ 150.
Hepsi geçerse canlıya alma kartı (2. KURAL) ayrıca çıkarılır; geçmezse kural canlıya bağlanmaz.

## Hüküm ölçeği
A kanıtlı olgu / B sağlam kenar / C iz (bir koşul eksik) / X yok. İstatistiğin kendisi A olabilir ama kenar sayılmaz.

## Yöntem tuzakları (defter §1)
- Saat ekseni (E4/E76): UTC'den NY'ye DST-doğru çeviri; 1m boşluğu olan gün atılır.
- Sızıntı: tetik yalnız kapanmış barla, giriş sonraki barın açılışı. IS uçları 10:29 barı kapanınca bilinir.
- Eşitlik: tepe birden çok barda eşitse ilk oluşum alınır (iddiayı şişirmemek için ikinci tanım "son oluşum" da raporlanır).

## DEĞİŞİKLİK
(boş)
