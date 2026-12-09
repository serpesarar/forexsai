"""Comprehensive unit, zero-leak causality, guardrail, and API tests for CORTEX v2 Second Brain."""
from __future__ import annotations

import asyncio
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

_BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from services.second_brain.ingestor import (
    ingest_gate_registry,
    ingest_go_live_cards,
    seed_foundational_nodes,
)
from services.second_brain.memory_store import SecondBrainStore
from services.second_brain.meta_cio import _is_opex_fear_veto_window, evaluate_symbol_cio
from services.second_brain.news_reaction_lab import (
    _causal_prior_vix,
    _measure_single_event_path,
    audit_volume_quality,
    evaluate_live_news_phase,
)
from services.second_brain.rd_hypothesis_engine import _evaluate_trade_series, _simulate_1m_bracket_or_time
from services.second_brain.schema import (
    BrainEdge,
    BrainNode,
    ShadowDecision,
    TradeEpisode,
    classify_trade_autopsy,
    normalize_symbol,
)


@pytest.fixture
def tmp_store(tmp_path: Path) -> SecondBrainStore:
    return SecondBrainStore(
        db_path=tmp_path / "test_cortex_v2.db",
        wiki_dir=tmp_path / "wiki",
        enable_supabase_mirror=False,
    )


def test_symbol_normalization_and_autopsy():
    assert normalize_symbol("NAS100") == "NDX.INDX"
    assert normalize_symbol("GER40") == "GDAXI.INDX"
    assert normalize_symbol("SpotCrude") == "USOIL.FOREX"
    assert normalize_symbol("XAUUSD") == "XAUUSD"

    assert classify_trade_autopsy("WIN", mfe_r=1.2, mae_r=0.2) == "WIN_clean"
    assert classify_trade_autopsy("WIN", mfe_r=1.1, mae_r=0.9) == "WIN_lucky"
    assert classify_trade_autopsy("LOSS", mfe_r=0.1, mae_r=1.0) == "LOSS_instant"
    assert classify_trade_autopsy("LOSS", mfe_r=0.75, mae_r=1.0) == "LOSS_reversal"
    assert classify_trade_autopsy("LOSS", mfe_r=0.5, mae_r=1.0, regime_mismatch=True) == "REGIME_MISMATCH"
    assert classify_trade_autopsy("LOSS", mfe_r=0.5, mae_r=1.0, news_shock=True) == "NEWS_SHOCK"


def test_sha256_tamper_evident_episode_chain_and_owm(tmp_store: SecondBrainStore):
    eps = [
        TradeEpisode(
            id=f"ep_{i}",
            episode_ts_utc=f"2026-12-0{(i % 8) + 1}T15:00:00+00:00",
            symbol="XAUUSD",
            source="bot_trade",
            strategy_id="XU_DON20",
            direction="BUY",
            regime="BULL_TREND",
            outcome="WIN" if i % 3 != 0 else "LOSS",
            pnl_r=0.9 if i % 3 != 0 else -1.0,
            autopsy_tag="WIN_clean" if i % 3 != 0 else "LOSS_instant",
        )
        for i in range(12)
    ]
    written = tmp_store.upsert_episodes(eps)
    assert written == 12
    # Verify chain integrity: every episode after first links prev_hash to previous entry_hash
    for i in range(1, len(eps)):
        assert eps[i].entry_hash != ""
        assert eps[i].prev_hash == eps[i - 1].entry_hash

    recalled = tmp_store.recall_outcome_weighted_episodes("XAUUSD", regime="BULL_TREND", limit=10)
    assert recalled["matched_n"] == 12
    assert recalled["weighted_wr"] is not None and 0.5 < recalled["weighted_wr"] < 0.8
    assert recalled["weighted_avg_r"] is not None and recalled["weighted_avg_r"] > 0


def test_wiki_build_and_qmd_hybrid_recall(tmp_store: SecondBrainStore):
    n_seed, e_seed = seed_foundational_nodes(tmp_store)
    assert n_seed >= 10
    assert e_seed >= 5

    card_res = ingest_go_live_cards(tmp_store)
    reg_res = ingest_gate_registry(tmp_store)
    assert card_res["cards"] > 20
    assert reg_res["pitfalls"] > 20

    wiki_res = tmp_store.rebuild_wiki()
    assert wiki_res["pages_written"] >= 10
    pages = tmp_store.list_wiki_pages()
    assert any(p["path"] == "INDEX.md" for p in pages)
    assert any(p["path"] == "graveyard_X.md" for p in pages)

    hits = tmp_store.hybrid_recall_search("XAU EMA200 bear guard", limit=8)
    assert len(hits) > 0
    assert any("XAU" in (h["title"] + h["snippet"]).upper() for h in hits)


