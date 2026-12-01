"""phase_rules.py — 2026-08-14 karşı-olgusal denetiminin kural motoru (SAF).

Bu modül MT5'e, config'e veya ağa BAĞLI DEĞİLDİR: yalnız sayı alır, karar
döndürür. Böylece Mac'te (MetaTrader5 paketi olmadan) pytest ile test edilir ve
kutuda bot tarafından çağrılır. Bot tarafı yalnız "veriyi topla → bu fonksiyonu
çağır → logla/uygula" yapar.

Kaynak analiz: 1MDATA/mt5_islem_analizi/ (133 NASDAQ işlemi, 33.353 adet 1m bar,
bar-bar karşı-olgusal simülasyon; iki bağımsız model + iki tur çapraz hakemlik).

BAYRAK FELSEFESİ: her kural ayrı bayrak, VARSAYILAN = ESKİ DAVRANIŞ.
Yalnız Faz-0 bayrakları açık teslim edilir (kullanıcı kararı). Bayraklar kutudaki
`config.py`'den okunur; `scripts/bot_flags.py` ile tek komutla açılıp kapanır.

⚠️ KANIT SINIRI: tüm eşikler TEK AYLIK (13 Tem – 13 Ağu 2026) veriden çıkarıldı
ve aynı veri üzerinde optimize edildi. Karşı-olgusal WR'lar (%81.7 / %88.9) örneklem
İÇİ değerlerdir; canlıda bu kadar yüksek çıkmasını BEKLEME. Bayrakların amacı
canlı ölçümü mümkün kılmak — kanıtı ilan etmek değil.
"""
from __future__ import annotations

import math
from datetime import datetime, time as dtime, timezone
from typing import Iterable, Optional, Sequence

