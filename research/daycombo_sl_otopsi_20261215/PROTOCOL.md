# DSO-01 — NDX DAYCOMBO (+4) + REENTRY (+6) SL/TP otopsisi — ÖN KAYIT (2026-12-15)

Kardeş çalışma: VSO-01 (`research/vixreg_sl_otopsi_20261215/`, yalnız VIXREG). Bu çalışma DAYCOMBO ve ona bağlı
REENTRY'yi kapsar. **Canlı bota dokunulmaz** (kod, config, bayrak, süreç).

## 0. Defterde zaten denenenler — TEKRARLANMAYACAK
Giriş anı SL ayırma beş bağımsız turda düştü: IO-11 → IO-26 (AUC 0,73 → 0,496 ileri) → SL-06 (SL-engel ↔ TP-kayıp
r 0,996) → SY-01…05 → SLD Tur 1–3 (338 özellik, 16 kural, ML; Claude denetimi: VAL→OOS sıra korelasyonu ≈ 0, E171).
DAYCOMBO'ya özel: TD-01 (89 aday 0 geçti: tepe, destek, limit, ATR stop, zaman çıkışı), SL-01…09 (probasyon 10/15,
buy-stop, gün düzeyi fren, gecikme, oynak rejim), IO-21 K2–K6 (üst üste binme, SL sonrası 60 dk, günde 1 DC, SQZ,
RE yalnız TP sonrası: X), IO-23 (112 özellik, C), IO-27 (TP sonrası kötü değil; çift bacak = tek bahis),
MA-05 (2024+2025 +0,003R), CK-03/05 (görülmemiş yıllar ≈0), SLD-03/04 (DC_AB, 30m hacim, RE_A), Tur 6 U1–U6
(TP 0,5R X, U2 C, U3 X, U4 C+). Bu aileleri **yeni eşikle yeniden taramıyorum**.

