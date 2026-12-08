# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (c) 2026 Toon Jonah Ahne
"""Stap 1.1: knopen (nodes.parquet) uit de IFC-deelmodellen halen.

Elk IfcProduct uit een deelmodel wordt een knoop: bouwdelen, installatie-
onderdelen, maar ook terrein, gebouw, bouwlagen, ruimtes en sparingen. Die
laatste zijn nodig voor de relaties `contained_in`, `aggregates`, `voids` en
`fills` in edges.parquet (stap 1.2). Zie docs/SPEC-PUNTEN.md, S-05.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import Any

import numpy as np
import pyarrow as pa
import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.util.element as ue
import ifcopenshell.util.shape as ushape

from .geometrie import driehoeken
from .schema import NODES

log = logging.getLogger(__name__)

# IfcOpenShell levert geometrie in meters; TAH rekent in millimeters.
M_NAAR_MM = 1000.0


@dataclass
class Deelmodel:
    """Eén ingelezen IFC-deelmodel."""

    nummer: int  # volgnummer in het manifest, vanaf 1
    bestand: str  # bestandsnaam zonder map
    discipline: str | None
    ifc: ifcopenshell.file


def maak_node_id(nummer: int, global_id: str) -> str:
    """node_id = modelnummer plus GlobalId, bijvoorbeeld `2:0pFmhV8oD1dB40_b4pscr8`.

    Het modelnummer is nodig omdat hetzelfde GlobalId in meerdere deelmodellen
    kan voorkomen (in simple-scene staat bijvoorbeeld het nulpunt-object in elk
    deelmodel).
    """
    return f"{nummer}:{global_id}"


def _common_eigenschap(psets: dict[str, dict[str, Any]], naam: str) -> Any:
    """Zoek een eigenschap in de Pset_...Common-sets (bijv. Pset_WallCommon.LoadBearing)."""
    for pset_naam, props in psets.items():
        if pset_naam.startswith("Pset_") and pset_naam.endswith("Common") and naam in props:
            waarde = props[naam]
            if waarde is not None:
                return waarde
    return None


def brandwerendheid_minuten(waarde: Any) -> float | None:
    """Zet een FireRating-tekst om naar minuten.

    Herkent onder andere `60`, `60 min`, `REI 60`, `EI30`, `F90`, `WBDBO 60`,
    `1h`, `2 HR`. Bij meerdere getallen (`REI 60/30`) telt het eerste.
    Niet te lezen = leeg (onbekend), nooit 0.
    """
    if waarde is None:
        return None
    if isinstance(waarde, (int, float)) and not isinstance(waarde, bool):
        return float(waarde)
    tekst = str(waarde).strip().lower()
    treffer = re.search(r"(\d+(?:[.,]\d+)?)\s*(h|hr|hrs|hour|hours|uur|u)?\b", tekst)
    if not treffer:
        return None
    getal = float(treffer.group(1).replace(",", "."))
    if treffer.group(2):
        getal *= 60.0
    return getal


def _ja_nee(waarde: Any) -> bool | None:
    if isinstance(waarde, bool):
        return waarde
    if isinstance(waarde, str):
        w = waarde.strip().lower()
        if w in ("true", "ja", "yes", ".t.", "1"):
            return True
        if w in ("false", "nee", "no", ".f.", "0"):
            return False
    return None


def hoofdmateriaal(element) -> str | None:
    """Naam van het hoofdmateriaal zoals het in IFC staat.

    Bij een opbouw in lagen telt de dikste laag, bij een profielset het eerste
    profiel, bij een samenstelling het grootste deel. De naam wordt niet
    vertaald naar `beton`, `staal` of `hout` (zie SPEC-PUNTEN S-06).
    """
    mat = ue.get_material(element, should_skip_usage=True)
    if mat is None:
        return None
    if mat.is_a("IfcMaterial"):
        return mat.Name
    if mat.is_a("IfcMaterialLayerSet"):
        lagen = [l for l in (mat.MaterialLayers or []) if l.Material is not None]
        if lagen:
            return max(lagen, key=lambda l: l.LayerThickness or 0).Material.Name
    if mat.is_a("IfcMaterialProfileSet"):
        for p in mat.MaterialProfiles or []:
            if p.Material is not None:
                return p.Material.Name
    if mat.is_a("IfcMaterialConstituentSet"):
        delen = [c for c in (mat.MaterialConstituents or []) if c.Material is not None]
        if delen:
            return max(delen, key=lambda c: c.Fraction or 0).Material.Name
    if mat.is_a("IfcMaterialList"):
        for m in mat.Materials or []:
            return m.Name
    return getattr(mat, "Name", None)


def bouwlaag(element) -> str | None:
    """Naam van de bouwlaag (IfcBuildingStorey) waarin het object staat.

    Loopt omhoog via `bevat` (IfcRelContainedInSpatialStructure), `is onderdeel
    van` (IfcRelAggregates) en `vult` / `sparing in`, tot een bouwlaag gevonden
    is. Een bouwlaag zelf krijgt haar eigen naam.
    """
    huidig = element
    for _ in range(50):  # vangnet tegen kringen in een fout model
        if huidig is None:
            return None
        if huidig.is_a("IfcBuildingStorey"):
            return huidig.Name
        volgende = ue.get_container(huidig) or ue.get_aggregate(huidig)
        if volgende is None and huidig.is_a("IfcElement"):
            # Sparing -> het object waar hij in zit; vulling -> de sparing.
            for rel in getattr(huidig, "VoidsElements", None) or []:
                volgende = rel.RelatingBuildingElement
            for rel in getattr(huidig, "FillsVoids", None) or []:
                volgende = rel.RelatingOpeningElement
        huidig = volgende
    return None


def typenaam(element) -> str | None:
    """Typenaam: de naam van het IFC-type (bijv. `TT-plaat`), anders het ObjectType."""
    t = ue.get_type(element)
    if t is not None and t.Name:
        return t.Name
    return getattr(element, "ObjectType", None) or None


def gewicht_kg(element) -> float | None:
    """Gewicht uit de hoeveelheden (GrossWeight, anders NetWeight). Leeg als onbekend."""
    qtos = ue.get_psets(element, qtos_only=True)
    for sleutel in ("GrossWeight", "NetWeight"):
        for props in qtos.values():
            w = props.get(sleutel)
            if isinstance(w, (int, float)) and not isinstance(w, bool):
                return float(w)
    return None


@dataclass
class Vorm:
    """Geometrie van één object in wereldcoördinaten (mm)."""

    bbox: list[float]
    volume: float | None  # m³
    driehoeken: np.ndarray  # (n, 3, 3), mm


def geometrie(ifc: ifcopenshell.file) -> dict[int, Vorm]:
    """Omhullende doos, volume en driehoeken per object-id."""
    producten = ifc.by_type("IfcProduct")
    if not producten:
        return {}
    settings = ifcopenshell.geom.settings()
    settings.set("use-world-coords", True)
    uit: dict[int, Vorm] = {}
    it = ifcopenshell.geom.iterator(settings, ifc, 1, include=producten)
    if not it.initialize():
        return uit
    while True:
        shape = it.get()
        verts = np.asarray(shape.geometry.verts, dtype=float).reshape(-1, 3)
        if len(verts):
            mn = verts.min(axis=0) * M_NAAR_MM
            mx = verts.max(axis=0) * M_NAAR_MM
            bbox = [float(mn[0]), float(mn[1]), float(mn[2]), float(mx[0]), float(mx[1]), float(mx[2])]
            try:
                volume = float(ushape.get_volume(shape.geometry))
            except Exception:  # open of kapotte geometrie
                volume = None
            # Een negatief of nul volume betekent een open of omgekeerde vorm: onbekend.
            if volume is not None and volume <= 0:
                volume = None
            tris = driehoeken(verts * M_NAAR_MM, np.asarray(shape.geometry.faces))
            uit[shape.id] = Vorm(bbox, volume, tris)
        if not it.next():
            break
    return uit


def knopen_uit_model(
    model: Deelmodel, fundering_klassen: list[str], geo: dict[int, Vorm] | None = None
) -> list[dict[str, Any]]:
    ifc = model.ifc
    if geo is None:
        geo = geometrie(ifc)
    rijen: list[dict[str, Any]] = []
    for el in ifc.by_type("IfcProduct"):
        psets = ue.get_psets(el, psets_only=True)
        vorm = geo.get(el.id())
        bbox, volume = (vorm.bbox, vorm.volume) if vorm is not None else (None, None)
        node_id = maak_node_id(model.nummer, el.GlobalId)
        rijen.append(
            {
                "node_id": node_id,
                # Eerste versie van het project: nog geen vorige .tah om mee te koppelen,
                # dus de stable_id is gelijk aan de node_id (zie SPEC-PUNTEN S-04).
                "stable_id": node_id,
                "global_id": el.GlobalId,
                "model": model.bestand,
                "discipline": model.discipline,
                "ifc_class": el.is_a(),
                "object_type": typenaam(el),
                "material": hoofdmateriaal(el),
                "storey": bouwlaag(el),
                "load_bearing": _ja_nee(_common_eigenschap(psets, "LoadBearing")),
                "is_foundation": any(el.is_a(k) for k in fundering_klassen if _bestaat(ifc, k)),
                # Krachtsafdracht is niveau 3; op niveau 1 nog niet bepaald.
                "grounded": None,
                "fire_rating_min": brandwerendheid_minuten(_common_eigenschap(psets, "FireRating")),
                "bbox": bbox,
                "volume": volume,
                "weight": gewicht_kg(el),
                # Verwachtingen zijn niveau 2; op niveau 1 nog niet bepaald.
                "unmet_expectations": None,
            }
        )
    return rijen


def _bestaat(ifc: ifcopenshell.file, klasse: str) -> bool:
    """Of een IFC-klasse in het schema van dit bestand bestaat (IfcDeepFoundation is pas IFC4X3)."""
    try:
        ifcopenshell.ifcopenshell_wrapper.schema_by_name(ifc.schema_identifier).declaration_by_name(klasse)
        return True
    except Exception:
        return False


def knopen_tabel(
    modellen: list[Deelmodel],
    fundering_klassen: list[str],
    vormen: dict[int, dict[int, Vorm]] | None = None,
) -> pa.Table:
    """nodes.parquet. `vormen` = geometrie per modelnummer (wordt anders hier berekend)."""
    rijen: list[dict[str, Any]] = []
    for model in modellen:
        geo = vormen.get(model.nummer) if vormen is not None else None
        rijen.extend(knopen_uit_model(model, fundering_klassen, geo))
    return pa.Table.from_pylist(rijen, schema=NODES)
