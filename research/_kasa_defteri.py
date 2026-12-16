"""Kör kasa (holdout) defteri — her kasa açılışını kayda geçirir.

Neden var (defter E171, E176, E185):
    Çok turlu araştırmada her tur "tek seferlik kör KASA" der ama aynı pencereyi
    tekrar tekrar açar; sonraki turun yönü öncekinin kasa sonucuna göre seçilir ve
    FDR tur içinde yapılır. Kurallar yazılı olduğu hâlde bu hata defalarca tekrarlandı.
    Bu modül kuralı metinden mekanizmaya taşır:

    1. Kasa verisi ancak ön kayıt dosyası git'e commit'lenmiş ve değişmemişken açılır.
    2. Her açılış `research/_kasa_defteri.jsonl` dosyasına bir satır yazar
       (program, dalga, ön kaydın commit'i ve özeti, aday sayısı, kasa penceresi).
    3. `rapor` komutu programın kasayı kaç kez açtığını, toplam aday sayısını (m),
       program geneli BH'nin ilk eşiğini ve gereken permütasyon sayısını verir.

Kullanım (araştırma betiğinde, kasa verisini okumadan HEMEN önce):

    import sys; sys.path.insert(0, "research")
    from _kasa_defteri import kasa_ac
    kayit = kasa_ac(
        program="erken_fiyatlama",          # aynı kasayı paylaşan tüm dalgalar AYNI ad
        dalga="EF15",
        protokol="research/ef15_x/PROTOCOL.md",
        aday_sayisi=12,                     # bu dalgada kasada sınanan aday sayısı
        kasa_baslangic="2024-01-01",
        kasa_bitis="2025-12-31",
    )

Komut satırı:

    python3 research/_kasa_defteri.py rapor                 # tüm programlar
    python3 research/_kasa_defteri.py rapor erken_fiyatlama
    python3 research/_kasa_defteri.py perm 157              # m=157 için gereken N

Denetim kuralı: defterde kaydı olmayan bir kasa sonucu "denetlenemez" sayılır ve
o sonuca dayanan hüküm C'den yükseğe çıkamaz (docs/ARASTIRMA_DENETIM_LISTESI.md).
"""

from __future__ import annotations

import hashlib
import json
import math
import subprocess
import sys
from dataclasses import asdict, dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Optional

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFTER_YOLU = REPO_ROOT / "research" / "_kasa_defteri.jsonl"

# Program geneli BH-FDR hedefi (proje standardı q < 0,10).
VARSAYILAN_Q = 0.10
# Permütasyon p tabanı 1/(N+1), BH ilk eşiğinin (q/m) bu kat altında olmalı.
P_TABANI_GUVENLIK_KATI = 10
# Hiçbir koşulda bundan az permütasyon önerilmez.
EN_AZ_PERMUTASYON = 2_000


class KasaKilidiHatasi(RuntimeError):
    """Ön kayıt koşulu sağlanmadığında kasa açılmaz."""


@dataclass(frozen=True)
class KasaKaydi:
    """Defterdeki tek satır."""

    zaman_utc: str
    program: str
    dalga: str
    protokol: str
    protokol_commit: str
    protokol_sha256: str
    aday_sayisi: int
    kasa_baslangic: str
    kasa_bitis: str
    yazan: str
    not_: str


def _git(*args: str) -> str:
    """Repo kökünde git çalıştırır, stdout döner; hata olursa KasaKilidiHatasi."""
    try:
        sonuc = subprocess.run(
            ["git", *args],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=True,
        )
    except (subprocess.CalledProcessError, FileNotFoundError) as exc:
        raise KasaKilidiHatasi(f"git {' '.join(args)} başarısız: {exc}") from exc
    return sonuc.stdout.strip()


def _goreli_yol(protokol: str | Path) -> str:
    yol = Path(protokol)
    if not yol.is_absolute():
        yol = REPO_ROOT / yol
    yol = yol.resolve()
    if not yol.is_file():
        raise KasaKilidiHatasi(f"ön kayıt dosyası yok: {yol}")
    try:
        return str(yol.relative_to(REPO_ROOT))
    except ValueError as exc:
        raise KasaKilidiHatasi(f"ön kayıt repo dışında: {yol}") from exc


