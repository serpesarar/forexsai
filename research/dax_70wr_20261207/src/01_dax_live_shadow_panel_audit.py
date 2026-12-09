"""Comprehensive audit of ALL DAX (GDAXI.INDX / GER40) live, shadow, and ForexSAI web panel trades."""
from __future__ import annotations

import json
import os
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
from dotenv import load_dotenv
from supabase import create_client

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "research" / "dax_70wr_20261207" / "results"
OUT.mkdir(parents=True, exist_ok=True)

for p in (ROOT / ".env", ROOT / "backend" / ".env"):
    if p.exists():
        load_dotenv(p)

sb = create_client(
    os.environ["SUPABASE_URL"],
    os.environ.get("SUPABASE_SERVICE_KEY") or os.environ["SUPABASE_KEY"],
)

MAGIC_MAP = {
    52890969: "BOT_BASE",
    52890970: "CHREV",
    52890971: "VIXREG",
    52890972: "REFLEX",
    52890973: "DAYCOMBO",
    52890974: "USOIL_BRK",
    52890975: "REENTRY",
    52890976: "CAPREV",
    52890977: "C3B",
    52890978: "ORBVIX",
    52890979: "CEKIC",
    52890980: "KSG",
    52890981: "AYSONU_SON",
    52890982: "AYSONU_E2",
    52890983: "XAU_R0B",
    52890984: "FX_VIXREG",
    52890985: "KORKU",
    52890986: "SOMA_E4X3",
    52890987: "SOMA_E2_XAU",
    52890988: "SOMA_E2_NDX",
    52890989: "DECIDER",
    52890990: "XAU_TDA",
}

DAX_SYMS = ["GDAXI.INDX", "GER40", "GDAXI", "DE40", "DAX", "GER40.cash", "DE40.cash", "GER30"]


def fetch_bot_trades_dax() -> list[dict]:
    cache = OUT / "bot_trades_dax.json"
    if cache.exists():
        return json.loads(cache.read_text())
    rows: list[dict] = []
    # Fetch all matching DAX symbols from bot_trades
    for sym in DAX_SYMS:
        off = 0
        while True:
            r = (
                sb.table("bot_trades")
                .select("*")
                .eq("symbol", sym)
                .order("open_time", desc=True)
                .range(off, off + 999)
                .execute()
            )
            if not r.data:
                break
            rows.extend(r.data)
            if len(r.data) < 1000:
                break
            off += 1000
    # Also check ilike '%GER%' or '%DAX%' in case of variant names
    seen_ids = {x.get("id") or x.get("ticket") for x in rows}
    for pat in ("%GER%", "%DAX%", "%DE40%"):
        r = sb.table("bot_trades").select("*").ilike("symbol", pat).limit(2000).execute()
        for row in (r.data or []):
            key = row.get("id") or row.get("ticket")
            if key not in seen_ids:
                seen_ids.add(key)
                rows.append(row)
    cache.write_text(json.dumps(rows, default=str))
    return rows


