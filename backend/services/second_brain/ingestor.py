"""Unified Knowledge & Trade Ingestor for CORTEX v2.

Compiles scattered ForexSAI institutional truth into the Temporal Knowledge Graph,
Outcome-Weighted Trade Memory, and living LLM Wiki:
  1. Canonical symbols, market regimes, and proven empirical danger zones
  2. All go-live validation cards (`backend/data/evolution/go_live_cards/*.json`)
  3. Tested hypotheses & methodology pitfalls (`docs/KAPI_KAYIT_DEFTERI.md`)
  4. Reverse-engineered trader tactics (`docs/STRATEJI_KUTUPHANESI.md`)
  5. Local `claude_decider/memory/journal.jsonl` & live Supabase trades/signals (fail-open)
"""
from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Any, Optional

from .memory_store import SecondBrainStore, get_brain_store
from .schema import (
    BrainEdge,
    BrainNode,
    CANONICAL_SYMBOLS,
    TradeEpisode,
    classify_trade_autopsy,
    normalize_symbol,
    utc_now_iso,
)

logger = logging.getLogger(__name__)

_PROJECT_ROOT = Path(__file__).resolve().parents[3]
# Railway deploys only backend/ as /app, so parents[3] is "/" there: resolve backend-owned
# data relative to the backend package itself (2026-12-09 audit: 0 cards were ingested in prod).
_BACKEND_DIR = Path(__file__).resolve().parents[2]
_CARDS_DIR = _BACKEND_DIR / "data" / "evolution" / "go_live_cards"
_GATE_REGISTRY_PATH = _PROJECT_ROOT / "docs" / "KAPI_KAYIT_DEFTERI.md"
_STRATEGY_LIB_PATH = _PROJECT_ROOT / "docs" / "STRATEJI_KUTUPHANESI.md"
_DECIDER_JOURNAL_PATH = _PROJECT_ROOT / "claude_decider" / "memory" / "journal.jsonl"


def _safe_float(val: Any) -> Optional[float]:
    if val is None or val == "":
        return None
    if isinstance(val, (int, float)):
        return float(val)
    try:
        cleaned = str(val).replace("%", "").replace(",", ".").replace("+", "").strip()
        return float(cleaned)
    except (ValueError, TypeError):
        return None


def _infer_symbol_from_card(filename: str, data: dict[str, Any]) -> Optional[str]:
    for key in ("symbol", "sembol"):
        sym = normalize_symbol(data.get(key))
        if sym in CANONICAL_SYMBOLS:
            return sym
    stem = filename.lower()
    if any(k in stem for k in ("xau", "altin", "gold")):
        return "XAUUSD"
    if any(k in stem for k in ("dax", "gdaxi", "ger40")):
        return "GDAXI.INDX"
    if any(k in stem for k in ("oil", "usoil", "crude")):
        return "USOIL.FOREX"
    if any(
        k in stem
        for k in (
            "ndx", "nasdaq", "nas100", "caprev", "ksg", "c3b", "korku", "orb",
            "vixreg", "ay_sonu", "qs03", "qs04", "qs06", "teyitli_cekic",
            "geri_cekilme", "reentry", "daycombo", "chrev", "momsr",
        )
    ):
        return "NDX.INDX"
    # Check nested broker/sembol_yon keys
    for container_key in ("sembol_yon", "broker"):
        sub = data.get(container_key)
        if isinstance(sub, dict):
            for k in sub.keys():
                sym = normalize_symbol(str(k))
                if sym in CANONICAL_SYMBOLS:
                    return sym
    # Fallback: scan description/scope with word-safe normalize_symbol
    blob = f"{data.get('scope', '')} {data.get('tanim', '')} {data.get('description', '')} {data.get('kural', '')}"
    sym_blob = normalize_symbol(blob)
    if sym_blob in CANONICAL_SYMBOLS:
        return sym_blob
    return None