def test_news_reaction_zero_leak_and_volume_audit():
    # Causal VIX lookup must NEVER read same-day or future close
    dates = ["2026-01-01", "2026-01-02", "2026-01-05"]
    vals = [15.0, 22.5, 30.0]
    assert _causal_prior_vix(dates, vals, "2026-01-02") == 15.0
    assert _causal_prior_vix(dates, vals, "2026-01-05") == 22.5
    assert _causal_prior_vix(dates, vals, "2026-01-01") is None

    # Synthetic volume quality audit: correlated vol passes, constant vol=1 fails
    rng = np.random.default_rng(7)
    moves = np.abs(rng.normal(2.0, 1.0, 500))
    good_df = pd.DataFrame({
        "high": 100.0 + moves,
        "low": 100.0,
        "vol": moves * 50.0 + rng.uniform(1, 5, 500),
    })
    bad_df = pd.DataFrame({"high": 100.0 + moves, "low": 100.0, "vol": np.ones(500)})
    assert audit_volume_quality(good_df)["passed"] is True
    assert audit_volume_quality(bad_df)["passed"] is False

    # Synthetic CPI upward impulse followed by steady drift: verify T50 <= T80 & positive drift
    n = 400
    t0_idx = 100
    ts = np.arange(n, dtype=np.int64) * 60 + 1_700_000_000
    close = np.full(n, 10000.0, dtype=np.float64)
    # 5m upward impulse (+40 pts) then continued drift (+60 pts over next 55m)
    for k in range(5):
        close[t0_idx + k] = 10000.0 + (k + 1) * 8.0
    for k in range(5, 250):
        close[t0_idx + k] = 10040.0 + min(60.0, (k - 4) * 1.1)
    open_p = np.roll(close, 1)
    open_p[0] = close[0]
    high = np.maximum(open_p, close) + 2.0
    low = np.minimum(open_p, close) - 2.0
    res = _measure_single_event_path(ts, open_p, high, low, close, int(ts[t0_idx]))
    assert res is not None
    assert 1.0 <= res["t50_min"] <= res["t80_min"] <= 60.0
    assert res["drift_60_bp"] > 0
    assert res["cont_60"] == 1.0


def test_rd_six_gate_honesty_and_conservative_intrabar():
    # Conservative intrabar check: if BOTH SL and TP hit on the same bar, MUST return -1.0 (SL first)
    o = np.array([100.0, 100.0, 100.0, 100.0])
    h = np.array([101.0, 105.0, 101.0, 101.0])
    l = np.array([99.0, 95.0, 99.0, 99.0])
    c = np.array([100.0, 100.0, 100.0, 100.0])
    r_net, r_stress = _simulate_1m_bracket_or_time(o, h, l, c, entry_idx=1, direction=+1, sl_dist=2.0, tp_dist=2.0, max_bars=2, spread_px=0.1)
    assert r_net == -1.0
    assert r_stress == -1.0

    # Positive series passes 6/6; negative series goes straight to GRAVEYARD_X
    good_trades = [
        {"date": f"2024-{(i % 12) + 1:02d}-{(i % 25) + 1:02d}", "r_net": 0.45 if i % 4 != 0 else -0.6, "r_stress": 0.40 if i % 4 != 0 else -0.65}
        for i in range(180)
    ]
    bad_trades = [
        {"date": f"2024-{(i % 12) + 1:02d}-{(i % 25) + 1:02d}", "r_net": -0.35 if i % 3 != 0 else 0.25, "r_stress": -0.40 if i % 3 != 0 else 0.20}
        for i in range(180)
    ]
    g_res = _evaluate_trade_series("T_GOOD", "Good", "NDX.INDX", "test", "spec", good_trades, [0.0] * 100, 1.2, True)
    b_res = _evaluate_trade_series("T_BAD", "Bad", "USOIL.FOREX", "test", "spec", bad_trades, [0.0] * 100, 4.5, True)
    assert g_res.status == "CANDIDATE_SHADOW"
    assert g_res.gates_passed == 6
    assert b_res.status == "GRAVEYARD_X"
    assert b_res.evidence_class == "X"


