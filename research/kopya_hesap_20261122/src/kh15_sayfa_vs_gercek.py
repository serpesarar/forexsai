"""KH-15 — "Sayfada çok başarılı, bizde neden eksi?" Hesap başına: sayfa ölçüleri ↔ işlem kanıtı (lot etkisi, yoğunlaşma, anlamlılık)
↔ kopya ayrıştırması (yön / zamanlama / maliyet). Betimleyici; yeni kural yok. Çıktı results/kh15_sayfa_vs_gercek.json"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

K = Path(__file__).resolve().parents[1]
ADLAR = {"2268766": "Soma PureGold", "2347514": "CWDT BAXP", "2111391": "TirolRisk", "2269966": "BreakZone",
         "2361794": "AI Wall Street", "2103795": "Bitcoin Scalp Pro"}
RNG = np.random.default_rng(20261125)


def gun_P(x, gun, n=4000):
    kod, ters = np.unique(gun, return_inverse=True)
    top, ad = np.bincount(ters, weights=x), np.bincount(ters).astype(float)
    sec = RNG.integers(0, len(kod), (n, len(kod)))
    return float((top[sec].sum(1) / ad[sec].sum(1) > 0).mean())


def hesap(h: str, man: pd.DataFrame, poz: pd.DataFrame) -> dict:
    x = poz[poz.hesap == h].copy()
    x["ot"] = pd.to_datetime(x.open_time)
    sg = np.where(x.side == "buy", 1, -1)
    x["bp"] = sg * (x.close_price - x.open_price) / x.open_price * 1e4          # lot'tan bağımsız brüt fiyat getirisi
    gun = (x.ot.astype("int64") // 86_400_000_000_000).to_numpy()
    m = man[man.sinyal_id.astype(str) == h]
    sayfa = m.iloc[0][["growth_pct", "weeks", "trades", "win_pct", "pf", "drawdown_pct"]].to_dict() if len(m) else {}
    net = x.net.to_numpy()
    srt = np.sort(net)[::-1]
    kaz, kay = net[net > 0].sum(), -net[net <= 0].sum()
    lot = x.volume.to_numpy()
    q = np.quantile(lot, 0.9)
    yari = len(x) // 2
    xs = x.sort_values("ot")
    yil = xs.groupby(xs.ot.dt.year).agg(n=("net", "size"), net=("net", "sum"), bp=("bp", "mean"))
    return {
        "isim": ADLAR[h], "sayfa": sayfa,
        "islem": {"n": len(x), "donem": [str(x.ot.min().date()), str(x.ot.max().date())], "net_usd": round(float(net.sum()), 1),
                  "isabet": round(float((net > 0).mean()), 3), "PF_usd": round(float(kaz / kay), 3) if kay > 0 else None,
                  "en_iyi_%5_islemin_net_payi": round(float(srt[: max(1, len(srt) // 20)].sum() / net.sum()), 2) if net.sum() > 0 else None,
                  "en_kotu_islem_usd": round(float(net.min()), 1)},
        "lot_etkisi": {"lot_min_maks": [float(lot.min()), float(lot.max())], "lot_zaman_korelasyonu": round(float(np.corrcoef(
                           x.ot.astype("int64"), lot)[0, 1]), 3) if lot.std() > 0 else 0.0,
                       "en_buyuk_%10_lotun_net_payi": round(float(net[lot >= q].sum() / net.sum()), 2) if net.sum() > 0 else None,
                       "esit_lot_ort_bp": round(float(x.bp.mean()), 3), "esit_lot_P(bp>0)": round(gun_P(x.bp.to_numpy(), gun), 4),
                       "esit_lot_yarilar_bp": [round(float(xs.bp.iloc[:yari].mean()), 3), round(float(xs.bp.iloc[yari:].mean()), 3)]},
        "yillik": {int(k): {"n": int(v.n), "net_usd": round(float(v.net), 1), "ort_bp": round(float(v.bp), 2)} for k, v in yil.iterrows()},
    }


def ayristir(h: str) -> dict | None:
    f = K / "results" / f"kh09_islemler_{h}.parquet"
    if not f.exists():
        return None
    d = pd.read_parquet(f)
    gun = (pd.to_datetime(d.t_utc, unit="s") if np.issubdtype(d.t_utc.dtype, np.number) else pd.to_datetime(d.t_utc)).dt.floor("D")
    gun = gun.astype("int64").to_numpy()
    out = {"n": len(d)}
    for k in ("kendi_bp", "gercek", "plasebo", "trend_kurali", "hep_alis", "ters", "gercek_stres"):
        out[k] = round(float(d[k].mean()), 2)
    out["maliyet_ve_gecikme_bp"] = round(out["kendi_bp"] - out["gercek"], 2)
    out["zamanlama_bp(kopya−plasebo)"] = round(out["gercek"] - out["plasebo"], 2)
    out["zamanlama_P"] = round(gun_P((d.gercek - d.plasebo).to_numpy(), gun), 4)
    out["yon_payi_bp(plasebo)"] = out["plasebo"]
    out["kopya_P(>0)"] = round(gun_P(d.gercek.to_numpy(), gun), 4)
    out["ens"] = d.ens.value_counts().to_dict()
    return out


def main() -> None:
    man = pd.read_csv(K / "data/raw/manifest.csv")
    poz = pd.read_parquet(K / "data/pozisyonlar.parquet")
    out = {}
    for h in ADLAR:
        out[h] = {**hesap(h, man, poz), "kopya_ayristirma": ayristir(h)}
        print(json.dumps(out[h], ensure_ascii=False, default=str)[:1400], "\n", flush=True)
    (K / "results/kh15_sayfa_vs_gercek.json").write_text(json.dumps(out, indent=1, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