def audit_bot_trades(bt: list[dict]) -> dict:
    print(f"\n=== 1. BOT_TRADES DAX (n={len(bt)}) ===")
    summary = {"total_n": len(bt), "groups": []}
    if bt:
        syms = sorted({str(x.get("symbol")) for x in bt})
        dates = sorted(str(x.get("open_time") or "") for x in bt if x.get("open_time"))
        print(f"Symbols: {syms} | Date range: {dates[0]} -> {dates[-1]}")
        summary["symbols"] = syms
        summary["date_range"] = [dates[0], dates[-1]]

    groups = defaultdict(list)
    all_r = []
    all_pnl = 0.0
    for row in bt:
        m = row.get("magic")
        tag = MAGIC_MAP.get(m, f"magic_{m}")
        cmt = str(row.get("comment") or "")
        if "fxs" in cmt.lower() and tag not in ("CAPREV", "CEKIC", "C3B"):
            tag = f"{tag}|{cmt[:12]}"
        d = row.get("direction") or ("BUY" if str(row.get("type", "")).upper() in ("0", "BUY") else "SELL")
        groups[(tag, d)].append(row)

    for (tag, d), rows in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        profs = [
            float(x.get("profit") or 0) + float(x.get("swap") or 0) + float(x.get("commission") or 0)
            for x in rows
        ]
        wins = [p for p in profs if p > 0]
        losses = [p for p in profs if p < 0]
        avg_w = sum(wins) / len(wins) if wins else 0.0
        avg_l = abs(sum(losses) / len(losses)) if losses else 0.0
        be = avg_l / (avg_w + avg_l) * 100 if (avg_w + avg_l) > 0 else 0.0
        r_vals = []
        hold_min = []
        hours_utc = defaultdict(list)
        for x, p in zip(rows, profs):
            try:
                op = float(x["open_price"])
                cl = float(x["close_price"])
                sl = float(x.get("sl") or 0)
                if sl > 0 and abs(op - sl) > 1.0:
                    sgn = 1.0 if d == "BUY" else -1.0
                    rv = sgn * (cl - op) / abs(op - sl)
                    r_vals.append(rv)
                    all_r.append(rv)
                    ot = pd.Timestamp(x["open_time"])
                    hours_utc[ot.hour].append(rv)
                if x.get("open_time") and x.get("close_time"):
                    dt_m = (pd.Timestamp(x["close_time"]) - pd.Timestamp(x["open_time"])).total_seconds() / 60.0
                    if dt_m >= 0:
                        hold_min.append(dt_m)
            except Exception:
                pass
        avg_r = float(np.mean(r_vals)) if r_vals else float("nan")
        med_hold = float(np.median(hold_min)) if hold_min else float("nan")
        wr = 100.0 * len(wins) / len(rows)
        all_pnl += sum(profs)
        print(
            f"  {tag:24s} {str(d):4s} n={len(rows):3d} W={len(wins):3d} L={len(losses):3d} "
            f"WR={wr:5.1f}% (BE={be:4.1f}%) avgR={avg_r:+.3f} "
            f"PnL={sum(profs):+9.2f}$ medHold={med_hold:5.0f}m"
        )
        summary["groups"].append({
            "tag": tag, "dir": d, "n": len(rows), "w": len(wins), "l": len(losses),
            "wr": round(wr, 2), "be": round(be, 2),
            "avg_r": round(avg_r, 4) if np.isfinite(avg_r) else None,
            "pnl": round(sum(profs), 2), "med_hold_min": round(med_hold, 1) if np.isfinite(med_hold) else None,
        })
    if all_r:
        print(f"  TOTAL with SL: n={len(all_r)} avgR={np.mean(all_r):+.3f} totalPnL={all_pnl:+.2f}$")
    return summary


def fetch_shadow_pattern_dax() -> list[dict]:
    cache = OUT / "shadow_pattern_dax.json"
    if cache.exists():
        return json.loads(cache.read_text())
    rows: list[dict] = []
    for sym in ("GDAXI.INDX", "GDAXI", "GER40"):
        off = 0
        while True:
            r = (
                sb.table("shadow_pattern_trades")
                .select("*")
                .eq("symbol", sym)
                .order("created_at", desc=True)
                .range(off, off + 999)
                .execute()
            )
            if not r.data:
                break
            rows.extend(r.data)
            if len(r.data) < 1000:
                break
            off += 1000
    cache.write_text(json.dumps(rows, default=str))
    return rows


def audit_shadow_pattern(sp: list[dict]) -> dict:
    print(f"\n=== 2. SHADOW_PATTERN_TRADES DAX (n={len(sp)}) ===")
    summary = {"total_n": len(sp), "groups": []}
    groups = defaultdict(list)
    for row in sp:
        st = row.get("status")
        if st in ("win", "loss", "ambiguous"):
            groups[(row.get("source"), row.get("timeframe"), row.get("direction"))].append(row)
    for k, rows in sorted(groups.items()):
        w = sum(1 for r in rows if r.get("status") == "win")
        l = len(rows) - w
        r_vals, rr_vals = [], []
        for r in rows:
            try:
                en, tp, sl = float(r["entry_price"]), float(r["tp_price"]), float(r["sl_price"])
                risk, rew = abs(en - sl), abs(tp - en)
                if risk > 0:
                    rr = rew / risk
                    rr_vals.append(rr)
                    r_vals.append(rr if r["status"] == "win" else -1.0)
            except Exception:
                pass
        avg_rr = float(np.mean(rr_vals)) if rr_vals else float("nan")
        avg_r = float(np.mean(r_vals)) if r_vals else float("nan")
        be = 100.0 / (1.0 + avg_rr) if avg_rr > 0 else float("nan")
        wr = 100.0 * w / len(rows)
        print(
            f"  {str(k):36s} n={len(rows):4d} W={w:3d} L={l:3d} "
            f"WR={wr:5.1f}% (BE={be:4.1f}% RR={avg_rr:.2f}) avgR={avg_r:+.3f}"
        )
        summary["groups"].append({
            "key": list(k), "n": len(rows), "w": w, "l": l,
            "wr": round(wr, 2), "be": round(be, 2), "rr": round(avg_rr, 3),
            "avg_r": round(avg_r, 4) if np.isfinite(avg_r) else None,
        })
    return summary


