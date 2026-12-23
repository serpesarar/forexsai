"""Unit & integration tests for calistir/nasdaq_bildirici (A + B + C + D).

Runs cleanly on Mac without MetaTrader5 using fake MT5 objects and fake HTTP
transports. Also enforces an AST read-only security check (zero order_send).
"""
from __future__ import annotations

import ast
import sys
import types
from datetime import datetime, timezone
from pathlib import Path

import pytest

PKG_DIR = Path(__file__).resolve().parent
REPO_ROOT = PKG_DIR.parents[1]
if str(PKG_DIR) not in sys.path:
    sys.path.insert(0, str(PKG_DIR))

import channels as ch  # noqa: E402
import context_provider as cp  # noqa: E402
import formatter as fmt  # noqa: E402
import nasdaq_bildirici as nb  # noqa: E402
import stats_engine as se  # noqa: E402


# ── 1. Strict Read-Only AST Guard ───────────────────────────────────────────

def test_strict_read_only_no_order_apis():
    """No module in calistir/nasdaq_bildirici may ever call MT5 order APIs."""
    forbidden = {"order_send", "order_check", "TRADE_ACTION_DEAL", "TRADE_ACTION_SLTP", "TRADE_ACTION_PENDING"}
    for py_file in PKG_DIR.glob("*.py"):
        if py_file.name.startswith("test_"):
            continue
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        names = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Name):
                names.add(node.id)
            elif isinstance(node, ast.Attribute):
                names.add(node.attr)
        hit = names & forbidden
        assert not hit, f"{py_file.name} references forbidden trading APIs: {hit}"


# ── 2. Context Provider (Strategy, VIX, Session Quality) ────────────────────

def test_resolve_strategy_all_known_offsets():
    base = 52890969
    assert cp.resolve_strategy(base + 4, "", base)["code"] == "DAYCOMBO"
    assert cp.resolve_strategy(base + 6, "", base)["code"] == "REENTRY"
    assert cp.resolve_strategy(base + 8, "fxs C3B", base)["code"] == "C3B"
    assert cp.resolve_strategy(base + 20, "CDEC NDX SELL", base)["code"] == "DECIDER"
    assert cp.resolve_strategy(base + 20, "fxs XAUTDA", base)["code"] == "KATALOG_ESKI"
    assert cp.resolve_strategy(0, "", base)["code"] == "MANUEL"


def test_session_time_quality_labels():
    # Wednesday 13:30 UTC -> Golden hour
    q_gold = cp.session_time_quality(datetime(2026, 12, 16, 13, 30, tzinfo=timezone.utc))
    assert q_gold["quality"] == "golden"
    # Wednesday 16:00 UTC -> Cool hour
    q_cool = cp.session_time_quality(datetime(2026, 12, 16, 16, 0, tzinfo=timezone.utc))
    assert q_cool["quality"] == "cool"
    # Friday 14:00 UTC -> Friday brake
    q_fri = cp.session_time_quality(datetime(2026, 12, 18, 14, 0, tzinfo=timezone.utc))
    assert q_fri["quality"] == "friday_brake"
    # Saturday -> Closed
    q_sat = cp.session_time_quality(datetime(2026, 12, 19, 14, 0, tzinfo=timezone.utc))
    assert q_sat["quality"] == "closed"


def test_vix_cache_and_interpretation():
    calls = []

    def fake_get(url: str, timeout: float):
        calls.append(url)
        return {"vix": {"value": 21.45, "source": "nowcast_pep_yahoo", "age_s": 42}}

    now = [1000.0]
    vc = cp.VixContextCache("https://api.example.com", ttl_sec=120.0, http_get_json=fake_get, now_fn=lambda: now[0])
    r1 = vc.get()
    assert r1["available"] is True
    assert r1["regime"] == "high"
    assert r1["value"] == 21.45
    assert r1["stale"] is False
    # Cached within TTL
    r2 = vc.get()
    assert len(calls) == 1 and r2["value"] == 21.45
    # Expired after TTL
    now[0] += 130.0
    vc.get()
    assert len(calls) == 2