def test_meta_cio_hard_guardrails_and_shadow_lock(tmp_store: SecondBrainStore):
    seed_foundational_nodes(tmp_store)
    # 3rd Friday of Dec 2026 is Dec 18 -> Dec 17 is within OPEX 0-2d veto window
    opex_thu = datetime(2026, 12, 17, 15, 0, tzinfo=timezone.utc)
    non_opex = datetime(2026, 12, 8, 15, 0, tzinfo=timezone.utc)
    assert _is_opex_fear_veto_window(opex_thu) is True
    assert _is_opex_fear_veto_window(non_opex) is False

    # USOIL must ALWAYS be blocked with 0.0 lot multiplier in SHADOW mode
    oil_dec = asyncio.run(evaluate_symbol_cio("USOIL.FOREX", store=tmp_store, now_utc=non_opex, persist=True))
    assert oil_dec.mode == "SHADOW"
    assert oil_dec.action == "HOLD"
    assert oil_dec.lot_multiplier == 0.0
    assert oil_dec.guardrails["usoil_trend_class_x_blocked"] is True

    # NDX during OPEX window reduces size
    ndx_opex = asyncio.run(evaluate_symbol_cio("NDX.INDX", store=tmp_store, now_utc=opex_thu, persist=True))
    assert ndx_opex.mode == "SHADOW"
    assert ndx_opex.guardrails["opex_fear_veto"] is True
    assert ndx_opex.lot_multiplier <= 0.5

    sb = tmp_store.get_shadow_scoreboard()
    assert sb["execution_mode"] == "SHADOW"
    assert sb["eligible_for_live"] is False
    assert sb["total_decisions"] == 2

    # Live news phase returns clean structure even offline
    phase = evaluate_live_news_phase("NDX.INDX", store=tmp_store, now_utc=non_opex)
    assert phase["symbol"] == "NDX.INDX"
    assert phase["phase"] in ("CLEAR", "PRE_EVENT_CAUTION", "SHOCK_ABSORBING", "POST_ABSORPTION_DRIFT", "BREAKING_STORY_WATCH")