# ── Varsayılanlar (bot config'i bunları ezer) ───────────────────────────────
DEFAULTS: dict[str, object] = {
    # FAZ 0 — çıkış tarafı; girişe dokunmaz
    "MGMT_BE_MODE": "conditional_mfe",   # "time30" = eski davranış
    "MGMT_BE_MFE_R": 0.5,                # MFE ≥ 0.5×SL mesafesi → BE
    # ⚠️ 2026-08-15 DIŞ-ÖRNEKLEM'DE ELENDİ → varsayılan KAPALI (0).
    # Plan 120 dk diyordu; iç-örneklemde 120 zararlı, 240 iyiydi. Kuraldan ÖNCEKİ
    # dönemde (2026-06-29→07-12, n=123 NASDAQ) ise 240 dk tek başına net'i
    # +1.607$ → −293$ yaptı (−1.900$). İç-örneklemde +760$. İki dönemin toplamı
    # negatif ve işaret kararsız → açılmıyor. Kanıt: backend/research/box_phase_oos.py
    "MGMT_TIME_STOP_MIN": 0,             # 240 = zombi koruması (kanıtı zayıf)
    "MGMT_TIME_STOP_SYMBOLS": ("NDX.INDX",),
    # ⚠️ 2026-08-15 DIŞ-ÖRNEKLEM'DE ELENDİ → varsayılan "fixed".
    # ATR70 hedefi kazanma oranını İKİ dönemde de yükseltiyor (OOS %58.5→%67.5,
    # iç %61.0→%72.8) ama PARAYI yalnız iç-örneklemde artırıyor: OOS +1.607$ →
    # +1.396$ (−211$), iç +2.842$ → +4.780$ (+1.938$). Çarpanı 4.0'a çıkarmak da
    # kurtarmıyor (OOS −216$). DAX/petrolde de aynı desen: WR ↑, para ↓.
    # Yani küçük hedef "yüksek WR" kozmetiği üretiyor, kenar üretmiyor.
    "TP_MODE": "fixed",                  # "atr" = 2.5×ATR70(1m) deneyi
    "TP_ATR_MULT": 2.5,
    "TP_ATR_PERIOD": 70,                 # 1m bar
    "TP_ATR_SYMBOLS": ("NDX.INDX",),
    "TP_ATR_EXCLUDE_SCOPES": ("DAYCOMBO",),   # scope_key son eki
    # ⚠️ EKLEME (planda yoktu — canlı duman testi zorunlu kıldı): ATR70 ölü
    # saatlerde çöküyor. 2026-08-14 22:02 UTC'de ATR70=4.8pt → TP 12pt / SL 110
    # = RR 0.11 (başabaş WR %90 + spread hedefin ~%15'ini yer). Örneklemde de
    # 133 işlemin 35'i RR<0.30 idi. Taban = TP en az bu kadar × SL mesafesi.
    # Taban taraması (aynı 133 işlem): 0.0→+2.678$ · 0.2→+3.827$ · 0.3→+4.110$ ·
    # 0.4→+3.793$ · 0.5→+500$ · 0.6→−6.219$. Yasak listesindeki "min TP 66pt"
    # tam olarak 0.6 tabanına denk geliyor ve gerçekten felaket — 0.3 ondan
    # çok uzakta ve her spread varsayımında (0/1.5/3pt) tabansızdan İYİ.
    "TP_ATR_MIN_R": 0.3,                      # 0 = taban yok (plandaki hâli)
    # FAZ 1 — varsayılan KAPALI (Faz-0 go/no-go sonrası açılır)
    "NDX_SESSION_BLOCK_ENABLED": False,
    "NDX_SESSION_BLOCK": (("22:00", "07:00"),),
    # ⚠️ 2026-08-30: repo varsayılanı False→True. Kutunun config'inde ~2026-08-07'den
    # beri True'ydu ve işe yarıyordu; repo varsayılanı yanlış kalmıştı.
    # Yeni kanıt (282 gerçek NAS100 işlemi, GERÇEKLEŞEN para — 3 ajan bağımsız doğruladı):
    #   Cuma ≥12 UTC : n=24  −4.050$   ·   Cuma <12 UTC : n=16  +48$
    #   en kötü hücre: Cuma 15 UTC n=9 −3.557$
    #   permutasyon (20.000): kalan ortR +0,071 vs elenen −0,349 → p=0,0146
    #   eşik platosu 10-15 UTC'nin hepsi iyi · hafta-çıkarma 9/9 · aile 4/5
    # Hasar öğleden sonrada yoğunlaşsa da TÜM Cuma'yı bloklamanın maliyeti yok
    # (Cuma sabahı zaten ≈başabaş, +48$/16 işlem) → bu geniş blok DOĞRU çözüm.
    # ⚠️ NDX-only: GER40'ta Cuma ≥12 POZİTİF (+1.047$, n=7) → genellenmez.
    "NDX_FRIDAY_BLOCK": True,
    "NDX_WEEKEND_HOLD_BLOCK": False,     # Cuma 20:45 UTC sonrası yeni giriş yok
    "NDX_WEEKEND_HOLD_FROM": "20:45",
    "NDX_SR_ENTRY_ENABLED": True,        # False → 1m S/R limit kolu kapalı
    "PHASE1_CONFIG_RESTORE": False,      # ONLY_CONFIRM=True + ZONE_MIN_TOUCH=4
    # FAZ 2 — gölge (ölç, bloklama)
    # ── SIKI KONUM KAPISI — 2026-09-02: sembol-bazlı CANLI ────────────────
    # Kanıt: botun KENDİ gölge ölçümü, gerçek TP/SL geometrisiyle geriye dönük
    # çözülmüş 960 kayıt (shadow_log takip penceresi 10 bar → gerçek yarış
    # olarak düzeltildikten sonra). "Bloklanacak sinyal gerçekte ne yapardı?":
    #   GDAXI.INDX BUY : 22W/55L = %28,6  vs başabaş %64,0 → −35,4pp  z=−6,47
    #                    p≈1e-10  → KAPI HAKLI, blokla
    #   NDX.INDX  SELL : 31W/19L = %62,0  vs başabaş %57,9 → +4,1pp   → BLOKLAMA
    #   USOIL     BUY  : 101W/1L = %99,0  vs başabaş %58,9 → +40,1pp  → BLOKLAMA
    # ⚠️ Backtest bunun TERSİNİ söylüyordu (NDX'te 6s/0,60 → +8.401$ vs +4.290$).
    # Backtest yanlıydı: 0,40 kapısından GEÇMİŞ işlemlere daha sıkı eşik uygulamak,
    # sıkı kapının canlıda BLOKLAYACAĞI popülasyonu ölçmez. Gölge kaydı gerçek
    # bloklanan kümeyi ölçüyor — bu yüzden gölge kanıtı backtest'i EZER.
    # Gölge ölçümü TÜM sembollerde sürer; yalnız BLOKLAMA sembol listesiyle sınırlı.
    # ⛔ 2026-09-05 GERİ ALINDI — kanıt SAHTE ÇOĞALTMAYLA şişmişti.
    # 09-02'de "GDAXI 22W/55L, n=77, z=−6,47, p≈1e-10" diye canlıya alınmıştı.
    # Gerçek: bot 60-75 sn'de bir tarayıp aynı koşulu tekrar tekrar kaydediyordu
    # (GDAXI 113 ham kayıt = yalnız 14 bağımsız epizod, 8,1× şişme).
    # EPİZOD BAZINDA doğru tablo (backend/research/golge_karne.py):
    #   GDAXI BUY : 2W/6L  = %25,0 vs başabaş %64,0 → fark −39,0  p=0,022
    #   USOIL BUY : 11W/1L = %91,7 vs %58,9         → fark +32,8  p=0,021 (BLOKLAMA)
    #   NDX  SELL : 8W/6L  = %57,1 vs %57,9         → fark  −0,8  p=0,955 (kanıt yok)
    #   XAUUSD BUY: 17W/19L= %47,2 vs %42,9         → fark  +4,4  p=0,597 (kanıt yok)
    # GDAXI'nin YÖNÜ doğru ama n=8 çözülmüş epizod ve 6 karşılaştırmada
    # Bonferroni eşiği p<0,0083 → 0,022 GEÇMİYOR. Kanıt yeterli değil.
    # Yeniden açma şartı: golge_karne.py'de GDAXI epizodu ≥30 ve p Bonferroni'yi
    # geçtiğinde. shadow_log artık yazarken epizod bastırıyor, yani biriken
    # kayıtlar bundan sonra gerçek olay sayısını verecek.
    "POS_TIGHT_ENABLED": True,                  # ölçüm sürüyor
    "POS_TIGHT_BLOCK": False,                   # ⛔ GÖLGEYE geri alındı
    "POS_TIGHT_SYMBOLS": (),                    # hiçbir sembolde bloklamıyor
    "POS_TIGHT_SELL_MIN": 0.60,
    "POS_TIGHT_BUY_MAX": 0.40,
    "SELL_RSI_SHADOW_ENABLED": True,
    "SELL_RSI_MIN": 55.0,
    # FAZ 3 — MOD-E probasyon: sinyalden 5 bar sonra, gürültü bandı geçilmediyse gir.
    # Dış-örneklem doğrulaması (2026-08-15) bunu Faz-0'ın elenen kurallarının
    # AKSİNE iki dönemde de pozitif buldu (dış +3.691$ / iç +7.582$, n=112/126).
    # Canlı icra: probation_exec.py. Varsayılan KAPALI kalır (geri alma güvencesi);
    # kutuda `scripts/bot_flags.py phase3 live` ile açılır.
    "PROBATION_SHADOW_ENABLED": True,    # canlıyken otomatik susar
    "PROBATION_LIVE": False,             # True → emir 5 bar geciktirilir
    "PROBATION_SYMBOLS": ("NDX.INDX",),  # kanıt yalnız NASDAQ'ta
    "PROBATION_BARS": 5,
    "PROBATION_Z": 1.28,
    "PROBATION_MAX_WAIT_MIN": 15,        # bu kadar sürede karara varılamazsa iptal
    # ── RE-ENTRY (2026-08-20): ana işlem kapanınca aynı yönde bir kez daha gir.
    # Üç kapılı sınav (bkz. reentry_exec.py başlığı):
    #   bağımsızlık ✅ (iç %55 / dış %53 örtüşme — piramitte %94'tü)
    #   eşit-risk alfa ✅ (iç +12.462$ / dış +3.850$)
    #   plasebo ❌ dış-örneklemde geçilemedi (p=0.187; iç p=0.000)
    # → VARSAYILAN GÖLGE. 2-4 hafta gölge verisinden sonra "live" yapılır.
    "REENTRY_MODE": "shadow",            # "off" | "shadow" | "live"
    "REENTRY_SYMBOLS": ("NDX.INDX",),    # kanıt yalnız NASDAQ'ta
    "REENTRY_DELAY_TP_MIN": 5,
    "REENTRY_DELAY_SL_MIN": 1,
    "REENTRY_MAX_WAIT_MIN": 20,          # bu süreyi aşan niyet iptal
    # ── U2 (2026-12-01, Tur 6 denetimi SLD-D5): ana işlem önceki NY gününden kalmışsa
    # veya saat NY 09:30'dan önceyse re-entry açma. Kanıt zayıf (VAL −5,45R, 2025 +5,77R,
    # 2023–26 ≈ 0) → kâr iddiası yok, ince piyasa hijyeni olarak GÖLGE: her re-entry
    # would_block/would_allow olarak sonuç takibiyle yazılır, emre dokunmaz.
    "REENTRY_U2_ENABLED": True,
    "REENTRY_U2_BLOCK": False,
    "REENTRY_U2_OPEN_NY_MIN": 570,       # 09:30 New York
    # ── USOIL BUY hedef mesafesi (2026-08-20 derin sınama) ──────────────────
    # v3 raporu "TP=0,6R" önerdi; 17 aylık dış-örneklem TERSİNİ söylüyor.
    # Botun USOIL:BUY momentum koşullarıyla üretilen 2.025 sızıntısız hipotetik
    # giriş (5m, spread 0,03, giriş = sinyal barı KAPANIŞI, çözüm SONRAKİ
    # barlardan), işlem başı net:
    #   RR 0,40 −2,3$ · 0,60 +9,3$ · 0,70 (BUGÜNKÜ) +11,2$ · 0,80 +20,2$
    #   RR 1,00 +34,0$ · 1,25 +30,4$ · 1,50 +32,2$ · 2,00 +29,1$
    # RR 1,00 mevcut ayarı HER kesitte geçiyor: kronolojik 1. yarı (−7,6$ vs
    # −17,0$), 2. yarı (+75,7$ vs +39,4$), 18 ayın 12'si, sürtünme ×1,5
    # (+24,7$ vs +4,2$), "aynı anda tek pozisyon" kısıtı (+21,9$ vs +5,8$) ve
    # canlı konum kapısı altında (pos≤0,60: +71,5$ vs +43,4$, n=153).
    # Bootstrap P(EV>0)=%99,6. Plato 0,80–2,00 geniş; uçurum 0,70'in ALTINDA.
    # ⚠️ Scope'un KENDİSİ 1. yarıda negatif (hangi RR olursa olsun) — bu yüzden
    # varsayılan KAPALI: kanıt "RR 1,0 > RR 0,7" için güçlü, "scope her rejimde
    # kârlı" için değil. Açmak: config'e USOIL_BUY_TP_RR = 1.0.
    # Kanıt: backend/research/box_usoil_tp_stability.py + box_usoil_pos_tp.py
    "USOIL_BUY_TP_RR": 0.0,              # 0 = kapalı (%1,04 sabit hedef sürer)
    "USOIL_BUY_TP_SYMBOLS": ("USOIL.FOREX",),
    # Opsiyonel (etkisi nötr ölçüldü)
    # ── FAZ 3 (2026-08-28) — ATR SIKIŞMA FİLTRESİ ────────────────────────
    # Kaynak: dış AI'ın "SL adli tıp" raporu; 120 günlük SIZINTISIZ dış-örneklemde
    # DOĞRULANDI (analyst_reports/sikisma_filtresi_denetimi_2026-08-28.md).
    # Hipotez: ATR14(1m) son 100 dakikanın ortalamasının altındaysa (sıkışma),
    # sinyali doğuran kıpırtı likidite fitilidir — giriş elenmeli.
    #   eşik 1.00'da ELENECEK işlemler: DIŞ n=122 ortR −0.070 / −4.399$
    #                                    İÇ  n= 11 ortR −0.292 / −1.028$
    #   kalan küme:                      DIŞ n=132 ortR +0.111 / +6.802$ (baz +0.024)
    #   4 ailenin 4'ünde de aynı yön (CHREV −0.216, MOM/SR −0.150, VIXREG −0.058).
    # ⚠️ NEDEN GÖLGE: (a) koşullu plasebo YALNIZ 1.00'da geçti (p=0.043;
    # 0.95→0.217, 1.05→0.073) — komşu eşiklerde geçmemesi sınırda etki imzası;
    # (b) 3. kronolojik çeyrek filtreyle de negatif kalıyor (−0.093 → −0.065).
    # Kart ölçüt-3 geçilmeden SQZ_FILTER_BLOCK açılmaz.
    "SQZ_FILTER_ENABLED": True,              # ölç + gölge logla
    "SQZ_FILTER_BLOCK": False,               # True → gerçekten bloklar
    "SQZ_FILTER_MIN": 1.00,                  # ATR14(1m)/ATR100(1m) alt sınırı
    "SQZ_FILTER_SYMBOLS": ("NDX.INDX",),     # kanıt yalnız NASDAQ'ta
    # ── 2026-10-20 — SQZ ∧ 1h EMA50 YAKINLIĞI GÖLGE KAYDI (IO-23, C) ────────
    # Aday: ATR14/ATR100(1m) < 1,00 VE (fiyat − 1h EMA50)/ATR14(1h) ≤ 1,32 → DAYCOMBO/
    # REENTRY girişi kötü. 356 yeniden üretilmiş DAYCOMBO'da −0,10R vs +0,07R, P %85,
    # plasebo %93, 2025 tek başına zayıf → kanıt yetersiz, YALNIZ ölçüm: her DAYCOMBO/
    # REENTRY girişi would_block / would_allow olarak sonuç takibiyle yazılır, emre
    # dokunulmaz. Karar: ≥60 ileri işlem (research/daycombo_kombo_20261020/SONUC.md).
    "SQZ_EMA50_SHADOW_ENABLED": True,
    "SQZ_EMA50_SCOPES": ("DAYCOMBO", "REENTRY"),
    "SQZ_EMA50_DIST_MAX": 1.32,
    # ── 2026-10-20 — HAFTALIK AÇILIŞ KAPISI (kullanıcı kararı, IO-25) ──────
    # Hafta sonu kapanışından sonraki ilk WEEKLY_OPEN_BLOCK_MIN dakika yeni giriş yok.
    # Vaka: #405554591 USOIL BUY, açılışın 9. dk'sında düşen bıçakta (15 dk −5,8 ATR5)
    # açıldı, −1.486$. ⚠️ KANIT ZAYIF: botun geçmişinde benzer 1 işlem; panel 199 sinyal
    # −0,15R ama yarılar tutarsız. Kullanıcı riski azaltan kural olarak istedi (BLOK).
    # Açılış zamanı saatten değil VERİDEN bulunur: son 1m barlarda ≥ GAP_HOURS boşluk →
    # boşluktan sonraki ilk bar = açılış (DST/broker saati bağımsız; günlük bakım arası
    # ~1 s olduğundan eşik 24 s).
    "WEEKLY_OPEN_BLOCK_ENABLED": True,
    "WEEKLY_OPEN_BLOCK": True,               # False → yalnız gölge kaydı
    "WEEKLY_OPEN_BLOCK_SYMBOLS": ("USOIL.FOREX",),
    "WEEKLY_OPEN_BLOCK_MIN": 60,
    "WEEKLY_OPEN_GAP_HOURS": 24,
    # ── 2026-11-28 — SL TİPİ YASAĞI (kullanıcı hedefi "SL tiplerini bul, yasakla"; defter §2.144 SY-01) ──
    # İşlem düzeyinde SL girişte tanınmıyor (IO-11/IO-26/SL-06/SY-02: SL-engel ↔ TP-kayıp r 0,98–0,996);
    # tanınan tek düzey aile×yön. Canlı NDX 452 karar (06-30→11-26): MOMSR BUY −0,040R (21; CK-01 −0,014,
    # IO-14 −0,04), CHREV BUY −0,071R (13; IO-14 −0,07), VIXREG SELL +0,003R (210, SL %43, 112.663 $
    # risk → +450 $; CK-01 +0,000). Üçü SL'lerin çoğunu üretip kâr getirmiyor → aday yasak, şimdilik GÖLGE. Kanıt sınıfı C
    # (MOMSR/CHREV n küçük) / A-olgu (VIXREG kenarsız). Engellenen her giriş gate_skipped.jsonl'e
    # 'sl_type_ban' olarak yazılır → yasağın bedeli research/gate_audit.py ile ölçülür.
    # Geri alma: config SL_TYPE_BAN_BLOCK=False (gölge) veya SL_TYPE_BAN_ENABLED=False.
    "SL_TYPE_BAN_ENABLED": True,
    "SL_TYPE_BAN_BLOCK": False,              # 2026-11-28 kullanıcı: canlıya almadan önce geliştir → GÖLGE (yalnız kayıt)
    "SL_TYPE_BAN": (("NDX.INDX", "MOMSR", "BUY"),
                    ("NDX.INDX", "CHREV", "BUY"),
                    ("NDX.INDX", "VIXREG", "SELL")),
    # ── 2026-10-21 — DECIDER XAU ERKEN KESME (kullanıcı kararı, defter DX-04, B) ──
    # decider_early_cut.py: decider (magic 52890989) XAUUSD BUY pozisyonu ilk kez ≥5 dk
    # yaşındayken son kapalı 1m kapanışında R ≤ −0,5 → piyasadan kapat (tek karar).
    # 2026-10-29 GÖLGE (kullanıcı kararı, defter DX-06): ileri dönemde (≥10-21) gerçek icra
    # 206 pozisyonda kural −3,6R; plato gerçek icrada 25 hücrenin 13'ünde + (yazı-tura).
    # Değerlendirme sürer, "kes" kararı yalnız [GÖLGE] satırı olarak loglanır, emir gitmez.
    "DECIDER_EARLY_CUT_ENABLED": True,
    "DECIDER_EARLY_CUT_LIVE": False,         # False → yalnız gölge kaydı
    "DECIDER_EARLY_CUT_MAGIC": 52890989,
    "DECIDER_EARLY_CUT_SYMBOLS": ("XAUUSD",),
    "DECIDER_EARLY_CUT_MIN": 5,
    "DECIDER_EARLY_CUT_MAX_LATE_MIN": 10,
    "DECIDER_EARLY_CUT_R": -0.5,
    "SCOPE_LOSS_COOLDOWN_ENABLED": False,
    "SCOPE_LOSS_COOLDOWN_MIN": 120,
    "SCOPE_LOSS_COOLDOWN_STREAK": 2,
    # ── 2026-09-29 — BACKEND FİYAT TABANI KORUMASI ───────────────────────
    # Backend'in sl_price'ı KENDİ fiyat beslemesindedir; bot onu broker
    # fiyatından çıkarıyordu (d = |broker − sl_price|). 2026-09-03'ten beri
    # backend emtia mumları Yahoo vadelisine (CL=F/GC=F) düştü → USOIL'de
    # broker−backend farkı 0,2→4,7$ oldu ve SL mesafesi bu FARKA eşitlendi:
    # ticket 390567007 SL 3,064 (%3,1, RR 0,34) → −3.064$ (config SL'le −1.470$).
    # Fark sıfırken de optimizer SL üretmediğinde (sl_price == fiyat) %0,06'lık
    # mikro SL'ler çıkıyordu. Tolerans aşılırsa backend seviyeleri KULLANILMAZ,
    # araştırılmış config geometrisi devreye girer.
    # Kanıt: analyst_reports/usoil_sl_fiyat_tabani_2026-09-29.md
    "BACKEND_BASIS_TOL_PCT": 0.25,
    # ── 2026-09-30 — USOIL BUY SEANS FİLTRESİ (GÖLGE) ─────────────────────
    # 950 pulse USOIL BUY (config geometri): 13–23 UTC +8,8 cR/işlem (yarılar
    # +4,8/+16,0) vs 0–12 UTC −4,5; bot 74 giriş 2.276$ → 3.937$; 17 ay rastgele
    # BUY 6 çeyreğin 4'ünde iyileşme. KART GEÇİLEMEDİ: gün-blok bootstrap %81
    # (<%90) + tek-pozisyon kısıtında toplam kazanç yok → yalnız ölç (BLOCK=False).
    # Kanıt: analyst_reports/usoil_sl_fiyat_tabani_2026-09-29.md §8
    "USOIL_SESSION_GATE_ENABLED": True,
    "USOIL_SESSION_GATE_BLOCK": False,
    "USOIL_SESSION_START_UTC": 13,          # bu saatten ÖNCE (0..12) → filtre engellerdi
    "USOIL_SESSION_SCOPES": ("USOIL.FOREX:BUY",),
    # ── 2026-09-30 — ZİKZAK KÂR KİLİDİ (GÖLGE, pozisyona DOKUNMAZ) ────────
    # Kural: pozisyon önce ≥ L×SL mesafesi aleyhe gidip sonra TP yolunun
    # P kesrine ulaşırsa SL → giriş + LOCK_FRAC×TP mesafesi. 44.064 varyantın en
    # iyisi: kazananı zarara çevirmiyor (A+B 6/632) ama hiçbir (sembol,yön)
    # grubunda 6/6 dilim tutmadı (USOIL BUY: bot +8R, pulse −8,5R, 17 ay −13,9R).
    # Yalnız "tetiklendi" ve "kilit vurulurdu" anlarını kaydeder.
    "SHADOW_LOCK_ENABLED": True,
    "SHADOW_LOCK_SYMBOLS": ("USOIL.FOREX",),
    "SHADOW_LOCK_L_R": 0.3,
    "SHADOW_LOCK_P": 0.6,
    "SHADOW_LOCK_FRAC": 0.5,
}