# ── 3. Stats Engine (Causal Post-SL Path + Recent Form) ─────────────────────

def test_evaluate_post_sl_path_causal_clean_and_dirty():
    # BUY trade: entry 20000, SL hit at 19900 (risk=100), TP 20080 -> TP50 = 20040, stop2 = 19800
    # Bar at t=1000 MUST NOT be used (strictly > sl_epoch).
    bars = [
        {"time": 1000, "high": 20500.0, "low": 19850.0},  # same timestamp -> ignored!
        {"time": 1300, "high": 19980.0, "low": 19880.0},  # +5m: still below entry
        {"time": 1600, "high": 20045.0, "low": 19950.0},  # +10m: hits Entry & TP50 cleanly!
        {"time": 1900, "high": 20090.0, "low": 20010.0},  # +15m: hits Full TP cleanly!
    ]
    bt = [b["time"] for b in bars]
    res = se.evaluate_post_sl_path("BUY", 20000.0, 19900.0, 20080.0, 1000, bt, bars)
    assert res is not None
    assert res["entry_4h"] is True
    assert res["tp50_4h"] is True
    assert res["tp100_4h"] is True
    assert res["clean_tp50_24h"] is True
    assert res["clean_tp100_24h"] is True
    assert res["min_to_tp50"] == pytest.approx(10.0)
    assert res["min_to_tp100"] == pytest.approx(15.0)

    # Now test dirty recovery: dips to stop2 (19790 <= 19800) before bouncing after 5h (outside 4h)
    bars_dirty = [
        {"time": 1300, "high": 19920.0, "low": 19790.0},        # breaks -1R beyond SL!
        {"time": 1000 + 5 * 3600, "high": 20090.0, "low": 20000.0},  # hits TP at +5h
    ]
    bt_d = [b["time"] for b in bars_dirty]
    res_d = se.evaluate_post_sl_path("BUY", 20000.0, 19900.0, 20080.0, 1000, bt_d, bars_dirty)
    assert res_d is not None
    assert res_d["tp50_4h"] is False
    assert res_d["tp100_4h"] is False
    assert res_d["tp50_24h"] is True
    assert res_d["tp100_24h"] is True
    assert res_d["clean_tp50_24h"] is False
    assert res_d["clean_tp100_24h"] is False


def test_compute_stats_form_and_post_sl_aggregation():
    base = 52890969
    # 6 DAYCOMBO BUY trades: 1 TP, 5 SL (so sl_eval >= 5)
    trades = [
        {"ticket": 1, "magic": base + 4, "direction": "BUY", "open_price": 20000.0, "close_price": 20080.0,
         "sl": 19890.0, "tp": 20080.0, "profit": 400.0, "commission": 0.0, "swap": 0.0,
         "comment": "[tp]", "close_epoch": 1000, "reason": 5},
    ]
    bars = []
    for i in range(5):
        t0 = 100000 + i * 100000
        trades.append({
            "ticket": 2 + i, "magic": base + 4, "direction": "BUY",
            "open_price": 20000.0, "close_price": 19890.0, "sl": 19890.0, "tp": 20080.0,
            "profit": -550.0, "commission": 0.0, "swap": 0.0,
            "comment": "[sl]", "close_epoch": t0, "reason": 4,
        })
        # First 3 recover cleanly within 30m; last 2 keep dropping
        if i < 3:
            bars.append({"time": t0 + 1800, "high": 20090.0, "low": 19895.0})
        else:
            bars.append({"time": t0 + 1800, "high": 19900.0, "low": 19600.0})

    stats = se.compute_stats(trades, bars=bars, magic_base=base)
    dc = stats["strategies"]["DAYCOMBO:BUY"]
    assert dc["n"] == 6
    assert dc["tp_n"] == 1 and dc["sl_n"] == 5
    assert dc["recent_form"]["streak"] == "5L"
    assert dc["post_sl"]["sl_eval"] == 5
    assert dc["post_sl"]["tp50_4h_pct"] == 60.0
    assert dc["post_sl"]["clean_tp100_24h_pct"] == 60.0

    lu = se.lookup_strategy_stats(stats, "DAYCOMBO", "BUY")
    assert lu["use_own_post_sl"] is True


