"""kural_katalogu.py — canlı kuralların KATALOĞU, lot seviyeleri ve "hangi sinyal açıldı" duyurusu.

Her canlı kural (C3b, ORB×VIX, FR-15 çekiç, CAPREV, KSG) burada tek satırla tanımlıdır: ad, geçmiş isabet oranı, ortalama
getiri, SL/TP, işlem sıklığı, lot, magic. İşlem açıldığında `announce_open()` ekrana (konsol log'u + demo_bot.log) şunu basar:

    ╔══ SİNYAL AÇILDI ═══ C3b — NDX RSI2 geri dönüşü ═══
    ║ GEÇMİŞ BAŞARI: isabet %78,1 (n 155) · ort +65 bp/işlem · sınıf A
    ║ NAS100 BUY 2.0 lot @ ... SL ... TP ...

LOT SEVİYELERİ (kanıt sınıfına göre; kullanıcı kararı 2026-11-08). Her biri `config` içinde `getattr(config, <lot_key>, varsayılan)`
ile ezilebilir (kutuda config.py gitignore'da → varsayılan BURADA):
    C3b 2.0  ·  CAPREV 1.0 (NDX 0.4, KQ-08)  ·  ORB×VIX 0.75  ·  FR-15 çekiç 0.5 (her endekste)  ·  KSG 0.5 (NAS100, gece)
    AYSONU son seans 1.0 · AYSONU ay başı 0.75 (NAS100; US500 aynı nominal) — 2026-11-12
    XAU 1h yeni tepe 0.05 (XAUUSD) — 2026-11-12
Aynı sembolde bu ailelerin toplam açık lotu `RULE_MAX_LOTS_PER_SYMBOL` (varsayılan 4.5) üstüne çıkamaz (yoğunlaşma freni).

Kapatma bayrakları (config): C3B_LIVE, ORB_VIX_LIVE, CEKIC_LIVE, CAPREV_LIVE, KSG_LIVE, AYSONU_SON_LIVE, AYSONU_E2_LIVE, XAU_R0B_LIVE, SOMA_E4X3_LIVE, SOMA_E2_XAU_LIVE, SOMA_E2_NDX_LIVE, XAU_TDA_LIVE — hepsi varsayılan True (LIVE_TRADING da True olmalı).
"""
from __future__ import annotations

import math

import json
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVENTS_JSONL = HERE / "kural_canli_olaylar.jsonl"

MAX_LOTS_PER_SYMBOL_DEFAULT = 4.5          # C3b 2.0 + CAPREV 1.0 + ORB 0.75 + FR-15 0.5 = 4.25 < 4.5 (KSG gece açıkken CAPREV/ORB kapalı: en çok 2.0+0.5+0.5)

# Başka kapsamların magic ofsetleri — katalog kuralı bunları KULLANAMAZ (test_xau_tda_live.test_katalog denetler):
# +1 CHREV, +2 VIXREG, +3 reflex, +4 DAYCOMBO, +5 USOIL breakout, +6 REENTRY, +15 FX VIXREG,
# +20 claude_decider (claude_decider/execute_mt5.py DECIDER_MAGIC = 52890989).
RESERVED_MAGIC_OFFSETS = frozenset({1, 2, 3, 4, 5, 6, 15, 20})
#: Katalog emirlerinin yorum öneki (buy/sell). Decider "CDEC" ile başlar → eski ortak magic'te sahip ayrımı buradan.
RULE_COMMENT_PREFIX = "fxs"