def flag(config, name: str):
    """config.<name> varsa onu, yoksa DEFAULTS[name] döndür."""
    if config is not None and hasattr(config, name):
        return getattr(config, name)
    return DEFAULTS[name]


def sl_type_banned(config, forexsai_sym: str, family: str, direction: str) -> bool:
    """True → (sembol, aile, yön) SL_TYPE_BAN listesinde ve yasak açık (blok/gölge ayrımı çağıranda)."""
    if not flag(config, "SL_TYPE_BAN_ENABLED"):
        return False
    key = (str(forexsai_sym), str(family).upper(), str(direction).upper())
    return any(tuple(x) == key for x in flag(config, "SL_TYPE_BAN"))


# ── Yardımcı: sembol/scope eşleme ───────────────────────────────────────────

def _in(value: str, items: Iterable[str]) -> bool:
    return any(value == x for x in items)


def scope_suffix(scope_key: str) -> str:
    """'NDX.INDX:BUY:DAYCOMBO' → 'DAYCOMBO'; 'NDX.INDX:BUY' → ''."""
    parts = scope_key.split(":")
    return parts[2] if len(parts) > 2 else ""


# ═══ FAZ 0.3 — TP geometrisi (ATR70 1m) ════════════════════════════════════

def true_ranges(bars: Sequence[dict]) -> list[float]:
    """TR listesi (ilk bar hariç). bars: [{"high","low","close"}, ...] eski→yeni."""
    out: list[float] = []
    for i in range(1, len(bars)):
        h, l = float(bars[i]["high"]), float(bars[i]["low"])
        pc = float(bars[i - 1]["close"])
        out.append(max(h - l, abs(h - pc), abs(l - pc)))
    return out