Yeni olan (bu çalışmanın gerekçesi):
1. VSO-01 denetimi araştırma motorunun canlı akışı birebir modellemediğini gösterdi. DAYCOMBO motorunun
   (`research/ndx_sl_derin_20261128/src/dc_re_engine.py`, ana checkout'ta, git dışı) canlı işlemlerle **eşleşme
   denetimi** hiç yapılmadı. Kod okumasında bilinen iki fark: (a) canlı `reentry_exec.tara()` REENTRY'yi **bot
   magic'lerinin TÜMÜNÜN** NDX kapanışından doğurur, motor yalnız DAYCOMBO ebeveynli REENTRY üretir; (b) canlıda
   fakeout vetosu, günlük fren, pozisyon tavanı, probasyon guard'ı, bot kesintileri var, motorda yok.
2. Dondurulmuş (eşiği sabit) adayların **ileri** verisi: canlı işlemler donma tarihinden sonra + hiç açılmamış
   kasa penceresi (motor verisi 2026-11-27 11:15 UTC'de bitiyor; broker 1m 11-27 → 12-15 bu aday ailesi için açılmadı).

## 1. Veri (VERİ KURALI)
- MT5 NAS100 M1 2017-06 → 2026-11-27 (tik hacmi + spread): karne `results/s0_hacim_karnesi.csv` — her yıl
  boş %0–0,7, ρ(hacim, aralık) 0,78–0,88 → GEÇER.
- Broker `indicator_snapshots` NDX 1m 2026-07-16 → 2026-12-15 (spread yok): ρ 0,79, boş %0 → GEÇER.
  Kasa penceresinde spread = 2026 MT5 medyanı (1,0 puan) sabit; ×1,5 stres ayrıca.
- Hacim yalnız göreli (DC_AB'nin `1m_prev_vol_rel20` bileşeni ≤20 bar normalize). Hacim bulgusu iki kaynakta
  sınanır: MT5 birleşik (geçmiş) + broker snapshot (kasa).
- Canlı: Supabase `bot_trades` magic 52890973 / 52890975 (+ ebeveyn tespiti için tüm NDX bot magic'leri),
  `scripts/islem_otopsi` saat hizalı (ALIGNED %99, yol yeniden oynatması %99).
- Geçmiş karar anları motorun nedensel küpüyle (`t_open + D ≤ t_entry`); MT5'ten yeni bar çekilmez
  (`_bars_upto.py` gereği yok — ileri bakan `copy_rates_from` kullanılmıyor).

## 2. Aşamalar
- **S0 canlı otopsi** (betimsel): `python3 -m scripts.islem_otopsi --symbol NDX --family DAYCOMBO,REENTRY
  --since 2026-11-23 --base-days 400` (⚠ bu ön kayıttan ÖNCE koşuldu; kartlarda 11-23 sonrası 7 SL görüldü —
  aşağıdaki adayların eşikleri dondurulmuş olduğundan ayar yapılamaz, ama F4 tanımı bu bilgiyle kuruldu → F4
  örneklem içi sayılır).
- **S1 sadakat denetimi** (betimsel, ölçüt önceden): motor 2026-07-30 → 2026-11-27, `lag=1`, braket dönemine göre
  (11-23 öncesi sabit 80/110, sonrası SL-08). Canlı her DAYCOMBO açılışı için ±3 dk içinde motor DC girişi var mı;
  eşleşenlerde sonuç (TP/SL) aynı mı. **Sadık** = eşleşme ≥ %85 VE sonuç uyumu ≥ %85; değilse fark kategorize edilir
  (bot kesintisi, kapı/fren, probasyon iptali farkı, giriş fiyatı farkı). REENTRY için ebeveyn ailesi dağılımı.
- **S2 aday tablosu** (aşağıda) — ileri pencereler.

## 3. Adaylar (eşikler DONMUŞ; bu çalışmada hiçbir eşik seçilmez)
| ID | Kural | Kaynak / donma | Kapsam |
|---|---|---|---|
| F1 | DC_S1: DC BUY anında son kapalı 210m (UTC epoch hizalı) `(close−EMA50)/ATR14 ≤ −2,624615` → BUY yerine SELL (aynı braket) | SLD-D3 / 2026-11-29 | DC |
| F2 | DC_AB: `210m_dist_e50 ≤ −2,6246` VEYA `1m_prev_vol_rel20 ≤ 0,7304` → DC açma | SLD-03 / 2026-11-28 | DC |
| F3 | U2: REENTRY'nin ebeveyni önceki NY gününde açılmışsa VEYA şimdi NY < 09:30 → REENTRY açma | SLD-D5 / 2026-12-01 | RE |
| F4 | REENTRY BUY yalnız DAYCOMBO ebeveynliyse (diğer ailelerin kapanışından doğan RE BUY açılmaz) | YENİ (S1 kod okumasından) | RE (yalnız canlı) |
| F5 | SL-08 oynaklık braketi (SL = max(110, 2,5×ATR5), TP = SL×80/110) vs sabit 80/110, aynı girişler | SL-08 / 2026-11-23 canlı | DC+RE |

F4 motorda üretilemez (diğer ailelerin geçmiş işlemleri bar verisinden kurulamaz) → yalnız canlı, betimsel, hüküm ≤ C.
F5 SL sayısını doğrudan etkileyen tek canlı ayar; ileri karşı-olgusu canlı girişlerde sabit 80/110 yeniden oynatılarak.

## 4. Pencereler
- **W-L (canlı ileri):** donma tarihinden sonra açılan canlı DC/RE işlemleri (F1/F2 ≥ 11-29, F3 ≥ 12-01, F5 ≥ 11-23).
  Kapı uygulanmış hâli = gerçek R'den kapının elediği işlemler çıkarılır / F1'de SELL karşı-olgusu 1m'de oynatılır.
- **W-K (kasa, ilk açılış):** motor, MT5 birleşik + broker snapshot ekiyle 2026-11-27 11:16 → 2026-12-15 21:50 UTC
  arasında üretilen DC/RE işlemleri. `_kasa_defteri.kasa_ac(program="daycombo_sl_otopsi", dalga="DSO-01",
  aday_sayisi=4)` (F1, F2, F3, F5; F4 kasada üretilemez).
- **W-H (geçmiş, referans):** motor 2017-06 → 2026-11-27 — yalnız yeniden üretim kontrolü; kanıt değildir (görüldü).

## 5. Ölçütler (sonuçtan önce)
Her aday ve pencere için: etkilenen işlem n, engellenen SL / TP, ΔΣR (kapılı − taban; F1'de SELL R − BUY R;
F5'te braket − sabit), ΔSL sayısı. 
- **İleri lehte:** W-L ve W-K'nın ikisinde de ΔΣR > 0 ve (blok adaylarında) engellenen SL > engellenen TP, her
  pencerede etkilenen n ≥ 3.
- **İleri aleyhte:** iki pencerede de ΔΣR < 0.
- n < 3 olan pencere "veri yok" sayılır. Toplam etkilenen n < 30 iken hiçbir aday sınıf yükseltmez (en fazla
  "gölge sürsün"); aleyhte ise defterde not düşülür.
- Program geneli: m = 4 (kasa); ileri pencerelerde n küçük olduğundan BH/permütasyon yalnız raporlanır, hüküm
  yükseltmez. Sınıf tavanı: C+ (kasa ikinci kez açılamaz; ilk açılış bu).

## 6. Kapsam dışı (kasıtlı)
Yeni giriş/çıkış kapısı taraması, yeni eşik, TP/SL ölçek ızgarası (§11 otopsi tablosu betimsel), BE/kilit (M9),
zaman stopu (M7, TD-01), geri çekilme limiti (TD-01, IO-09, C1) — defterde X.
