# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (c) 2026 Toon Jonah Ahne
"""Stap 1.2 en 1.3: relaties (edges.parquet).

1.2  Relaties die al in de IFC-deelmodellen staan (`origin` = `ifc`):

     IfcRelContainedInSpatialStructure  ->  contained_in  (onderdeel -> bouwlaag/ruimte/terrein)
     IfcRelAggregates                   ->  aggregates    (onderdeel -> geheel)
     IfcRelVoidsElement                 ->  voids         (bouwdeel, sparing)
     IfcRelFillsElement                 ->  fills         (kozijn/deur, sparing)
     IfcRelConnectsElements (+ subtypes),
     IfcRelConnectsPorts                ->  connects

1.3  Relaties tussen objecten uit verschillende deelmodellen, afgeleid uit de
     geometrie (`origin` = `geometry`): intersects, penetrates, supports,
     touches en near. Een rtree-index op de omhullende dozen zorgt dat alleen
     objecten die binnen de zoekafstand van elkaar kunnen liggen worden
     vergeleken.

Keuzes waar de spec geen antwoord geeft staan in docs/SPEC-PUNTEN.md (S-12 t/m S-18).
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Iterable

import numpy as np
import pyarrow as pa
import ifcopenshell
from rtree import index

from .geometrie import meet_paar
from .knopen import Deelmodel, Vorm, maak_node_id
from .schema import EDGES

log = logging.getLogger(__name__)

STATUS_DOORSNIJDT = "doorsnijdt"
STATUS_GEEN_REGEL = "geen_regel"


def edge_id(relation: str, source: str, target: str) -> str:
    """Leesbare, stabiele sleutel: `<relatie>|<source>|<target>` (zie SPEC-PUNTEN S-12)."""
    return f"{relation}|{source}|{target}"


def _rij(relation: str, source: str, target: str, origin: str, cross_model: bool,
         gap_min: float | None = None, contact_area: float | None = None,
         status: str | None = None) -> dict[str, Any]:
    return {
        "edge_id": edge_id(relation, source, target),
        "source": source,
        "target": target,
        "relation": relation,
        "origin": origin,
        "cross_model": cross_model,
        "gap_min": gap_min,
        "contact_area": contact_area,
        "status": status,
    }


# --------------------------------------------------------------------------
# 1.2  Relaties uit IFC
# --------------------------------------------------------------------------

def _soorten(ifc: ifcopenshell.file, klasse: str) -> list:
    """Alle relaties van een klasse; lege lijst als de klasse niet in dit IFC-schema bestaat."""
    try:
        return ifc.by_type(klasse)
    except RuntimeError:
        return []


def ifc_relaties(model: Deelmodel) -> list[dict[str, Any]]:
    """Relaties die expliciet in één deelmodel staan.

    Alleen relaties tussen twee knopen (IfcProduct's). IfcProject is geen
    knoop, dus `terrein is onderdeel van project` komt er niet in.
    """
    ifc = model.ifc
    nr = model.nummer
    rijen: list[dict[str, Any]] = []

    def knoop(el) -> str | None:
        if el is None or not el.is_a("IfcProduct"):
            return None
        return maak_node_id(nr, el.GlobalId)

    def voeg_toe(relation: str, a, b) -> None:
        s, t = knoop(a), knoop(b)
        if s is None or t is None or s == t:
            return
        rijen.append(_rij(relation, s, t, "ifc", False))

    for rel in _soorten(ifc, "IfcRelContainedInSpatialStructure"):
        for el in rel.RelatedElements or []:
            voeg_toe("contained_in", el, rel.RelatingStructure)
    for rel in _soorten(ifc, "IfcRelAggregates"):
        for deel in rel.RelatedObjects or []:
            voeg_toe("aggregates", deel, rel.RelatingObject)
    for rel in _soorten(ifc, "IfcRelVoidsElement"):
        voeg_toe("voids", rel.RelatingBuildingElement, rel.RelatedOpeningElement)
    for rel in _soorten(ifc, "IfcRelFillsElement"):
        voeg_toe("fills", rel.RelatedBuildingElement, rel.RelatingOpeningElement)
    for rel in _soorten(ifc, "IfcRelConnectsElements"):  # ook PathElements en WithRealizingElements
        voeg_toe("connects", rel.RelatingElement, rel.RelatedElement)
    for rel in _soorten(ifc, "IfcRelConnectsPorts"):
        voeg_toe("connects", rel.RelatingPort, rel.RelatedPort)
    return rijen


# --------------------------------------------------------------------------
# 1.3  Geometrische relaties tussen deelmodellen
# --------------------------------------------------------------------------

@dataclass
class GeoObject:
    node_id: str
    model: int
    ifc_class: str
    element: Any  # ifcopenshell entity_instance
    driehoeken: np.ndarray
    bbox: np.ndarray


def _is_een(element, klassen: Iterable[str]) -> bool:
    for k in klassen:
        try:
            if element.is_a(k):
                return True
        except Exception:  # klasse bestaat niet in dit schema
            continue
    return False


def geo_objecten(
    modellen: list[Deelmodel], vormen: dict[int, dict[int, Vorm]], uitsluiten: list[str]
) -> list[GeoObject]:
    """Alle bouwdelen met geometrie die meedoen aan de geometrische vergelijking."""
    uit: list[GeoObject] = []
    for model in modellen:
        geo = vormen.get(model.nummer, {})
        for el in model.ifc.by_type("IfcElement"):
            if _is_een(el, uitsluiten):
                continue
            vorm = geo.get(el.id())
            if vorm is None or len(vorm.driehoeken) == 0:
                continue
            uit.append(
                GeoObject(
                    node_id=maak_node_id(model.nummer, el.GlobalId),
                    model=model.nummer,
                    ifc_class=el.is_a(),
                    element=el,
                    driehoeken=vorm.driehoeken,
                    bbox=np.asarray(vorm.bbox, dtype=float),
                )
            )
    return uit


def kandidaat_paren(objecten: list[GeoObject], zoekafstand: float) -> list[tuple[int, int]]:
    """Paren (i, j) uit verschillende deelmodellen waarvan de dozen binnen de zoekafstand liggen.

    Gebruikt een 3D rtree-index, zodat niet alle paren met elkaar worden vergeleken.
    """
    eigenschappen = index.Property()
    eigenschappen.dimension = 3
    boom = index.Index(properties=eigenschappen)
    for i, o in enumerate(objecten):
        boom.insert(i, tuple(o.bbox))
    rek = np.array([-zoekafstand] * 3 + [zoekafstand] * 3)
    paren: list[tuple[int, int]] = []
    for i, o in enumerate(objecten):
        for j in boom.intersection(tuple(o.bbox + rek)):
            if j > i and objecten[j].model != o.model:
                paren.append((i, j))
    return sorted(paren)


def geometrische_relaties(
    objecten: list[GeoObject], zoekafstand: float, instellingen: dict[str, Any]
) -> list[dict[str, Any]]:
    """Eén relatie per paar objecten uit verschillende deelmodellen binnen de zoekafstand.

    Per paar telt één relatiesoort, de eerste die van toepassing is
    (zie SPEC-PUNTEN S-14):

      1. penetrates  doorsnijding van een doorvoerend object (kanaal, leiding,
                     kabelgoot) met een wand, vloer, dak, ...
      2. intersects  overige doorsnijdingen
      3. supports    raakt, met een horizontaal raakvlak van minstens
                     `min_draagvlak`; source = het onderste (dragende) object
      4. touches     tussenruimte niet groter dan `raak_tolerantie`
      5. near        tussenruimte tot en met de zoekafstand
    """
    tol = float(instellingen["raak_tolerantie"])
    hoek = float(instellingen["hoek_tolerantie"])
    min_draagvlak = float(instellingen["min_draagvlak"])
    doorvoerend = instellingen["doorvoerend"]
    doorboord = instellingen["doorboord"]

    rijen: list[dict[str, Any]] = []
    for i, j in kandidaat_paren(objecten, zoekafstand):
        a, b = objecten[i], objecten[j]
        m = meet_paar(a.driehoeken, b.driehoeken, zoekafstand, tol, hoek)
        if m is None:
            continue
        gap = round(m.gap_min, 3)
        opp = round(m.contact_area, 1)
        if m.snijdt:
            if _is_een(a.element, doorvoerend) and _is_een(b.element, doorboord):
                rijen.append(_rij("penetrates", a.node_id, b.node_id, "geometry", True, gap, opp, STATUS_DOORSNIJDT))
            elif _is_een(b.element, doorvoerend) and _is_een(a.element, doorboord):
                rijen.append(_rij("penetrates", b.node_id, a.node_id, "geometry", True, gap, opp, STATUS_DOORSNIJDT))
            else:
                s, t = sorted((a.node_id, b.node_id))
                rijen.append(_rij("intersects", s, t, "geometry", True, gap, opp, STATUS_DOORSNIJDT))
            continue
        if m.gap_min <= tol and max(m.a_draagt_b, m.b_draagt_a) >= min_draagvlak:
            if m.a_draagt_b >= m.b_draagt_a:
                rijen.append(_rij("supports", a.node_id, b.node_id, "geometry", True, gap, opp, STATUS_GEEN_REGEL))
            else:
                rijen.append(_rij("supports", b.node_id, a.node_id, "geometry", True, gap, opp, STATUS_GEEN_REGEL))
            continue
        s, t = sorted((a.node_id, b.node_id))
        soort = "touches" if m.gap_min <= tol else "near"
        rijen.append(_rij(soort, s, t, "geometry", True, gap, opp if soort == "touches" else 0.0, STATUS_GEEN_REGEL))
    return rijen


# --------------------------------------------------------------------------
# Alles samen
# --------------------------------------------------------------------------

def relaties_tabel(
    modellen: list[Deelmodel],
    vormen: dict[int, dict[int, Vorm]],
    zoekafstand: float,
    instellingen: dict[str, Any],
) -> pa.Table:
    rijen: list[dict[str, Any]] = []
    for model in modellen:
        rijen.extend(ifc_relaties(model))
    objecten = geo_objecten(modellen, vormen, instellingen["geen_geometrische_relaties"])
    rijen.extend(geometrische_relaties(objecten, zoekafstand, instellingen))

    # Dezelfde relatie kan in een fout model twee keer staan; houd er één.
    gezien: set[str] = set()
    uniek: list[dict[str, Any]] = []
    for r in rijen:
        if r["edge_id"] not in gezien:
            gezien.add(r["edge_id"])
            uniek.append(r)
    return pa.Table.from_pylist(uniek, schema=EDGES)