def _extract_card_metrics(data: dict[str, Any]) -> dict[str, Any]:
    """Defensively extract canonical OOS metrics from ALL ForexSAI go_live_cards schemas:
    XU (test_2022_2026 / test_2022_2026_05 / blind_test_2022_2026 / upgraded_test),
    DX (checks.2_positive_ev_and_wr70 + all9y_2018_2026),
    QS / CAPREV / OR5 / KKB / DAX-FOMC (kart / kart_duka / kart_broker_GER40 / tek_pozisyon / 2_beklenti),
    plus checks/olcutler fallback for policy/veto cards.
    """
    checks = data.get("checks") if isinstance(data.get("checks"), dict) else {}
    olcutler = data.get("olcutler") if isinstance(data.get("olcutler"), dict) else {}
    dx_ev = checks.get("2_positive_ev_and_wr70") if isinstance(checks.get("2_positive_ev_and_wr70"), dict) else None
    dx_vol = checks.get("1_sample_volume") if isinstance(checks.get("1_sample_volume"), dict) else None
    tr_ev = (
        checks.get("2_beklenti")
        if isinstance(checks.get("2_beklenti"), dict)
        else olcutler.get("2_beklenti")
        if isinstance(olcutler.get("2_beklenti"), dict)
        else None
    )
    tr_vol = (
        checks.get("1_hacim")
        if isinstance(checks.get("1_hacim"), dict)
        else olcutler.get("1_hacim")
        if isinstance(olcutler.get("1_hacim"), dict)
        else None
    )
    qs_ev = data.get("2_beklenti") if isinstance(data.get("2_beklenti"), dict) else None
    qs_broker = (data.get("broker") or {}).get("NAS100") if isinstance(data.get("broker"), dict) else None

    # Build ordered list of candidate metric dicts (preferring OOS / blind test / kart blocks)
    candidate_blocks: list[dict[str, Any]] = []
    priority_keys = (
        "test_2022_2026",
        "test_2022_2026_05",
        "blind_test_2022_2026",
        "upgraded_test",
        "kor_TEST_SON_2024_07_2026_11",
        "kart_duka",
        "kart_broker_GER40",
        "kart_NDX_2016_2026",
        "kart",
        "kart_ek",
        "tek_pozisyon",
        "tum_sinyaller",
        "bagimsiz_teyit",
        "all9y_2018_2026",
        "full_16y",
        "test",
        "oos",
        "K1",
        "K6",
        "kor_dogrulama",
        "olcum",
        "ana_olcum",
    )
    for k in priority_keys:
        v = data.get(k)
        if isinstance(v, dict):
            candidate_blocks.append(v)
    for sub in (dx_ev, qs_broker, qs_ev, tr_ev):
        if isinstance(sub, dict):
            candidate_blocks.append(sub)
    # Also include any dynamically-named test_*/kart_*/kor_* dict not yet in list
    for k, v in data.items():
        if isinstance(v, dict) and k not in priority_keys and any(
            k.lower().startswith(p) for p in ("test_", "blind_test", "kart_", "kor_", "dukascopy")
        ):
            candidate_blocks.append(v)
    # Unwrap nested market dicts like olcum.MT5_NAS100 / olcum.DUKA_NDX / yerel.NDX_T / mt5_h1_2018_26.NAS100
    for wrapper_key in ("olcum", "yerel", "mt5_h1_2018_26", "test_tur3"):
        w = data.get(wrapper_key)
        if isinstance(w, dict):
            for sub_k in ("MT5_NAS100", "DUKA_NDX", "NAS100", "NDX_T", "NDX24-26", "GER40"):
                if isinstance(w.get(sub_k), dict):
                    candidate_blocks.append(w[sub_k])
    candidate_blocks.append(data)
    block = candidate_blocks[0]

    def _first_num(keys: tuple[str, ...], extra_sources: tuple[dict[str, Any], ...] = ()) -> Optional[float]:
        for src in (*candidate_blocks, *extra_sources):
            if not isinstance(src, dict):
                continue
            for k in keys:
                if k in src and src[k] is not None and not isinstance(src[k], (bool, list, dict)):
                    val = _safe_float(src[k])
                    if val is not None:
                        return val
        return None

    # Sample count
    n_candidates = [
        _first_num(("n", "test_n", "all9y_n", "olay", "karar"), extra_sources=(dx_vol or {}, tr_vol or {})),
    ]
    n_val = n_candidates[0]
    if n_val is None and isinstance(tr_vol, dict):
        # Extract leading integer from text like "157 rejim epizodu" or "n=245"
        m_n = re.search(r"\b(\d{2,5})\b", str(tr_vol.get("deger") or tr_vol.get("olcum") or tr_vol))
        if m_n:
            n_val = float(m_n.group(1))
    n = int(n_val) if n_val is not None and n_val > 0 else None

    # Win rate
    wr = _first_num(("wr", "isabet", "win_rate"))
    if wr is not None and wr > 1.0:
        wr = round(wr / 100.0, 4)

    # Expectancy avg_r
    avg_r = _first_num(("avg_r", "ort_R", "ortR", "ev_r", "R", "mR"))
    # Mean return in bp (`ort`, `net_bp`, `ort_bp`, `bp`) or % (`ort_net_pct`)
    avg_bp = _first_num(("avg_bp", "net_bp", "ort_bp", "bp", "ort"))
    if avg_bp is None:
        ort_pct = _first_num(("ort_net_pct", "strat_yillik_%"))
        if ort_pct is not None:
            avg_bp = round(ort_pct * 100.0, 2)
    if avg_r is None and avg_bp is None and isinstance(tr_ev, dict):
        txt = str(tr_ev.get("deger") or tr_ev.get("olcum") or tr_ev)
        m_r = re.search(r"([+\-−]?\d+(?:[.,]\d+)?)\s*R\b", txt)
        m_bp = re.search(r"([+\-−]?\d+(?:[.,]\d+)?)\s*bp\b", txt, re.IGNORECASE)
        if m_r:
            avg_r = _safe_float(m_r.group(1).replace("−", "-"))
        elif m_bp:
            avg_bp = _safe_float(m_bp.group(1).replace("−", "-"))

    sum_r = _first_num(("sum_r", "toplam_R", "yillik_R"))
    sharpe = _first_num(("sharpe", "Sharpe", "Sharpe_s"))
    p_ev = _first_num(("p_ev", "P_EV", "p_ev_pozitif", "P_EV_ay_kumeli", "P_blok", "havuz_P", "P"))
    if p_ev is not None and p_ev > 1.0:
        p_ev = round(p_ev / 100.0, 4)
    pf = _first_num(("pf", "PF"))
    max_dd_r = _first_num(("max_dd_r", "maks_DD_R", "maxDD_%"))
    card_score = data.get("card_score") or data.get("kart_gecen") or data.get("gecen")
    by_yr = block.get("by_yr") if isinstance(block.get("by_yr"), dict) else None
    return {
        "n": n,
        "wr": round(wr, 4) if wr is not None else None,
        "avg_r": round(avg_r, 4) if avg_r is not None else None,
        "avg_bp": round(avg_bp, 2) if avg_bp is not None else None,
        "sum_r": round(sum_r, 2) if sum_r is not None else None,
        "sharpe": round(sharpe, 2) if sharpe is not None else None,
        "pf": round(pf, 2) if pf is not None else None,
        "p_ev": round(p_ev, 4) if p_ev is not None else None,
        "max_dd_r": round(max_dd_r, 2) if max_dd_r is not None else None,
        "card_score": str(card_score) if card_score is not None else None,
        "by_yr": by_yr,
    }