# id → tanım. magic_offset: config.MAGIC_NUMBER + offset (RESERVED_MAGIC_OFFSETS dışında).
# legacy_magic_offsets: kuralın ESKİ ofsetleri — o ofsette hâlâ açık, bu katalogca (yorum "fxs") açılmış pozisyonlar
# kuralın sayılmaya devam eder (geçiş; ör. XAU_TDA 2026-11-28'e kadar decider'la aynı +20'yi kullanıyordu).
RULES: dict[str, dict] = {
    "C3B": {
        "ad": "C3b — NDX RSI2 geri dönüşü", "kisa": "C3B", "sinif": "A", "magic_offset": 8,
        "lot_key": "C3B_LIVE_LOT", "lot": 2.0, "live_key": "C3B_LIVE",
        "isabet": "%78,1", "n": 155, "ort": "+65 bp/işlem", "tutus": "≈1,6 gün (en fazla 5 gün)",
        "sl": "yok (acil durum SL %10 — geçmişteki en kötü işlem −%6,8)", "tp": "yok; ilk yükselen 15:30 ET fiyatında çık (giriş 16:00)",
        "siklik": "≈ 1,2 işlem/ay (yılda ≈ 15)",
        "kanit": "go_live_cards/ndx_c3b_rsi2_upexit.json (6/6; kör US500/US30/US2000/GER40 pozitif); Dukascopy 1m 2018-26 n 132 +68 bp; "
                 "vade haftasında yarım lot (C3B_OPEX_HALF); 2026-11-24: giriş 16:00 ET (C3B_ENTRY_1600) + K1 dozu "
                 "stres∧derin 3.0 / diğer 1.0 lot (C3B_DOSE_K1; research/c3b_derin_20261124)",
    },
    "CAPREV": {
        "ad": "CAPREV — kapitülasyon alımı (NDX + DAX)", "kisa": "CAPREV", "sinif": "B+", "magic_offset": 7,
        "lot_key": "CAPREV_LIVE_LOT", "lot": 1.0, "live_key": "CAPREV_LIVE",
        "isabet": "%55,3", "n": 161, "ort": "+0,22 R/işlem", "tutus": "aynı gün (seans kapanışı)",
        "sl": "1× günlük oynaklık", "tp": "yok; seans kapanışında çık",
        "siklik": "≈ 1,3 işlem/ay (yılda ≈ 16)",
        "kanit": "go_live_cards/caprev_portfoy.json (6/6)",
    },
    "ORBVIX": {
        "ad": "ORB × VIX — NDX açılış aralığı kırılımı (VIX≥18,4)", "kisa": "ORBVIX", "sinif": "B", "magic_offset": 9,
        "lot_key": "ORB_VIX_LIVE_LOT", "lot": 0.75, "live_key": "ORB_VIX_LIVE",
        "isabet": "%39,8", "n": 741, "ort": "+0,199 R/işlem (TP 3R; 2R'de +0,101)", "tutus": "aynı gün (15:55 ET'ye kadar)",
        "sl": "açılış aralığı ortası", "tp": "3R (2026-11-16'dan beri; önce 2R)",
        "siklik": "≈ 7 işlem/ay (VIX ≥ 18,4 günlerinde)",
        "kanit": "go_live_cards/ndx_orb_vix_tp3.json (Dukascopy 1m 2018-26, 6/6, 9/9 yıl artı; research/ndx_10y_1m_20261116)",
    },
    "CEKIC": {
        "ad": "FR-15 — teyitli çekiç (1h alt fitil)", "kisa": "CEKIC", "sinif": "B", "magic_offset": 10,
        "lot_key": "CEKIC_LIVE_LOT", "lot": 0.5, "live_key": "CEKIC_LIVE",
        "isabet": "≈%26–30 (FR-10 ölçümü; bu kuralın kendi isabeti kayıtlı değil)", "n": 3969, "ort": "+0,07 R/işlem (swap sonrası)",
        "tutus": "en fazla 24 saat", "sl": "çekiç dibi", "tp": "5R",
        "siklik": "endeks başına ≈ 7–8/ay (iki endeks ≈ 15/ay, ≈ 3–4/hafta)",
        "kanit": "go_live_cards/teyitli_cekic_1h.json (yerel 10/10 set artı; MT5 havuz +0,085R P 0,98)",
    },
    "KSG": {
        "ad": "KSG — kapanış saati gecesi (NAS100)", "kisa": "KSG", "sinif": "C+", "magic_offset": 11,
        "lot_key": "KSG_LIVE_LOT", "lot": 0.5, "live_key": "KSG_LIVE",
        "isabet": "%56,0", "n": 1039, "ort": "+7,0 bp/gece net (karşı kol −6,1)", "tutus": "gece (16:00 → ertesi 09:30 ET)",
        "sl": "yok (acil durum SL %7 — araştırmada giriş sonrası en kötü seyir −%6,1, net −%4,0)", "tp": "yok; ertesi işlem günü 09:30 ET'de çık",
        "siklik": "≈ 10 işlem/ay (yılda ≈ 123)",
        "kanit": "go_live_cards/ndx_ksg_gece.json (6/6; C+: 2018-19 eksi, 2020→ 7/7 yıl; durdurma: n=60'ta ort<0); "
                 "dünkü VIX ≥ 25'te çift lot (KSG_VIX25_DOUBLE); vadeye 0–2 işlem günü kala açılmaz (KSG_OPEX_VETO, GX-06); "
                 "gölge: ksg_shadow.py (sabah kurtarma KZ-02, 18:30 ekleme KZ-03, olay öncesi gece OG-01)",
    },
    # 2026-11-12 kullanıcı kararı: ay sonu dengeleme akışı CANLI (aysonu_live.py). NAS100 lotu burada; US500 aynı nominal (parite).
    "AYSONU_SON": {
        "ad": "AY SONU son seans — fon dengeleme akışı (NAS100 + US500)", "kisa": "AYSSON", "sinif": "B", "magic_offset": 12,
        "lot_key": "AYSONU_SON_LIVE_LOT", "lot": 1.0, "live_key": "AYSONU_SON_LIVE",
        "isabet": "%55 NAS100 / %70 US500 (broker 2018-26)", "n": 204,
        "ort": "+38 bp NAS100 / +44 bp US500 (broker); ETF 2002-26 +24 bp P 1,00",
        "tutus": "aynı gün 09:30 → 16:00 ET (ayın son işlem günü)",
        "sl": "yok (acil durum SL %4 — en kötü seyir −%2,3)", "tp": "yok; 16:00 ET'de çık",
        "siklik": "≈ 8–9 işlem/yıl (ayda en çok 1; |Δ| < %2 olan ay yok)",
        "kanit": "go_live_cards/qs06_son_seans.json (6/6; 2014-26 +31 bp t 4,0)",
    },
    "AYSONU_E2": {
        "ad": "AY BAŞI uzun — dengeleme sonrası geri tepme (NAS100 + US500)", "kisa": "AYSE2", "sinif": "B", "magic_offset": 13,
        "lot_key": "AYSONU_E2_LIVE_LOT", "lot": 0.75, "live_key": "AYSONU_E2_LIVE",
        "isabet": "%61 broker NAS100 / %71 QQQ", "n": 123, "ort": "+56 bp broker NAS100; QQQ 2002-26 +70 bp",
        "tutus": "3 işlem günü (D 16:30 → D+3 16:30 ET)",
        "sl": "yok (acil durum SL %8 — en kötü seyir −%6,5)", "tp": "yok; 3. işlem günü 16:30 ET'de çık",
        "siklik": "≈ 5 işlem/yıl (yalnız ay hisse lehine ≥ %2 kapandıysa)",
        "kanit": "go_live_cards/qs04_e2_ay_basi_uzun.json + qs04_ay_sonu_dongusu.json (döngü 6/6)",
    },
    # 2026-11-12 kullanıcı kararı: XAU 1h yeni tepe (R0B_G1 + S2) CANLI (xau_r0b_live.py); gölge xau_shadow.py yan yana sürer.
    # Lot 0.05 = 5 ons ≈ 20 bin $ nominal (NAS100 1 lot mertebesi); stop 1,5×ATR_H1 ≈ 24 $ → işlem başı risk ≈ 120 $.
    "XAU_R0B": {
        "ad": "XAU 1h yeni 20 mum tepesi AL (+ dün > %1 ise atla)", "kisa": "XAUR0B", "sinif": "B+", "magic_offset": 14,
        "lot_key": "XAU_R0B_LIVE_LOT", "lot": 0.05, "live_key": "XAU_R0B_LIVE",
        "isabet": "%36,3", "n": 3259, "ort": "+0,109 R/işlem (Dukascopy 2008-26, tek pozisyon)",
        "tutus": "en fazla 20 saatlik bar (≈1 gün)", "sl": "1,5 × ATR14(H1)", "tp": "yok; 20. bar kapanışı / Cuma 16:50 NY",
        "siklik": "≈ 3,4 işlem/hafta (≈ 14–15/ay)",
        "kanit": "MK-06 kart 10/10 (research/decider_xau_tpsl_20261015/mekanik) + MK-13 S2 (A); uyarı: sürüklenme-üstü fark seçim "
                 "düzeltmesinden geçmiyor (p_sel 0,47), gölge ileri n 6; durdurma n=60'ta ort R<0",
    },
    # 2026-11-19 kullanıcı kararı: korku gecesi paketi K1-T30 + OPEX vetosu + XP CANLI (korku_live.py). Sayılar kart ndx_korku_t30_paket.json.
    "KORKU": {
        "ad": "KORKU GECESİ — K1-T30 + OPEX vetosu + XP (NAS100)", "kisa": "KORKU", "sinif": "B", "magic_offset": 16,
        "lot_key": "KORKU_LIVE_LOT", "lot": 0.75, "live_key": "KORKU_LIVE",
        "isabet": "%77", "n": 324, "ort": "+74 bp/işlem (Dukascopy NDX 1m 2018-26; MT5 NAS100 n 309 +74 bp)",
        "tutus": "ort. 1,5 işlem günü (en fazla 5)",
        "sl": "yok (acil durum SL %13 — en derin seyir −%11,9, 2025-04-03)", "tp": "yok; ilk yükselen 16:00 ET fiyatında çık (XP)",
        "siklik": "≈ 36 işlem/yıl (≈ 3/ay); vadeye 0–2 işlem günü kala açılmaz",
        "dusus": "ort −155 bp, medyan −96 bp; kazananlarda ort −95 / kaybedenlerde −355 bp; işlemlerin %48'i ≥ 100 bp, %27'si ≥ 200 bp, "
                 "%6'sı ≥ 500 bp aşağı iner; en derin %10 ≤ −358 bp, en derin −1.188 bp (2025-04-03); dip medyan 18 saat sonra; "
                 "en kötü net −783 bp",
        "kanit": "go_live_cards/ndx_korku_t30_paket.json (6/6, 9/9 yıl artı; MT5 6/6); research/korku_evren_20261119 EV-01; "
                 "durdurma n=40'ta ort < 0",
    },
    # 2026-11-23 kullanıcı kararı ("canlıya al direk"): Soma PureGold çözümlemesinden türeyen üç kural CANLI (research/soma_cozum_20261122,
    # SC-13 → SC-19; kart penceresi son 4 yıl — kullanıcı ölçütü). Lot: XAU 0.05 (stop 1×ATR_H1 ≈ 15–20 $ → işlem başı ≈ 80–100 $),
    # NAS100 0.5 (stop ≈ 60–100 puan → ≈ 30–50 $). Durdurma: kural başına canlı n=60'ta ort R < 0.
    "SOMA_E4X3": {
        "ad": "SOMA E4X3 — XAU trend içi yeni gün tepesi + H4 kanal tavanı AL (modelsiz)", "kisa": "SOMAE4", "sinif": "C+",
        "magic_offset": 17, "lot_key": "SOMA_E4X3_LIVE_LOT", "lot": 0.05, "live_key": "SOMA_E4X3_LIVE",
        "isabet": "%37,5", "n": 421, "ort": "+0,20 R/işlem (son 4 yıl; rastgele alışa +6,5 bp, P 0,99)",
        "tutus": "480 dk", "sl": "1 × ATR14(H1)", "tp": "yok; 480 dk zaman çıkışı / Cuma 16:50 NY",
        "siklik": "≈ 2 işlem/hafta (günde en çok 1)",
        "kanit": "go_live_cards/soma_e4x3_xau.json (6/6; 2023–26 her yıl artı, 2018–22 karışık); SC-19c canlı kod paritesi 494/494",
    },
    "SOMA_E2_XAU": {
        "ad": "SOMA E2X3 — Soma klon modeli AL (XAUUSD)", "kisa": "SOMAE2X", "sinif": "C+",
        "magic_offset": 18, "lot_key": "SOMA_E2_XAU_LIVE_LOT", "lot": 0.05, "live_key": "SOMA_E2_XAU_LIVE",
        "isabet": "%39,7", "n": 945, "ort": "+0,27 R/işlem (son 4 yıl; tek pozisyon +0,28 R)",
        "tutus": "480 dk", "sl": "1 × ATR14(H1)", "tp": "yok; 480 dk zaman çıkışı / Cuma 16:50 NY",
        "siklik": "≈ 4–5 sinyal/hafta (tek pozisyonla ≈ 1,5/hafta)",
        "kanit": "go_live_cards/soma_e2x3_xau.json (6/6; 2025 model eğitimiyle kısmen çakışır); SC-19b parite skor korelasyonu 1,0",
    },
    "SOMA_E2_NDX": {
        "ad": "SOMA E2X3 — Soma klon modeli AL (NAS100, dondurulmuş taşıma)", "kisa": "SOMAE2N", "sinif": "B",
        "magic_offset": 19, "lot_key": "SOMA_E2_NDX_LIVE_LOT", "lot": 0.5, "live_key": "SOMA_E2_NDX_LIVE",
        "isabet": "%42,1", "n": 589, "ort": "+0,27 R/işlem (son 4 yıl; rastgele alışa +7,8 bp, P 0,98; tek pozisyon +0,19 R)",
        "tutus": "480 dk", "sl": "1 × ATR14(H1); +1R'de girişe çekilir (başabaş, 2026-11-24)", "tp": "yok; 480 dk zaman çıkışı / Cuma 16:50 NY",
        "siklik": "≈ 3 sinyal/hafta (tek pozisyonla ≈ 1/hafta)",
        "kanit": "go_live_cards/soma_e2x3_ndx.json (6/6; Dukascopy NDX 2018–26 dokuz yılın dokuzu artı); SC-19b parite 1,0; "
                 "başabaş go_live_cards/soma_e2x3_ndx_be1.json (SC-20 DOĞRULAMA B: 567→786 puan/yıl, Sharpe 0,60→0,96)",
    },
    "XAU_TDA": {
        "ad": "XAU TREND-DURAKLAMA AL — My AI Gold davranışından türetilip geliştirildi (MG-4 G0)", "kisa": "XAUTDA", "sinif": "B",
        # 2026-11-28: +20 → +21. +20 claude_decider'ın magic'iydi (52890989): TDA decider'ın XAU pozisyonlarını kendi
        # sanıp 4.000 dk çıkışı/kilit uygulayabiliyor, decider açık TDA'yı görünce XAU'da işlem açmıyordu; bot_trades'te
        # iki kaynak ayrılamıyordu. +20'de kalan eski TDA pozisyonları yorum önekiyle tanınır (legacy_magic_offsets).
        "magic_offset": 21, "legacy_magic_offsets": (20,), "lot_key": "XAU_TDA_LIVE_LOT", "lot": 0.05, "live_key": "XAU_TDA_LIVE",
        "isabet": "%76", "n": 308, "ort": "+0,096 R/işlem (TEST 2022–26/05; 2022–26 her yıl artı; plaseboya +0,062 R, P 0,95)",
        "tutus": "TP/SL/kilit; en çok 4.000 dk", "sl": "−94,7 bp (≈ −40 $ @4.000); +38,2 bp görünce +37,9 bp'ye kilit",
        "tp": "+59,2 bp (≈ +25 $)", "siklik": "≈ 6 işlem/ay (saat başı, 07/08/12/15/20/22 UTC)",
        "kanit": "go_live_cards/xau_trend_duraklama_al.json (6/6); canlı kod paritesi 11.761/11.761 saat başı; KASA 2010–17 doğrulaması YAPILMADI (kullanıcı kararı)",
    },
    # 2026-12-07 kullanıcı kararı ("direk canliya bagla"): XU-01..05 20 bağımsız ≥%70 WR 6/6 XAUUSD stratejisi CANLI (xau_xu20_live.py).
    # Magic ofsetleri +22..+41 (52890991..52891010; RESERVED dışı). Eşit-dolar riskli lot: dar SL (0,8–1,2×D1_ATR) 0,02 lot, geniş SL 0,01 lot.
    # TP = 0,90R (evrensel fizik tavanı; 3/3 çağda iyileşme, 20/20 6/6 kart, TEST WR %74,8 +240,37R PF 1,61 Sharpe 2,77, KASA +19,9R).
    # Master kapatma: config.XAU_XU20_LIVE = False · Strateji bazlı kapatma: config.<RULE>_LIVE = False.
    "XU_DON20_D1": {
        "ad": "XU-01 D1 Donchian-20 Kırılım + Kâr Kilidi (XAUUSD)", "kisa": "XUDON20", "sinif": "B+", "magic_offset": 22,
        "lot_key": "XU_DON20_D1_LIVE_LOT", "lot": 0.01, "live_key": "XU_DON20_D1_LIVE",
        "isabet": "%78,3", "n": 83, "ort": "+0,144 R (TP 0,90R)", "tutus": "en çok 168 saat (7g)",
        "sl": "1,50 × D1_ATR14 (+0,42R→+0,36R kilit)", "tp": "0,90 R", "siklik": "≈ 1,4/ay",
        "kanit": "go_live_cards/xau_don20_kilit_d1.json (6/6; XU-01..05 adli denetim 60/60; KASA +0,035R)",
    },
    "XU_H1_SQZ": {
        "ad": "XU-02 H1 Volatilite Sıkışması + D1-ATR Kilit (XAUUSD)", "kisa": "XUH1SQZ", "sinif": "B", "magic_offset": 23,
        "lot_key": "XU_H1_SQZ_LIVE_LOT", "lot": 0.02, "live_key": "XU_H1_SQZ_LIVE",
        "isabet": "%71,5", "n": 172, "ort": "+0,071 R (TP 0,90R)", "tutus": "en çok 48 saat",
        "sl": "0,80 × D1_ATR14 (+0,42R→+0,36R kilit)", "tp": "0,90 R", "siklik": "≈ 3,0/ay",
        "kanit": "go_live_cards/xau_h1_sqz_d1atr_kilit.json (6/6; CME 1h +0,058R; Pepperstone +0,203R)",
    },
    "XU_NR7_D1": {
        "ad": "XU-03 D1 NR7 Dar Gün Sıkışması + Kâr Kilidi (XAUUSD)", "kisa": "XUNR7D1", "sinif": "B", "magic_offset": 24,
        "lot_key": "XU_NR7_D1_LIVE_LOT", "lot": 0.01, "live_key": "XU_NR7_D1_LIVE",
        "isabet": "%74,6", "n": 63, "ort": "+0,112 R (TP 0,90R)", "tutus": "en çok 336 saat (14g)",
        "sl": "2,50 × D1_ATR14 (+0,35R→+0,30R kilit)", "tp": "0,90 R", "siklik": "≈ 1,1/ay",
        "kanit": "go_live_cards/xau_d1_nr7_kilit.json (6/6; NYSE GLD 22y n=264 %73,1 P=0,988; KASA +0,021R)",
    },
    "XU_H4_SQZ": {
        "ad": "XU-04 H4 Sıkışma + Hacim Kuruması (XAUUSD)", "kisa": "XUH4SQZ", "sinif": "B+", "magic_offset": 25,
        "lot_key": "XU_H4_SQZ_LIVE_LOT", "lot": 0.01, "live_key": "XU_H4_SQZ_LIVE",
        "isabet": "%68,8 (CME %75,6)", "n": 64, "ort": "+0,151 R (TP 0,90R)", "tutus": "en çok 96 saat",
        "sl": "1,50 × D1_ATR14 (+0,36R→+0,32R kilit)", "tp": "0,90 R", "siklik": "≈ 1,1/ay",
        "kanit": "go_live_cards/xau_h4_sqz_vdry_kilit.json (6/6; CME GC=F 4h %75,6 PF 4,19 P=1,000)",
    },
    "XU_DXY_H1": {
        "ad": "XU-05 H1 DXY Gizli Altın Gücü (XAUUSD)", "kisa": "XUDXYH1", "sinif": "B+", "magic_offset": 26,
        "lot_key": "XU_DXY_H1_LIVE_LOT", "lot": 0.02, "live_key": "XU_DXY_H1_LIVE",
        "isabet": "%70,5", "n": 349, "ort": "+0,081 R (TP 0,90R)", "tutus": "en çok 48 saat",
        "sl": "1,00 × D1_ATR14 (+0,35R→+0,30R kilit)", "tp": "0,90 R", "siklik": "≈ 6,0/ay",
        "kanit": "go_live_cards/xau_dxy_hidden_h1.json (6/6; 5/5 yıl+; +24s ekstra gecikmede %71,0 WR P=0,998)",
    },
    "XU_CHOP_H6": {
        "ad": "XU-06 H6 Choppiness Kırılımı (XAUUSD)", "kisa": "XUCHOP6", "sinif": "B+", "magic_offset": 27,
        "lot_key": "XU_CHOP_H6_LIVE_LOT", "lot": 0.01, "live_key": "XU_CHOP_H6_LIVE",
        "isabet": "%85,7", "n": 49, "ort": "+0,202 R (TP 0,90R)", "tutus": "en çok 120 saat",
        "sl": "1,30 × D1_ATR14 (+0,35R→+0,30R kilit)", "tp": "0,90 R", "siklik": "≈ 0,8/ay",
        "kanit": "go_live_cards/xau_chop_brk_h6.json (6/6; CME GC=F 6h %84,6 PF 3,84; 4/4 son yıl+)",
    },
    "XU_TTM_H8": {
        "ad": "XU-07 H8 TTM Squeeze + Yükselen Momentum (XAUUSD)", "kisa": "XUTTMH8", "sinif": "B+", "magic_offset": 28,
        "lot_key": "XU_TTM_H8_LIVE_LOT", "lot": 0.01, "live_key": "XU_TTM_H8_LIVE",
        "isabet": "%77,8", "n": 72, "ort": "+0,153 R (TP 0,90R)", "tutus": "en çok 120 saat",
        "sl": "1,40 × D1_ATR14 (+0,35R→+0,30R kilit)", "tp": "0,90 R", "siklik": "≈ 1,2/ay",
        "kanit": "go_live_cards/xau_ttm_sqz_h8.json (6/6; KASA ayı +0,247R PF 3,05; CME 8h %76,9)",
    },
    "XU_PREHOL2_D1": {
        "ad": "XU-08 D1 ABD Tatil Öncesi T-2 Akışı (XAUUSD)", "kisa": "XUPREHL", "sinif": "B+", "magic_offset": 29,
        "lot_key": "XU_PREHOL2_D1_LIVE_LOT", "lot": 0.01, "live_key": "XU_PREHOL2_D1_LIVE",
        "isabet": "%73,9", "n": 46, "ort": "+0,130 R (TP 0,90R)", "tutus": "en çok 120 saat",
        "sl": "1,50 × D1_ATR14 (+0,30R→+0,25R kilit)", "tp": "0,90 R", "siklik": "≈ 0,8/ay",
        "kanit": "go_live_cards/xau_prehol2_all_d1.json (6/6; 0 gösterge; NYSE GLD 22y P=0,9975; KASA +0,090R)",
    },
    "XU_HL3_H8": {
        "ad": "XU-09 H8 3-Bar Yükselen Dip Merdiveni (XAUUSD)", "kisa": "XUHL3H8", "sinif": "B+", "magic_offset": 30,
        "lot_key": "XU_HL3_H8_LIVE_LOT", "lot": 0.01, "live_key": "XU_HL3_H8_LIVE",
        "isabet": "%75,4", "n": 244, "ort": "+0,119 R (TP 0,90R)", "tutus": "en çok 120 saat",
        "sl": "1,40 × D1_ATR14 (+0,35R→+0,30R kilit)", "tp": "0,90 R", "siklik": "≈ 4,2/ay",
        "kanit": "go_live_cards/xau_hl3_ladder_h8.json (6/6; CME GC=F 8h %80,6 3/3 yıl; FDR q=0,012)",
    },
    "XU_SEASON_D1": {
        "ad": "XU-10 D1 Fiziksel Altın Mevsimselliği (XAUUSD)", "kisa": "XUSEAS", "sinif": "B+", "magic_offset": 31,
        "lot_key": "XU_SEASON_D1_LIVE_LOT", "lot": 0.01, "live_key": "XU_SEASON_D1_LIVE",
        "isabet": "%83,0", "n": 59, "ort": "+0,147 R (TP 0,90R)", "tutus": "en çok 168 saat",
        "sl": "1,80 × D1_ATR14 (+0,35R→+0,30R kilit)", "tp": "0,90 R", "siklik": "≈ 1,0/ay",
        "kanit": "go_live_cards/xau_season_phys_d1.json (6/6; NYSE GLD 22y n=216 P=0,998; KASA +0,055R)",
    },
    "XU_BTC_H6": {
        "ad": "XU-11 H6 BTC Likidite Dalgası + Altın İtkisi (XAUUSD)", "kisa": "XUBTCH6", "sinif": "B+", "magic_offset": 32,
        "lot_key": "XU_BTC_H6_LIVE_LOT", "lot": 0.01, "live_key": "XU_BTC_H6_LIVE",
        "isabet": "%76,9", "n": 104, "ort": "+0,102 R (TP 0,90R)", "tutus": "en çok 120 saat",
        "sl": "1,30 × D1_ATR14 (+0,35R→+0,30R kilit)", "tp": "0,90 R", "siklik": "≈ 1,8/ay",
        "kanit": "go_live_cards/xau_btc_liq_h6.json (6/6; 2026 ayı +0,24R; tam 00:00 UTC +24s %100 aynı)",
    },
    "XU_STPULL_D1": {
        "ad": "XU-12 D1 Supertrend İçi Geri-Çekilme Dönüşü (XAUUSD)", "kisa": "XUSTPL", "sinif": "B+", "magic_offset": 33,
        "lot_key": "XU_STPULL_D1_LIVE_LOT", "lot": 0.01, "live_key": "XU_STPULL_D1_LIVE",
        "isabet": "%84,9", "n": 66, "ort": "+0,163 R (TP 0,90R)", "tutus": "en çok 168 saat",
        "sl": "1,80 × D1_ATR14 (+0,35R→+0,30R kilit)", "tp": "0,90 R", "siklik": "≈ 1,1/ay",
        "kanit": "go_live_cards/xau_stpull_d1.json (6/6; PF 2,94; 3 kriz epizodunda pozitif; FDR q=0,012)",
    },
    "XU_SHRINK3_H6": {
        "ad": "XU-13 H6 3-Bar Kademeli Daralma Kırılımı (XAUUSD)", "kisa": "XUSHRK6", "sinif": "B+", "magic_offset": 34,
        "lot_key": "XU_SHRINK3_H6_LIVE_LOT", "lot": 0.01, "live_key": "XU_SHRINK3_H6_LIVE",
        "isabet": "%74,0", "n": 127, "ort": "+0,080 R (TP 0,90R)", "tutus": "en çok 120 saat",
        "sl": "1,30 × D1_ATR14 (+0,35R→+0,30R kilit)", "tp": "0,90 R", "siklik": "≈ 2,2/ay",
        "kanit": "go_live_cards/xau_shrink3_h6.json (6/6; CME GC=F 6h %81,0 PF 2,42 P=0,999 3/3 yıl)",
    },
    "XU_PWH_RB85": {
        "ad": "XU-14 RB85 Olay-Saati Range Bar Önceki Hafta Zirvesi (XAUUSD)", "kisa": "XUPWHRB", "sinif": "B+", "magic_offset": 35,
        "lot_key": "XU_PWH_RB85_LIVE_LOT", "lot": 0.01, "live_key": "XU_PWH_RB85_LIVE",
        "isabet": "%75,8", "n": 95, "ort": "+0,077 R (TP 0,90R)", "tutus": "en çok 120 saat",
        "sl": "1,40 × D1_ATR14 (+0,35R→+0,30R kilit)", "tp": "0,90 R", "siklik": "≈ 1,6/ay",
        "kanit": "go_live_cards/xau_pwh_rb85.json (6/6; 3 kriz epizodunun 3'ünde de pozitif +2,30R; KASA +0,064R)",
    },
    "XU_ATRP20_D1": {
        "ad": "XU-15 D1 En Düşük %20 ATR Sıkışması + İtki (XAUUSD)", "kisa": "XUATR20", "sinif": "B", "magic_offset": 36,
        "lot_key": "XU_ATRP20_D1_LIVE_LOT", "lot": 0.01, "live_key": "XU_ATRP20_D1_LIVE",
        "isabet": "%77,5", "n": 49, "ort": "+0,110 R (TP 0,90R)", "tutus": "en çok 168 saat",
        "sl": "1,80 × D1_ATR14 (+0,35R→+0,30R kilit)", "tp": "0,90 R", "siklik": "≈ 0,8/ay",
        "kanit": "go_live_cards/xau_atrp20_d1.json (6/6; 2026 ayı +0,44R; KASA +0,051R; GLD P=0,952)",
    },
    "XU_STOCH_H6": {
        "ad": "XU-16 H6 Slow Stochastic <40 Dönüşü (XAUUSD)", "kisa": "XUSTCH6", "sinif": "B", "magic_offset": 37,
        "lot_key": "XU_STOCH_H6_LIVE_LOT", "lot": 0.01, "live_key": "XU_STOCH_H6_LIVE",
        "isabet": "%72,5", "n": 167, "ort": "+0,058 R (TP 0,90R)", "tutus": "en çok 120 saat",
        "sl": "1,30 × D1_ATR14 (+0,35R→+0,30R kilit)", "tp": "0,90 R", "siklik": "≈ 2,9/ay",
        "kanit": "go_live_cards/xau_stoch_h6.json (6/6; 16y n=418; CME GC=F 6h %72,2; max|ρ|=0,17)",
    },
    "XU_CHOP_VB4": {
        "ad": "XU-17 VB4 Olay-Saati Göreli Hacim Çubuğu Choppiness (XAUUSD)", "kisa": "XUCHPVB", "sinif": "B+", "magic_offset": 38,
        "lot_key": "XU_CHOP_VB4_LIVE_LOT", "lot": 0.02, "live_key": "XU_CHOP_VB4_LIVE",
        "isabet": "%78,8", "n": 66, "ort": "+0,140 R (TP 0,90R)", "tutus": "en çok 96 saat",
        "sl": "1,20 × D1_ATR14 (+0,35R→+0,30R kilit)", "tp": "0,90 R", "siklik": "≈ 1,1/ay",
        "kanit": "go_live_cards/xau_chop_vb4.json (6/6; CME GC=F gerçek hacim VB4 %88,0 PF 2,61; KASA +0,047R)",
    },
    "XU_FLAG1_H4": {
        "ad": "XU-18 H4 1-Bar Sessiz Bull-Flag Dinlenmesi (XAUUSD)", "kisa": "XUFLG4", "sinif": "B+", "magic_offset": 39,
        "lot_key": "XU_FLAG1_H4_LIVE_LOT", "lot": 0.02, "live_key": "XU_FLAG1_H4_LIVE",
        "isabet": "%72,2", "n": 227, "ort": "+0,079 R (TP 0,90R)", "tutus": "en çok 96 saat",
        "sl": "1,20 × D1_ATR14 (+0,35R→+0,30R kilit)", "tp": "0,90 R", "siklik": "≈ 3,9/ay",
        "kanit": "go_live_cards/xau_flag1_h4.json (6/6; CME GC=F 4h n=104 %78,8 PF 2,03 P=1,000)",
    },
    "XU_ADXHGR_H8": {
        "ad": "XU-19 H8 Wilder ADX≥25 Holy-Grail Geri-Çekilme (XAUUSD)", "kisa": "XUADXH8", "sinif": "B+", "magic_offset": 40,
        "lot_key": "XU_ADXHGR_H8_LIVE_LOT", "lot": 0.01, "live_key": "XU_ADXHGR_H8_LIVE",
        "isabet": "%77,8", "n": 90, "ort": "+0,142 R (TP 0,90R)", "tutus": "en çok 120 saat",
        "sl": "1,40 × D1_ATR14 (+0,35R→+0,30R kilit)", "tp": "0,90 R", "siklik": "≈ 1,5/ay",
        "kanit": "go_live_cards/xau_adxhgr_h8.json (6/6; CME 8h %78,4 PF 2,31; KASA +0,066R; 9/9 plato %78–82)",
    },
    "XU_ELDER_RB85": {
        "ad": "XU-20 RB85 Range Bar Elder Impulse Yeşil Dönüş (XAUUSD)", "kisa": "XUELDRB", "sinif": "B+", "magic_offset": 41,
        "lot_key": "XU_ELDER_RB85_LIVE_LOT", "lot": 0.01, "live_key": "XU_ELDER_RB85_LIVE",
        "isabet": "%76,2", "n": 126, "ort": "+0,102 R (TP 0,90R)", "tutus": "en çok 120 saat",
        "sl": "1,40 × D1_ATR14 (+0,35R→+0,30R kilit)", "tp": "0,90 R", "siklik": "≈ 2,2/ay",
        "kanit": "go_live_cards/xau_elder_rb85.json (6/6; CME GC=F RB85 %84,2 PF 2,35 P=0,996; 4/4 son yıl+)",
    },
}