def test_second_brain_fastapi_router_endpoints(tmp_store: SecondBrainStore, monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    import routers.second_brain_router as sbr
    import services.second_brain.memory_store as ms
    from services.admin_auth import require_admin

    monkeypatch.setattr(sbr, "get_brain_store", lambda: tmp_store)
    monkeypatch.setattr(ms, "get_brain_store", lambda: tmp_store)

    app = FastAPI()
    app.include_router(sbr.router)
    client = TestClient(app)

    # Unauthenticated POST must return 401 (admin guard verified)
    r_unauth = client.post("/api/brain/sync")
    assert r_unauth.status_code == 401

    # Override require_admin for authenticated operator tests
    app.dependency_overrides[require_admin] = lambda: {"email": "admin@test", "role": "admin"}

    r_sync = client.post("/api/brain/sync")
    assert r_sync.status_code == 200 and r_sync.json()["ok"] is True

    r_ov = client.get("/api/brain/overview")
    assert r_ov.status_code == 200
    ov = r_ov.json()
    assert ov["ok"] is True
    assert ov["ai_provider"] == "ANTIGRAVITY_ONLY"
    assert ov["antigravity"]["deepseek_enabled"] is False
    assert ov["antigravity"]["kimi_enabled"] is False
    assert ov["antigravity"]["claude_cli_used"] is False
    assert ov["kpis"]["total_nodes"] > 20
    assert ov["scoreboard"]["execution_mode"] == "SHADOW"

    r_gr = client.get("/api/brain/graph?symbol=GDAXI.INDX")
    assert r_gr.status_code == 200
    dax_strats = [n for n in r_gr.json()["nodes"] if n["node_type"] == "strategy" and n["symbol"] == "GDAXI.INDX"]
    dax_disk = list((_BACKEND_DIR / "data" / "evolution" / "go_live_cards").glob("*dax*.json"))
    assert len(dax_strats) >= len(dax_disk) >= 2  # Verifies Bug #1 fix: ZERO DAX cards collide with NDX!

    # Default ALL graph slice must prioritize symbol hubs and return visible connecting edges
    r_gr_all = client.get("/api/brain/graph?symbol=ALL&limit=220")
    assert r_gr_all.status_code == 200
    all_nodes = r_gr_all.json()["nodes"]
    assert sum(1 for n in all_nodes if n["node_type"] == "symbol") == 4
    assert len(r_gr_all.json()["edges"]) >= 50

    r_wk = client.get("/api/brain/wiki")
    assert r_wk.status_code == 200 and r_wk.json()["count"] >= 10

    r_sq = client.get("/api/brain/wiki/search?q=XAU+EMA200")
    assert r_sq.status_code == 200 and r_sq.json()["count"] >= 1

    r_cio = client.get("/api/brain/cio")
    assert r_cio.status_code == 200 and len(r_cio.json()["directives"]) == 4

    r_nr = client.get("/api/brain/news-reactions")
    assert r_nr.status_code == 200 and len(r_nr.json()["live_phases"]) == 4

    r_hyp = client.get("/api/brain/hypotheses")
    assert r_hyp.status_code == 200 and r_hyp.json()["ok"] is True

    r_inb = client.get("/api/brain/antigravity/inbox")
    assert r_inb.status_code == 200 and r_inb.json()["ai_provider"] == "ANTIGRAVITY_ONLY"


def test_symbol_collision_guard_and_antigravity_only_purity():
    # Bug #1 regression: "NDX" must NEVER match ".INDX" in GDAXI.INDX
    assert normalize_symbol("GDAXI.INDX") == "GDAXI.INDX"
    assert normalize_symbol("GDAXI.INDX (GER40)") == "GDAXI.INDX"
    assert normalize_symbol("DAX40") == "GDAXI.INDX"
    assert normalize_symbol("NDX.INDX") == "NDX.INDX"

    # Strict ANTIGRAVITY_ONLY purity check: zero imports of llm_router / deepseek / kimi / claude CLI
    sb_dir = _BACKEND_DIR / "services" / "second_brain"
    forbidden_imports = ("llm_router", "deepseek", "moonshot", "anthropic", "claude_decider")
    for py_file in list(sb_dir.glob("*.py")) + [_BACKEND_DIR / "routers" / "second_brain_router.py"]:
        text = py_file.read_text(encoding="utf-8")
        for line in text.splitlines():
            stripped = line.strip()
            if stripped.startswith(("import ", "from ")):
                low = stripped.lower()
                for bad in forbidden_imports:
                    assert bad not in low, f"Forbidden LLM import '{bad}' found in {py_file.name}: {line}"


def test_live_breaking_news_eye_and_antigravity_reflection(tmp_store: SecondBrainStore, monkeypatch):
    from services.second_brain.antigravity_bridge import (
        apply_antigravity_reflection,
        build_antigravity_review_packet,
    )
    import services.second_brain.live_observer as lo

    async def _fake_price(sym: str):
        return 25000.0 if sym == "NDX.INDX" else 3800.0

    monkeypatch.setattr(lo, "_fetch_live_price", _fake_price)

    story = {
        "id": "st_test_1",
        "headline": "Fed Chair signals unexpected pause in rate cuts",
        "event_type": "central_bank",
        "urgency": "breaking",
        "relevance": 90,
        "symbols": ["NDX.INDX", "XAUUSD"],
        "first_source": "reuters",
        "first_seen_at": "2026-12-09T14:00:00+00:00",
        "seeded": False,
    }
    tracked = asyncio.run(lo.handle_breaking_news_event(story, store=tmp_store))
    assert tracked == 2
    assert len(tmp_store.list_live_news_tracking(status="TRACKING")) == 2

    packet = build_antigravity_review_packet(store=tmp_store, write_file=False)
    assert packet["ai_provider"] == "ANTIGRAVITY_ONLY"
    assert packet["unreviewed_count"] == 2
    event_ids = [e["id"] for e in packet["pending_events"]]

    # Verify Antigravity reflection caps unverified verbal lessons at C+ (no self-promotion to Class A!)
    res = apply_antigravity_reflection(
        {
            "verdict_summary": "Fed pause shock monitored; waiting for T80 absorption.",
            "reviewed_event_ids": event_ids,
            "lessons": [
                {
                    "id": "fed_pause_obs",
                    "symbol": "NDX.INDX",
                    "title": "Fed pause shock observation",
                    "evidence_class": "A",  # must be capped to C+ until 6/6 quantitative test!
                    "summary": "Observed live spike; needs 6/6 test before live use.",
                }
            ],
        },
        store=tmp_store,
    )
    assert res["events_marked_reviewed"] == 2
    assert res["lessons_added"] == 1
    lesson_nodes = [n for n in tmp_store.get_graph(node_types=["lesson"])["nodes"] if n["id"] == "lesson:fed_pause_obs"]
    assert len(lesson_nodes) == 1
    assert lesson_nodes[0]["evidence_class"] == "C+"


def test_bot_brain_shield_shadow_vs_block():
    import importlib.util
    shield_path = _BACKEND_DIR.parent / "yeni deneme" / "brain_shield.py"
    spec = importlib.util.spec_from_file_location("brain_shield", shield_path)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)

    class ShadowCfg:
        BRAIN_SHIELD_ENABLED = True
        BRAIN_SHIELD_BLOCK = False

    class BlockCfg:
        BRAIN_SHIELD_ENABLED = True
        BRAIN_SHIELD_BLOCK = True

    pause_dir = {"action": "WAIT_NEWS_ABSORPTION", "lot_multiplier": 0.0, "news_phase": "SHOCK_ABSORBING", "reasoning": "CPI T80 wait"}
    s_res = mod.check_brain_shield("NAS100", "C3B", "BUY", config_obj=ShadowCfg(), directive_override=pause_dir)
    assert s_res["allow"] is True and s_res["shadow_would_block"] is True and s_res["lot_multiplier"] == 1.0

    b_res = mod.check_brain_shield("NAS100", "C3B", "BUY", config_obj=BlockCfg(), directive_override=pause_dir)
    assert b_res["allow"] is False and b_res["shadow_would_block"] is True and b_res["lot_multiplier"] == 0.0