def _infer_card_status_and_class(data: dict[str, Any], metrics: dict[str, Any]) -> tuple[str, str]:
    raw_status = str(
        data.get("status")
        or data.get("verdikt_kod")
        or data.get("verdikt")
        or data.get("verdict")
        or data.get("karar")
        or "SHADOW"
    ).upper()
    # Check RED/SHADOW/ADAY BEFORE LIVE so "LIVE adayı (önce GÖLGE)" is NEVER mispromoted to LIVE!
    if "RED" in raw_status or "ELEND" in raw_status or "REJECT" in raw_status:
        status = "GRAVEYARD"
    elif "SHADOW" in raw_status or "GOLGE" in raw_status or "GÖLGE" in raw_status or "ADAY" in raw_status:
        status = "SHADOW"
    elif "LIVE" in raw_status or "CANLI" in raw_status:
        status = "LIVE"
    else:
        status = "CANDIDATE"

    raw_cls = str(data.get("sinif") or data.get("evidence_class") or "").strip().upper()
    card_6_of_6 = str(metrics.get("card_score") or "").strip().startswith("6/6")
    if raw_cls in ("A", "A-", "B+", "B", "B-", "C+", "C", "C-", "X", "X*"):
        ev_class = raw_cls
    elif status == "GRAVEYARD":
        ev_class = "X"
    elif (metrics.get("avg_r") is not None and metrics["avg_r"] < 0):
        ev_class = "X"
    elif card_6_of_6 and (metrics.get("p_ev") or 0) >= 0.95 and (metrics.get("avg_r") or 0) > 0.06:
        ev_class = "B+"
    elif card_6_of_6 or ((metrics.get("avg_r") or 0) > 0.05 and (metrics.get("p_ev") or 0) >= 0.90):
        ev_class = "B"
    elif status == "LIVE" and ((metrics.get("avg_r") or 0) > 0 or (metrics.get("avg_bp") or 0) > 0):
        ev_class = "B"
    else:
        ev_class = "C+"
    return status, ev_class


