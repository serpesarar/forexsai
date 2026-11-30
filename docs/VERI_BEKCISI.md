# Veri Bekçisi — kendi kendini onaran veri ve canlı-sistem denetimi (2026-11-30)

**Neden:** 2026-11-28/30'da üç ayrı hata günlerce sessiz kaldı (dedektif raporu `research/sistem_dedektif_20261130/RAPOR.md`):
kaydedici hafta sonu bayat tikle saat farkını yanlış ölçüp gelecek tarihli bar yazdı → backend fiyatı 7 saat dondu; ORB×VIX 6/6 emirde
geçersiz lotla reddedildi; tatil kilidi eksikti. Sağlık ekranı her şeyi "yeşil" gösterdi; mevcut `candle_integrity` penceresini
`şimdi − 10 dk`'da kestiği için gelecek barları göremedi. Bekçi bu **sınıfları** sürekli arar ve güvenli olanları kendisi onarır.

## İlke
- **Ölç → onar → doğrula → bildir.** Her onarımdan önce satırların tam yedeği alınır (Supabase Storage `research-xfer/veri_bekcisi/`).
- **Yalnız tanımı gereği yanlış olanı otomatik düzelt** (gelecekteki bar, piyasa kapalıyken bar, donmuş besleme). Belirsiz olanı
  (fiyat seri farkı, emir reddi, takvim) **bildir**, düzeltmeyi insana bırak.
- Her olay `/api/veri-bekcisi/status`'ta ve Telegram'da (aynı olay saatte en fazla bir kez).
- Fail-open: bekçinin hatası hiçbir sinyal/emir akışını durdurmaz. Kapatma: `VERI_BEKCISI_ENABLED=0`, onarım kapalı/yalnız bildirim: `VERI_BEKCISI_REPAIR=0`.

## Kurallar
| ID | Nerede | Tespit | Otomatik eylem |
|---|---|---|---|
| G1 | Railway, 5 dk | `indicator_snapshots` / `candle_cache`'te `candle_time > şimdi + 2 dk` | yedekle + sil + kaydedici yeniden başlat komutu |
| G2 | Railway, 5 dk | son 8 günde piyasa kapalı pencerede bar (Cumartesi; Pazar 21:00 UTC öncesi; NDX/XAU/USOIL Cuma 22:00 UTC sonrası) | yedekle + sil |
| G3 | Railway, 5 dk | backend beslemesinin fiyatı broker barından > 10 dk eski ya da > 30 bp farklı, broker barı taze | beslemeyi tam yeniden tohumla |
| G4 | Railway, 5 dk | son 45 dk sinyal giriş fiyatı broker kapanışından medyan > eşik bp (n ≥ 3) | sapmış sinyaller `expired + market_closed_invalid` (`factors.data_invalid`), G3 |
| G5 | Railway, günde 1 | açılış dakikası testi: NDX 09:30 New York / DAX 09:00 Berlin oynaklık (high−low) sıçraması beklenen UTC dakikasında mı, ±60 dk kaymış mı (yaz/kış saati, broker saat değişimi) | tek gün: olay kaydı; art arda 2 işlem günü: bildir + kaydedici yeniden başlat |
| G6 | Railway, 5 dk | çekirdek seansta (NDX nakit, DAX Xetra, XAU/USOIL 13:30–20:00 UTC) son 6 saatte > 5 eksik 1m bar | kaydedici yeniden başlat (2 saatte en fazla 1) + bildir; sonraki turda doğrula |
| G7 | Railway, 5 dk | kutu kalp atışı > 10 dk eski ya da yeni `health_issues` kodu | bildir |
| R1 | Kutu, kaydedici | her 30 dk son 320 barı yeniden yaz (upsert, eşgüdümlü); gösterge tavanını aşan eski barlar `indicator_snapshots`'a OHLC olarak "varsa dokunma" kipinde | — (kendi kendini onarır) |
| R2 | Kutu, kaydedici | saat farkı `broker_time` kuralından her döngü; gelecek bar yazılmaz (b9d87165, ccbe7bd7) | — |
| A1 | Kutu, ajan sağlığı | bir kural son 14 günde ≥ 2 emir reddi ve 0 başarı (ORB×VIX 10014 sınıfı) | `health_issues` → G7 bildirir |
| A2 | Kutu, ajan sağlığı | NYSE takvimi (`aysonu_live.NYSE_HOLIDAYS`) 120 günden kısa süre sonra bitiyor | `health_issues` |
| A3 | Kutu, ajan sağlığı | kaydedici logunda son 2 saatte "GELECEKTE" ya da "kuralı" ERROR satırı | `health_issues` |
| B1 | Bot, ortak emir | lot sembol adımına yuvarlanır; ABD endeksinde NYSE tatil / yarım gün (3 Temmuz dahil) girişi atlanır (19bd5e9f, ccbe7bd7) | — |

## Bilinen sınırlar
- G5 hacim yerine mum aralığı kullanır (MT5 tik hacmi NDX açılışında ≈ 300/dk tavanında düzleşiyor). −60 dk NDX için 08:30 ET veri saatidir; o yüzden eylem art arda 2 gün ister. Kararsızsa "belirsiz", eylem yok.
- G6 kaydedici yeniden başlatması ancak MT5'te bar varsa doldurur; MT5 geçmişi de boşsa bildirim kalır.
- Bot kodu değişiklikleri yalnız bot yeniden başlayınca yüklenir (açık pozisyonda borç, 72 saat).