def atr_simple(bars: Sequence[dict], period: int) -> Optional[float]:
    """Son `period` barın ortalama true range'i (basit ortalama).

    Analizde "ATR70(1m) = ~70 barlık ortalama true range" olarak tanımlandı;
    Wilder yumuşatması DEĞİL, düz ortalama kullanılır (tanımla birebir)."""
    if not bars or len(bars) < period + 1:
        return None
    trs = true_ranges(bars)[-period:]
    if not trs:
        return None
    atr = sum(trs) / len(trs)
    return atr if atr > 0 else None


def tp_distance(scope_key: str, forexsai_sym: str, bars_1m: Optional[Sequence[dict]],
                fixed_tp_dist: float, config=None,
                sl_dist: float | None = None) -> tuple[float, str]:
    """(tp_mesafesi, kaynak). Kapsam dışı / veri yoksa sabit değere düşer (fail-open).

    Kapsam: TP_MODE='atr' + sembol TP_ATR_SYMBOLS içinde + scope son eki
    TP_ATR_EXCLUDE_SCOPES'ta DEĞİL (DAYCOMBO muaf — kendi geometrisi sağlıklı).

    sl_dist verilirse TP_ATR_MIN_R tabanı uygulanır (ölü saatte RR 0.11 koruması).
    """
    if str(flag(config, "TP_MODE")).lower() != "atr":
        return fixed_tp_dist, "fixed"
    if not _in(forexsai_sym, flag(config, "TP_ATR_SYMBOLS")):
        return fixed_tp_dist, "fixed_scope_out"
    if _in(scope_suffix(scope_key), flag(config, "TP_ATR_EXCLUDE_SCOPES")):
        return fixed_tp_dist, "fixed_scope_excluded"
    atr = atr_simple(bars_1m or [], int(flag(config, "TP_ATR_PERIOD")))
    if atr is None:
        return fixed_tp_dist, "fixed_no_atr"
    dist = float(flag(config, "TP_ATR_MULT")) * atr
    if dist <= 0:
        return fixed_tp_dist, "fixed_bad_atr"
    min_r = float(flag(config, "TP_ATR_MIN_R") or 0)
    if sl_dist and min_r > 0 and dist < min_r * sl_dist:
        return min_r * float(sl_dist), "atr70_floored"
    return dist, "atr70"