# ═════════════════════════ saf yardımcılar ═════════════════════════

def magic(config, rule_id: str) -> int:
    return int(getattr(config, "MAGIC_NUMBER", 52890969)) + RULES[rule_id]["magic_offset"]


def lot_of(config, rule_id: str) -> float:
    r = RULES[rule_id]
    return float(getattr(config, r["lot_key"], r["lot"]))


def is_enabled(config, rule_id: str) -> bool:
    r = RULES[rule_id]
    return bool(getattr(config, r["live_key"], True)) and bool(getattr(config, "LIVE_TRADING", False))


def rule_magics(config) -> set[int]:
    return {magic(config, k) for k in RULES}


def _is_rule_comment(pos) -> bool:
    return str(getattr(pos, "comment", "") or "").startswith(RULE_COMMENT_PREFIX)


def owns(config, rule_id: str, pos) -> bool:
    """pos bu kuralın mı? Güncel magic → evet; eski (legacy) magic → yalnız katalog yorumuyla açıldıysa."""
    base = int(getattr(config, "MAGIC_NUMBER", 52890969))
    if pos.magic == magic(config, rule_id):
        return True
    legacy = {base + o for o in RULES[rule_id].get("legacy_magic_offsets", ())}
    return pos.magic in legacy and _is_rule_comment(pos)