def _protokol_dogrula(goreli: str) -> tuple[str, str]:
    """Ön kaydın commit'li ve değişmemiş olduğunu doğrular; (commit, sha256) döner."""
    if not _git("ls-files", "--", goreli):
        raise KasaKilidiHatasi(
            f"{goreli} git'te izlenmiyor. Ön kaydı commit'lemeden kasa açılamaz."
        )
    if _git("status", "--porcelain", "--", goreli):
        raise KasaKilidiHatasi(
            f"{goreli} commit'ten sonra değiştirilmiş. Değişikliği ayrı bir ek (EK-n) "
            "olarak commit'le; sonra kasayı aç."
        )
    commit = _git("log", "-n", "1", "--format=%H", "--", goreli)
    if not commit:
        raise KasaKilidiHatasi(f"{goreli} için commit bulunamadı.")
    sha = hashlib.sha256((REPO_ROOT / goreli).read_bytes()).hexdigest()
    return commit, sha


def _tarih_dogrula(deger: str, ad: str) -> str:
    try:
        return date.fromisoformat(deger).isoformat()
    except ValueError as exc:
        raise KasaKilidiHatasi(f"{ad} YYYY-AA-GG olmalı: {deger!r}") from exc


def kasa_ac(
    program: str,
    dalga: str,
    protokol: str | Path,
    aday_sayisi: int,
    kasa_baslangic: str,
    kasa_bitis: str,
    yazan: str = "bilinmiyor",
    not_: str = "",
) -> KasaKaydi:
    """Ön kaydı doğrular, kasa açılışını deftere yazar ve kaydı döner.

    Args:
        program: Aynı kasayı paylaşan dalgaların ortak adı (ör. "erken_fiyatlama").
        dalga: Bu turun kimliği (ör. "EF15").
        protokol: Commit'lenmiş ön kayıt dosyası (repo köküne göre ya da mutlak).
        aday_sayisi: Bu dalgada kasada sınanan aday kural sayısı (> 0).
        kasa_baslangic: Kasa penceresinin ilk günü, YYYY-AA-GG.
        kasa_bitis: Kasa penceresinin son günü, YYYY-AA-GG.
        yazan: Kasayı açan ajan/kişi (ör. "gemini", "claude").
        not_: Serbest not.

    Raises:
        KasaKilidiHatasi: Ön kayıt commit'li değilse, değiştirilmişse ya da
            argümanlar geçersizse. Bu durumda kasa verisi OKUNMAMALIDIR.
    """
    if not program.strip() or not dalga.strip():
        raise KasaKilidiHatasi("program ve dalga boş olamaz.")
    if int(aday_sayisi) <= 0:
        raise KasaKilidiHatasi("aday_sayisi pozitif olmalı.")
    bas = _tarih_dogrula(kasa_baslangic, "kasa_baslangic")
    bit = _tarih_dogrula(kasa_bitis, "kasa_bitis")
    if bit < bas:
        raise KasaKilidiHatasi("kasa_bitis kasa_baslangic'tan önce olamaz.")

    goreli = _goreli_yol(protokol)
    commit, sha = _protokol_dogrula(goreli)
    kayit = KasaKaydi(
        zaman_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        program=program.strip(),
        dalga=dalga.strip(),
        protokol=goreli,
        protokol_commit=commit,
        protokol_sha256=sha,
        aday_sayisi=int(aday_sayisi),
        kasa_baslangic=bas,
        kasa_bitis=bit,
        yazan=yazan,
        not_=not_,
    )
    with DEFTER_YOLU.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(asdict(kayit), ensure_ascii=False) + "\n")
    onceki = [k for k in kayitlari_oku() if k["program"] == kayit.program]
    if len(onceki) > 1:
        print(
            f"[kasa_defteri] UYARI: '{kayit.program}' kasası {len(onceki)}. kez açıldı. "
            "FDR program genelinde yapılmalı (python3 research/_kasa_defteri.py rapor "
            f"{kayit.program}).",
            file=sys.stderr,
        )
    return kayit


