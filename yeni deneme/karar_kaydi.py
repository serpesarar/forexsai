"""karar_kaydi.py — sinyal karar kaydı (2026-12-16, defter DSO-01 / E192).

AMAÇ: botun bir sinyali gördüğünde açtı mı, atladı mı, NEDEN atladı — tek satırla
`karar_kaydi.jsonl`e yazmak. DSO-01'de araştırma motoru Eylül–Kasım'da canlının
açmadığı 32 DAYCOMBO işlemi üretti ve bunların çoğunun izi yoktu (pozisyon açık,
global tavan, bayat bar, kesinti… sessiz `return`). Bu kayıt olmadan motor ↔ canlı
paritesi ölçülemez.

DAVRANIŞI DEĞİŞTİRMEZ: hiçbir fonksiyon bir karar döndürmez, emir/kuyruk/durum
değiştirmez. Her çağrı kendi içinde try/except'lidir; yazma hatası (ör. OneDrive
OSError 22) botu etkilemez. Kapatma: config.KARAR_KAYDI_ENABLED = False.

Satır biçimi (JSON):
    ts, oturum, aile (DAYCOMBO|REENTRY|VIXREG|...), olay, scope, neden, sinyal_id, + alanlar
Olaylar (aile başına):
    degerlendirme      — DC: kapalı 5m bar değerlendirildi (ok=False ise neden = ilk tutmayan koşul)
    sinyal             — koşullar tuttu, open_trade'e gidiyor
    sinyal_atlandi     — DC koşulları tuttu ama sinyal hiç denenmedi (neden: dc_pozisyon_acik,
                         zaman_penceresi_yasagi, global_tavan)
    atlandi / engellendi — kapı ya da ön koşul (neden alanında)
    probasyona_alindi, probasyon_iptal, probasyon_engel, probasyon_gecti
    golge, acildi, reddedildi, emir_yok
    re_dogdu, re_dogmadi, re_iptal, re_engel, re_golge, re_aciliyor
`sinyal_id` aynı sinyalin bütün aşamalarını birleştirir (DC/VIXREG: aile:bar/zaman,
RE: RE:<ana ticket>).
"""
from __future__ import annotations

import json
import os
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Optional

HERE = Path(__file__).resolve().parent
DOSYA = HERE / "karar_kaydi.jsonl"
DONDURME_BAYT = 50 * 1024 * 1024          # 50 MB'ta tarihli dosyaya devredilir
OTURUM = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

_aktif_id: Optional[str] = None
_son_yazim: dict = {}                      # yaz_seyrek tekrar bastırma: anahtar → zaman


def acik() -> bool:
    try:
        import config
        return bool(getattr(config, "KARAR_KAYDI_ENABLED", True))
    except Exception:
        return True


def aile(scope_key: Optional[str]) -> str:
    """'NDX.INDX:BUY:DAYCOMBO' → 'DAYCOMBO'; 2 parçalı (momentum) scope → 'MOMSR'."""
    try:
        parca = str(scope_key or "").split(":")
        return parca[2].upper() if len(parca) >= 3 and parca[2] else "MOMSR"
    except Exception:
        return "DIGER"


def yeni_id(aile_adi: str, t: Optional[float] = None) -> str:
    return f"{aile_adi}:{int(t if t is not None else time.time())}"


def aktif_id() -> Optional[str]:
    return _aktif_id


@contextmanager
def baglam(sinyal_id: Optional[str]):
    """Bu blok içindeki yaz() çağrıları sinyal_id'yi devralır (iç içe güvenli)."""
    global _aktif_id
    onceki = _aktif_id
    _aktif_id = sinyal_id
    try:
        yield
    finally:
        _aktif_id = onceki


def ile(sinyal_id: Optional[str], fn: Callable, *a, **k) -> Any:
    """fn'i sinyal_id bağlamında çalıştır; dönüş değeri ve istisnalar aynen geçer."""
    with baglam(sinyal_id):
        return fn(*a, **k)


def sarmala(sinyal_id: Optional[str], fn: Callable[[], Any]) -> Callable[[], Any]:
    """Probasyon gibi SONRA çağrılacak açıcıyı aynı sinyal_id'ye bağla."""
    return lambda: ile(sinyal_id, fn)


def _devret() -> None:
    try:
        if DOSYA.exists() and DOSYA.stat().st_size > DONDURME_BAYT:
            DOSYA.rename(DOSYA.with_name(f"karar_kaydi_{datetime.now(timezone.utc):%Y%m%d_%H%M%S}.jsonl"))
    except Exception:
        pass


def _temiz(v: Any) -> Any:
    if isinstance(v, float):
        return round(v, 5)
    if isinstance(v, (str, int, bool)) or v is None:
        return v
    if isinstance(v, (list, tuple)):
        return [_temiz(x) for x in v]
    if isinstance(v, dict):
        return {str(a): _temiz(b) for a, b in v.items()}
    try:
        return float(v)                     # numpy sayıları
    except Exception:
        return str(v)


def yaz(aile_adi: str, olay: str, scope: Optional[str] = None, neden: Optional[str] = None,
        sinyal_id: Optional[str] = None, **alan: Any) -> None:
    """Bir karar satırı yaz. ASLA istisna fırlatmaz."""
    try:
        if not acik():
            return
        rec = {"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "oturum": OTURUM,
               "aile": aile_adi, "olay": olay, "scope": scope, "neden": neden,
               "sinyal_id": sinyal_id if sinyal_id is not None else _aktif_id}
        for k, v in alan.items():
            rec[k] = _temiz(v)
        _devret()
        with open(DOSYA, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except Exception:
        pass


def yaz_seyrek(aralik_s: float, aile_adi: str, olay: str, scope: Optional[str] = None,
               neden: Optional[str] = None, **alan: Any) -> None:
    """Aynı (aile, olay, scope, neden) aralik_s içinde bir kez yazılır — her döngüde tekrar
    eden 'oy yok' / 'pozisyon açık' gibi durumlar dosyayı şişirmesin."""
    try:
        anahtar = (aile_adi, olay, scope, neden)
        simdi = time.time()
        if simdi - _son_yazim.get(anahtar, 0.0) < aralik_s:
            return
        _son_yazim[anahtar] = simdi
        if len(_son_yazim) > 2000:
            _son_yazim.clear()
        yaz(aile_adi, olay, scope, neden, **alan)
    except Exception:
        pass


def dosya_yolu() -> str:
    return os.fspath(DOSYA)