def owned_by_any_rule(config, pos) -> bool:
    return any(owns(config, k, pos) for k in RULES)


def banner(rule_id: str, line: str, extra: dict | None = None) -> list[str]:
    """İşlem açılış duyurusu satırları (log + stdout için)."""
    r = RULES[rule_id]
    out = [f"╔══ SİNYAL AÇILDI ═══ {r['ad']}",
           f"║ GEÇMİŞ BAŞARI: isabet {r['isabet']} (n {r['n']}) · ort {r['ort']} · sınıf {r['sinif']}",
           f"║ SL: {r['sl']} · TP: {r['tp']} · tutuş: {r['tutus']} · sıklık: {r['siklik']}"]
    if r.get("dusus"):                          # giriş sonrası geçmiş düşüş (MAE) — işlem açılınca "ne kadar aşağı gidebilir" bilgisi
        out.append(f"║ GİRİŞ SONRASI DÜŞÜŞ (geçmiş): {r['dusus']}")
    out.append(f"║ {line}")
    if extra:
        out.append("║ " + " · ".join(f"{k}={v}" for k, v in extra.items()))
    out.append("╚══ " + r["kanit"])
    return out


def announce_open(log, rule_id: str, line: str, extra: dict | None = None) -> None:
    """Kural adı + geçmiş başarı oranını log'a VE ekrana yaz; olay dosyasına ekle."""
    for ln in banner(rule_id, line, extra):
        log.info("%s", ln)                      # bot log'u konsola (ekran) ve demo_bot.log'a yazar
    append_event({"kind": "announce", "rule": rule_id, "line": line, **(extra or {})})


