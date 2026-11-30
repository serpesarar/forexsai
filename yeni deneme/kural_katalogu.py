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