def fetch_bias_dax() -> list[dict]:
    cache = OUT / "bias_test_dax.json"
    if cache.exists():
        return json.loads(cache.read_text())
    r = (
        sb.table("bias_test_log")
        .select("*")
        .ilike("run_label", "%dax%")
        .order("created_at", desc=True)
        .limit(1000)
        .execute()
    )
    rows = r.data or []
    cache.write_text(json.dumps(rows, default=str))
    return rows


def audit_bias(rows: list[dict]) -> dict:
    print(f"\n=== 3. BIAS_TEST_LOG DAX (n={len(rows)}) ===")
    summary = {"total_n": len(rows)}
    if not rows:
        return summary
    for hcol in ("ret_60m", "ret_240m"):
        vals = []
        wins = 0
        for r in rows:
            bias = str(r.get("predicted_bias") or r.get("final_bias") or "").lower()
            v = r.get(hcol)
            if v is None:
                continue
            try:
                fv = float(v)
            except Exception:
                continue
            if "bull" in bias:
                vals.append(fv)
                if fv > 0:
                    wins += 1
            elif "bear" in bias:
                vals.append(-fv)
                if fv < 0:
                    wins += 1
        if vals:
            print(f"  {hcol}: directional n={len(vals)} WR={100*wins/len(vals):.1f}% avg={np.mean(vals):+.3f}%")
            summary[hcol] = {"n": len(vals), "wr": round(100 * wins / len(vals), 2), "avg_pct": round(float(np.mean(vals)), 4)}
    return summary


def fetch_panel_dax(since: str = "2026-06-17T00:00:00+00:00", limit_max: int = 30000) -> list[dict]:
    cache = OUT / "prediction_logs_dax_202606.json"
    if cache.exists():
        return json.loads(cache.read_text())
    cols = (
        "id,created_at,timeframe,model_type,ml_direction,ml_confidence,"
        "ml_entry_price,ml_target_price,ml_stop_price,status,"
        "highest_profit_pips,lowest_drawdown_pips,exit_price,factors"
    )
    rows: list[dict] = []
    cursor = "2099-01-01T00:00:00+00:00"
    while len(rows) < limit_max:
        r = (
            sb.table("prediction_logs")
            .select(cols)
            .eq("symbol", "GDAXI.INDX")
            .gte("created_at", since)
            .lt("created_at", cursor)
            .in_("status", ["completed", "stopped", "expired", "flip_closed"])
            .order("created_at", desc=True)
            .limit(1000)
            .execute()
        )
        if not r.data:
            break
        rows.extend(r.data)
        last_ts = r.data[-1]["created_at"]
        if last_ts == cursor or len(r.data) < 1000:
            break
        cursor = last_ts
    cache.write_text(json.dumps(rows, default=str))
    return rows