def test_go_live_card_metric_extraction_and_shadow_precedence(tmp_store: SecondBrainStore):
    ingest_go_live_cards(tmp_store)
    nodes = tmp_store.get_graph(node_types=["strategy"], include_graveyard=True, limit_nodes=500)["nodes"]
    by_id = {n["id"]: n for n in nodes}

    # Verify previously-empty multi-schema cards now extract real OOS metrics
    if "strat:dax_xetra_bond_2sm" in by_id:
        m = by_id["strat:dax_xetra_bond_2sm"]["metrics"]
        assert m.get("n") and m.get("wr") and m.get("avg_r") is not None
    if "strat:xau_upg_tda_d1atr" in by_id:
        m = by_id["strat:xau_upg_tda_d1atr"]["metrics"]
        assert m.get("n") and m.get("wr") and m.get("avg_r") is not None

    # Verify "LIVE adayı (önce GÖLGE)" is NEVER mispromoted to LIVE and maps to NDX.INDX
    if "strat:qs06_son_seans" in by_id:
        qs06 = by_id["strat:qs06_son_seans"]
        assert qs06["status"] == "SHADOW"
        assert qs06["symbol"] == "NDX.INDX"

    # Vast majority of cards must have extracted metrics (previously 81/121 were empty!)
    empty_metric_cards = [
        n["id"]
        for n in nodes
        if all((n.get("metrics") or {}).get(k) is None for k in ("n", "wr", "avg_r", "avg_bp", "sum_r"))
    ]
    assert len(empty_metric_cards) <= 15, f"Too many empty-metric cards: {empty_metric_cards}"


