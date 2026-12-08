# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (c) 2026 Toon Jonah Ahne
"""Download de openbare IFC-testmodellen uit samples/bronnen.toml en controleer de sha256.

Gebruik:  python scripts/fetch_samples.py [setnaam ...]
"""
import hashlib
import sys
import urllib.request
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    import tomli as tomllib

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "samples"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main(wanted: list[str]) -> int:
    config = tomllib.loads((SAMPLES / "bronnen.toml").read_text(encoding="utf-8"))
    fouten = 0
    for s in config.get("set", []):
        if wanted and s["naam"] not in wanted:
            continue
        doel = SAMPLES / s["naam"]
        doel.mkdir(parents=True, exist_ok=True)
        print(f"== {s['naam']}  ({s['licentie']}, {s['naamsvermelding']})")
        for b in s["bestand"]:
            pad = doel / b["naam"]
            if pad.exists() and sha256(pad) == b["sha256"]:
                print(f"   ok (al aanwezig)  {b['naam']}")
                continue
            urllib.request.urlretrieve(s["basis_url"] + b["naam"], pad)
            if sha256(pad) != b["sha256"]:
                print(f"   FOUT: hash klopt niet voor {b['naam']}", file=sys.stderr)
                pad.unlink()
                fouten += 1
            else:
                print(f"   gedownload        {b['naam']}")
    return 1 if fouten else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