def usoil_buy_tp_distance(scope_key: str, forexsai_sym: str, direction: str,
                          sl_dist: float, config=None) -> Optional[float]:
    """USOIL BUY için RR-tabanlı hedef mesafesi. Kapsam dışıysa None (dokunma).

    Kapsam: USOIL_BUY_TP_RR > 0 + sembol USOIL_BUY_TP_SYMBOLS içinde +
    yön BUY. SL mesafesi geçerli değilse None (fail-open).

    Gerekçe ve ölçüm: DEFAULTS["USOIL_BUY_TP_RR"] başlığındaki blok.
    """
    try:
        rr = float(flag(config, "USOIL_BUY_TP_RR") or 0)
    except (TypeError, ValueError):
        return None
    if rr <= 0:
        return None
    if direction.upper() != "BUY":
        return None
    if not _in(forexsai_sym, flag(config, "USOIL_BUY_TP_SYMBOLS")):
        return None
    if _in(scope_suffix(scope_key), flag(config, "TP_ATR_EXCLUDE_SCOPES")):
        return None
    if not sl_dist or sl_dist <= 0:
        return None
    return rr * float(sl_dist)


def session_gate(now_utc: datetime, scope_key: str, config=None) -> tuple[bool, str]:
    """USOIL BUY seans filtresi → (filtre bu girişi engellerdi mi, sebep).

    Engelleme kararı çağırana ait (USOIL_SESSION_GATE_BLOCK); bu fonksiyon yalnız
    "kural ne derdi" sorusunu cevaplar."""
    if not flag(config, "USOIL_SESSION_GATE_ENABLED"):
        return False, ""
    base = ":".join(scope_key.split(":")[:2])
    if not _in(base, flag(config, "USOIL_SESSION_SCOPES")):
        return False, ""
    start = int(flag(config, "USOIL_SESSION_START_UTC"))
    if now_utc.hour < start:
        return True, f"{now_utc.hour:02d} UTC < {start:02d} (0–{start - 1} UTC seansı)"
    return False, ""