def save_json(path: Path, obj) -> None:
    """Durum dosyasını yaz: tmp+replace; OneDrive kilidi (WinError 5) olursa birkaç kez dene, olmazsa doğrudan yaz."""
    data = json.dumps(obj, ensure_ascii=False)
    tmp = path.with_suffix(".tmp")
    for _ in range(3):
        try:
            tmp.write_text(data, encoding="utf-8")
            tmp.replace(path)
            return
        except OSError:
            time.sleep(0.2)
    path.write_text(data, encoding="utf-8")


def append_event(rec: dict) -> None:
    try:
        with EVENTS_JSONL.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"ts": time.time(), **rec}, ensure_ascii=False) + "\n")
    except OSError:
        pass


def concentration_ok(mt5, config, symbol: str, new_lot: float) -> tuple[bool, float, float]:
    """(izin, açık lot, tavan): bu ailelerin AYNI sembolde toplam açık lotu tavanı aşmasın."""
    cap = float(getattr(config, "RULE_MAX_LOTS_PER_SYMBOL", MAX_LOTS_PER_SYMBOL_DEFAULT))
    open_lot = sum(float(p.volume) for p in (mt5.positions_get(symbol=symbol) or []) if owned_by_any_rule(config, p))
    return open_lot + new_lot <= cap + 1e-9, open_lot, cap


