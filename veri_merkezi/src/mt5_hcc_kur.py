"""Kutudan gelen MT5 hcc yıl dosyaları → UTC M1 parquet (tik hacmi + spread), sembol başına (2026-11-29).

Kaynak: research-xfer/tfy_hcc_<SYM>_<YIL>.hcc (calistir/arac_mt5_gecmis_liste.py --yukle). Ayrıştırıcı ve
saat çevirisi ndx_tf_yapilandirma s12_hcc / kaynak ile aynı (sunucu = NY + 7). NAS100 dışında yerli M5 karşılaştırması
yok → gün yalnız M1 ise kabul (medyan aralık 60 sn ve ≥ MIN_DAKIKA bar). Çıktı: veri_merkezi/data/mt5_m1/<SYM>.parquet
Yerel kopya doğrulandıktan sonra depodaki geçici dosya silinir (--sil).
  python veri_merkezi/src/mt5_hcc_kur.py US500 US30 ... [--sil]
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "research/ndx_tf_yapilandirma_20261117/src"
sys.path.insert(0, str(SRC))
import kaynak as K  # noqa: E402
import s12_hcc as H  # noqa: E402

RAW = ROOT / "veri_merkezi/data/mt5_hcc"
OUT = ROOT / "veri_merkezi/data/mt5_m1"
MIN_DAKIKA = 300


def client():
    s = importlib.util.spec_from_file_location("remote", ROOT / "scripts/remote.py")
    rm = importlib.util.module_from_spec(s); s.loader.exec_module(rm)
    return rm._client()


def kur(sym: str, st, sil: bool) -> dict:
    RAW.mkdir(parents=True, exist_ok=True); OUT.mkdir(parents=True, exist_ok=True)
    names = sorted(i["name"] for i in st.list("", {"limit": 1000, "search": f"tfy_hcc_{sym}_"})
                   if i["name"].startswith(f"tfy_hcc_{sym}_"))
    parts, rep = [], {}
    for n in names:
        y = int(n.rsplit("_", 1)[1].split(".")[0])
        p = RAW / n
        if not p.exists():
            p.write_bytes(st.download(n))
        d = H.parse_hcc(p, y)
        if d.empty:
            rep[y] = {"bar": 0}; continue
        df = pd.DataFrame({"t": K.server_to_utc(d["t_srv"].to_numpy()), "open": d["open"], "high": d["high"],
                           "low": d["low"], "close": d["close"], "vol": d["vol"], "spr_pt": d["sp"]})
        df, n_kapali = H.U.drop_closed_hour(df)   # NY 17:00–17:59 (sunucu 00:00) günlük özet/dolgu kaydı — M1 değil
        day = df.t // 86400
        g = df.groupby(day).t.agg(n="size", gap=lambda x: float(np.median(np.diff(np.sort(x.to_numpy())))) if len(x) > 1 else 0)
        ok = g.index[(g.gap == 60) & (g.n >= MIN_DAKIKA)]
        kept = df[day.isin(ok)]
        parts.append(kept)
        rep[y] = {"bar": int(len(df)), "m1_gun": int(len(ok)), "kabul_bar": int(len(kept)), "atilan_17NY": n_kapali}
    if not parts:
        return {"sembol": sym, "hata": "dosya yok"}
    out = pd.concat(parts).drop_duplicates("t").sort_values("t").reset_index(drop=True)
    out.to_parquet(OUT / f"{sym}.parquet", index=False)
    if sil and len(out):
        st.remove(names)
    return {"sembol": sym, "bar": int(len(out)), "ilk": str(pd.to_datetime(out.t.min(), unit="s")),
            "son": str(pd.to_datetime(out.t.max(), unit="s")), "yillar": rep, "depodan_silindi": bool(sil)}


def main() -> None:
    syms = [a for a in sys.argv[1:] if not a.startswith("--")]
    st = client().storage.from_("research-xfer")
    res = [kur(s, st, "--sil" in sys.argv) for s in syms]
    p = OUT / "ozet.json"
    old = json.loads(p.read_text()) if p.exists() else {}
    old.update({r["sembol"]: r for r in res})
    p.write_text(json.dumps(old, ensure_ascii=False, indent=1))
    for r in res:
        print(r.get("sembol"), r.get("bar"), r.get("ilk"), r.get("son"), r.get("hata", ""))


if __name__ == "__main__":
    main()
