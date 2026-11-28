"""KH-16 — indirilen her hesap için otomatik test hattı (PROTOCOL KH-16). Kullanım: python src/kh16_otomatik.py [hesap_id ...]
Argümansız: data/raw'daki tüm hesaplar. Çıktı: results/kh16_<id>.json + results/kh16_ozet.md"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kh03_giris_kenari as K  # noqa: E402
import kh09_kopya_duzeltilmis as K9  # noqa: E402
import kh15_sayfa_vs_gercek as K15  # noqa: E402
import kh_yukle as Y  # noqa: E402

KOK = Path(__file__).resolve().parents[1]
R = KOK / "results"
DH = KOK.parent / "diger_hesap_20261124"
EK_ENS = {"EURAUD": r"^EURAUD", "GBPAUD": r"^GBPAUD", "USDJPY": r"^USDJPY"}


PEP_M5 = KOK.parent / "fx_secim_20261113" / "data" / "fx"


def pepperstone_m5(ens: str) -> Path | None:
    """Duka yoksa yedek: kutudan çekilmiş Pepperstone M5 (sunucu = NY+7 → UTC), bar spread'i puan → fiyat. 5 dk çözünürlük."""
    src = PEP_M5 / f"{ens}_M5.csv.gz"
    if not src.exists():
        return None
    out = KOK / "data" / f"{ens}_m5_pepperstone.parquet"
    if not out.exists():
        sys.path.insert(0, str(KOK.parents[1] / "yeni deneme"))
        import broker_time as bt
        d = pd.read_csv(src)
        saat = d.t.to_numpy(np.int64) // 3600
        u, inv = np.unique(saat, return_inverse=True)
        off = np.array([bt.rule_offset_sec(int(x) * 3600) for x in u], np.int64)
        nokta = 0.001 if ens.endswith("JPY") else 0.00001
        pd.DataFrame({"t": d.t.to_numpy(np.int64) - off[inv], "open": d.o, "high": d.h, "low": d.l, "close": d.c,
                      "spr": d.sp * nokta}).to_parquet(out)
    return out


def ek_kaynaklar() -> None:
    """DH indiricisinin BID+ASK barlarını (varsa) KH-03 kaynak tablosuna ekle; yoksa Pepperstone M5 yedeği; ESLE desenlerini genişlet."""
    sys.path.insert(0, str(DH / "src"))
    import dh_veri as V
    for ens, desen in EK_ENS.items():
        ch = DH / "data" / "chunks" / ens
        if ch.exists() and len(list(ch.glob("*.bi5"))) >= 100:
            V.barlar(ens)
            yol = next((DH / "data").glob(f"{ens}_1m_*.parquet"))
            K.KAYNAK[ens] = (str(yol.relative_to(K.ROOT)), "ao")
        elif (yol := pepperstone_m5(ens)) is not None:
            K.KAYNAK[ens] = (str(yol.relative_to(K.ROOT)), "spr")
        else:
            continue
        if (desen, ens) not in K.ESLE:
            K.ESLE.append((desen, ens))


def mekanizma(x: pd.DataFrame) -> dict:
    """KH-01 tanımı, SİNYAL düzeyinde: aynı sembol+yönde ≤ 5 dk arayla açılan bacaklar tek sinyal."""
    x = x.assign(_o=pd.to_datetime(x.open_time), _c=pd.to_datetime(x.close_time)).sort_values("_o")
    sig = []
    for (s, yon), g in x.groupby(["symbol", "side"]):
        yeni = g._o.diff().dt.total_seconds().fillna(1e9) > 300
        sid = yeni.cumsum()
        a = g.groupby(sid.rename("sid")).agg(_o=("_o", "first"), _c=("_c", "max"), p=("open_price", "first")).reset_index(drop=True)
        sig.append(a.assign(symbol=s, side=yon))
    S = pd.concat(sig).sort_values("_o")
    izg, derin = 0, 1
    for (s, yon), g in S.groupby(["symbol", "side"]):
        o, c, p = g._o.to_numpy(), g._c.to_numpy(), g.p.to_numpy()
        for k in range(len(g)):
            acik = (o[:k] < o[k]) & (c[:k] > o[k])
            derin = max(derin, int(acik.sum()) + 1)
            if acik.any() and ((yon == "buy" and p[k] < p[:k][acik].min()) or (yon == "sell" and p[k] > p[:k][acik].max())):
                izg += 1
    net = x.net.to_numpy()
    kaz, kay = net[net > 0], net[net <= 0]
    oran = float(kaz.mean() / -kay.mean()) if len(kaz) and len(kay) else None
    isabet = float((net > 0).mean())
    tut = (x._c - x._o).dt.total_seconds() / 60
    sinif = ("IZGARA" if izg / len(S) >= 0.20 else
             "GIZLI_KUYRUK" if (isabet >= 0.75 and oran is not None and oran < 0.5) else "YONLU")
    return {"sinyal": len(S), "izgara_payi": round(izg / len(S), 3), "maks_derinlik_sinyal": derin, "isabet": round(isabet, 3),
            "kazanc_kayip": round(oran, 3) if oran else None, "tutus_medyan_dk": round(float(tut.median()), 1), "sinif": sinif}