# ── 4. Multi-Channel Dispatcher (ntfy UTF-8 JSON + Telegram HTML) ───────────

def test_channels_ntfy_and_telegram_dispatch():
    sent: list[tuple[str, dict, dict]] = []

    def fake_post(url: str, body: dict, headers: dict, timeout: float):
        sent.append((url, body, headers))
        return 200, '{"ok": true}'

    ntfy = ch.NtfyChannel(topic="forexsai-test-topic", server_url="https://ntfy.sh", token="tok123", post_fn=fake_post)
    tg = ch.TelegramChannel(bot_token="123:ABC", chat_ids="111, 222", post_fn=fake_post)
    disp = ch.MultiChannelDispatcher([ntfy, tg])

    assert disp.active_channel_names() == ["ntfy", "telegram"]
    payload = ch.NotificationPayload(
        title="🟢 NAS100 BUY AÇILDI — ŞĞÜÖÇİ",
        text_plain="Giriş: 21.500,0",
        text_html="<b>Giriş:</b> 21.500,0",
        priority=4,
        tags=("green_circle",),
    )
    res = disp.send_all(payload)
    assert all(r["ok"] for r in res)
    # 1 ntfy call + 2 Telegram chat calls
    assert len(sent) == 3
    assert sent[0][0] == "https://ntfy.sh"
    assert sent[0][1]["topic"] == "forexsai-test-topic"
    assert "ŞĞÜÖÇİ" in sent[0][1]["title"]
    assert sent[0][2]["Authorization"] == "Bearer tok123"
    assert sent[1][1]["chat_id"] == "111" and sent[2][1]["chat_id"] == "222"


# ── 5. Full Watcher Lifecycle (Hydrate -> Open -> SL Close -> Live Recovery -> Daily Summary) ──

class FakeMT5:
    DEAL_ENTRY_IN = 0
    DEAL_ENTRY_OUT = 1

    def __init__(self) -> None:
        self.positions: list[Any] = []
        self.deals_by_pos: dict[int, list[Any]] = {}
        self.ticks: dict[str, Any] = {}

    def positions_get(self):
        return list(self.positions)

    def history_deals_get(self, position: int = 0):
        return list(self.deals_by_pos.get(position, []))

    def symbol_info_tick(self, sym: str):
        return self.ticks.get(sym)

    def last_error(self):
        return (0, "ok")


