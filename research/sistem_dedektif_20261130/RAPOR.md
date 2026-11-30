# Sistem dedektif taraması — 2026-11-30 (03:40–04:00 UTC)

Kapsam: kutu sağlığı, botun koştuğu kod, Supabase veri akışları, backend beslemesi, canlı kural olay kaydı,
gölge karneleri, kod tutarlılığı, Supabase güvenlik uyarıları. Her bulgunun kanıtı yanında. **Hiçbir şey değiştirilmedi.**

## 🔴 KRİTİK — şu an canlıyı etkiliyor

### K1. Kaydedici saat farkı hatası → "gelecekten bar" → backend fiyatı donmuş
- **Ne:** `indicator_snapshots` ve `candle_cache`'te 11-29 23:01–23:55 UTC arası yazılan barlar **ertesi gün 10:00–10:54** diye etiketlenmiş
  (sembol başına 54 bar, 1m/5m/15m/30m). Ayrıca 11-28 Cumartesi 00:45–06:48 UTC'de piyasa kapalıyken sembol başına **480 bar** yazılmış
  (zaman damgası −2 saat kayık).
- **Neden:** `data_recorder.detect_server_offset()` saat farkını son tikten ölçüyor. Piyasa kapalıyken bütün sembollerin son tiki aynı an;
  kapanıştan tam N saat sonra yapılan ölçüm ±4 dk toleransa girip **tüm sembollerin oyuyla** kabul ediliyor
  (Cumartesi −2 s; Pazar açılışında ≈ −9 s → sunucu +2 ile birlikte **+11 saat**). Saatlik yeniden ölçüm 00:00'da düzeltmiş.
- **Etki (kanıtlı):** backend `mt5_recorder_feed` "son bar" olarak 10:54 etiketli barı alıyor ve sonraki sorgularını oradan başlatıyor →
  **backend fiyatı ve modelleri Pazar 23:55 fiyatında donmuş**. Örnek: XAUUSD sinyalleri 00:52 → 02:01 boyunca hep **3690,26** ile yazılmış
  (gerçek 3674 → 3666); USOIL 83,97 (gerçek 84,35). Bu 10:54 UTC'ye kadar sürer; bu gecenin `prediction_logs` satırları ve çözümleri bozuk.
  Sağlık izleyicisi `recorder_bar_age_s=0` diyor çünkü en taze bar "gelecekte".
