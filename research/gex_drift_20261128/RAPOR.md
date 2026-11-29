# GEX duvarı + net drift — rapor (2026-11-28)

Kaynak: bpt.nq reels "you're reading GEX with half the data". Ön kayıt: `PROTOCOL.md` (sonuçlardan önce yazıldı).

## Strateji ne diyor
- **GEX = nerede:** call wall tavan, put wall taban; gamma flip üstünde duvarlar tutar, altında kırılır.
- **Net drift = eğer:** işaretli opsiyon primi; duvardayken karşı taraf primi tırmanıyorsa AL/SAT (A), aynı taraf
  patlıyorsa kırılım (yakalama), düzse bekle.

## Veri gerçeği
Geçmiş strike-OI ve agresör işaretli opsiyon akışı ücretsiz yok → strateji tam hâliyle geçmişte sınanamaz.
Bu yüzden iki ayak: GX-01 (geçmiş, rejim × duvar vekili) ve GX-02 (canlı gölge, gerçek zincir + drift vekili).

## GX-01 — sonuç: X (vekil sürümü)
NDX Duka 1m 2018→2026-11 (2.038 gün; GEX<0 günleri 234), QQQ $10 strike = duvar vekili (2026-11-28 zincirinde
en büyük 20 OI strike'ın %100'ü $5, %65'i $10 katı), hayalet +$3/+$7, SqueezeMetrics GEX(d−1) rejimi.

| Kesim (birincil g10, m %0,25) | G+ (GEX>0) | G− (GEX<0) |
|---|---|---|
| Tutma gerçek / hayalet | %49,7 / %50,1 (n 1.687) | %49,8 / %48,8 (n 315) |
| Fark | −0,4 pp (P>0 0,31) | +1,0 pp (P<0 0,30) |
| **H3 etkileşim** | **−1,4 pp, P 0,25 → geçmedi** | |
| Duvarda işlem (destek AL + direnç SAT) | −0,019R, P(EV>0) 0,10, yarılar −/−, hayalet −0,030R | aynı kural −0,067R |

Duyarlılık (ikincil, seçim değil): m %0,15 ve $5 ızgara aynı resim (H3 negatif). Tek iz: **m %0,40, G−'de gerçek
strike hayaletten 3,9 pp daha sık kırılıyor (P 0,987, n 315)**, ama G+'da tutma yok (−1,0 pp) ve üçte bir
rejimde 1,7 pp / P 0,94; işlem tarafı eksi. "Flip altında kırılır" yarısının zayıf izi — C− değil, not.

**Neden:** yuvarlak strike'lar zaten defterde hayalet (YL-01/02, NB-04); günlük S&P GEX işareti de NDX gün-içi
seviye davranışını ayırmıyor. Vekil, gerçek duvar strike'ının kendisini değil tüm OI-yoğun strike kümesini temsil
ediyor; bu yüzden hüküm **gerçek duvar + drift sürümünü bağlamaz**.

## GX-02 — kuruldu, gölgede toplanıyor
- `backend/services/gex_drift_service.py` (5 dk, NY 09:30–16:05): Yahoo QQQ ≤35 gün zinciri → BS gamma × OI →
  call/put wall, gamma flip (±%8 ızgarada sıfır geçişi), toplam GEX; net drift vekili (Δhacim × son fiyat, kotasyon
  kuralıyla işaret) call/put çizgisi + 30 dk eğim; duvar başına `A_HOLD/BREAK/WAIT`.
- 16:20 NY sonrası çözümleyici: QQQ 1m ile dokunuş (yalnız dokunuştan ÖNCE alınmış görüntü), ±%0,25 yarışı, R.
- Tablolar `gex_drift_snapshots`, `gex_drift_events` (migration `20261128_gex_drift.sql`, Supabase'e uygulandı).
- API `/api/gex-drift/{latest,history,status,report}`, yönetici `run-once`, `resolve`. Test `backend/tests/test_gex_drift.py` (10/10).
- Cuma 2026-11-27 kapanış zinciri (ilk gerçek görüntü): spot 650,99 · call wall 680 · put wall 650 · flip ≈ 655 →
  **flip altında** (videoya göre "duvarlar kırılır" rejimi), toplam GEX −5,6e8 $/%1.

**Hüküm eşiği:** ≥150 çözülmüş olay (tahmini 2–4 ay) + 6 ölçüt; birincil `A_HOLD` tutma − `BREAK` tutma > 0, P ≥ 0,95.
O zamana kadar hiçbir kapıya/bota bağlanmaz.

**Bilinen zayıflıklar:** Yahoo ~15 dk gecikme (sızıntı değil, sinyal zayıflatır); kotasyon-kuralı işaretlemesi gerçek
agresör akışından kaba; dealer işaret varsayımı (call +, put −) standart ama tartışmalı; OI günde bir güncellenir.

## GX-03 / GX-04 — GERÇEK duvarlarla geçmiş (kullanıcının bulduğu zincir arşivi) — sonuç: X

Kaynak: QQQ gün sonu opsiyon zinciri (Dubach, MIT; ayna `anahatsingh-ui/options-dataset-hist`, SHA-1 doğrulamalı,
`research/options_market_data/download_qqq.py`). Her gün d için d−1 kapanış zincirinden, canlı servisle AYNI
`compute_profile` ile call/put wall + gamma flip; olay/yarış GX-01 ile aynı; hayalet duvar ±$3.

| Dönem | Rejim | Tutma gerçek / hayalet | Sönümleme işlemi | n |
|---|---|---|---|---|
| 2023–25 (GX-03, ön kayıt EK-1) | flip üstü | %43,9 / %45,5 | −0,144R | 171 |
| | flip altı | %52,8 / %48,1 | +0,118R (P 0,93) | 159 |
| 2018–22 (GX-04, ters hipotez ön kaydı EK-2) | flip üstü | %47,3 / %44,5 | +0,015R | 165 |
| | flip altı | %49,0 / %47,0 | **−0,048R (P 0,21)** | 304 |

- Videonun yönü (flip üstü tutar / altı kırılır) iki dönemde de yok: etkileşim −6,4 pp (P 0,16) ve +0,7 pp (P 0,53).
- GX-03'ün tersi (flip altı tutar) bağımsız dönemde tutmadı → tesadüf (E170).
- Gerçek duvar hayaletten iki dönemde de 2–5 pp daha çok tutuyor ama anlamlı değil ve işlem kazandırmıyor.
- İkincil "dünün drift" vekili (gün sonu last−mark işaretli prim) tutarsız; videodaki gün-içi drift bu arşivde yok.

**QuantConnect:** NDX/SPX/VIX endeks opsiyonları 2012→, günlük OI+greeks; yalnız QC bulutunda ücretsiz, yerel indirme
ücretli (toplu $1.200). İşaretli işlem akışı vermediği için drift sorusunu çözmez; GEX tarafı QQQ'da iki dönemde X olduğundan
şimdilik gereksiz. Açık tek parça: gün-içi net drift → GX-02 canlı gölge.