def test_full_end_to_end_watcher_lifecycle(tmp_path: Path):
    mt5 = FakeMT5()
    sent_payloads: list[ch.NotificationPayload] = []

    class CaptureChannel:
        name = "capture"
        enabled = True

        def send(self, p: ch.NotificationPayload):
            sent_payloads.append(p)
            return {"channel": "capture", "ok": True}

    disp = ch.MultiChannelDispatcher([CaptureChannel()])
    vix = cp.VixContextCache("", http_get_json=lambda u, t: {})

    # Pre-seed stats cache with DAYCOMBO stats
    stats = se.compute_stats(
        [{"ticket": i, "magic": 52890969 + 4, "direction": "BUY", "open_price": 21000.0,
          "close_price": 20890.0 if i <= 5 else 21080.0, "sl": 20890.0, "tp": 21080.0,
          "profit": -550.0 if i <= 5 else 400.0, "commission": 0.0, "swap": 0.0,
          "comment": "[sl]" if i <= 5 else "[tp]", "close_epoch": 10000 * i, "reason": 4 if i <= 5 else 5}
         for i in range(1, 11)],
        bars=[{"time": 10000 * i + 600, "high": 21100.0, "low": 20895.0} for i in range(1, 6)],
    )

    clock = [datetime(2026, 12, 22, 14, 30, tzinfo=timezone.utc)]  # Tue 09:30 ET
    watcher = nb.NasdaqWatcher(
        mt5=mt5,
        dispatcher=disp,
        vix_cache=vix,
        stats_cache=stats,
        settings={
            "MAGIC_NUMBER": 52890969, "NASDAQ_SYMBOL": "NAS100",
            "NOTIFY_CLOSE": True, "NOTIFY_SL_RECOVERY": True, "NOTIFY_DAILY_SUMMARY": True,
        },
        state_path=tmp_path / "state.json",
        log_path=tmp_path / "log.jsonl",
        now_utc_fn=lambda: clock[0],
    )

    # Step 0: Pre-existing open position on first launch -> hydrated silently (no spam!)
    mt5.positions = [
        types.SimpleNamespace(ticket=100, symbol="NAS100", type=0, volume=5.0,
                              price_open=21000.0, sl=20890.0, tp=21080.0, magic=52890969 + 4, comment="old"),
    ]
    c0 = watcher.step()
    assert c0["opened"] == 0 and len(sent_payloads) == 0

    # Step 1: Brand-new DAYCOMBO BUY opens (plus non-Nasdaq XAUUSD ignored!)
    mt5.positions.append(
        types.SimpleNamespace(ticket=200, symbol="NAS100", type=0, volume=5.0,
                              price_open=21500.0, sl=21390.0, tp=21580.0, magic=52890969 + 4, comment="fxs daycombo"),
    )
    mt5.positions.append(
        types.SimpleNamespace(ticket=201, symbol="XAUUSD", type=0, volume=0.05,
                              price_open=2650.0, sl=2630.0, tp=2680.0, magic=52890969 + 14, comment="xau"),
    )
    c1 = watcher.step()
    assert c1["opened"] == 1
    assert sent_payloads[-1].event_kind == "open"
    assert "DAYCOMBO" in sent_payloads[-1].title
    assert "TP %50" in sent_payloads[-1].text_plain
    assert "50% TP" in sent_payloads[-1].text_plain
    assert "Temiz" in sent_payloads[-1].text_plain
    assert "Clean" in sent_payloads[-1].text_plain
    # Light-weight typography check: at most ONE <b> tag in Telegram HTML!
    assert sent_payloads[-1].text_html.count("<b>") == 1
    assert "<blockquote>" in sent_payloads[-1].text_html

    # Step 2: Ticket 200 hits SL at 21390 -> close alert + 24h post-SL recovery watch registered!
    clock[0] = datetime(2026, 12, 22, 15, 0, tzinfo=timezone.utc)
    mt5.positions = [p for p in mt5.positions if p.ticket != 200]
    mt5.deals_by_pos[200] = [
        types.SimpleNamespace(entry=1, price=21390.0, profit=-550.0, commission=0.0, swap=0.0,
                              comment="[sl 21390]", reason=4, time=int(clock[0].timestamp())),
    ]
    c2 = watcher.step()
    assert c2["closed"] == 1
    assert sent_payloads[-1].event_kind == "close_sl"
    assert "200" in watcher.state["sl_watches"]
    assert watcher.state["sl_watches"]["200"]["tp50"] == pytest.approx(21540.0)

    # Step 3: Live price bounces cleanly (without touching stop2=21280) to TP 50% (21545)
    clock[0] = datetime(2026, 12, 22, 15, 45, tzinfo=timezone.utc)
    mt5.ticks["NAS100"] = types.SimpleNamespace(bid=21545.0, ask=21546.5)
    c3 = watcher.step()
    assert c3["sl_rec"] == 1
    assert sent_payloads[-1].event_kind == "sl_recovery_tp50"
    assert "Temiz dönüş" in sent_payloads[-1].text_plain

    # Step 4: Live price reaches Full TP (21582) -> alert fires & watch completes
    clock[0] = datetime(2026, 12, 22, 16, 10, tzinfo=timezone.utc)
    mt5.ticks["NAS100"] = types.SimpleNamespace(bid=21582.0, ask=21583.5)
    c4 = watcher.step()
    assert c4["sl_rec"] == 1
    assert sent_payloads[-1].event_kind == "sl_recovery_tp100"
    assert "200" not in watcher.state["sl_watches"]

    # Step 5: NY Close (16:20 ET = 21:20 UTC in winter EST) -> Daily summary fires once!
    clock[0] = datetime(2026, 12, 22, 21, 20, tzinfo=timezone.utc)
    c5 = watcher.step()
    assert c5["summary"] == 1
    assert sent_payloads[-1].event_kind == "daily_summary"
    assert "TP %50'ye dönen 1" in sent_payloads[-1].text_plain
    assert "50% TP 1" in sent_payloads[-1].text_plain
    assert sent_payloads[-1].text_html.count("<b>") == 1

    # Step 6: Next tick on same NY date does NOT duplicate daily summary
    clock[0] = datetime(2026, 12, 22, 21, 25, tzinfo=timezone.utc)
    c6 = watcher.step()
    assert c6["summary"] == 0


