# İS — "NQ günlerinin %77'sinde tepe ya da dip ilk saatte" — RAPOR (2026-11-28)

Ön kayıt: `PROTOCOL.md` (sonuçlardan önce). Kod: `src/is_lab.py` (15 sn). Çıktı: `results/ozet.json`, `egri.csv`,
`saat_dagilimi.csv`, `yillik_S1.csv`, `p1_islemler_*.csv` (git dışı).

## 1. İddia doğru: %77 birebir çıkıyor
| besleme | gün | S1 (tepe ∨ dip ilk saatte) | ikisi birden | tepe ilk saatte | dip ilk saatte |
|---|---|---|---|---|---|
| MT5 NAS100 1m 2018-03 → 2026-11 | 2.156 | **%78,1** | %3,4 | %37,2 | %44,3 |
| Dukascopy 1m 2018 → 2026-11 | 2.160 | **%77,2** | %3,4 | %36,3 | %44,4 |
| CME NQ vadeli 5m 2019-12 → 2024-08 | 465 | **%77,4** | %3,9 | %36,8 | %44,5 |

1m ile 5m ve "ilk/son oluşum" tanımları aynı sonucu veriyor (fark ≤ 0,2 pp). Reel'deki %72 hiçbir tanımda çıkmadı;
yıllara bakınca %70–87 arasında oynuyor (2018 %70–73, 2020 %69–70) → %72 muhtemelen daha kısa bir dönemden.

## 2. Şanstan ayrışıyor, ama "bilgi" değil "saat yapısı"
- Rastgele yürüyüşte (390 adım) aynı oran **%51,1**. Günün kendi 5m mumları karıştırılınca **%52,2**.
- Gerçek %77–78 → +25 pp, p < 1e-27, 9/9 yılda karıştırma tabanının üstünde. Sebep açılış saatinin en oynak saat olması
  (U biçimli oynaklık). Aynı nedenle son yarım saat de tepelerin %21'ini, diplerin %14–15'ini topluyor; öğle saatleri %5–8.
- Eğri: uç ilk 15 dk'da %47, 30 dk'da %61, 60 dk'da %78, 90 dk'da %86, 120 dk'da %91.
**Hüküm: A (olgu).** Ama hangi ucun kalacağını söylemiyor: dip biraz daha sık ilk saatte (%44 vs %37), bu da NDX'in
yukarı sürüklenmesinin izi.

## 3. Yön (bias) olarak işe yarıyor mu? — P1: ilk saat kırılımı, stop karşı uç, 16:00 çıkışı
10:30–14:59 ilk 1m kapanış ilk saat aralığının dışında → o yöne gir (sonraki açılış + gerçek spread), stop karşı uç.
İşlemlerin %78–79'unda karşı uç gerçekten gün sonuna kadar kalıyor (stop oranı %21–22), yani iddia burada da doğru;
**ama fiyat girişten sonra kapanışa kadar yazı-tura:**

| | MT5 | DUKA | NQ |
|---|---|---|---|
| KEŞİF 2018–21 ort. R | +0,001 (n 873) | +0,010 (n 932) | −0,052 (n 48) |
| TEST 2022→ ort. R | +0,034 (P 0,91) | +0,029 (P 0,89) | +0,063 (P 0,92) |
| TEST plasebo (aynı gün/yön/stop, rastgele an) | +0,019 | +0,019 | +0,041 |
| TEST fark | +0,015 (P 0,84) | +0,010 (P 0,76) | +0,022 (P 0,81) |
| spread ×1,5 TEST | +0,031 | +0,026 | — |
| 2025 / 2026 | −0,002 / 0,000 | −0,028 / 0,000 | — |

Ölçütler: KEŞİF NQ'da eksi (1 ✗), plasebo farkı P < 0,90 (4 ✗). **P1 hükmü: X.** Kırılımın kendisi rastgele andan
ayırt edilemiyor; kazancın büyüğü aynı günün yön sürüklenmesi.

İkincil (seçim için değil): yalnız AL kolu plaseboyu üç beslemede de geçiyor (+0,027 / +0,027 / +0,057R, P 0,98), SAT
geçmiyor. Ama AL'ın yarısı 2023'ten geliyor (+0,20R), 2026 eksi (−0,03); ORB uzun ailesiyle (canlı ORB×VIX, OR15)
örtüşüyor. **AL kolu: C− (iz), ayrı kural olarak canlıya alınmaz.** Stop orta / 2R çıkış / VIX dilimi sonucu değiştirmiyor.

## 4. Sonuç
İstatistik gerçek ve bizim üç veride de %77–78 çıkıyor. Ama bu açılış saatinin oynaklığından geliyor; hangi ucun
kalacağını söylemiyor. Bir uç kırıldığında da kalan sürenin yönü konusunda rastgele andan fazla bilgi vermiyor.
Reel'in kendisi de "giriş vermez, yön verir" diyor; ölçüme göre yön de vermiyor. Önerdiği "DX ile konum, order flow ile
teyit" kısmı tanımsız; order flow (footprint/gerçek delta) bu veride sınanamaz (defter OR-01 ile aynı sınır).
**Kullanılabilir tek parça:** stop yerleşimi. Kırılım yönünde açık bir işlemde ilk saatin karşı ucu %78 ihtimalle gün sonuna
kadar kalıyor. Gün içi stop için yapısal bir referans olabilir, kâr kuralı değil.
