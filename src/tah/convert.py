"""`tah convert`: IFC-deelmodellen -> .tah (niveau 1).

Deze versie vult nodes.parquet (roadmap-stap 1.1). edges.parquet wordt met de
juiste kolommen maar nog zonder rijen geschreven; dat volgt in stap 1.2 en 1.3.
"""
from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import ifcopenshell
import pyarrow as pa

from . import TAH_VERSION, __version__
from .config import laad_config
from .container import schrijf_tah
from .knopen import Deelmodel, knopen_tabel
from .schema import EDGES


def sha256(pad: Path) -> str:
    h = hashlib.sha256()
    with open(pad, "rb") as fh:
        for blok in iter(lambda: fh.read(1 << 20), b""):
            h.update(blok)
    return h.hexdigest()


def herken_discipline(bestand: str, herkenning: list[list[str]]) -> str | None:
    naam = bestand.lower()
    for stukje, discipline in herkenning:
        if stukje.lower() in naam:
            return discipline
    return None


def _exportdatum(ifc: ifcopenshell.file) -> str | None:
    try:
        return ifc.header.file_name.time_stamp or None
    except Exception:
        return None


def converteer(
    bestanden: list[str | Path],
    uitvoer: str | Path,
    config_pad: str | Path | None = None,
    disciplines: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Zet IFC-deelmodellen om naar een .tah. Geeft het manifest terug."""
    config = laad_config(config_pad)
    disciplines = disciplines or {}
    paden = [Path(b) for b in bestanden]
    if not paden:
        raise ValueError("Geen IFC-bestanden opgegeven.")

    modellen: list[Deelmodel] = []
    manifest_modellen: list[dict[str, Any]] = []
    for nummer, pad in enumerate(paden, start=1):
        ifc = ifcopenshell.open(str(pad))
        discipline = disciplines.get(pad.name) or herken_discipline(
            pad.name, config["discipline"]["herkenning"]
        )
        modellen.append(Deelmodel(nummer=nummer, bestand=pad.name, discipline=discipline, ifc=ifc))
        manifest_modellen.append(
            {
                "number": nummer,
                "file": pad.name,
                "discipline": discipline,
                "ifc_schema": ifc.schema,
                "exported": _exportdatum(ifc),
                "sha256": sha256(pad),
            }
        )

    nodes = knopen_tabel(modellen, config["nodes"]["fundering_klassen"])
    edges = pa.Table.from_pylist([], schema=EDGES)

    projectnaam = config["project"]["name"]
    if not projectnaam:
        projecten = modellen[0].ifc.by_type("IfcProject")
        projectnaam = projecten[0].Name if projecten else ""

    m = config["manifest"]
    manifest: dict[str, Any] = {
        "tah_version": TAH_VERSION,
        "conformance": 1,
        "project": {"name": projectnaam, "code": config["project"]["code"]},
        "units": {"length": "mm"},
        # De spec schrijft geen vorm voor (SPEC-PUNTEN S-08). De converter neemt
        # de wereldcoördinaten van de deelmodellen over zonder ze te verschuiven.
        "origin": {"x": 0.0, "y": 0.0, "z": 0.0, "rotation": 0.0, "method": "wereldcoordinaten_deelmodellen"},
        "models": manifest_modellen,
        "search_distance": m["search_distance"],
        "work_clearance": m["work_clearance"],
        "tolerance_method": m["tolerance_method"],
        "previous": "",
        "created": {
            "date": datetime.now(timezone.utc).date().isoformat(),
            "software": f"tah {__version__}",
        },
        "bcf_status_map": m["bcf_status_map"],
        "detail_radius": m["detail_radius"],
        "detail_min_members": m["detail_min_members"],
        "insertion_travel": m["insertion_travel"],
        "min_insert_margin": m["min_insert_margin"],
        "tight_margin": m["tight_margin"],
        "tolerance_distribution": m["tolerance_distribution"],
    }

    schrijf_tah(uitvoer, manifest, {"nodes": nodes, "edges": edges})
    return manifest