def test_qmd_turkish_diacritic_search_ranking(tmp_store: SecondBrainStore):
    from services.second_brain.schema import NewsReactionProfile

    seed_foundational_nodes(tmp_store)
    ingest_gate_registry(tmp_store)
    tmp_store.upsert_news_reactions([
        NewsReactionProfile(
            id="rx:NDX.INDX:FOMC:ALL",
            symbol="NDX.INDX",
            event_type="FOMC",
            vix_bucket="ALL",
            sample_n=52,
            t50_median_min=7.0,
            t80_median_min=32.0,
            vol_halflife_min=120.0,
            continuation_60m_rate=0.49,
            placebo_cont_60m_rate=0.50,
            drift_60m_bp=-1.2,
            signature="CHOP_MEAN_REVERT",
            evidence_class="A-",
        )
    ])
    tmp_store.rebuild_wiki()

    # Turkish query with diacritics must rank FOMC reaction profile in top 3 (not pitfall E108!)
    fomc_hits = tmp_store.hybrid_recall_search("FOMC kaç dakika", limit=5)
    assert len(fomc_hits) >= 1
    assert any("FOMC" in (h["title"] + " " + h["path"] + " " + h["snippet"]).upper() for h in fomc_hits[:3])
    assert "E108" not in fomc_hits[0]["title"]

    # ASCII query without diacritics must still match Turkish wiki/node text ("altın ayı")
    xau_hits = tmp_store.hybrid_recall_search("altin ayi EMA200", limit=5)
    assert len(xau_hits) >= 1
    assert any("XAU" in (h["title"] + " " + h["snippet"]).upper() for h in xau_hits[:3])


def test_meta_cio_offline_daily_snapshot_d1_ema200_and_staleness(tmp_store: SecondBrainStore, monkeypatch):
    import services.second_brain.meta_cio as mc

    seed_foundational_nodes(tmp_store)
    monkeypatch.setattr(mc, "_load_yahoo_daily_snapshot", lambda sym: None)

    now = datetime(2026, 12, 8, 15, 0, tzinfo=timezone.utc)
    # Fresh snapshot showing XAUUSD below D1 EMA200 -> MUST trigger PAUSE_DANGER_ZONE even offline!
    tmp_store.set_meta(
        "latest_daily_snapshots",
        {
            "XAUUSD": {
                "date": "2026-12-07",
                "close": 2400.0,
                "ema200": 2550.0,
                "d1_above_ema200": False,
                "dd60_pct": -9.2,
            }
        },
    )
    bear_dec = asyncio.run(evaluate_symbol_cio("XAUUSD", store=tmp_store, now_utc=now, persist=False))
    assert bear_dec.action == "PAUSE_DANGER_ZONE"
    assert bear_dec.lot_multiplier == 0.0
    assert bear_dec.guardrails["xau_bear_guard_d1_ema200"] is True
    assert bear_dec.guardrails["snapshot_stale"] is False

    # Stale snapshot (>45d old) -> MUST NOT blindly trigger bear pause; flags snapshot_stale=True
    tmp_store.set_meta(
        "latest_daily_snapshots",
        {
            "XAUUSD": {
                "date": "2024-01-01",
                "close": 2000.0,
                "ema200": 2100.0,
                "d1_above_ema200": False,
                "dd60_pct": -12.0,
            }
        },
    )
    stale_dec = asyncio.run(evaluate_symbol_cio("XAUUSD", store=tmp_store, now_utc=now, persist=False))
    assert stale_dec.guardrails["snapshot_stale"] is True
    assert stale_dec.guardrails["d1_above_ema200"] is None
    assert stale_dec.guardrails["xau_bear_guard_d1_ema200"] is False


def test_5m_candle_close_two_arg_datahub_contract_and_shock_detection(tmp_store: SecondBrainStore, monkeypatch):
    import services.second_brain.live_observer as lo
    import services.data_fetcher as df_mod

    monkeypatch.setattr(lo, "get_brain_store", lambda: tmp_store)
    # 24 calm 5m candles (range=10) + 1 giant 5m shock candle (range=60 -> 6.0x ATR >= 3.5x)
    candles = [
        {"timestamp": 1700000000 + i * 300, "open": 25000.0, "high": 25005.0, "low": 24995.0, "close": 25002.0}
        for i in range(24)
    ]
    candles.append({"timestamp": 1700000000 + 24 * 300, "open": 25000.0, "high": 25060.0, "low": 25000.0, "close": 25055.0})

    async def _fake_ohlc(sym: str, tf: str, limit: int = 30):
        return candles

    monkeypatch.setattr(df_mod, "fetch_ohlc_data", _fake_ohlc)

    # Call with EXACT 2-arg DataHub contract (symbol, timeframe) — previously crashed with TypeError!
    asyncio.run(lo.on_5m_candle_close("NDX.INDX", "5m"))
    inbox = tmp_store.list_antigravity_inbox(unreviewed_only=True)
    assert any(ev["event_kind"] == "PRICE_SHOCK" and ev["symbol"] == "NDX.INDX" for ev in inbox)