def hesap_kos(h: str, poz: pd.DataFrame, man: pd.DataFrame, barlar: dict, n_test: int) -> dict:
    x = poz[poz.hesap == h]
    if len(x) < 50:
        return {"hesap": h, "hukum": "ELENDİ", "neden": f"az işlem ({len(x)})"}
    if h not in K15.ADLAR:
        K15.ADLAR[h] = str(man.loc[man.sinyal_id.astype(str) == h, "isim"].iloc[0]) if (man.sinyal_id.astype(str) == h).any() else h
    a = K15.hesap(h, man, poz)
    mek = mekanizma(x)
    le = a["lot_etkisi"]
    A_ok = mek["sinif"] == "YONLU" and le["esit_lot_P(bp>0)"] >= 0.95 and mek["tutus_medyan_dk"] >= 15
    rng = np.random.default_rng(K.TOHUM)
    d, hiza = K9.hesap_olc(h, poz, barlar, rng)
    B = None
    if len(d) >= 50:
        B = K.hukum(d, max(n_test, 1), rng)
        B["enstruman"] = {e: K.hukum(g, max(n_test, 1), rng) for e, g in d.groupby("ens") if len(g) >= 50}
        d.to_parquet(R / f"kh16_islemler_{h}.parquet")
    B_ok = bool(B and B["hukum"] == "B")
    hukum = "ADAY" if (A_ok and B_ok) else ("ZAYIF" if A_ok else "ELENDİ")
    neden = [] if A_ok else [k for k, v in {"mekanizma " + mek["sinif"]: mek["sinif"] != "YONLU",
                                            "eşit lot P<0,95": le["esit_lot_P(bp>0)"] < 0.95,
                                            "tutuş < 15 dk": mek["tutus_medyan_dk"] < 15}.items() if v]
    if (a["islem"]["en_iyi_%5_islemin_net_payi"] or 0) >= 1.5:
        neden.append(f"uyarı: en iyi %5 işlem net kârın %{a['islem']['en_iyi_%5_islemin_net_payi'] * 100:.0f}'i")
    if A_ok and not B_ok:
        neden.append("kopya/plasebo ✗" if B else "veri kapsamı yok (enstrüman barı yok / hizalama < %90)")
    return {"hesap": h, "isim": K15.ADLAR[h], "hukum": hukum, "neden": neden, "mekanizma": mek, "islem_kaniti": a, "hizalama": hiza,
            "kopya": B}


def main(sec: list[str]) -> None:
    poz = Y.yukle()
    poz.to_parquet(Y.CIKTI)
    man = pd.read_csv(KOK / "data/raw/manifest.csv")
    hesaplar = sec or sorted(poz.hesap.unique())
    ek_kaynaklar()
    poz["ens"] = poz.symbol.map(K.enstruman)
    gerek = poz.loc[poz.hesap.isin(hesaplar), "ens"].dropna().unique()
    barlar = {e: K.bar_yukle(e) for e in gerek}
    out = [hesap_kos(h, poz, man, barlar, len(hesaplar)) for h in hesaplar]
    for o in out:
        (R / f"kh16_{o['hesap']}.json").write_text(json.dumps(o, indent=1, ensure_ascii=False, default=str))
    satir = ["| Hesap | Hüküm | Sınıf | Eşit lot bp (P) | Tutuş dk | Kopya bp | Plasebo bp | Fark P | Neden |", "|---|---|---|---|---|---|---|---|---|"]
    for o in out:
        if "mekanizma" not in o:
            satir.append(f"| {o['hesap']} | {o['hukum']} | — | — | — | — | — | — | {o['neden']} |")
            continue
        le, b = o["islem_kaniti"]["lot_etkisi"], o["kopya"] or {}
        satir.append(f"| {o['isim']} ({o['hesap']}) | **{o['hukum']}** | {o['mekanizma']['sinif']} | {le['esit_lot_ort_bp']:+.2f} "
                     f"({le['esit_lot_P(bp>0)']:.3f}) | {o['mekanizma']['tutus_medyan_dk']:.0f} | {b.get('gercek_bp', '—')} | "
                     f"{b.get('plasebo_bp', '—')} | {b.get('P_fark_pozitif', '—')} | {'; '.join(o['neden']) or '—'} |")
    (R / "kh16_ozet.md").write_text("\n".join(satir) + "\n")
    print("\n".join(satir))


if __name__ == "__main__":
    main(sys.argv[1:])