- **Bot etkilenmiyor** (fiyatı doğrudan MT5'ten okuyor).
- **Çare:** (1) offset'i `broker_time.rule_offset_sec` kuralına bağla, ölçümü yalnız denetim için kullan; bayat tiki (son tik > 2 dk eski) reddet;
  (2) `candle_time > now()` satırlarını ve hafta sonu hayalet barlarını sil; (3) backend beslemesini yeniden başlat (bellekteki `last_ts`);
  (4) 11-29 23:00 → düzelme arası `prediction_logs` satırlarını geçersiz işaretle; (5) yazım tarafına "gelecek bar reddi" koy (candle_cache'te var
  sanılıyordu, `indicator_snapshots`'ta yok).

### K2. Decider 11-29 23:05 UTC'den beri ölü
- **Ne:** her çağrı `Your organization has disabled Claude subscription access for Claude Code · Use an Anthropic API key instead` (403).
  Son 25 kararın 25'i sahte WAIT. Kutudaki `remote.py ask` de aynı nedenle çalışmaz.
- **Kör nokta:** sağlık ekranı `claude_logged_in=True` gösteriyor — oturum açık ama erişim yetkisi yok.
- **Çare:** kullanıcı/yönetici işi: Claude Code abonelik erişimini aç **veya** kutuya API anahtarı tanımla. Ben düzeltemem.

### K3. ORB×VIX canlıya alındığından beri hiç işlem açamadı
- **Ne:** `kural_canli_olaylar.jsonl` — 11-10, 11-11, 11-20, 11-24, 11-25, 11-27: **6/6 emir `retcode 10014` (geçersiz lot)**.
- **Neden:** lot 0,75; NAS100'de `volume_step = 0,1`. `kural_katalogu.buy/sell` lotu sembol adımına yuvarlamıyor (AYSONU kendi
  yuvarlamasını yaptığı için 0,75 ile çalışıyor). Başka hiçbir NAS100 kuralı 0,1'in katı olmayan lot kullanmadığı için yalnız ORB×VIX düşüyor.
- **Çare:** `buy/sell` içinde `volume_step`'e aşağı yuvarla (riski aşma) + reddedilen emirde uyarı.

## 🟠 YÜKSEK

### Y1. Tatil / yarım gün takvimi canlı kuralların çoğunda yok
- KSG 11-26 (Şükran) `10018` piyasa kapalı ile reddedildi. CAPREV düzeltildi (2b817623), **KSG, ORB×VIX, ÇEKİÇ, C3b, SOMA E2/E4, XAU_TDA'da tatil kontrolü yok**.
- Yaklaşan: **24 Aralık yarım gün (NDX 18:15 UTC kapanış), 25 Aralık, 1 Ocak, 19 Ocak MLK.**

### Y2. "n = 60'ta ort R < 0 → kapat" durdurma ölçütleri yalnız metinde
- Her canlı kuralın docstring'inde yazılı, ama **hiçbir kod hesaplamıyor**; `kural_canli_olaylar.jsonl` sonuç (R) alanı taşımıyor. Kötüleşen bir kural kendiliğinden durmaz.

### Y3. Bot 11-28 05:13'ten beri eski kodla çalışıyor
- Yeniden başlatma borcu açık pozisyon yüzünden bekliyor; 72 saat kuralıyla ≈ 12-01 05:54 UTC'de zorlanacak. O zamana kadar **DC_S1 gölgesi ve SL tipi gölgesi yüklü değil**.

## 🟡 ORTA

### O1. DAYCOMBO gölge sonuçları yanlış braketle çözülüyor
- `_scope_geometry()` DAYCOMBO için sabit 80/110 döndürüyor; canlı işlem 11-23'ten beri SL-08 oynaklık braketini kullanıyor.
  SQZ∧EMA50, probasyon vb. DAYCOMBO gölgelerinin sanal TP/SL'si oynak günlerde gerçek işlemden farklı → karneler yanıltıcı.

### O2. Sağlık izleyicisinin iki kör noktası
- `recorder_stale` "gelecek bar"la kandırılıyor (K1); `claude_logged_in` 403 erişim engelini görmüyor (K2).

### O3. Supabase güvenlik uyarıları
- **ERROR:** `public.signal_veto_summary` görünümü SECURITY DEFINER (RLS'i görüntüyü yaratanın yetkisiyle atlar).
- `public.claim_mapbox_web_load(...)` SECURITY DEFINER ve **anon rolüyle çağrılabilir** — bu projeye ait görünmüyor.
- `claim_active_signals`, `fill_enriched_news_bilingual_fields` search_path ayarsız. 17 tablo RLS açık / politika yok (service-role yazar — bilinçli, bilgi düzeyi).

## ⚪ DÜŞÜK / temizlik
- `yeni deneme/test_soma_live.py::test_model_dosyasi` yerelde numpy pickle sürüm uyuşmazlığıyla kırık (kutuda değil).
- Yahoo 1m/5m gerçek borsa hacmi 7/60 gün tutuluyor; günlük toplayıcı yok (backlog'da).
- `research-xfer` deposunda ≈ 1,8 GB geçici hcc kopyası (yerelde doğrulandı).
- Bilgi: çok sembol klon gölgesi GER40 A kolu −245.476 $ (sanal ızgara, kesicisiz) — RH-07'nin beklenen sonucu, ama bu ölçekte "kesicisiz ızgara" artık reddedilmiş sayılabilir.

## Önerilen sıra
1. K1 (kaydedici + DB temizliği + backend yeniden başlatma) · 2. K3 (lot yuvarlama) · 3. Y1 (tatil takvimi ortak modül) ·
4. Y2 (otomatik durdurma karnesi) · 5. O1, O2 · 6. O3 · K2 kullanıcı/yönetici işi.

---

## ✅ Yapılanlar (2026-11-30, kullanıcı onayıyla)

| Bulgu | Yapılan | Doğrulama |
|---|---|---|
| K1 kaydedici | `data_recorder`: offset `broker_time` kuralından; ölçüm yalnız taze tikte (≤ 2 dk) denetim, kurala uymazsa damga kaydırmaz; kapanışı şimdi + 2 dk'yı aşan bar **yazılmaz** (`broker_time.rule_offset_for_utc` eklendi). Commit b9d87165, kaydedici yeniden başlatıldı | 4 test (bayat tik tam saatte reddi dahil) · kaydedici sonrası gelecek bar **0**, Pazar 23:00 gerçek barları geri doldu (58–60/sembol) |
| K1 backend | `mt5_recorder_feed.drop_future` + gelecekte kalmış `last_ts` sıfırlama | test · **06:41'den beri sinyal fiyatı = gerçek fiyat** (XAU 3654,00 / 3654,47) |
| K1 veri | `indicator_snapshots` 7.625 + `candle_cache` 8.622 hayalet/gelecek satır silindi (son 120 günün Cumartesi + Pazar 21:00 öncesi, 11-28 partisi, gelecek damgalar) — **09-26/27 ve 10-17/18 hafta sonları da etkilenmişti** | yedekler `yedek_indicator_snapshots_20261130.csv`, `yedek_candle_cache_20261130.csv` |
| K1 sinyaller | 11-29 23:00 → 11-30 06:40 arası 95 `prediction_logs` satırı `expired` + `market_closed_invalid` (eski durum `factors.data_invalid`'de), 27 `shadow_pattern_trades` → `invalid` | yedekler `yedek_prediction_logs_20261130.csv`, `yedek_shadow_pattern_trades_20261130.csv` |
| K3 lot | `kural_katalogu.buy/sell` lotu `volume_step`'e **aşağı** yuvarlar, min altını göndermez, reddi loglar → ORB×VIX artık **0,7 lot** | 3 test · commit 19bd5e9f |
| Y1 tatil | ortak gönderimde ABD endeksleri için NYSE tam tatil + yarım gün 13:00 ET sonrası giriş kilidi (`KK_US_HOLIDAY_GUARD`) | test (Şükran, 24 Ara 10:00/15:00 ET, Noel, GER40 muaf) |

**Not:** K3 ve Y1 botun kodunda; bot açık pozisyon yüzünden yeniden başlatma borcunda (≈ 12-01 05:54 UTC zorla) — o zamana kadar eski kod. Kaydedici ve backend düzeltmeleri **şu an canlı**.
**Açık kalan:** K2 (Claude erişimi — kullanıcı/yönetici), Y2 otomatik durdurma karnesi, O1 DAYCOMBO gölge geometrisi, O3 Supabase güvenlik uyarıları.

## 🔁 İkinci inceleme turu (2026-11-30) — kendi düzeltmelerimde bulunan hatalar

| # | Bulunan | Düzeltme |
|---|---|---|
| İ1 | Kaydedici offset'i yalnız saatlik ve taze tikli ölçümde güncelliyordu. DST geçişi Pazar (piyasa kapalı) olduğundan açılıştan sonraki ilk ölçüme dek barlar **1 saat geçmişe** damgalanırdı — gelecek bar reddi bunu yakalamaz | Kural (`broker_time`) her döngüde uygulanır; değişince son pencere yeni kuralla yeniden yazılır. Ölçüm yalnız denetim |
| İ2 | Gelecek bar atlansa bile `last_seen` en son (atlanan) bara ayarlanıyordu → o barlar bir daha yazılmazdı | `last_seen` yalnız yazılan son bar; test |
| İ3 | Backend: bellekte gelecek `last_ts` bulunca yalnız "ekle" yapıyordu, hub serisindeki gelecek barlar kalırdı (log "yeniden tohumlanıyor" diyordu ama yapmıyordu) | O dalda `replace_candles` ile tam yeniden tohumlama; test |
| İ4 | NYSE yarım gün tanımında **3 Temmuz** yoktu (ör. 2028-07-03); CAPREV'de de | Tek tanım `kural_katalogu.nyse_half_day`, CAPREV de onu kullanır; test |
| İ5 | Önceki olayların **Cuma 22:00–24:00 UTC** hayalet barları kalmıştı (09-25, 10-16 tam; 09-18, 10-09, 11-20 1h) | NDX/XAU/USOIL'de 966 + 1.020 satır yedeklenip silindi (DAX kapanış saati kesin olmadığından dokunulmadı) |
| — | Kontrol: 09-28 ve 10-19 Pazar gecesi sinyallerinde sapma vardı ama saat saat sabit (USOIL ≈ 400 bp, XAU ≈ 80 bp) → donma değil, o dönemin bilinen Yahoo vadeli baz farkı (11-04'te düzeltildi). İşaretlenmedi | — |
| — | Kontrol: `kk.buy/sell` yalnız girişlerde çağrılıyor; çıkışlar `close()` — tatil kilidi çıkışı engellemez | — |

## Kalıcı otomasyon — Veri Bekçisi (a6385fa0)
Kullanıcı isteği: bu sınıf hatalar bir daha elle bulunmasın. Tasarım ve kurallar `docs/VERI_BEKCISI.md`.
- Railway `services/veri_bekcisi.py` G1–G8: gelecek bar, piyasa kapalı bar, donmuş besleme, sapık sinyal fiyatı, açılış dakikası
  saat kayması, çekirdek seans boşluğu, kutu sağlığı, takvim kapsamı. Yedeksiz silme yok; restart 2 saatte en fazla 1.
- G5 ayarı: hacim oranı NDX açılışında 1,1–1,3 (MT5 tik tavanı), mum aralığı oranı 2,2–4,9 → aralığa geçildi; 2026-11 16 günün
  15'i "ok", 1 "belirsiz" (11-10, −60 dk = 08:30 ET veri saati daha oynak). Bu yüzden eylem art arda 2 gün ister.
- Kaydedici R1: 30 dk'da bir son pencere yeniden yazılır, gösterge boşlukları doldurulur (eski kalıcı boşluk sınıfı).
- Ajan 1.10: A1 emir reddi (ORB×VIX 10014 sınıfı), A2 NYSE takvim bitişi, A3 kaydedici saat hatası.
- Canlı kuru koşu (REPAIR=0, 11-30): hata yok, boşluk yok, NDX açılış "ok".