def audit_panel_honest_1m(rows: list[dict]) -> dict:
    """Replay ForexSAI web panel GDAXI signals honestly on Pepperstone broker 1m bars."""
    b = pd.read_parquet(ROOT / "output/islem_otopsi/_cache/GDAXI_INDX_1m_raw.parquet")
    b["ts"] = pd.to_datetime(b["candle_time"], utc=True)
    b = b.sort_values("ts").reset_index(drop=True)
    t_ns = b["ts"].astype("int64").to_numpy()
    o = b["open"].to_numpy(float)
    h = b["high"].to_numpy(float)
    l = b["low"].to_numpy(float)
    c = b["close"].to_numpy(float)
    t_min, t_max = t_ns[0], t_ns[-1]

    # Pepperstone GER40 conservative RT spread = 1.5 points
    COST = 1.5

    print(f"\n=== 4. FOREXSAI WEB PANEL GDAXI.INDX REPORTED vs HONEST 1M REPLAY (n={len(rows)}) ===")
    if rows:
        print(f"Date range: {rows[-1]['created_at']} -> {rows[0]['created_at']}")

    agg_rep = defaultdict(lambda: {"w": 0, "l": 0, "exp": 0})
    agg_1m = defaultdict(lambda: {"w": 0, "l": 0, "to": 0, "r": [], "mfe_r": [], "mae_r": []})

    seen = set()
    for x in sorted(rows, key=lambda z: z["created_at"]):
        mt = x.get("model_type") or "?"
        d = x.get("ml_direction") or "?"
        if d not in ("BUY", "SELL"):
            continue
        fac = x.get("factors") or {}
        if isinstance(fac, str):
            try:
                fac = json.loads(fac)
            except Exception:
                fac = {}
        ep = fac.get("target_type") or "legacy"
        k = (mt, d, ep)
        st = x.get("status")
        br = agg_rep[k]
        if st == "completed":
            br["w"] += 1
        elif st == "stopped":
            br["l"] += 1
        elif st == "expired":
            br["exp"] += 1

        try:
            en = float(x["ml_entry_price"])
            tp = float(x["ml_target_price"])
            sl = float(x["ml_stop_price"])
        except Exception:
            continue
        if not (np.isfinite(en) and np.isfinite(tp) and np.isfinite(sl)):
            continue
        risk = abs(en - sl)
        rew = abs(tp - en)
        if risk < 5.0 or rew < 5.0:
            continue

        ts_val = pd.Timestamp(x["created_at"]).value
        if ts_val < t_min or ts_val > t_max - 3600 * 10**9:
            continue

        # Dedup: 1 trade per model x dir x epoch per 60 min
        bucket = (mt, d, ep, int(ts_val // (3600 * 10**9)))
        if bucket in seen:
            continue
        seen.add(bucket)

        idx = int(np.searchsorted(t_ns, ts_val, side="right"))
        if idx >= len(o) - 60:
            continue
        # Sanity: within 30 pts of broker open (reject stale/basis mismatch)
        if abs(o[idx] - en) > 30.0:
            continue
        sgn = 1.0 if d == "BUY" else -1.0
        entry_px = o[idx] + sgn * COST / 2.0
        sl_px = entry_px - sgn * risk
        tp_px = entry_px + sgn * rew
        end = min(len(o), idx + 240)
        b1 = agg_1m[k]
        hit = None
        for j in range(idx, end):
            if sgn > 0:
                if l[j] <= sl_px:
                    hit = ("L", -1.0 - COST / (2.0 * risk))
                    break
                if h[j] >= tp_px:
                    hit = ("W", rew / risk - COST / (2.0 * risk))
                    break
            else:
                if h[j] >= sl_px:
                    hit = ("L", -1.0 - COST / (2.0 * risk))
                    break
                if l[j] <= tp_px:
                    hit = ("W", rew / risk - COST / (2.0 * risk))
                    break
        if hit is None:
            ex = c[end - 1] - sgn * COST / 2.0
            r_val = sgn * (ex - entry_px) / risk
            b1["to"] += 1
            b1["r"].append(r_val)
            if r_val > 0:
                b1["w"] += 1
            else:
                b1["l"] += 1
        elif hit[0] == "W":
            b1["w"] += 1
            b1["r"].append(hit[1])
        else:
            b1["l"] += 1
            b1["r"].append(hit[1])

    print(f"  {'Model':22s} {'Dir':4s} {'Epoch':14s} | {'RepWR':>6s} {'RepN':>5s} | {'1mDedupN':>8s} {'1mWR':>6s} {'1mAvgR':>8s}")
    out_rows = []
    for k, b1 in sorted(agg_1m.items(), key=lambda kv: -len(kv[1]["r"])):
        n1 = len(b1["r"])
        if n1 < 10:
            continue
        br = agg_rep[k]
        nr = br["w"] + br["l"]
        rep_wr = f"{100*br['w']/nr:5.1f}%" if nr else "   -  "
        wr1 = 100.0 * b1["w"] / n1
        ar1 = float(np.mean(b1["r"]))
        print(f"  {k[0]:22s} {k[1]:4s} {k[2]:14s} | {rep_wr:>6s} {nr:5d} | {n1:8d} {wr1:5.1f}% {ar1:+8.3f}R")
        out_rows.append({
            "model": k[0], "dir": k[1], "epoch": k[2],
            "rep_n": nr, "rep_wr": round(100 * br["w"] / nr, 2) if nr else None,
            "m1_n": n1, "m1_wr": round(wr1, 2), "m1_avg_r": round(ar1, 4),
        })
    return {"total_logs": len(rows), "models": out_rows}


if __name__ == "__main__":
    res = {}
    bt = fetch_bot_trades_dax()
    res["bot_trades"] = audit_bot_trades(bt)
    sp = fetch_shadow_pattern_dax()
    res["shadow_pattern"] = audit_shadow_pattern(sp)
    bs = fetch_bias_dax()
    res["bias_test"] = audit_bias(bs)
    pl = fetch_panel_dax()
    res["panel_1m"] = audit_panel_honest_1m(pl)
    (OUT / "audit_dax_all_sources.json").write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print("\nSaved audit_dax_all_sources.json")
