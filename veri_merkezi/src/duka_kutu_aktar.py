"""Kutu ↔ Mac Dukascopy bi5 aktarımı (research-xfer/duka_m1/<SYM>_<SIDE>_<YIL>.zip) — 2026-11-29.

  kutuda:  python veri_merkezi/src/duka_kutu_aktar.py yukle     → her (sembol, taraf, yıl) klasörünü zipler, yükler (upsert)
  Mac'te:  .venv/bin/python veri_merkezi/src/duka_kutu_aktar.py al → zipleri indirir, data/duka/<SYM>/<SIDE>/ altına açar
Yarım yıllar da yüklenir; tekrar çalıştırmak üstüne yazar (sonraki çağrı daha çok dosya taşır). .err dosyaları taşınmaz.
"""
from __future__ import annotations

import io
import os
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = Path(os.getenv("DUKA_OUT_DIR") or ROOT / "veri_merkezi/data/duka")
PREFIX = "duka_m1"
BUCKET = "research-xfer"


def yukle() -> None:
    import requests
    sys.path.insert(0, str(ROOT / "remote_agent"))
    import agent_config as cfg  # noqa: E402
    url, key = cfg.SUPABASE_URL.rstrip("/"), cfg.SUPABASE_SERVICE_KEY
    h = {"Authorization": f"Bearer {key}", "apikey": key, "x-upsert": "true", "Content-Type": "application/zip"}
    for side_dir in sorted(p for p in RAW.glob("*/*") if p.is_dir()):
        sym, side = side_dir.parent.name, side_dir.name
        years = sorted({f.name[:4] for f in side_dir.glob("*.bi5")})
        for y in years:
            files = sorted(side_dir.glob(f"{y}*.bi5"))
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:   # bi5 zaten LZMA sıkıştırılmış
                for f in files:
                    z.write(f, f.name)
            r = requests.post(f"{url}/storage/v1/object/{BUCKET}/{PREFIX}/{sym}_{side}_{y}.zip", headers=h,
                              data=buf.getvalue(), timeout=600)
            print(sym, side, y, len(files), "dosya", r.status_code, flush=True)


def al() -> None:
    import importlib.util
    s = importlib.util.spec_from_file_location("remote", ROOT / "scripts/remote.py")
    rm = importlib.util.module_from_spec(s); s.loader.exec_module(rm)
    st = rm._client().storage.from_(BUCKET)
    for it in st.list(PREFIX, {"limit": 1000}):
        name = it["name"]
        if not name.endswith(".zip"):
            continue
        sym, side, _y = name[:-4].rsplit("_", 2)
        dst = RAW / sym / side
        dst.mkdir(parents=True, exist_ok=True)
        z = zipfile.ZipFile(io.BytesIO(st.download(f"{PREFIX}/{name}")))
        new = [n for n in z.namelist() if not (dst / n).exists()]
        for n in new:
            (dst / n).write_bytes(z.read(n))
        print(name, "yeni", len(new), "/", len(z.namelist()), flush=True)


if __name__ == "__main__":
    {"yukle": yukle, "al": al}[sys.argv[1] if len(sys.argv) > 1 else "al"]()