def zz_lock_step(st: dict, bid: float, entry: float, sl_dist: float,
                 tp_dist: float, config=None) -> Optional[str]:
    """Zikzak kâr kilidi durum makinesi (BUY) — `st`'yi günceller, olay döndürür.

    Olaylar: "loss_seen" (≥L×SL aleyhe), "fired" (sonra TP yolunun P kesri →
    kilit fiyatı st["lock"]), "lock_hit" (tetik SONRASI fiyat kilide indi —
    kural bu noktada kârla çıkardı). Olay yoksa None."""
    if sl_dist <= 0 or tp_dist <= 0:
        return None
    if not st.get("loss_seen"):
        if bid <= entry - float(flag(config, "SHADOW_LOCK_L_R")) * sl_dist:
            st["loss_seen"] = True
            return "loss_seen"
        return None
    if not st.get("fired"):
        if bid >= entry + float(flag(config, "SHADOW_LOCK_P")) * tp_dist:
            st["fired"] = True
            st["lock"] = entry + float(flag(config, "SHADOW_LOCK_FRAC")) * tp_dist
            return "fired"
        return None
    if not st.get("lock_hit") and bid <= st["lock"]:
        st["lock_hit"] = True
        return "lock_hit"
    return None


def backend_basis_gap_pct(bot_signal: Optional[dict], price: float) -> Optional[float]:
    """Backend fiyatı ile broker fiyatı arasındaki fark (% broker). Bilinmiyorsa None."""
    if not bot_signal or not price or price <= 0:
        return None
    try:
        ref = float(bot_signal.get("current_market_price") or 0)
    except (TypeError, ValueError):
        return None
    if ref <= 0:
        return None
    return abs(price - ref) / price * 100.0


def backend_sl_distance(bot_signal: Optional[dict], price: float,
                        config=None) -> tuple[Optional[float], str]:
    """Backend SL'ini broker fiyatına göre MESAFEYE çevir → (mesafe, sebep).

    None → backend SL'i kullanılmamalı (config geometrisine düş):
      * "no_sl"        : sl_price yok
      * "basis_gap"    : backend fiyatı broker'dan BACKEND_BASIS_TOL_PCT'den
                         fazla sapmış — mutlak seviye başka bir enstrümanın
                         tabanında, broker fiyatına taşınamaz
      * "degenerate"   : sl_price == entry_price (optimizer SL üretmemiş;
                         bot fiyat farkını SL sanıyordu)
    Sebep "ok" ise mesafe = |fiyat − sl_price| (eski davranış, taban uyumlu).
    """
    if not bot_signal or not bot_signal.get("sl_price"):
        return None, "no_sl"
    try:
        slp = float(bot_signal["sl_price"])
        ent = float(bot_signal.get("entry_price") or 0)
    except (TypeError, ValueError):
        return None, "no_sl"
    gap = backend_basis_gap_pct(bot_signal, price)
    tol = float(flag(config, "BACKEND_BASIS_TOL_PCT"))
    if gap is not None and gap > tol:
        return None, "basis_gap"
    if ent > 0 and abs(ent - slp) <= 1e-9 * max(1.0, abs(ent)):
        return None, "degenerate"
    d = abs(price - slp)
    return (d, "ok") if d > 0 else (None, "degenerate")


# ═══ FAZ 0.1 / 0.2 — pozisyon yönetimi kararları ════════════════════════════

def be_should_arm(mode: str, mfe: float, sl_dist: float, age_sec: float,
                  be_minutes: float, mfe_r: float = 0.5) -> bool:
    """Başabaş-stop devreye girmeli mi?

    mode='conditional_mfe' → pozisyon en az mfe_r×SL kadar lehe gitmişse (MFE)
    mode='time30'          → eski davranış: yaş ≥ be_minutes
    Diğer/kapalı           → asla.
    """
    if sl_dist <= 0:
        return False
    if mode == "conditional_mfe":
        return mfe >= mfe_r * sl_dist
    if mode == "time30":
        return age_sec >= be_minutes * 60
    return False


