"""`tah info`: korte samenvatting van een .tah."""
from __future__ import annotations

import zipfile
from collections import Counter
from pathlib import Path

from .container import lees_manifest, lees_tabel


def samenvatting(pad: str | Path) -> str:
    regels: list[str] = []
    with zipfile.ZipFile(pad) as zf:
        manifest = lees_manifest(zf)
        regels.append(f"TAH {manifest.get('tah_version')}  niveau {manifest.get('conformance')}")
        regels.append(f"Project: {manifest.get('project', {}).get('name')}")
        regels.append("Deelmodellen:")
        for m in manifest.get("models", []):
            regels.append(f"  {m.get('number')}. {m.get('file')}  ({m.get('discipline') or 'discipline onbekend'}, {m.get('ifc_schema')})")
        namen = set(zf.namelist())
        if "nodes.parquet" in namen:
            nodes = lees_tabel(zf, "nodes")
            regels.append(f"Knopen: {nodes.num_rows}")
            per_model = Counter(nodes.column("model").to_pylist())
            for model, n in sorted(per_model.items()):
                regels.append(f"  {model}: {n}")
            per_klasse = Counter(nodes.column("ifc_class").to_pylist())
            regels.append("Knopen per IFC-klasse:")
            for klasse, n in per_klasse.most_common():
                regels.append(f"  {klasse}: {n}")
        if "edges.parquet" in namen:
            regels.append(f"Relaties: {lees_tabel(zf, 'edges').num_rows}")
    return "\n".join(regels)