def test_sell_dirty_recovery_and_time_exit_catalog_formatting(tmp_path: Path):
    """Verify SELL post-SL dirty (-1R breached first) recovery and time-exit catalog open alert."""
    mt5 = FakeMT5()
    sent: list[ch.NotificationPayload] = []

    class Cap:
        name = "cap"
        enabled = True
        def send(self, p):
            sent.append(p)
            return {"channel": "cap", "ok": True}

    catalog = {
        "KORKU": {
            "ad": "KORKU GECESİ — K1-T30 + XP (NAS100)",
            "isabet": "%77", "n": 324, "ort": "+74 bp/işlem", "sinif": "B",
            "sl": "yok (acil SL %13)", "tp": "ilk yükselen 16:00 ET", "tutus": "ort 1,5g",
            "dusus": "ort −155 bp, medyan −96 bp",
        }
    }
    stats = se.compute_stats([], bars=None, magic_base=52890969, catalog_rules=catalog)
    clock = [datetime(2026, 12, 22, 15, 0, tzinfo=timezone.utc)]
    w = nb.NasdaqWatcher(
        mt5=mt5,
        dispatcher=ch.MultiChannelDispatcher([Cap()]),
        vix_cache=cp.VixContextCache("", http_get_json=lambda u, t: {}),
        stats_cache=stats,
        settings={"MAGIC_NUMBER": 52890969, "NASDAQ_SYMBOL": "NAS100",
                  "NOTIFY_CLOSE": True, "NOTIFY_SL_RECOVERY": True},
        state_path=tmp_path / "s2.json",
        log_path=tmp_path / "l2.jsonl",
        now_utc_fn=lambda: clock[0],
    )
    w.step()  # hydrate empty

    # 1) Time-exit KORKU BUY (no fixed TP -> tp=0)
    mt5.positions = [
        types.SimpleNamespace(ticket=300, symbol="NAS100", type=0, volume=0.75,
                              price_open=21000.0, sl=18270.0, tp=0.0, magic=52890969 + 16, comment="fxs KORKU"),
    ]
    w.step()
    assert sent[-1].event_kind == "open"
    assert "KORKU" in sent[-1].title
    assert "Katalog Başarısı" in sent[-1].text_plain
    assert "Catalog Rate" in sent[-1].text_plain
    assert "MAE" in sent[-1].text_plain

    # 2) VIXREG SELL opens (entry 21000, SL 21100, TP 20920 -> TP50=20960, stop2=21200)
    mt5.positions.append(
        types.SimpleNamespace(ticket=301, symbol="NAS100", type=1, volume=0.1,
                              price_open=21000.0, sl=21100.0, tp=20920.0, magic=52890969 + 2, comment="fxs vixreg"),
    )
    w.step()
    assert sent[-1].event_kind == "open" and "SELL" in sent[-1].title

    # SL hit at 21100
    mt5.positions = [p for p in mt5.positions if p.ticket != 301]
    mt5.deals_by_pos[301] = [
        types.SimpleNamespace(entry=1, price=21100.0, profit=-10.0, commission=0.0, swap=0.0,
                              comment="[sl]", reason=4, time=int(clock[0].timestamp())),
    ]
    w.step()
    assert "301" in w.state["sl_watches"]

    # Price first spikes past stop2 (21210 >= 21200 -> dirty!), then drops to TP50 (20955)
    mt5.ticks["NAS100"] = types.SimpleNamespace(bid=21208.5, ask=21210.0)
    w.step()
    assert w.state["sl_watches"]["301"]["broke_2r"] is True

    mt5.ticks["NAS100"] = types.SimpleNamespace(bid=20953.5, ask=20955.0)
    w.step()
    assert sent[-1].event_kind == "sl_recovery_tp50"
    assert "savruldu" in sent[-1].text_plain