def open_positions(mt5, config, rule_id: str, symbol: str | None = None) -> list:
    pos = mt5.positions_get(symbol=symbol) if symbol else mt5.positions_get()
    return [p for p in (pos or []) if owns(config, rule_id, p)]


# ═════════════════════════ MT5 icra (ortak) ═════════════════════════

def normalize_lot(mt5, sym: str, lot: float) -> float:
    """Lotu sembolün volume_step'ine AŞAĞI yuvarla (riski aşma), volume_max'a kırp; min altındaysa 0.

    2026-11-30: ORB×VIX 0,75 lot NAS100'de (adım 0,1) 6/6 emirde retcode 10014 ile reddedildi —
    kural canlıya alındığından beri hiç işlem açmamıştı. Bilgi alınamazsa lot olduğu gibi döner.
    """
    try:
        info = mt5.symbol_info(sym)
        step, vmin, vmax = float(info.volume_step), float(info.volume_min), float(info.volume_max)
    except Exception:
        return lot
    if step <= 0:
        return lot
    n = math.floor(lot / step + 1e-9)
    out = min(round(n * step, 8), vmax)
    return out if out >= vmin - 1e-12 else 0.0


US_INDEX_SYMBOLS = ("NAS100", "US500", "US30", "US2000", "USTEC")
HALF_DAY_CLOSE_MIN = 13 * 60          # yarım günde NYSE 13:00 ET kapanır