def test_shadow_scoreboard_blocks_frozen_and_overlapping_inflation(tmp_store: SecondBrainStore, monkeypatch):
    import services.second_brain.meta_cio as mc
    import services.data_fetcher as df_mod

    seed_foundational_nodes(tmp_store)
    t0 = datetime(2026, 12, 9, 10, 0, tzinfo=timezone.utc)
    t1 = datetime(2026, 12, 9, 10, 15, tzinfo=timezone.utc)

    async def _frozen_price(sym: str):
        return 26445.4

    monkeypatch.setattr(df_mod, "fetch_latest_price", _frozen_price)

    # Two evaluations 15m apart with identical action must persist ONLY ONCE (Gate #6 non-overlapping!)
    asyncio.run(mc.evaluate_symbol_cio("NDX.INDX", store=tmp_store, now_utc=t0, persist=True))
    asyncio.run(mc.evaluate_symbol_cio("NDX.INDX", store=tmp_store, now_utc=t1, persist=True))
    decs = tmp_store.list_shadow_decisions(symbol="NDX.INDX", limit=10)
    assert len(decs) == 1

    # Manually backdate decision by 5h and resolve with IDENTICAL frozen price -> must mark FROZEN_FEED_SKIP (not fake 0.0R!)
    with tmp_store._connect() as conn:
        conn.execute("UPDATE shadow_decisions SET decided_at = '2026-12-09T01:00:00+00:00' WHERE id = ?", (decs[0]["id"],))
    # The resolver now prices the 4h horizon from the 5m bar at decided_at+4h (not "now").
    horizon_ms = int(datetime(2026, 12, 9, 5, 0, tzinfo=timezone.utc).timestamp() * 1000)

    async def _frozen_bars(sym: str, tf: str = "5m", limit: int = 600):
        return [{"timestamp": horizon_ms, "open": 26445.4, "high": 26445.4, "low": 26445.4, "close": 26445.4}]

    monkeypatch.setattr(df_mod, "fetch_ohlc_data", _frozen_bars)
    resolved_n = asyncio.run(mc.resolve_pending_shadow_decisions(store=tmp_store))
    assert resolved_n == 0
    row = tmp_store.list_shadow_decisions(symbol="NDX.INDX", limit=1)[0]
    assert row["resolved_outcome"] == "FROZEN_FEED_SKIP"
    assert row["resolved_r"] is None
    sb = tmp_store.get_shadow_scoreboard()
    assert sb["resolved_decisions"] == 0
    assert sb["graduation_gates"]["volume_150"] is False






def test_shadow_resolver_never_grades_with_a_late_price(tmp_store: SecondBrainStore, monkeypatch):
    """No bar near decided_at+4h (feed gap / weekend) → NO_PRICE_AT_HORIZON, never a later price."""
    import services.second_brain.meta_cio as mc
    import services.data_fetcher as df_mod

    seed_foundational_nodes(tmp_store)

    async def _price(sym: str):
        return 26000.0

    async def _no_bars(sym: str, tf: str = "5m", limit: int = 600):
        return []

    monkeypatch.setattr(df_mod, "fetch_latest_price", _price)
    monkeypatch.setattr(df_mod, "fetch_ohlc_data", _no_bars)
    t0 = datetime(2026, 12, 9, 10, 0, tzinfo=timezone.utc)
    asyncio.run(mc.evaluate_symbol_cio("NDX.INDX", store=tmp_store, now_utc=t0, persist=True))
    dec = tmp_store.list_shadow_decisions(symbol="NDX.INDX", limit=1)[0]
    with tmp_store._connect() as conn:
        conn.execute("UPDATE shadow_decisions SET decided_at = '2026-12-01T01:00:00+00:00', entry_price = 25000 WHERE id = ?", (dec["id"],))
    assert asyncio.run(mc.resolve_pending_shadow_decisions(store=tmp_store)) == 0
    row = tmp_store.list_shadow_decisions(symbol="NDX.INDX", limit=1)[0]
    assert row["resolved_outcome"] == "NO_PRICE_AT_HORIZON"
    assert row["resolved_r"] is None
    assert row["guardrails"].get("writer") in ("local", "railway")
    assert tmp_store.get_shadow_scoreboard()["graduation_gates"]["guardrails_verified"] is False