def test_post_tp_50p_continuation_buy_and_sell():
    """Verify causal post-TP +50p continuation (UP for BUY, DOWN for SELL) + clean pullback guard."""
    # SELL TP hit at 21000 @ t=1000 -> +50p DOWN target = 20950, pullback guard = 21050
    bars_sell_clean = [
        {"time": 1000, "high": 21200.0, "low": 20800.0},  # same timestamp -> ignored!
        {"time": 1300, "high": 21030.0, "low": 20970.0},  # stays below 21050 pullback
        {"time": 1600, "high": 20980.0, "low": 20945.0},  # hits 20950 cleanly in 10m!
    ]
    r1 = se.evaluate_post_tp_path("SELL", 21000.0, 1000, [b["time"] for b in bars_sell_clean], bars_sell_clean)
    assert r1 is not None
    assert r1["cont50_4h"] is True
    assert r1["cont50_24h"] is True
    assert r1["clean_cont50_24h"] is True
    assert r1["min_to_cont50"] == pytest.approx(10.0)

    # BUY TP hit at 21000 @ t=1000 -> +50p UP target = 21050, pullback guard = 20950
    # First pulls back to 20940 (dirty), then reaches 21060 at +5h (outside 4h, inside 24h)
    bars_buy_dirty = [
        {"time": 1300, "high": 21010.0, "low": 20940.0},
        {"time": 1000 + 5 * 3600, "high": 21060.0, "low": 21000.0},
    ]
    r2 = se.evaluate_post_tp_path("BUY", 21000.0, 1000, [b["time"] for b in bars_buy_dirty], bars_buy_dirty)
    assert r2 is not None
    assert r2["cont50_4h"] is False
    assert r2["cont50_24h"] is True
    assert r2["clean_cont50_24h"] is False