def nyse_half_day(d) -> bool:
    """NYSE erken kapanış (13:00 ET) günleri: Şükran Günü ertesi Cuma, 24 Aralık ve 3 Temmuz (hafta içiyse).
    Tatil olan günler çağıranda önce elenir (ör. 2026-07-03 gözlenen tatil, 2027-12-24 tatil). Tek tanım —
    caprev_live.nyse_full_day de bunu kullanır (2026-11-30 incelemesi: 3 Temmuz eksikti)."""
    from datetime import date
    first = date(d.year, 11, 1)
    thanksgiving = first.toordinal() + (3 - first.weekday()) % 7 + 21
    if d.weekday() >= 5:
        return False
    return d.toordinal() == thanksgiving + 1 or (d.month == 12 and d.day == 24) or (d.month == 7 and d.day == 3)


def us_session_block(sym: str, now_utc: float | None = None) -> str | None:
    """ABD endeks CFD'sinde giriş yasağı nedeni (None = serbest). 2026-11-30: KSG Şükran'da 10018 ile reddedildi;
    takvim yalnız CAPREV/AYSONU/KORKU'daydı. NYSE tam tatil → giriş yok; yarım gün 13:00 ET sonrası → giriş yok."""
    if not any(sym.upper().startswith(x) for x in US_INDEX_SYMBOLS):
        return None
    import time as _t
    from datetime import datetime, timezone
    from zoneinfo import ZoneInfo
    import aysonu_live as ay
    et = datetime.fromtimestamp(now_utc if now_utc is not None else _t.time(), tz=timezone.utc).astimezone(ZoneInfo("America/New_York"))
    d = et.date()
    if d.year > ay.CAL_LAST_YEAR:
        return None                                   # takvim dışı: engelleme (aysonu zaten uyarı yazar)
    if d in ay.NYSE_HOLIDAYS:
        return f"NYSE tatili {d}"
    if nyse_half_day(d) and et.hour * 60 + et.minute >= HALF_DAY_CLOSE_MIN:
        return f"NYSE yarım gün {d} (13:00 ET sonrası)"
    return None