def time_stop_due(age_sec: float, minutes: float) -> bool:
    """120 dk dolduysa ve pozisyon hâlâ açıksa piyasadan kapat."""
    return bool(minutes) and minutes > 0 and age_sec >= minutes * 60


# ═══ FAZ 1.1 / 1.2 — giriş zaman pencereleri ═══════════════════════════════

def _parse_hhmm(s: str) -> dtime:
    h, m = str(s).split(":")
    return dtime(int(h), int(m))


def _in_window(now: dtime, start: dtime, end: dtime) -> bool:
    """Gece yarısını aşan pencereleri de doğru değerlendirir (22:00→07:00)."""
    if start <= end:
        return start <= now < end
    return now >= start or now < end


def entry_window_block(now_utc: datetime, forexsai_sym: str,
                       config=None) -> tuple[bool, str]:
    """(bloklandı_mı, sebep) — NDX'e özel seans/gün yasakları. Diğer semboller serbest.

    Kanıt (bu ayın 133 NASDAQ işlemi):
      ASIA 22-07 UTC : n=36  WR %50.0  −2.139$
      Cuma           : n=21  WR %38.1  −1.518$
    """
    if forexsai_sym != "NDX.INDX":
        return False, ""
    t = now_utc.timetz().replace(tzinfo=None)

    if flag(config, "NDX_SESSION_BLOCK_ENABLED"):
        for start_s, end_s in flag(config, "NDX_SESSION_BLOCK"):
            if _in_window(t, _parse_hhmm(start_s), _parse_hhmm(end_s)):
                return True, f"ASIA/seans yasağı {start_s}-{end_s} UTC (n=36, WR %50, −2.139$)"

    if flag(config, "NDX_FRIDAY_BLOCK") and now_utc.isoweekday() == 5:
        return True, "Cuma yasağı (n=21, WR %38.1, −1.518$)"

    if flag(config, "NDX_WEEKEND_HOLD_BLOCK") and now_utc.isoweekday() == 5:
        if t >= _parse_hhmm(flag(config, "NDX_WEEKEND_HOLD_FROM")):
            return True, "hafta sonu taşıma yasağı (Cuma kapanışa yakın giriş yok)"
    return False, ""


def only_confirm_required(config=None) -> Optional[bool]:
    """Faz-1.4: SCOUT sinyaller oy sayılmasın (repo varsayılanına dönüş).

    None → dokunma (config ne diyorsa o). True → CONFIRM zorunlu."""
    return True if flag(config, "PHASE1_CONFIG_RESTORE") else None


def zone_min_touch(config=None, current: int = 2) -> int:
    """Faz-1.4: zayıf S/R bölgesi musluğunu kıs (2 → 4)."""
    return 4 if flag(config, "PHASE1_CONFIG_RESTORE") else current


def sr_entry_allowed(forexsai_sym: str, config=None) -> bool:
    """Faz-1.3: NDX'te 1m S/R pullback (limit) kolu.

    ⚠️ Bu kol KAPATILIR, DÜZELTİLMEZ: analizde min-TP tabanı koymak
    (66pt) −5.909$ üretti — yasak listesinde."""
    if forexsai_sym != "NDX.INDX":
        return True
    return bool(flag(config, "NDX_SR_ENTRY_ENABLED"))


# ═══ FAZ 2 — dalga konumu + RSI (gölge) ════════════════════════════════════

def wave_position(bars_5m: Sequence[dict], price: float) -> Optional[float]:
    """wavePos = (fiyat − min) / (max − min), son 48×5m bar. 0=dip, 1=tepe."""
    if not bars_5m or len(bars_5m) < 20:
        return None
    hi = max(float(b["high"]) for b in bars_5m)
    lo = min(float(b["low"]) for b in bars_5m)
    if hi <= lo:
        return None
    return (float(price) - lo) / (hi - lo)


def position_gate_blocks(direction: str, pos: Optional[float],
                         sell_min: float, buy_max: float) -> bool:
    """SELL dalganın dibinde / BUY tepesinde → blok. pos=None → fail-open."""
    if pos is None:
        return False
    if direction == "SELL":
        return pos < sell_min
    if direction == "BUY":
        return pos > buy_max
    return False


def _atr_from(bars: Sequence[dict]) -> Optional[float]:
    """Wilder-olmayan basit ATR (ortalama TR). Yetersiz veri → None."""
    if not bars or len(bars) < 2:
        return None
    trs = []
    for i in range(1, len(bars)):
        h, l = float(bars[i]["high"]), float(bars[i]["low"])
        pc = float(bars[i - 1]["close"])
        trs.append(max(h - l, abs(h - pc), abs(l - pc)))
    return sum(trs) / len(trs) if trs else None


def squeeze_ratio(closed_1m: Sequence[dict], fast: int = 14,
                  slow: int = 100) -> Optional[float]:
    """ATR14(1m) / ATR100(1m) — sıkışma oranı. <1 = piyasa son 100 dakikanın
    ortalamasından SAKİN. Yalnız KAPANMIŞ barlar verilmelidir (koşan bar
    çağıran tarafta elenir). Yetersiz veri → None (fail-open)."""
    if not closed_1m or len(closed_1m) < slow + 1:
        return None
    a_fast = _atr_from(list(closed_1m)[-(fast + 1):])
    a_slow = _atr_from(list(closed_1m)[-(slow + 1):])
    if not a_fast or not a_slow:
        return None
    return a_fast / a_slow


def squeeze_blocks(ratio: Optional[float], min_ratio: float) -> bool:
    """True → sıkışık piyasa, giriş elenmeli. ratio=None → fail-open (False)."""
    if ratio is None:
        return False
    return float(ratio) < float(min_ratio)


