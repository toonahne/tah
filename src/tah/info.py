# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (c) 2026 Toon Jonah Ahne
"""`tah info`: korte samenvatting van een .tah."""
from __future__ import annotations

import zipfile
from collections import Counter
from pathlib import Path

from .container import lees_manifest, lees_tabel


def samenvatting(pad: str | Path, aantal_voorbeelden: int = 10) -> str:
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
            edges = lees_tabel(zf, "edges")
            knopen = {r["node_id"]: r for r in nodes.to_pylist()} if "nodes.parquet" in namen else {}
            regels.extend(_relaties(edges, knopen, aantal_voorbeelden))
    return "\n".join(regels)


# Volgorde van de voorbeelden: eerst de zwaarste soort.
_VOLGORDE = ("penetrates", "intersects", "supports", "touches", "near")


def _relaties(edges, knopen: dict[str, dict], aantal_voorbeelden: int) -> list[str]:
    rijen = edges.to_pylist()
    regels = [f"Relaties: {len(rijen)}"]
    per_soort = Counter((r["relation"], r["origin"]) for r in rijen)
    regels.append("Relaties per soort:")
    for (soort, herkomst), n in sorted(per_soort.items(), key=lambda x: (-x[1], x[0])):
        regels.append(f"  {soort:<13} {herkomst:<9} {n}")
    tussen = [r for r in rijen if r["cross_model"]]
    regels.append(f"Relaties tussen deelmodellen: {len(tussen)}")
    per_status = Counter(r["status"] for r in tussen)
    for status, n in per_status.most_common():
        regels.append(f"  {status or '(leeg)'}: {n}")

    dubbel = [r for r in tussen if _zelfde_globalid(r, knopen)]
    if dubbel:
        regels.append(
            f"Waarvan {len(dubbel)} tussen objecten met hetzelfde GlobalId "
            "(waarschijnlijk hetzelfde object in meerdere deelmodellen, zie SPEC-PUNTEN S-18)"
        )

    voorbeelden = _kies_voorbeelden(tussen, aantal_voorbeelden)
    if voorbeelden:
        regels.append(f"{len(voorbeelden)} voorbeelden van relaties tussen deelmodellen (om in een viewer na te lopen):")
        for nr, r in enumerate(voorbeelden, start=1):
            maten = f"gap_min {r['gap_min']:.1f} mm, raakvlak {r['contact_area'] / 1e6:.3f} m²" \
                if r["gap_min"] is not None and r["contact_area"] is not None else "geen maten"
            regels.append(f"  {nr:>2}. {r['relation']} ({r['status'] or 'geen status'}; {maten})")
            for rol, node_id in (("source", r["source"]), ("target", r["target"])):
                k = knopen.get(node_id, {})
                naam = k.get("object_type") or ""
                regels.append(
                    f"      {rol}: {k.get('global_id', node_id)}  {k.get('ifc_class', '?')}"
                    f"{'  ' + naam if naam else ''}  [{k.get('model', '?')}]"
                )
    return regels


def _zelfde_globalid(r: dict, knopen: dict[str, dict]) -> bool:
    a, b = knopen.get(r["source"]), knopen.get(r["target"])
    return a is not None and b is not None and a["global_id"] == b["global_id"]


def _kies_voorbeelden(rijen: list[dict], aantal: int) -> list[dict]:
    """Om en om een voorbeeld per relatiesoort, zodat elke soort aan bod komt."""
    groepen: dict[str, list[dict]] = {}
    for r in sorted(rijen, key=lambda r: r["edge_id"]):
        groepen.setdefault(r["relation"], []).append(r)
    volgorde = [s for s in _VOLGORDE if s in groepen] + sorted(s for s in groepen if s not in _VOLGORDE)
    uit: list[dict] = []
    while len(uit) < aantal and any(groepen[s] for s in volgorde):
        for s in volgorde:
            if groepen[s] and len(uit) < aantal:
                uit.append(groepen[s].pop(0))
    return uit