def kayitlari_oku() -> list[dict]:
    """Defterdeki tüm kayıtları döner (dosya yoksa boş liste)."""
    if not DEFTER_YOLU.exists():
        return []
    kayitlar: list[dict] = []
    for satir in DEFTER_YOLU.read_text(encoding="utf-8").splitlines():
        if satir.strip():
            kayitlar.append(json.loads(satir))
    return kayitlar


def gerekli_permutasyon(m: int, q: float = VARSAYILAN_Q) -> int:
    """Program geneli BH'nin ilk eşiğini (q/m) çözebilecek en az permütasyon sayısı.

    p tabanı 1/(N+1), ilk eşiğin P_TABANI_GUVENLIK_KATI kat altında olmalı:
    N + 1 >= kat * m / q.
    """
    if m <= 0:
        raise ValueError("m pozitif olmalı")
    gerekli = math.ceil(P_TABANI_GUVENLIK_KATI * m / q) - 1
    return max(EN_AZ_PERMUTASYON, gerekli)


def _pencereler_ortusuyor(a: dict, b: dict) -> bool:
    return a["kasa_baslangic"] <= b["kasa_bitis"] and b["kasa_baslangic"] <= a["kasa_bitis"]


def program_ozeti(program: str, q: float = VARSAYILAN_Q) -> dict:
    """Bir programın kasa kullanım özeti."""
    kayitlar = [k for k in kayitlari_oku() if k["program"] == program]
    m = sum(k["aday_sayisi"] for k in kayitlar)
    ortusen = sum(
        1
        for i, a in enumerate(kayitlar)
        for b in kayitlar[i + 1:]
        if _pencereler_ortusuyor(a, b)
    )
    return {
        "program": program,
        "acilis_sayisi": len(kayitlar),
        "dalgalar": [k["dalga"] for k in kayitlar],
        "toplam_aday_m": m,
        "ortusen_pencere_cifti": ortusen,
        "bh_ilk_esik": (q / m) if m else None,
        "gerekli_permutasyon": gerekli_permutasyon(m, q) if m else None,
    }


def _rapor_yaz(program: Optional[str]) -> None:
    kayitlar = kayitlari_oku()
    if not kayitlar:
        print("Kasa defteri boş.")
        return
    programlar = [program] if program else sorted({k["program"] for k in kayitlar})
    for ad in programlar:
        ozet = program_ozeti(ad)
        if not ozet["acilis_sayisi"]:
            print(f"{ad}: kayıt yok.")
            continue
        print(f"== {ad}")
        print(f"  kasa açılışı      : {ozet['acilis_sayisi']}  ({', '.join(ozet['dalgalar'])})")
        print(f"  toplam aday (m)   : {ozet['toplam_aday_m']}")
        print(f"  örtüşen pencere   : {ozet['ortusen_pencere_cifti']} çift")
        print(f"  BH ilk eşik q/m   : {ozet['bh_ilk_esik']:.6f}")
        print(f"  gereken perm. (N) : ≥ {ozet['gerekli_permutasyon']:,}")
        if ozet["acilis_sayisi"] > 1:
            print("  ⚠ Kasa birden çok kez açıldı: FDR bu m ile program genelinde yapılır,")
            print("    sonraki dalgalar önceki kasa sonuçlarını görmüş sayılır (E185).")


def main(argv: list[str]) -> int:
    if len(argv) >= 2 and argv[1] == "rapor":
        _rapor_yaz(argv[2] if len(argv) > 2 else None)
        return 0
    if len(argv) == 3 and argv[1] == "perm":
        m = int(argv[2])
        print(f"m={m}, q={VARSAYILAN_Q}: BH ilk eşik {VARSAYILAN_Q / m:.6f}, "
              f"gereken permütasyon ≥ {gerekli_permutasyon(m):,}")
        return 0
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