def minutes_since_weekly_open(bar_times: Sequence[int], now_ts: float,
                              gap_hours: float = 24.0) -> Optional[float]:
    """Son hafta sonu boşluğundan (ardışık 1m bar arası ≥ gap_hours) sonraki ilk bardan
    bu yana geçen dakika. Pencerede böyle bir boşluk yoksa None (açılıştan çok sonra).
    bar_times ve now_ts AYNI saat tabanında olmalı (ör. ikisi de broker saati)."""
    if not bar_times or len(bar_times) < 2:
        return None
    t = [float(x) for x in bar_times]
    for i in range(len(t) - 1, 0, -1):
        if t[i] - t[i - 1] >= gap_hours * 3600.0:
            return (float(now_ts) - t[i]) / 60.0
    return None


def weekly_open_blocks(minutes_since_open: Optional[float], window_min: float) -> bool:
    """Açılıştan bu yana < window_min dakika → True. Bilinmiyorsa False (fail-open)."""
    return minutes_since_open is not None and 0 <= minutes_since_open < float(window_min)


EMA50_SPAN, ATR1H_N, EMA50_MIN_BARS = 50, 14, 120


def ema50_dist_atr(bars_1h: Sequence[dict], price: float) -> Optional[tuple[float, float, float]]:
    """(fiyat − EMA50(1h)) / ATR14(1h) — islem_otopsi `pre_dist_ema50_1h` ile aynı tanım
    (EMA span 50, ATR Wilder α=1/14). Yalnız KAPANMIŞ 1h barlar verilmeli.
    Dönüş: (uzaklık_ATR, ema50, atr) · yetersiz veri → None."""
    if not bars_1h or len(bars_1h) < EMA50_MIN_BARS or not price:
        return None
    k = 2.0 / (EMA50_SPAN + 1)
    ema = float(bars_1h[0]["close"])
    for b in bars_1h[1:]:
        ema = float(b["close"]) * k + ema * (1 - k)
    trs = true_ranges(bars_1h)
    atr = trs[0]
    for x in trs[1:]:
        atr = atr + (x - atr) / ATR1H_N
    if atr <= 0:
        return None
    return (float(price) - ema) / atr, ema, atr


def sqz_ema50_would_block(sqz: Optional[float], dist_atr: Optional[float], direction: str,
                          sqz_min: float = 1.0, dist_max: float = 1.32) -> Optional[bool]:
    """IO-23 adayı: sıkışık VE fiyat 1h EMA50'ye (lehte tarafta) yakın. Veri yoksa None.
    SELL için uzaklık işaret çevrilerek okunur (lehte = EMA50'nin altında)."""
    if sqz is None or dist_atr is None:
        return None
    signed = dist_atr if direction == "BUY" else -dist_atr
    return bool(sqz < sqz_min and signed <= dist_max)


def rsi(closes: Sequence[float], period: int = 14) -> Optional[float]:
    """Wilder RSI. Yetersiz veri → None (fail-open)."""
    if closes is None or len(closes) < period + 1:
        return None
    gains = losses = 0.0
    for i in range(1, period + 1):
        d = float(closes[i]) - float(closes[i - 1])
        gains += max(d, 0.0)
        losses += max(-d, 0.0)
    ag, al = gains / period, losses / period
    for i in range(period + 1, len(closes)):
        d = float(closes[i]) - float(closes[i - 1])
        ag = (ag * (period - 1) + max(d, 0.0)) / period
        al = (al * (period - 1) + max(-d, 0.0)) / period
    if al == 0:
        return 100.0
    return 100.0 - 100.0 / (1.0 + ag / al)


# ═══ FAZ 3 — MOD-E probasyon ═══════════════════════════════════════════════

def probation_band(atr_1m: float, bars: int = 5, z: float = 1.28) -> float:
    """Brownian %90 gürültü bandı: z × ATR14(1m) × √bars."""
    return float(z) * float(atr_1m) * math.sqrt(float(bars))


def probation_verdict(direction: str, signal_price: float, atr_1m: float,
                      bars_after: Sequence[dict], bars: int = 5,
                      z: float = 1.28) -> tuple[bool, float, float]:
    """(iptal_mi, aleyhe_max_hareket, band).

    Sinyalden sonraki `bars` adet 1m barda aleyhe en fazla ne kadar gidildi?
    Band aşıldıysa sinyal ölmüş sayılır → giriş İPTAL.
    BUY için aleyhe = signal_price − min(low); SELL için = max(high) − signal_price.
    """
    band = probation_band(atr_1m, bars, z)
    if not bars_after:
        return False, 0.0, band
    seg = list(bars_after)[:bars]
    if direction == "BUY":
        adverse = float(signal_price) - min(float(b["low"]) for b in seg)
    else:
        adverse = max(float(b["high"]) for b in seg) - float(signal_price)
    adverse = max(adverse, 0.0)
    return adverse > band, adverse, band


# ═══ Opsiyonel — ardışık SL soğuması ═══════════════════════════════════════
# ⚠️ DURUM: kural motoru hazır ama BOTA BAĞLANMADI (etkisi karşı-olgusalda nötr
# ölçüldü: −106$ kaybı kesiyor). Bağlamak scope başına kayıp-serisi takibi
# gerektiriyor (MT5 geçmişi) — backlog'da. Bayrak açılsa bile şu an bir yerde
# çağrılmıyor; yanıltmasın diye burada açıkça yazılıdır.

def loss_streak_cooldown_active(last_loss_ts: Optional[float], streak: int,
                                now_ts: float, config=None) -> tuple[bool, float]:
    """(aktif_mi, kalan_dk). streak ≥ eşik ve son kayıptan bu yana < süre ise blok."""
    if not flag(config, "SCOPE_LOSS_COOLDOWN_ENABLED") or not last_loss_ts:
        return False, 0.0
    need = int(flag(config, "SCOPE_LOSS_COOLDOWN_STREAK"))
    if streak < need:
        return False, 0.0
    minutes = float(flag(config, "SCOPE_LOSS_COOLDOWN_MIN"))
    elapsed = (now_ts - last_loss_ts) / 60.0
    return (elapsed < minutes), max(0.0, minutes - elapsed)