def _send(mt5, config, log, send_order, mk_comment, rule_id: str, sym: str, lot: float, price: float,
          sl: float, tp: float, tag: str, order_type):
    why = us_session_block(sym) if getattr(config, "KK_US_HOLIDAY_GUARD", True) else None
    if why:
        log.warning("%s %s: giriş atlandı — %s", rule_id, sym, why)
        append_event({"kind": "skip", "rule": rule_id, "reason": why, "market": sym})
        return False, 0, None
    vol = normalize_lot(mt5, sym, lot)
    if vol != lot:
        log.warning("%s %s: lot %.4g → %.4g (sembol lot adımı)", rule_id, sym, lot, vol)
    if vol <= 0:
        log.error("%s %s: lot %.4g sembolün en küçük lotunun altında — emir gönderilmedi", rule_id, sym, lot)
        return False, 0, None
    req = {"action": mt5.TRADE_ACTION_DEAL, "symbol": sym, "volume": vol, "type": order_type,
           "price": price, "sl": sl, "tp": tp, "deviation": config.DEVIATION_POINTS, "magic": magic(config, rule_id),
           "comment": mk_comment("fxs ", tag), "type_time": mt5.ORDER_TIME_GTC}
    res = send_order(req, sym)
    ok = res is not None and res.retcode == mt5.TRADE_RETCODE_DONE
    if not ok:
        log.error("%s %s: emir reddedildi retcode=%s (lot %.4g)", rule_id, sym, getattr(res, "retcode", None), vol)
    return ok, int(getattr(res, "order", 0)) if ok else 0, getattr(res, "retcode", None)


def buy(mt5, config, log, send_order, mk_comment, rule_id: str, sym: str, lot: float, ask: float,
        sl: float, tp: float, tag: str):
    """Market BUY. (ok, ticket, retcode). SL/TP 0.0 = yok. Lot sembol adımına aşağı yuvarlanır."""
    return _send(mt5, config, log, send_order, mk_comment, rule_id, sym, lot, ask, sl, tp, tag, mt5.ORDER_TYPE_BUY)


def sell(mt5, config, log, send_order, mk_comment, rule_id: str, sym: str, lot: float, bid: float,
         sl: float, tp: float, tag: str):
    """Market SELL (açığa satış). (ok, ticket, retcode). SL/TP 0.0 = yok. 2026-11-12: AYSONU son seans iki yönlü."""
    return _send(mt5, config, log, send_order, mk_comment, rule_id, sym, lot, bid, sl, tp, tag, mt5.ORDER_TYPE_SELL)


def _is_short(mt5, pos) -> bool:
    """pos SELL pozisyonu mu? MT5: POSITION_TYPE_BUY=0, POSITION_TYPE_SELL=1. Alan yoksa BUY sayılır (eski davranış)."""
    return int(getattr(pos, "type", 0)) == int(getattr(mt5, "POSITION_TYPE_SELL", 1))


def close(mt5, config, log, send_order, rule_id: str, pos, why: str) -> bool:
    """Açık pozisyonu market kapat (BUY → SELL @bid, SELL → BUY @ask)."""
    tick = mt5.symbol_info_tick(pos.symbol)
    if tick is None:
        return False
    short = _is_short(mt5, pos)
    px = tick.ask if short else tick.bid
    req = {"action": mt5.TRADE_ACTION_DEAL, "symbol": pos.symbol, "position": pos.ticket, "volume": float(pos.volume),
           "type": mt5.ORDER_TYPE_BUY if short else mt5.ORDER_TYPE_SELL, "price": px, "deviation": config.DEVIATION_POINTS,
           "magic": magic(config, rule_id), "comment": f"fxs {RULES[rule_id]['kisa']} exit"[:28]}
    res = send_order(req, pos.symbol)
    ok = res is not None and res.retcode == mt5.TRADE_RETCODE_DONE
    append_event({"kind": "exit", "rule": rule_id, "ticket": pos.ticket, "symbol": pos.symbol, "why": why,
                  "bid": tick.bid, "price": px, "short": short, "ok": ok, "retcode": getattr(res, "retcode", None),
                  "entry_price": pos.price_open, "volume": pos.volume})
    (log.info if ok else log.error)("%s %s kapanış ticket=%s @%.2f (%s) retcode=%s", RULES[rule_id]["kisa"],
                                    "✅" if ok else "❌", pos.ticket, px, why, getattr(res, "retcode", None))
    return ok
