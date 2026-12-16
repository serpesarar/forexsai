"""DSO-01 S1 (motor ↔ canlı sadakat) + S2 (donmuş adaylar F1–F5, ileri pencereler W-L / W-K, referans W-H).

Ön kayıt: research/daycombo_sl_otopsi_20261215/PROTOCOL.md (commit d672e875). Canlı bota dokunmaz.

Girdi:
  * MT5 NAS100 M1 birleşik (ana checkout, git dışı) — motor verisi, 2026-11-27 11:15 UTC'de biter
  * broker indicator_snapshots NDX 1m (output/islem_otopsi/_cache) — 11-27 sonrası EK (kasa) + canlı yol oynatması
  * canlı işlemler: output/islem_otopsi/<koşu>/islemler.csv (saat hizalı) + Supabase bot_trades (ebeveynler)
Çalıştırma (worktree kökünden):  SUPABASE_SERVICE_KEY=... python3 research/daycombo_sl_otopsi_20261215/src/s1_s2_sadakat_ileri.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
WT = BASE.parents[1]
MAIN = Path("/Users/melihcanodacioglu/Desktop/panel")
RES = BASE / "results"
RES.mkdir(exist_ok=True)

sys.path.insert(0, str(MAIN / "research/ndx_sl_derin_20261128/src"))
sys.path.insert(0, str(WT))
import dc_re_engine as E  # noqa: E402
import data_cube as DC  # noqa: E402

M1_PATH = MAIN / "research/ndx_sl_derin_20261128/data/mt5_nas100_m1_2017_2026.parquet"
SNAP_PATH = WT / "output/islem_otopsi/_cache/NDX_INDX_1m_raw.parquet"
LIVE_CSV = WT / "output/islem_otopsi/2026-12-16_0229_ndx_daycombo,reentry/islemler.csv"

DC_MAGIC, RE_MAGIC = 52890973, 52890975
THR_210 = -2.624615          # F1 / F2 (DC_S1, dc_s1_shadow.THRESHOLD)
THR_210_AB = -2.6246         # F2 (SLD-03 metni)
THR_VOL1 = 0.7304            # F2 1m_prev_vol_rel20
SNAP_SPREAD = 1.0            # 2026 MT5 spr medyanı (puan) — snapshot'ta spread yok
MATCH_MIN = 3                # canlı ↔ motor eşleşme toleransı (dk)
BRACKET_LIVE_FROM = pd.Timestamp("2026-11-23", tz="UTC")
LIVE_FROM = pd.Timestamp("2026-07-30", tz="UTC")
KASA_FROM_T = None           # MT5 verisinin son barından sonrası (aşağıda)
FREEZE = {"F1": "2026-11-29", "F2": "2026-11-28", "F3": "2026-12-01", "F5": "2026-11-23"}


# ───────────────────────────── veri ─────────────────────────────
def load_m1_ext() -> tuple[pd.DataFrame, int]:
    m1 = pd.read_parquet(M1_PATH)[["t", "open", "high", "low", "close", "vol", "spr", "seg"]]
    m1["t"] = m1["t"].astype(np.int64)
    last_t = int(m1["t"].max())
    s = pd.read_parquet(SNAP_PATH)
    s = pd.DataFrame({
        "t": s["candle_time"].astype("int64") // 10**9,
        "open": s["open"], "high": s["high"], "low": s["low"], "close": s["close"],
        "vol": s["volume"].astype(float),
    })
    # örtüşme kontrolü (aynı besleme mi?)
    ov = m1.merge(s, on="t", suffixes=("", "_s"))
    ov = ov[ov["t"] >= int(pd.Timestamp("2026-08-01", tz="UTC").timestamp())]
    cdiff = (ov["close"] - ov["close_s"]).abs()
    overlap = {"n": int(len(ov)), "close_absdiff_median": float(cdiff.median()),
               "close_absdiff_p95": float(cdiff.quantile(0.95)),
               "share_exact": float((cdiff < 1e-6).mean()),
               "vol_spearman": float(ov[["vol", "vol_s"]].corr(method="spearman").iloc[0, 1])}
    ek = s[s["t"] > last_t].copy()
    ek["spr"] = SNAP_SPREAD
    ek["seg"] = int(m1["seg"].iloc[-1])
    gap_min = (int(ek["t"].min()) - last_t) / 60 if len(ek) else None
    overlap["junction_gap_min"] = gap_min
    overlap["ek_bars"] = int(len(ek))
    # SAPMA (ön kayıt sonrası bulundu): MT5 birleşik dosyada 2026-11-19 kısmi, 11-20 yok, 11-23 yalnız 20 bar.
    # Aynı besleme (kapanış %99 birebir) → eksik dakikalar broker 1m ile doldurulur (yalnız 07-16 sonrası, kasa öncesi).
    have = set(m1["t"].to_numpy(np.int64).tolist())
    fill = s[(s["t"] <= last_t) & (s["t"] >= int(pd.Timestamp("2026-07-16", tz="UTC").timestamp()))
             & ~s["t"].isin(have)].copy()
    fill["spr"] = SNAP_SPREAD
    fill["seg"] = int(m1["seg"].iloc[-1])
    overlap["gap_fill_bars"] = int(len(fill))
    overlap["gap_fill_days"] = pd.to_datetime(fill["t"], unit="s", utc=True).dt.date.astype(str).value_counts().sort_index().to_dict()
    ek = pd.concat([fill, ek], ignore_index=True)
    out = pd.concat([m1, ek[m1.columns]], ignore_index=True).sort_values("t").reset_index(drop=True)
    return out, last_t, overlap, s


def tf_lookup(m1: pd.DataFrame, tf: int, col: str):
    b = DC.build_tf_bars_and_indicators(m1, tf)
    te = b["t_end"].to_numpy(np.int64)
    v = b[col].to_numpy(np.float64)

    def at(t_entry: np.ndarray) -> np.ndarray:
        j = np.searchsorted(te, t_entry, side="right") - 1
        r = np.full(len(t_entry), np.nan)
        ok = j >= 0
        r[ok] = v[j[ok]]
        return r
    return at


# ───────────────────────────── yol oynatma (canlı girişler) ─────────────────────────────
def replay(snap_t, snap_h, snap_l, snap_c, t_entry: int, entry: float, tp: float, sl: float,
           side: str, max_min: int = 4320) -> tuple[str, float]:
    """Canlı giriş fiyatından, giriş dakikasından SONRAKİ ilk tam 1m bardan başlayarak oynat (snapshot = bid).
    BUY: TP bid≥entry+tp, SL bid≤entry−sl. SELL: giriş bid; TP/SL ask'ta → bid+spread ile yaklaşık."""
    k = int(np.searchsorted(snap_t, (t_entry // 60 + 1) * 60, side="left"))
    end = int(np.searchsorted(snap_t, t_entry + max_min * 60, side="right"))
    if k >= end:
        return "NA", np.nan
    h, l = snap_h[k:end], snap_l[k:end]
    if side == "BUY":
        hs, ht = l <= entry - sl, h >= entry + tp
    else:
        hs, ht = h + SNAP_SPREAD >= entry + sl, l + SNAP_SPREAD <= entry - tp
    a = hs | ht
    if not a.any():
        c = snap_c[end - 1]
        pts = (c - entry) if side == "BUY" else (entry - c - SNAP_SPREAD)
        return "TIME", pts / sl
    o = int(np.argmax(a))
    return ("SL", -1.0) if hs[o] else ("TP", tp / sl)


def sell_outcome(mkt: E.DCREMarket, k: int, tp: float, sl: float, spread_mult: float = 1.0):
    """Motor eşdeğeri SELL: k barı açılışında bid'den sat, ask (bid+spr) ile kapat; aynı barda SL önce."""
    spr = float(mkt.spr[k]) * spread_mult
    e0 = float(mkt.o[k])
    T, S = e0 - tp, e0 + sl
    end_idx = int(np.searchsorted(mkt.tm, int(mkt.tm[k]) + E.MAX_HOLD_MIN, side="right"))
    h, l = mkt.h[k:end_idx] + spr, mkt.l[k:end_idx] + spr
    hs, ht = h >= S, l <= T
    a = hs | ht
    if not a.any():
        j = end_idx - 1
        return "TIME", (e0 - float(mkt.c[j]) - spr) / sl
    o = int(np.argmax(a))
    return ("SL", -1.0) if hs[o] else ("TP", tp / sl)


# ───────────────────────────── yardımcılar ─────────────────────────────
def ny_wall(ts_utc: pd.Series) -> pd.Series:
    return ts_utc.dt.tz_convert("America/New_York").dt.tz_localize(None)


def summ(df: pd.DataFrame, rcol: str = "R", wcol: str = "why") -> dict:
    if len(df) == 0:
        return {"n": 0, "TP": 0, "SL": 0, "TIME": 0, "sumR": 0.0, "meanR": np.nan}
    return {"n": int(len(df)), "TP": int((df[wcol] == "TP").sum()), "SL": int((df[wcol] == "SL").sum()),
            "TIME": int((~df[wcol].isin(["TP", "SL"])).sum()), "sumR": round(float(df[rcol].sum()), 3),
            "meanR": round(float(df[rcol].mean()), 4)}


def boot_p(x: np.ndarray, n: int = 5000, seed: int = 7) -> float:
    if len(x) < 3:
        return np.nan
    rng = np.random.default_rng(seed)
    m = rng.choice(x, size=(n, len(x)), replace=True).mean(axis=1)
    return float((m > 0).mean())


# ───────────────────────────── ana ─────────────────────────────
def main() -> None:
    # Kasa defteri: kasa verisini (11-27 sonrası EK) okumadan HEMEN önce kayıt
    sys.path.insert(0, str(WT / "research"))
    import _kasa_defteri as KD
    KD.DEFTER_YOLU = MAIN / "research/_kasa_defteri.jsonl"     # ortak defter (ana checkout)
    kayit = KD.kasa_ac(program="daycombo_sl_otopsi", dalga="DSO-01",
                       protokol=str(BASE / "PROTOCOL.md"), aday_sayisi=4,
                       kasa_baslangic="2026-11-27", kasa_bitis="2026-12-15", yazan="claude",
                       not_="2. koşum (aynı dalga): ön kayıt sonrası bulunan MT5 boşluğu 11-19/20/23 broker 1m ile "
                            "dolduruldu; kasa penceresi ve adaylar aynı, kasa sonucu 1. koşumda görüldü")
    print("KASA KAYDI:", kayit)

    m1, last_t, overlap, snap = load_m1_ext()
    print("örtüşme/ek:", overlap)
    mkt = E.DCREMarket(m1)
    runs = {vb: E.run_sequential(mkt, vol_bracket=vb, lag=1) for vb in (False, True)}
    for vb, df in runs.items():
        df["ts"] = pd.to_datetime(df["t_ent"], unit="s", utc=True)
        df["kasa"] = df["t_ent"] > last_t
        # ebeveyn DC girişi (RE satırı kendi DC'sinin hemen ardından gelir)
        df["parent_t_ent"] = np.where(df["fam"] == "RE", df["t_ent"].shift(1), np.nan)
        df["parent_why"] = np.where(df["fam"] == "RE", df["why"].shift(1), None)

    # özellikler (DC girişleri için)
    f210 = tf_lookup(m1, 210, "dist_e50")
    f1v = tf_lookup(m1, 1, "prev_vol_rel20")
    for df in runs.values():
        te = df["t_ent"].to_numpy(np.int64)
        df["d210"] = f210(te)
        df["v1prev"] = f1v(te)

    # ── referans yeniden üretim (W-H) ──
    ref = {}
    for vb, df in runs.items():
        h = df[~df["kasa"]]
        ref[f"vb={vb}"] = {fam: summ(h[h.fam == fam]) for fam in ("DC", "RE")}
    print("W-H referans:", json.dumps(ref, ensure_ascii=False))

    # ── canlı işlemler ──
    lv = pd.read_csv(LIVE_CSV, parse_dates=["entry_utc", "exit_utc"])
    lv = lv[(lv.symbol == "NDX.INDX")].copy()
    lv["fam"] = np.where(lv.magic == DC_MAGIC, "DC", np.where(lv.magic == RE_MAGIC, "RE", "?"))
    lv["sl_d"] = (lv.open_price - lv.sl0).abs()
    lv["tp_d"] = (lv.tp0 - lv.open_price).abs()
    lv["R"] = lv["r_exit"]
    lv["why"] = lv["outcome"]
    lv["t_ent"] = lv["entry_utc"].astype("int64") // 10**9

    # ── S1 sadakat: canlı DC ↔ motor DC (±3 dk), 07-30 → motor verisi sonu ──
    par_rows = []
    for _, r in lv[(lv.fam == "DC") & (lv.t_ent <= last_t)].iterrows():
        vb = bool(r.sl_d > 111.0)          # canlı braket fiilen uygulanmış mı (SL > 110 p)
        df = runs[vb]
        d = df[(df.fam == "DC") & ((df.t_ent - r.t_ent).abs() <= MATCH_MIN * 60)]
        mm = d.iloc[(d.t_ent - r.t_ent).abs().argmin()] if len(d) else None
        par_rows.append({"pid": r.pid, "entry_utc": r.entry_utc, "live_why": r.why, "live_R": r.R,
                         "live_sl": round(r.sl_d, 1), "matched": mm is not None,
                         "eng_dt_min": None if mm is None else round((mm.t_ent - r.t_ent) / 60, 1),
                         "eng_why": None if mm is None else mm.why, "eng_R": None if mm is None else mm.R,
                         "eng_sl": None if mm is None else round(mm.sl_pts, 1),
                         "entry_px_diff": None if mm is None else round(r.open_price - mm.entry_px, 1)})
    par = pd.DataFrame(par_rows)
    # motorda olup canlıda olmayan DC'ler (aynı pencere)
    lo_t = int(LIVE_FROM.timestamp())
    eng_only = []
    for vb in (False, True):
        df = runs[vb]
        sel = df[(df.fam == "DC") & (df.t_ent >= lo_t) & (df.t_ent <= last_t)]
        sel = sel[(pd.to_datetime(sel.t_ent, unit="s", utc=True) >= BRACKET_LIVE_FROM) == vb]
        for _, e in sel.iterrows():
            if not ((lv.fam == "DC") & ((lv.t_ent - e.t_ent).abs() <= MATCH_MIN * 60)).any():
                eng_only.append({"t_ent": pd.Timestamp(e.t_ent, unit="s", tz="UTC"), "why": e.why, "R": e.R,
                                 "sl": round(e.sl_pts, 1)})
    eng_only = pd.DataFrame(eng_only)
    par.to_csv(RES / "s1_parite_dc.csv", index=False)
    eng_only.to_csv(RES / "s1_motor_var_canli_yok.csv", index=False)
    m = par[par.matched]
    s1 = {"live_dc_n": int(len(par)), "matched": int(par.matched.sum()),
          "match_rate": round(float(par.matched.mean()), 3) if len(par) else None,
          "outcome_agree": round(float((m.live_why == m.eng_why).mean()), 3) if len(m) else None,
          "eng_only_n": int(len(eng_only)),
          "eng_only_sumR": round(float(eng_only.R.sum()), 2) if len(eng_only) else 0.0,
          "eng_only_SL": int((eng_only.why == "SL").sum()) if len(eng_only) else 0,
          "eng_only_TP": int((eng_only.why == "TP").sum()) if len(eng_only) else 0,
          "live_unmatched": par.loc[~par.matched, ["entry_utc", "live_why", "live_R"]].astype(str).to_dict("records"),
          "matched_live_sumR": round(float(m.live_R.sum()), 2), "matched_eng_sumR": round(float(m.eng_R.sum()), 2),
          "median_abs_entry_px_diff": round(float(m.entry_px_diff.abs().median()), 1) if len(m) else None,
          "median_abs_dt_min": round(float(m.eng_dt_min.abs().median()), 1) if len(m) else None}
    print("S1:", json.dumps(s1, ensure_ascii=False, default=str))

    # canlı yol oynatmasının kendi doğruluğu (gerçek geometriyle gerçek sonucu tutuyor mu?)
    st, sh, sl_, sc = (snap["t"].to_numpy(np.int64), snap["high"].to_numpy(), snap["low"].to_numpy(),
                       snap["close"].to_numpy())
    rep = []
    for _, r in lv.iterrows():
        w, rr = replay(st, sh, sl_, sc, int(r.t_ent), float(r.open_price), float(r.tp_d), float(r.sl_d), r.direction)
        wf, rf = replay(st, sh, sl_, sc, int(r.t_ent), float(r.open_price), 80.0, 110.0, r.direction)
        rep.append({"pid": r.pid, "rep_why": w, "rep_R": rr, "fix_why": wf, "fix_R": rf})
    lv = lv.merge(pd.DataFrame(rep), on="pid")
    rep_agree = float((lv.rep_why == lv.why).mean())

    # ── F4: REENTRY ebeveyn ailesi (canlı) — Supabase'ten tüm NDX bot pozisyonları ──
    from scripts.remote import _client
    cli = _client()
    rows, start = [], 0
    while True:
        b = (cli.table("bot_trades").select("magic,direction,open_time,close_time,profit,raw,normalized_symbol")
             .eq("normalized_symbol", "NDX.INDX").gte("close_time", "2026-07-29").order("close_time")
             .range(start, start + 999).execute().data or [])
        rows += b
        if len(b) < 1000:
            break
        start += 1000
    bt = pd.DataFrame(rows)
    bt["pid"] = bt["raw"].map(lambda x: int((x or {}).get("position_id") or 0))
    g = bt.groupby("pid").agg(magic=("magic", "first"), direction=("direction", "first"),
                              open_srv=("open_time", "min"), close_srv=("close_time", "max"),
                              profit=("profit", "sum")).reset_index()
    g["open_srv"] = pd.to_datetime(g.open_srv, utc=True)
    g["close_srv"] = pd.to_datetime(g.close_srv, utc=True)
    re_live = g[g.magic == RE_MAGIC].copy()
    par_info = []
    for _, r in re_live.iterrows():
        c = g[(g.magic != RE_MAGIC) & (g.direction == r.direction) & (g.close_srv <= r.open_srv)
              & (g.close_srv >= r.open_srv - pd.Timedelta(minutes=25))].sort_values("close_srv")
        p = c.iloc[-1] if len(c) else None
        par_info.append({"pid": r.pid, "parent_magic": None if p is None else int(p.magic),
                         "parent_open_srv": None if p is None else p.open_srv,
                         "re_open_srv": r.open_srv})
    par_info = pd.DataFrame(par_info)
    lv = lv.merge(par_info, on="pid", how="left")
    # U2 (sunucu = New York + 7): ebeveyn önceki NY gününden VEYA RE NY < 09:30
    srv2ny = pd.Timedelta(hours=7)
    p_ny = (pd.to_datetime(lv.parent_open_srv, utc=True) - srv2ny).dt.tz_localize(None)
    r_ny = (pd.to_datetime(lv.re_open_srv, utc=True) - srv2ny).dt.tz_localize(None)
    lv["u2"] = (lv.fam == "RE") & ((p_ny.dt.date != r_ny.dt.date) | ((r_ny.dt.hour * 60 + r_ny.dt.minute) < 570))
    fam_map = {DC_MAGIC: "DAYCOMBO", 52890971: "VIXREG", 52890969: "MOMSR"}
    lv["parent_fam"] = lv.parent_magic.map(lambda x: fam_map.get(int(x), f"+{int(x) - 52890969}") if pd.notna(x) else None)

    # canlı özellikler (F1/F2) — snapshot birleşik m1'den (giriş anı nedensel)
    te = lv["t_ent"].to_numpy(np.int64)
    lv["d210"] = f210(te)
    lv["v1prev"] = f1v(te)

    # ── S2 adaylar ──
    out = {"kasa": kayit.__dict__ if hasattr(kayit, "__dict__") else str(kayit), "overlap": overlap,
           "W_H_ref": ref, "S1": s1, "replay_agree_live": round(rep_agree, 3)}
    cand = {}

    # F1 DC_S1 SELL dönüşümü
    def f1_eng(df: pd.DataFrame) -> pd.DataFrame:
        ev = df[(df.fam == "DC") & (df.d210 <= THR_210)].copy()
        res = []
        for _, e in ev.iterrows():
            k = int(np.searchsorted(mkt.t, e.t_ent))
            w, rs = sell_outcome(mkt, k, e.tp_pts, e.sl_pts)
            res.append((w, rs))
        ev["sell_why"] = [x[0] for x in res]
        ev["sell_R"] = [x[1] for x in res]
        ev["dR"] = ev.sell_R - ev.R
        return ev
    f1k = f1_eng(runs[True][runs[True].kasa])
    f1h = f1_eng(runs[True][~runs[True].kasa])
    lvF1 = lv[(lv.fam == "DC") & (lv.entry_utc >= pd.Timestamp(FREEZE["F1"], tz="UTC")) & (lv.d210 <= THR_210)].copy()
    sres = [replay(st, sh, sl_, sc, int(r.t_ent), float(r.open_price) - SNAP_SPREAD, float(r.tp_d), float(r.sl_d), "SELL")
            for _, r in lvF1.iterrows()]
    lvF1["sell_why"] = [x[0] for x in sres]
    lvF1["sell_R"] = [x[1] for x in sres]
    lvF1["dR"] = lvF1.sell_R - lvF1.R
    cand["F1"] = {
        "W_H": {"n": len(f1h), "buy": summ(f1h), "sell_SL": int((f1h.sell_why == "SL").sum()),
                "sell_TP": int((f1h.sell_why == "TP").sum()), "dR": round(float(f1h.dR.sum()), 2)},
        "W_K": {"n": len(f1k), "buy": summ(f1k), "sell_SL": int((f1k.sell_why == "SL").sum()) if len(f1k) else 0,
                "sell_TP": int((f1k.sell_why == "TP").sum()) if len(f1k) else 0,
                "dR": round(float(f1k.dR.sum()), 2) if len(f1k) else 0.0},
        "W_L": {"n": len(lvF1), "buy": summ(lvF1), "dR": round(float(lvF1.dR.sum()), 2) if len(lvF1) else 0.0,
                "rows": lvF1[["pid", "entry_utc", "d210", "why", "R", "sell_why", "sell_R"]].astype(str).to_dict("records")},
    }

    # F2 DC_AB blok (sıralı motorla W-K; statik W-L)
    def f2_flag(d210, v1):
        return (d210 <= THR_210_AB) | (v1 <= THR_VOL1)
    gate_ctx = {}

    def dc_gate(k_ent: int, ctx: dict) -> bool:
        t = np.array([int(mkt.t[k_ent])])
        return not bool(f2_flag(f210(t), f1v(t))[0])
    f2run = E.run_sequential(mkt, vol_bracket=True, lag=1, dc_gate=dc_gate)
    f2run["kasa"] = f2run["t_ent"] > last_t
    base = runs[True]
    cand["F2"] = {
        "W_H": {"base": summ(base[~base.kasa]), "gated": summ(f2run[~f2run.kasa])},
        "W_K": {"base": summ(base[base.kasa]), "gated": summ(f2run[f2run.kasa]),
                "flagged_dc_static": summ(base[base.kasa & (base.fam == "DC") & f2_flag(base.d210, base.v1prev)])},
    }
    lvF2 = lv[(lv.entry_utc >= pd.Timestamp(FREEZE["F2"], tz="UTC")) & (lv.fam == "DC")]
    fl = lvF2[f2_flag(lvF2.d210, lvF2.v1prev)]
    # bloklanan DC'nin canlı REENTRY çocuğu da doğmazdı (ebeveyn = o DC, kapanıştan ≤25 dk sonra)
    kids = []
    for _, r in fl.iterrows():
        k = lv[(lv.fam == "RE") & (lv.parent_fam == "DAYCOMBO") & (lv.entry_utc > r.exit_utc)
               & (lv.entry_utc <= r.exit_utc + pd.Timedelta(minutes=25))]
        kids.append(k)
    kids = pd.concat(kids) if kids else lv.iloc[0:0]
    cand["F2"]["W_L"] = {"dc_n": len(lvF2), "flagged": summ(fl), "children": summ(kids),
                         "dR_static": round(-float(fl.R.sum()) - float(kids.R.sum()), 2),
                         "rows": fl[["pid", "entry_utc", "d210", "v1prev", "why", "R"]].astype(str).to_dict("records")}

    # F3 U2 (motor: RE ebeveyni önceki NY günü veya RE NY < 09:30)
    def u2_eng(df: pd.DataFrame) -> pd.Series:
        re_ = df.fam == "RE"
        pts = pd.to_datetime(df.parent_t_ent, unit="s", utc=True)
        rts = pd.to_datetime(df.t_ent, unit="s", utc=True)
        p_ny_, r_ny_ = ny_wall(pts), ny_wall(rts)
        return re_ & ((p_ny_.dt.date != r_ny_.dt.date) | ((r_ny_.dt.hour * 60 + r_ny_.dt.minute) < 570))
    for vb in (True,):
        df = runs[vb]
        df["u2"] = u2_eng(df)
    b = runs[True]
    lvF3 = lv[(lv.fam == "RE") & (lv.entry_utc >= pd.Timestamp(FREEZE["F3"], tz="UTC"))]
    cand["F3"] = {
        "W_H": {"flagged": summ(b[~b.kasa & b.u2]), "re_all": summ(b[~b.kasa & (b.fam == "RE")])},
        "W_K": {"flagged": summ(b[b.kasa & b.u2]), "re_all": summ(b[b.kasa & (b.fam == "RE")])},
        "W_L": {"re_n": len(lvF3), "flagged": summ(lvF3[lvF3.u2]),
                "rows": lvF3[lvF3.u2][["pid", "entry_utc", "parent_fam", "why", "R"]].astype(str).to_dict("records")},
        "W_L_all_live": {"flagged": summ(lv[lv.u2]), "not_flagged_re": summ(lv[(lv.fam == "RE") & ~lv.u2])},
    }

    # F4 RE ebeveyn ailesi (yalnız canlı)
    reb = lv[(lv.fam == "RE") & (lv.direction == "BUY")]
    cand["F4"] = {fam: summ(reb[reb.parent_fam == fam]) for fam in reb.parent_fam.dropna().unique()}
    cand["F4"]["RE_SELL_by_parent"] = {fam: summ(lv[(lv.fam == "RE") & (lv.direction == "SELL") & (lv.parent_fam == fam)])
                                       for fam in lv[(lv.fam == "RE") & (lv.direction == "SELL")].parent_fam.dropna().unique()}

    # F5 SL-08 braket vs sabit 80/110
    f0, f1_ = runs[False], runs[True]
    lvF5 = lv[(lv.entry_utc >= pd.Timestamp(FREEZE["F5"], tz="UTC")) & (lv.direction == "BUY")]
    cand["F5"] = {
        "W_H": {"fixed": summ(f0[~f0.kasa]), "bracket": summ(f1_[~f1_.kasa])},
        "W_H_2025_26": {"fixed": summ(f0[~f0.kasa & (f0.ts >= "2025-01-01")]),
                        "bracket": summ(f1_[~f1_.kasa & (f1_.ts >= "2025-01-01")])},
        "W_K": {"fixed": summ(f0[f0.kasa]), "bracket": summ(f1_[f1_.kasa])},
        "W_L": {"n": len(lvF5), "actual": summ(lvF5),
                "replay_actual_geom": summ(lvF5.rename(columns={"rep_R": "R2", "rep_why": "w2"}), "R2", "w2"),
                "replay_fixed_80_110": summ(lvF5.rename(columns={"fix_R": "R2", "fix_why": "w2"}), "R2", "w2"),
                "bracket_wider_n": int((lvF5.sl_d > 111).sum())},
    }
    out["cand"] = cand
    out["live_by_parent_and_epoch"] = {
        "DC_pre_bracket": summ(lv[(lv.fam == "DC") & (lv.entry_utc < BRACKET_LIVE_FROM)]),
        "DC_bracket": summ(lv[(lv.fam == "DC") & (lv.entry_utc >= BRACKET_LIVE_FROM)]),
        "RE_BUY_pre_bracket": summ(lv[(lv.fam == "RE") & (lv.direction == "BUY") & (lv.entry_utc < BRACKET_LIVE_FROM)]),
        "RE_BUY_bracket": summ(lv[(lv.fam == "RE") & (lv.direction == "BUY") & (lv.entry_utc >= BRACKET_LIVE_FROM)]),
    }
    lv.to_csv(RES / "s2_canli_zengin.csv", index=False)
    for vb, df in runs.items():
        df.to_csv(RES / f"s2_motor_vb{int(vb)}.csv.gz", index=False)
    (RES / "s1_s2_ozet.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str))
    print(json.dumps(cand, ensure_ascii=False, indent=1, default=str)[:6000])


if __name__ == "__main__":
    main()
