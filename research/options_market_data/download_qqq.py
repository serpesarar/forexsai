"""Download and verify the public QQQ end-of-day options archive."""

import hashlib
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.error import URLError
from urllib.request import urlopen

BASE_URL = (
    "https://raw.githubusercontent.com/anahatsingh-ui/options-dataset-hist/"
    "88b5b931879306a2a0b835e52016c741eb6afd3b/qqq/"
)
FILES = {
    "options_2023.parquet": "bbaa5aeefc54c76628142a6e95c7424995049063",
    "options_2024.parquet": "40c1c2fd986da9b5bcf363cd44c9d5ac3eecc8c3",
    "options_2025.parquet": "e92ad6b5c2e757d2c869f747a94853e630142cbf",
    "underlying_prices.parquet": "f3a892bc4c88c692900b5c0071322c6db408996a",
}


def verified(path: Path, expected: str) -> bool:
    with path.open("rb") as handle:
        size = path.stat().st_size
        if size < 8 or handle.read(4) != b"PAR1":
            return False
        handle.seek(-4, 2)
        if handle.read() != b"PAR1":
            return False
        handle.seek(0)
        digest = hashlib.sha1(f"blob {size}\0".encode())
        while chunk := handle.read(1024 * 1024):
            digest.update(chunk)
        return digest.hexdigest() == expected


def main() -> int:
    directory = Path(__file__).resolve().parent / "qqq"
    directory.mkdir(exist_ok=True)
    failed = False
    for name, expected in FILES.items():
        path = directory / name
        if path.exists():
            if verified(path, expected):
                print(f"Verified: {path}")
            else:
                print(f"Existing file has a different checksum: {path}")
                failed = True
            continue

        with NamedTemporaryFile(dir=directory) as temp:
            try:
                with urlopen(BASE_URL + name, timeout=20) as response:
                    while chunk := response.read(1024 * 1024):
                        temp.write(chunk)
                temp.flush()
                source = Path(temp.name)
                if not verified(source, expected):
                    raise ValueError("Parquet signature or Git blob checksum mismatch")
                path.hardlink_to(source)
                print(f"Downloaded and verified: {path}")
            except (URLError, OSError, ValueError) as error:
                print(f"Failed: {name}: {error}")
                failed = True
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
