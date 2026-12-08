# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (c) 2026 Toon Jonah Ahne
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SIMPLE_SCENE = ROOT / "samples" / "simple-scene"


@pytest.fixture(scope="session")
def simple_scene_bestanden() -> list[Path]:
    bestanden = sorted(SIMPLE_SCENE.glob("*.ifc"))
    if len(bestanden) < 4:
        pytest.skip("simple-scene ontbreekt; draai eerst: python scripts/fetch_samples.py simple-scene")
    return bestanden


@pytest.fixture(scope="session")
def simple_scene_tah(simple_scene_bestanden, tmp_path_factory) -> Path:
    from tah.convert import converteer

    uit = tmp_path_factory.mktemp("tah") / "simple-scene.tah"
    converteer(simple_scene_bestanden, uit)
    return uit


# ---------------------------------------------------------------------------
# Kleine zelfgebouwde testmodellen (stap 1.2 en 1.3)
#
# simple-scene bevat geen sparingen, vullingen, verbindingen of doorvoeringen.
# Daarom bouwen de tests hier twee mini-deelmodellen met rechthoekige blokken
# op bekende plekken (maten in mm):
#
#   A-Architectuur.ifc (bouwkundig)
#     wand W   x 0..4000,     y 0..200,    z 0..3000   met sparing O en deur D
#     wand W2  x -200..0,     y 0..4000,   z 0..3000   verbonden met W
#   B-Constructie.ifc (constructief)
#     vloer S  x -500..5000,  y -500..5000, z -300..0  -> draagt W, W2 en D
#     kanaal K x 1000..1400,  y -300..500, z 1000..1400 -> gaat door W
#     kolom C  x 4000..4300,  y 0..200,    z 0..3000   -> raakt de kopse kant van W
#     kolom C2 x 3000..3300,  y -100..300, z 0..3000   -> doorsnijdt W
#     balk L   x 500..1500,   y 230..430,  z 1000..1200 -> 30 mm naast W
#     balk V   x 10000..11000 (ver weg)                 -> geen relatie
# ---------------------------------------------------------------------------

def _maak_ifc():
    import ifcopenshell.api.aggregate
    import ifcopenshell.api.context
    import ifcopenshell.api.geometry
    import ifcopenshell.api.project
    import ifcopenshell.api.root
    import ifcopenshell.api.spatial
    import ifcopenshell.api.unit
    import ifcopenshell.api as api

    f = api.project.create_file(version="IFC4")
    proj = api.root.create_entity(f, ifc_class="IfcProject", name="test")
    api.unit.assign_unit(f, length={"is_metric": True, "raw": "MILLIMETERS"})
    model = api.context.add_context(f, context_type="Model")
    body = api.context.add_context(
        f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
    )
    site = api.root.create_entity(f, ifc_class="IfcSite", name="terrein")
    api.aggregate.assign_object(f, products=[site], relating_object=proj)
    gebouw = api.root.create_entity(f, ifc_class="IfcBuilding", name="gebouw")
    api.aggregate.assign_object(f, products=[gebouw], relating_object=site)
    laag = api.root.create_entity(f, ifc_class="IfcBuildingStorey", name="00 begane grond")
    api.aggregate.assign_object(f, products=[laag], relating_object=gebouw)
    return f, body, laag


def _blok(f, body, laag, klasse, naam, mn, mx, bevat=True):
    import numpy as np
    import ifcopenshell.api as api

    el = api.root.create_entity(f, ifc_class=klasse, name=naam)
    m = np.eye(4)
    m[:3, 3] = mn
    api.geometry.edit_object_placement(f, product=el, matrix=m, is_si=False)
    rep = api.geometry.add_wall_representation(
        f, context=body,
        length=(mx[0] - mn[0]) / 1000, height=(mx[2] - mn[2]) / 1000, thickness=(mx[1] - mn[1]) / 1000,
    )
    api.geometry.assign_representation(f, product=el, representation=rep)
    if bevat:
        api.spatial.assign_container(f, products=[el], relating_structure=laag)
    return el


@pytest.fixture(scope="session")
def testmodellen(tmp_path_factory) -> dict:
    import ifcopenshell.api.feature
    import ifcopenshell.api as api

    map_ = tmp_path_factory.mktemp("ifc")
    ids: dict[str, str] = {}

    f, body, laag = _maak_ifc()
    w = _blok(f, body, laag, "IfcWall", "W", (0, 0, 0), (4000, 200, 3000))
    w2 = _blok(f, body, laag, "IfcWall", "W2", (-200, 0, 0), (0, 4000, 3000))
    o = _blok(f, body, laag, "IfcOpeningElement", "O", (2000, -10, 0), (2900, 210, 2100), bevat=False)
    d = _blok(f, body, laag, "IfcDoor", "D", (2000, 50, 0), (2900, 150, 2100))
    api.feature.add_feature(f, feature=o, element=w)
    api.feature.add_filling(f, opening=o, element=d)
    f.createIfcRelConnectsPathElements(
        ifcopenshell_guid(), None, "W-W2", None, None, w, w2, [], [], "ATEND", "ATSTART"
    )
    for el in (w, w2, o, d, laag):
        ids[el.Name] = "1:" + el.GlobalId
    a = map_ / "A-Architectuur.ifc"
    f.write(str(a))

    f, body, laag = _maak_ifc()
    for klasse, naam, mn, mx in [
        ("IfcSlab", "S", (-500, -500, -300), (5000, 5000, 0)),
        ("IfcDuctSegment", "K", (1000, -300, 1000), (1400, 500, 1400)),
        ("IfcColumn", "C", (4000, 0, 0), (4300, 200, 3000)),
        ("IfcColumn", "C2", (3000, -100, 0), (3300, 300, 3000)),
        ("IfcBeam", "L", (500, 230, 1000), (1500, 430, 1200)),
        ("IfcBeam", "V", (10000, 0, 0), (11000, 200, 300)),
    ]:
        el = _blok(f, body, laag, klasse, naam, mn, mx)
        ids[naam] = "2:" + el.GlobalId
    b = map_ / "B-Constructie.ifc"
    f.write(str(b))
    return {"bestanden": [a, b], "ids": ids, "map": map_}


def ifcopenshell_guid() -> str:
    import ifcopenshell.guid

    return ifcopenshell.guid.new()


@pytest.fixture(scope="session")
def testmodellen_tah(testmodellen) -> Path:
    from tah.convert import converteer

    uit = testmodellen["map"] / "test.tah"
    converteer(testmodellen["bestanden"], uit)
    return uit