def seed_foundational_nodes(store: SecondBrainStore) -> tuple[int, int]:
    """Seed canonical symbols, core regimes, and empirically proven danger zones."""
    now = utc_now_iso()
    nodes: list[BrainNode] = [
        BrainNode(
            id="sym:NDX.INDX", node_type="symbol", label="NASDAQ-100 (NDX)",
            symbol="NDX.INDX", evidence_class="A", status="ACTIVE",
            summary="Canonical index symbol. Verified edges: Fear/VIX mean-reversion (C3b, KSG, CAPREV, ORB×VIX, Month-End) + Fakeout 70/70.",
            updated_at=now,
        ),
        BrainNode(
            id="sym:GDAXI.INDX", node_type="symbol", label="DAX-40 (GDAXI)",
            symbol="GDAXI.INDX", evidence_class="A", status="ACTIVE",
            summary="Canonical European index. Verified DX-15 shadow arsenal (+103.7R TEST, Sharpe 1.70) + EMEL V2/Pulse 3 V3.",
            updated_at=now,
        ),
        BrainNode(
            id="sym:XAUUSD", node_type="symbol", label="Gold Spot (XAUUSD)",
            symbol="XAUUSD", evidence_class="A", status="ACTIVE",
            summary="Canonical gold symbol. Verified XU-20 LIVE portfolio (TEST 74.8% WR, +240.4R, Sharpe 2.77) + V2 D1>EMA200 bull guards.",
            updated_at=now,
        ),
        BrainNode(
            id="sym:USOIL.FOREX", node_type="symbol", label="WTI Crude Oil (USOIL)",
            symbol="USOIL.FOREX", evidence_class="B", status="ACTIVE",
            summary="Canonical energy symbol. Trend-follow breakout & panel models structurally negative EV (Class X); watch EIA news continuation only.",
            updated_at=now,
        ),
        # Core regimes
        BrainNode(
            id="regime:BULL_TREND", node_type="regime", label="Bull Trend (D1 > EMA200)",
            evidence_class="A", status="ACTIVE",
            summary="Structural uptrend regime. XAU XU-20 and NDX dip-buy families achieve peak expectancy here.",
            updated_at=now,
        ),
        BrainNode(
            id="regime:BEAR_TREND", node_type="regime", label="Bear Regime (D1 < EMA200)",
            evidence_class="A", status="ALERT",
            summary="Structural bear regime. Long-only momentum/breakout rules suffer sharp SL clusters (cf. 2026-12-08 XAU 4/4 SL crisis); bear squeeze breakouts activate.",
            updated_at=now,
        ),
        BrainNode(
            id="regime:HIGH_VIX_STRESS", node_type="regime", label="VIX Stress (VIX ≥ 18.4 / Panic)",
            evidence_class="A", status="ACTIVE",
            summary="Elevated equity volatility. Verified positive edge for NDX fear-reversion (VIXREG, CAPREV, ORB×VIX, C3b) and XAU safe-haven breakouts.",
            updated_at=now,
        ),
        BrainNode(
            id="regime:LOW_VOL_CHOP", node_type="regime", label="Low-Vol Dead Chop (GVZ<14 / ADX<18)",
            evidence_class="B", status="ALERT",
            summary="Compressed dead volatility with choppy mean-noise. Breakout & range-bar entries suffer elevated false starts.",
            updated_at=now,
        ),
        BrainNode(
            id="regime:NEWS_SHOCK", node_type="regime", label="Scheduled Macro Shock (CPI/NFP/FOMC)",
            evidence_class="B+", status="ALERT",
            summary="Macro news release window. Per ZA-01..05: news-driven moves persist (drift) while unscheduled spikes revert. Never fade scheduled shock before absorption.",
            updated_at=now,
        ),
        # Empirically proven Danger Zones
        BrainNode(
            id="danger:XAU_D1_BELOW_EMA200", node_type="danger_zone",
            label="XAU Bear Guard (D1 < EMA200)",
            symbol="XAUUSD", evidence_class="A", status="ALERT",
            summary="XU-08 proven: when XAU daily close falls below EMA200, bull breakout bots bleed rapidly (4/4 SL on 2026-12-08). Pause bull-only bots or switch to XU-09 bear squeeze.",
            metrics={"trigger": "D1_close < EMA200", "action": "PAUSE_BULL_STRATEGIES"},
            updated_at=now,
        ),
        BrainNode(
            id="danger:XAU_GVZ25_DD5", node_type="danger_zone",
            label="XAU Broken Panic (GVZ≥25 & DD60<-5%)",
            symbol="XAUUSD", evidence_class="C+", status="ALERT",
            summary="XU-06 diagnostic: KASA -0.090R and TEST -0.095R (-12.8R) when gold volatility spikes after a >5% 60-day drawdown. Shadow half-risk guard.",
            metrics={"trigger": "GVZ >= 25 AND DD60 < -5%", "kasa_r": -0.090, "test_r": -0.095},
            updated_at=now,
        ),
        BrainNode(
            id="danger:NDX_OPEX_FEAR_VETO", node_type="danger_zone",
            label="NDX OPEX Window Fear Veto (k0..2)",
            symbol="NDX.INDX", evidence_class="B", status="ALERT",
            summary="GX-06 / §2.91 proven: NDX overnight fear buying (K1/KSG) turns negative 0-2 days before monthly OPEX across 5/5 feeds (P=1.00). Active veto.",
            metrics={"trigger": "OPEX_days_to_expiry in [0,1,2]", "action": "VETO_FEAR_BUY"},
            updated_at=now,
        ),
        BrainNode(
            id="danger:USOIL_TREND_CLASS_X", node_type="danger_zone",
            label="USOIL Trend/Breakout Negative EV (Class X)",
            symbol="USOIL.FOREX", evidence_class="A", status="GRAVEYARD",
            summary="PM-01 & 2026-08-11 audit: USOIL Donchian breakout (-0.147R, P=0.3%) and all panel trend models (-0.089R..-0.142R) are structurally negative EV. Hard guardrail blocks trend opens.",
            metrics={"breakout_r": -0.147, "p_ev": 0.003},
            updated_at=now,
        ),
        BrainNode(
            id="danger:NAIVE_LLM_OHLC_NO_EDGE", node_type="lesson",
            label="Law: Raw OHLC LLM Guessing Has Zero Alpha",
            evidence_class="A", status="ACTIVE",
            summary="Proven by 5,297 claude_decider decisions (EV≈0 vs market cf_outcome) and 3,567 CORTEX kNN episodes. The brain MUST govern via verified rules, regime guards, and news reaction profiles — never raw candlestick folklore.",
            metrics={"decider_n": 5297, "cortex_knn_n": 3567},
            updated_at=now,
        ),
        BrainNode(
            id="danger:NEWS_VS_FLOW_LAW", node_type="lesson",
            label="Law: News Moves Persist, Unscheduled Spikes Revert (ZA)",
            symbol="NDX.INDX", evidence_class="B+", status="ACTIVE",
            summary="ZA-01..05 proven: Unscheduled intraday drops ≥1% rebound (+74bp next day, +98bp recent) while identical drops on CPI/NFP/FOMC days continue falling (-126bp). Reaction context > headline sentiment.",
            metrics={"unscheduled_bp": 74, "event_day_bp": -126},
            updated_at=now,
        ),
    ]

    edges: list[BrainEdge] = [
        BrainEdge(
            id="edge:xau_bear_guard", source_id="danger:XAU_D1_BELOW_EMA200", target_id="sym:XAUUSD",
            relation="GUARDS", weight=1.0, evidence_class="A", valid_from="2026-12-08",
        ),
        BrainEdge(
            id="edge:xau_gvz_guard", source_id="danger:XAU_GVZ25_DD5", target_id="sym:XAUUSD",
            relation="GUARDS", weight=0.75, evidence_class="C+", valid_from="2026-12-07",
        ),
        BrainEdge(
            id="edge:ndx_opex_guard", source_id="danger:NDX_OPEX_FEAR_VETO", target_id="sym:NDX.INDX",
            relation="GUARDS", weight=0.95, evidence_class="B", valid_from="2026-11-18",
        ),
        BrainEdge(
            id="edge:usoil_x_guard", source_id="danger:USOIL_TREND_CLASS_X", target_id="sym:USOIL.FOREX",
            relation="FAILS_IN", weight=-1.0, evidence_class="A", valid_from="2026-08-11",
        ),
        BrainEdge(
            id="edge:news_law_ndx", source_id="danger:NEWS_VS_FLOW_LAW", target_id="regime:NEWS_SHOCK",
            relation="LEARNED_FROM", weight=0.90, evidence_class="B+", valid_from="2026-11-18",
        ),
        BrainEdge(
            id="edge:vix_stress_ndx", source_id="regime:HIGH_VIX_STRESS", target_id="sym:NDX.INDX",
            relation="PERFORMS_IN", weight=0.92, evidence_class="A", valid_from="2026-06-27",
        ),
    ]
    return store.upsert_nodes(nodes), store.upsert_edges(edges)