def test_decider_and_manual_excluded_from_stats_and_alerts(tmp_path: Path):
    """Claude Decider (+20) and Manual (0) trades must NEVER notify or pollute bot stats."""
    base = 52890969
    trades = [
        # 5 DAYCOMBO BUY TPs -> included
        *[
            {"ticket": i, "magic": base + 4, "direction": "BUY", "open_price": 21000.0, "close_price": 21080.0,
             "sl": 20890.0, "tp": 21080.0, "profit": 400.0, "commission": 0.0, "swap": 0.0,
             "comment": "[tp]", "close_epoch": 10000 * i, "reason": 5}
            for i in range(1, 6)
        ],
        # 2 DECIDER SELL TPs + 1 MANUEL -> MUST BE EXCLUDED!
        {"ticket": 50, "magic": base + 20, "direction": "SELL", "open_price": 21000.0, "close_price": 20950.0,
         "sl": 21100.0, "tp": 20950.0, "profit": 1.5, "commission": 0.0, "swap": 0.0,
         "comment": "CDEC NDX SELL [tp]", "close_epoch": 90000, "reason": 5},
        {"ticket": 51, "magic": 0, "direction": "BUY", "open_price": 21000.0, "close_price": 21050.0,
         "sl": 20900.0, "tp": 21050.0, "profit": 50.0, "commission": 0.0, "swap": 0.0,
         "comment": "manual", "close_epoch": 95000, "reason": 5},
    ]
    bars = [{"time": 10000 * i + 600, "high": 21140.0, "low": 21070.0} for i in range(1, 6)]
    stats = se.compute_stats(trades, bars=bars, magic_base=base)
    assert stats["total_trades"] == 5
    assert "DECIDER:SELL" not in stats["strategies"]
    assert "MANUEL:BUY" not in stats["strategies"]
    assert stats["strategies"]["DAYCOMBO:BUY"]["post_tp"]["tp_eval"] == 5
    assert stats["strategies"]["DAYCOMBO:BUY"]["post_tp"]["cont50_4h_pct"] == 100.0
    assert stats["strategies"]["DAYCOMBO:BUY"]["post_tp"]["clean_cont50_24h_pct"] == 100.0

    # Live watcher test: Decider opens & closes -> ZERO notifications; DAYCOMBO opens -> 1 unified signal with +50p!
    mt5 = FakeMT5()
    sent: list[ch.NotificationPayload] = []

    class Cap:
        name = "cap"
        enabled = True
        def send(self, p):
            sent.append(p)
            return {"channel": "cap", "ok": True}

    clock = [datetime(2026, 12, 22, 15, 0, tzinfo=timezone.utc)]
    w = nb.NasdaqWatcher(
        mt5=mt5,
        dispatcher=ch.MultiChannelDispatcher([Cap()]),
        vix_cache=cp.VixContextCache("", http_get_json=lambda u, t: {}),
        stats_cache=stats,
        settings={"MAGIC_NUMBER": base, "NASDAQ_SYMBOL": "NAS100"},
        state_path=tmp_path / "s3.json",
        log_path=tmp_path / "l3.jsonl",
        now_utc_fn=lambda: clock[0],
    )
    w.step()  # hydrate empty

    # Decider opens -> must NOT notify
    mt5.positions = [
        types.SimpleNamespace(ticket=400, symbol="NAS100", type=1, volume=0.03,
                              price_open=21000.0, sl=21090.0, tp=20920.0, magic=base + 20, comment="CDEC NDX SELL"),
    ]
    assert w.step()["opened"] == 0 and len(sent) == 0

    # Decider hits SL -> must NOT notify and must NOT create SL watch
    mt5.positions = []
    mt5.deals_by_pos[400] = [
        types.SimpleNamespace(entry=1, price=21090.0, profit=-2.7, commission=0.0, swap=0.0,
                              comment="[sl]", reason=4, time=int(clock[0].timestamp())),
    ]
    assert w.step()["closed"] == 0 and len(sent) == 0 and "400" not in w.state["sl_watches"]

    # Real bot DAYCOMBO opens -> 1 unified bilingual signal containing WR + post-SL + post-TP +50p!
    mt5.positions = [
        types.SimpleNamespace(ticket=401, symbol="NAS100", type=0, volume=5.0,
                              price_open=21500.0, sl=21390.0, tp=21580.0, magic=base + 4, comment="fxs daycombo"),
    ]
    assert w.step()["opened"] == 1 and len(sent) == 1
    msg = sent[0].text_plain
    assert "Başarı Oranı" in msg and "Win Rate" in msg
    assert "SL Olursa Geri Dönüş" in msg and "If SL Hits" in msg
    assert "TP Olursa +50p Yukarı Devam" in msg and "If TP Hits — +50p Up Continuation" in msg
    assert "21.630,0" in msg  # 21580 + 50 = 21630.0!
    assert sent[0].text_html.count("<b>") == 1
    assert sent[0].click_url == ""  # No forexsai.com redirect on tap!
    assert sent[0].tags == ()       # No duplicate emoji in ntfy!

    # Default mode is OPEN-ONLY: SL hit, recovery bounce, and NY close MUST send ZERO alerts!
    mt5.positions = []
    mt5.deals_by_pos[401] = [
        types.SimpleNamespace(entry=1, price=21390.0, profit=-550.0, commission=0.0, swap=0.0,
                              comment="[sl]", reason=4, time=int(clock[0].timestamp())),
    ]
    w.step()
    assert len(sent) == 1
    assert not w.state["sl_watches"]

    mt5.ticks["NAS100"] = types.SimpleNamespace(bid=21600.0, ask=21601.5)
    w.step()
    assert len(sent) == 1

    clock[0] = datetime(2026, 12, 22, 21, 20, tzinfo=timezone.utc)
    w.step()
    assert len(sent) == 1
