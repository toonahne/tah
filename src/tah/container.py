# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (c) 2026 Toon Jonah Ahne
"""Lezen en schrijven van een .tah-archief (zip met manifest.json en Parquet-tabellen)."""
from __future__ import annotations

import json
import zipfile
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq


def schrijf_tah(pad: str | Path, manifest: dict[str, Any], tabellen: dict[str, pa.Table]) -> None:
    pad = Path(pad)
    with zipfile.ZipFile(pad, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("manifest.json", json.dumps(manifest, indent=2, ensure_ascii=False))
        for naam, tabel in tabellen.items():
            buf = pa.BufferOutputStream()
            pq.write_table(tabel, buf)
            zf.writestr(f"{naam}.parquet", buf.getvalue().to_pybytes())


def lees_manifest(zf: zipfile.ZipFile) -> dict[str, Any]:
    return json.loads(zf.read("manifest.json").decode("utf-8"))


def lees_tabel(zf: zipfile.ZipFile, naam: str) -> pa.Table:
    # pa.BufferReader en niet io.BytesIO: met een Python-bestandsobject crasht
    # pyarrow 26 bij het afsluiten van Python ("terminate called without an active exception").
    return pq.read_table(pa.BufferReader(zf.read(f"{naam}.parquet")))