def ingest_go_live_cards(store: SecondBrainStore, cards_dir: Optional[Path] = None) -> dict[str, int]:
    """Ingest all `go_live_cards/*.json` into Temporal Knowledge Graph strategy nodes & edges."""
    target = cards_dir or _CARDS_DIR
    if not target.exists():
        return {"cards": 0, "edges": 0}

    nodes: list[BrainNode] = []
    edges: list[BrainEdge] = []
    for path in sorted(target.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:
            logger.debug("[second_brain] skip unreadable card %s: %s", path.name, exc)
            continue
        if not isinstance(data, dict):
            continue

        scope = str(data.get("scope") or data.get("scope_id") or path.stem)
        sym = _infer_symbol_from_card(path.name, data)
        metrics = _extract_card_metrics(data)
        status, ev_class = _infer_card_status_and_class(data, metrics)
        summary = str(
            data.get("tanim")
            or data.get("description")
            or data.get("aciklama")
            or data.get("kural")
            or data.get("gerekce")
            or scope
        )[:400]
        created = str(data.get("tarih") or data.get("created_at") or "2026-01-01")[:10]
        node_id = f"strat:{path.stem}"

        nodes.append(
            BrainNode(
                id=node_id,
                node_type="strategy",
                label=str(data.get("id") or scope),
                symbol=sym,
                evidence_class=ev_class,
                status=status,
                valid_from=created,
                valid_until=created if status == "GRAVEYARD" else None,
                metrics={**metrics, "card_file": path.name, "timeframe": data.get("timeframe")},
                summary=summary,
            )
        )

        if sym and sym in CANONICAL_SYMBOLS:
            avg_r = metrics.get("avg_r")
            weight = round(max(-1.0, min(1.0, (avg_r or 0.0) * 5.0)), 3)
            if status == "LIVE" and weight == 0.0:
                weight = 0.65
            elif status == "GRAVEYARD" and weight >= 0.0:
                weight = -0.5
            edges.append(
                BrainEdge(
                    id=f"edge:{node_id}->sym:{sym}",
                    source_id=node_id,
                    target_id=f"sym:{sym}",
                    relation="FAILS_IN" if status == "GRAVEYARD" or ev_class in ("X", "X*") else "PERFORMS_IN",
                    weight=weight,
                    evidence_class=ev_class,
                    sample_n=metrics.get("n") or 0,
                    avg_r=avg_r,
                    win_rate=metrics.get("wr"),
                    valid_from=created,
                    metadata={"status": status},
                )
            )
            # Connect bull/fear strategies to their governing regimes
            low_sum = f"{scope} {summary}".lower()
            if "ema200" in low_sum or "d1" in low_sum:
                edges.append(
                    BrainEdge(
                        id=f"edge:{node_id}->bull",
                        source_id=node_id,
                        target_id="regime:BULL_TREND",
                        relation="PERFORMS_IN",
                        weight=max(0.4, abs(weight)),
                        evidence_class=ev_class,
                        sample_n=metrics.get("n") or 0,
                        avg_r=avg_r,
                    )
                )
            if any(k in low_sum for k in ("vix", "korku", "caprev", "ksg", "c3b")):
                edges.append(
                    BrainEdge(
                        id=f"edge:{node_id}->vixstress",
                        source_id=node_id,
                        target_id="regime:HIGH_VIX_STRESS",
                        relation="PERFORMS_IN",
                        weight=max(0.5, abs(weight)),
                        evidence_class=ev_class,
                        sample_n=metrics.get("n") or 0,
                        avg_r=avg_r,
                    )
                )

    n_nodes = store.upsert_nodes(nodes)
    n_edges = store.upsert_edges(edges)
    return {"cards": n_nodes, "edges": n_edges}


def ingest_gate_registry(store: SecondBrainStore, registry_path: Optional[Path] = None) -> dict[str, int]:
    """Parse `docs/KAPI_KAYIT_DEFTERI.md` for pitfall guards (E1..E172) and major study verdicts."""
    target = registry_path or _GATE_REGISTRY_PATH
    if not target.exists():
        return {"pitfalls": 0, "lessons": 0}

    text = target.read_text(encoding="utf-8", errors="ignore")
    nodes: list[BrainNode] = []

    # 1. Pitfalls table rows: | E1 | Tuzak | Bedeli | Önlem |
    pitfall_pat = re.compile(r"^\|\s*(E\d+)\s*\|\s*([^|]+)\|\s*([^|]+)\|\s*([^|]+)\|", re.MULTILINE)
    pitfalls = 0
    for m in pitfall_pat.finditer(text):
        eid, trap, cost, guard = (m.group(1).strip(), m.group(2).strip(), m.group(3).strip(), m.group(4).strip())
        nodes.append(
            BrainNode(
                id=f"pitfall:{eid}",
                node_type="pitfall",
                label=f"{eid}: {trap[:80]}",
                evidence_class="A",
                status="ACTIVE",
                summary=f"Tuzak: {trap[:180]} | Önlem: {guard[:180]}",
                metrics={"cost": cost[:160], "guard": guard[:160]},
            )
        )
        pitfalls += 1

    # 2. Recent major study blocks (`### CODE — DATE Title`)
    sec_pat = re.compile(r"^###\s+([A-Z0-9\-]+)\s+[—-]\s+(\d{4}-\d{2}-\d{2})\s+(.+)$", re.MULTILINE)
    matches = list(sec_pat.finditer(text))
    lessons = 0
    for i, m in enumerate(matches):
        code, dt_str, title = m.group(1).strip(), m.group(2).strip(), m.group(3).strip()
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else min(len(text), start + 1200)
        body = text[start:end].strip()
        sym = _infer_symbol_from_card(title, {"description": title})
        ev_cls = "B+"
        if "Sınıf: A" in body or "Sınıf A" in body:
            ev_cls = "A"
        elif "Sınıf: X" in body or "→ X" in title or " X)" in title:
            ev_cls = "X"
        elif "Sınıf: C" in body:
            ev_cls = "C+"
        nodes.append(
            BrainNode(
                id=f"lesson:{code}",
                node_type="lesson",
                label=f"{code}: {title[:90]}",
                symbol=sym,
                evidence_class=ev_cls,
                status="GRAVEYARD" if ev_cls == "X" else "ACTIVE",
                valid_from=dt_str,
                summary=re.sub(r"\s+", " ", body)[:360],
            )
        )
        lessons += 1

    store.upsert_nodes(nodes)
    return {"pitfalls": pitfalls, "lessons": lessons}


def ingest_decider_journal(store: SecondBrainStore, journal_path: Optional[Path] = None, limit: int = 500) -> int:
    """Ingest local claude_decider journal episodes with automatic path autopsy."""
    target = journal_path or _DECIDER_JOURNAL_PATH
    if not target.exists():
        return 0
    episodes: list[TradeEpisode] = []
    seen_fp: set[tuple[Any, ...]] = set()
    lines = target.read_text(encoding="utf-8", errors="ignore").splitlines()[-limit:]
    for idx, line in enumerate(lines):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except Exception:
            continue
        sym = normalize_symbol(row.get("symbol"))
        if not sym or sym not in CANONICAL_SYMBOLS:
            continue
        ts = str(row.get("ts") or row.get("timestamp") or utc_now_iso())
        cf = row.get("counterfactual") or {}
        trade = row.get("trade") or {}
        entry_p = trade.get("entry") or cf.get("entry_price")
        direction = row.get("direction") or cf.get("dir")
        # Frozen-feed dedup matching claude_decider load_journal(clean=True)
        fp = (sym, direction, round(float(entry_p), 3) if entry_p else None)
        if fp in seen_fp:
            continue
        seen_fp.add(fp)

        outcome = row.get("outcome") or row.get("cf_outcome") or "OPEN"
        pnl_r = _safe_float(row.get("pnl_r") if row.get("pnl_r") is not None else row.get("cf_pnl_r"))
        path = row.get("path") or row.get("cf_path") or {}
        mfe_r = _safe_float(path.get("mfe_r"))
        mae_r = _safe_float(path.get("mae_r"))
        tag = classify_trade_autopsy(outcome, mfe_r, mae_r, pnl_r)
        episodes.append(
            TradeEpisode(
                id=f"decider:{ts[:19]}:{sym}:{idx}",
                episode_ts_utc=ts,
                symbol=sym,
                source="decider",
                strategy_id=f"claude_decider:{row.get('mode', 'evidence')}",
                direction=direction,
                regime=str((row.get("situation") or {}).get("vix_regime") or "UNKNOWN"),
                vix_level=_safe_float((row.get("situation") or {}).get("vix")),
                outcome=str(outcome).upper(),
                pnl_r=pnl_r,
                mfe_r=mfe_r,
                mae_r=mae_r,
                autopsy_tag=tag,
                counterfactual_r=_safe_float(row.get("cf_pnl_r")),
                payload={"action": row.get("action"), "size_factor": row.get("size_factor")},
            )
        )
    return store.upsert_episodes(episodes)


def ingest_supabase_live_records(store: SecondBrainStore, limit_per_table: int = 200) -> dict[str, int]:
    """Best-effort, fail-open ingestion of live bot trades and panel predictions from Supabase."""
    counts = {"bot_trades": 0, "prediction_logs": 0, "news_stories": 0}
    try:
        from database.supabase_client import get_supabase_client, is_db_available
        if not is_db_available():
            return counts
        client = get_supabase_client()
        if client is None:
            return counts
    except Exception:
        return counts

    # 1. bot_trades (ground-truth MT5 executions)
    try:
        res = (
            client.table("bot_trades")
            .select("*")
            .order("close_time", desc=True)
            .limit(limit_per_table)
            .execute()
        )
        rows = (res.get("data") if isinstance(res, dict) else getattr(res, "data", None)) or []
        eps: list[TradeEpisode] = []
        for r in rows:
            sym = normalize_symbol(r.get("normalized_symbol") or r.get("symbol"))
            if not sym:
                continue
            pnl = _safe_float(r.get("profit")) or 0.0
            comm = _safe_float(r.get("commission")) or 0.0
            swap = _safe_float(r.get("swap")) or 0.0
            net_pnl = pnl + comm + swap
            open_p = _safe_float(r.get("open_price"))
            close_p = _safe_float(r.get("close_price"))
            sl_p = _safe_float(r.get("sl"))
            direction = str(r.get("direction") or r.get("type") or "").upper()
            if open_p and close_p and sl_p and abs(open_p - sl_p) > 0:
                sgn = 1.0 if direction in ("BUY", "LONG", "0") else -1.0
                pnl_r = round(sgn * (close_p - open_p) / abs(open_p - sl_p), 3)
            else:
                risk = _safe_float(r.get("risk_usd")) or 100.0
                pnl_r = round(net_pnl / risk, 3) if risk > 0 else None
            outcome = "WIN" if net_pnl > 0 else ("LOSS" if net_pnl < 0 else "NEUTRAL")
            eps.append(
                TradeEpisode(
                    id=f"bot:{r.get('ticket') or r.get('id')}",
                    episode_ts_utc=str(r.get("close_time") or r.get("open_time") or r.get("inserted_at") or utc_now_iso()),
                    symbol=sym,
                    source="bot_trade",
                    strategy_id=str(r.get("comment") or r.get("scope") or r.get("strategy") or "bot"),
                    direction=direction,
                    outcome=outcome,
                    pnl_r=pnl_r,
                    autopsy_tag=classify_trade_autopsy(outcome, None, None, pnl_r),
                    payload={"profit_usd": round(net_pnl, 2), "magic": r.get("magic"), "host": r.get("host")},
                )
            )
        counts["bot_trades"] = store.upsert_episodes(eps)
    except Exception as exc:
        logger.debug("[second_brain] bot_trades ingest skipped: %s", exc)

    # 2. prediction_logs (resolved panel signals with real MFE/MAE R autopsy)
    try:
        res = (
            client.table("prediction_logs")
            .select(
                "id,created_at,symbol,model_type,strategy,ml_direction,ml_confidence,status,"
                "stop_loss_pips,highest_profit_pips,lowest_drawdown_pips,targets_hit,closed_at,close_reason,factors"
            )
            .in_("status", ["completed", "stopped"])
            .order("created_at", desc=True)
            .limit(limit_per_table)
            .execute()
        )
        rows = (res.get("data") if isinstance(res, dict) else getattr(res, "data", None)) or []
        eps = []
        for r in rows:
            sym = normalize_symbol(r.get("symbol"))
            if not sym:
                continue
            status_str = str(r.get("status") or "").lower()
            outcome = "WIN" if status_str == "completed" else "LOSS"
            sl_pips = _safe_float(r.get("stop_loss_pips"))
            hi_pips = _safe_float(r.get("highest_profit_pips"))
            lo_pips = _safe_float(r.get("lowest_drawdown_pips"))
            mfe_r = round(max(0.0, hi_pips) / sl_pips, 3) if (sl_pips and sl_pips > 0 and hi_pips is not None) else None
            mae_r = round(abs(lo_pips) / sl_pips, 3) if (sl_pips and sl_pips > 0 and lo_pips is not None) else None
            pnl_r = round(mfe_r, 3) if (outcome == "WIN" and mfe_r and mfe_r > 0) else (1.0 if outcome == "WIN" else -1.0)
            factors = r.get("factors") if isinstance(r.get("factors"), dict) else {}
            eps.append(
                TradeEpisode(
                    id=f"pred:{r.get('id')}",
                    episode_ts_utc=str(r.get("closed_at") or r.get("created_at") or utc_now_iso()),
                    symbol=sym,
                    source="prediction_log",
                    strategy_id=str(r.get("strategy") or r.get("model_type") or "panel"),
                    direction=str(r.get("ml_direction") or "").upper(),
                    regime=str(factors.get("regime") or factors.get("market_regime") or "UNKNOWN"),
                    vix_level=_safe_float(factors.get("macro_vix_price")),
                    outcome=outcome,
                    pnl_r=pnl_r,
                    mfe_r=mfe_r,
                    mae_r=mae_r,
                    autopsy_tag=classify_trade_autopsy(outcome, mfe_r, mae_r, pnl_r),
                    payload={
                        "confidence": r.get("ml_confidence"),
                        "model_type": r.get("model_type"),
                        "close_reason": r.get("close_reason"),
                        "targets_hit": r.get("targets_hit"),
                    },
                )
            )
        counts["prediction_logs"] = store.upsert_episodes(eps)
    except Exception as exc:
        logger.debug("[second_brain] prediction_logs ingest skipped: %s", exc)

    return counts


def run_full_ingest(store: Optional[SecondBrainStore] = None) -> dict[str, Any]:
    """Execute complete Phase-A ingestion across all local + live sources and rebuild LLM Wiki."""
    st = store or get_brain_store()
    seed_n, seed_e = seed_foundational_nodes(st)
    card_res = ingest_go_live_cards(st)
    reg_res = ingest_gate_registry(st)
    dec_n = ingest_decider_journal(st)
    sb_res = ingest_supabase_live_records(st)
    wiki_res = st.rebuild_wiki()

    summary = {
        "seeded_nodes": seed_n,
        "seeded_edges": seed_e,
        "go_live_cards": card_res["cards"],
        "strategy_edges": card_res["edges"],
        "pitfalls": reg_res["pitfalls"],
        "registry_lessons": reg_res["lessons"],
        "decider_episodes": dec_n,
        "supabase_ingested": sb_res,
        "wiki_pages": wiki_res["pages_written"],
        "synced_at": utc_now_iso(),
    }
    st.set_meta("last_ingest", summary)
    st.log_activity(
        kind="INGEST",
        severity="positive",
        title=f"Bilgi grafı senkronize edildi ({card_res['cards']} kart, {reg_res['pitfalls']} tuzak kilidi)",
        detail=(
            f"Wiki: {wiki_res['pages_written']} sayfa · "
            f"Bot/Panel/Decider epizod: {sb_res['bot_trades'] + sb_res['prediction_logs'] + dec_n}"
        ),
    )
    return summary
