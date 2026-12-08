# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (c) 2026 Toon Jonah Ahne
"""Stap 1.2 en 1.3: edges.parquet.

Elke relatiesoort uit de spec wordt getest op de zelfgebouwde testmodellen
(zie conftest.py voor de plattegrond). simple-scene wordt daarnaast gebruikt
voor de relaties die daar echt in zitten.
"""
import zipfile

import pyarrow as pa
import pytest

from tah.container import lees_tabel
from tah.schema import EDGES, RELATIES


def _edges(pad) -> list[dict]:
    with zipfile.ZipFile(pad) as zf:
        return lees_tabel(zf, "edges").to_pylist()


@pytest.fixture(scope="module")
def rel(testmodellen, testmodellen_tah):
    """Relaties, met objectnamen (W, S, K, ...) in plaats van node_id's."""
    naam = {v: k for k, v in testmodellen["ids"].items()}
    uit = {}
    for r in _edges(testmodellen_tah):
        sleutel = (r["relation"], naam.get(r["source"], r["source"]), naam.get(r["target"], r["target"]))
        uit[sleutel] = r
    return uit


def _paren(rel, soort):
    return {(s, t) for (r, s, t) in rel if r == soort}


# --- kolommen --------------------------------------------------------------

def test_kolommen_en_types_exact_volgens_spec(testmodellen_tah):
    with zipfile.ZipFile(testmodellen_tah) as zf:
        edges = lees_tabel(zf, "edges")
    assert edges.schema.names == [
        "edge_id", "source", "target", "relation", "origin",
        "cross_model", "gap_min", "contact_area", "status",
    ]
    assert edges.schema.equals(EDGES)
    assert edges.schema.field("cross_model").type == pa.bool_()
    assert edges.schema.field("gap_min").type == pa.float64()


# --- 1.2 relaties uit IFC --------------------------------------------------

def test_contained_in_onderdeel_naar_bouwlaag(rel):
    assert {("W", "00 begane grond"), ("W2", "00 begane grond"), ("D", "00 begane grond")} <= _paren(rel, "contained_in")
    r = rel[("contained_in", "W", "00 begane grond")]
    assert r["origin"] == "ifc" and r["cross_model"] is False


def test_aggregates_onderdeel_naar_geheel(testmodellen, testmodellen_tah):
    # Bouwlaag is onderdeel van gebouw: source = bouwlaag, target = gebouw.
    with zipfile.ZipFile(testmodellen_tah) as zf:
        nodes = {r["node_id"]: r for r in lees_tabel(zf, "nodes").to_pylist()}
    paren = {
        (nodes[r["source"]]["ifc_class"], nodes[r["target"]]["ifc_class"])
        for r in _edges(testmodellen_tah) if r["relation"] == "aggregates"
    }
    assert paren == {("IfcBuildingStorey", "IfcBuilding"), ("IfcBuilding", "IfcSite")}
    # IfcProject is geen knoop, dus terrein -> project staat er niet in.


def test_voids_en_fills(rel):
    assert ("voids", "W", "O") in rel
    assert ("fills", "D", "O") in rel
    assert rel[("voids", "W", "O")]["origin"] == "ifc"


def test_connects(rel):
    assert ("connects", "W", "W2") in rel


def test_ifc_relaties_hebben_geen_maten_en_geen_status(rel):
    for (soort, _, _), r in rel.items():
        if r["origin"] == "ifc":
            assert r["gap_min"] is None and r["contact_area"] is None and r["status"] is None
            assert r["cross_model"] is False


# --- 1.3 geometrische relaties tussen deelmodellen --------------------------

def test_supports_dragend_object_is_source(rel):
    assert {("S", "W"), ("S", "W2"), ("S", "D")} <= _paren(rel, "supports")
    r = rel[("supports", "S", "W")]
    assert r["gap_min"] == 0
    # Onderkant wand 4000 x 200 min de deuropening 900 x 200.
    assert r["contact_area"] == pytest.approx(4000 * 200 - 900 * 200)
    assert r["status"] == "geen_regel"


def test_touches_met_raakvlak(rel):
    r = rel[("touches", "W", "C")]
    assert r["gap_min"] == 0
    assert r["contact_area"] == pytest.approx(200 * 3000)  # kopse kant van de wand
    assert r["status"] == "geen_regel"


def test_intersects_negatieve_gap_en_doorsnijdt(rel):
    r = rel[("intersects", "W", "C2")]
    assert r["gap_min"] == pytest.approx(-200)  # kolom steekt door de hele wanddikte
    assert r["status"] == "doorsnijdt"


def test_penetrates_kanaal_is_source(rel):
    r = rel[("penetrates", "K", "W")]
    assert r["gap_min"] == pytest.approx(-200)
    assert r["status"] == "doorsnijdt"
    assert ("intersects", "K", "W") not in rel and ("intersects", "W", "K") not in rel


def test_near_binnen_zoekafstand(rel):
    r = rel[("near", "W", "L")]
    assert r["gap_min"] == pytest.approx(30)
    assert r["contact_area"] == 0
    assert r["status"] == "geen_regel"


def test_ver_weg_geen_relatie(rel):
    assert not any("V" in (s, t) for (_, s, t), r in rel.items() if r["origin"] == "geometry")


def test_alleen_tussen_verschillende_deelmodellen(rel):
    for (soort, s, t), r in rel.items():
        if r["origin"] == "geometry":
            assert r["cross_model"] is True
            assert r["source"].split(":")[0] != r["target"].split(":")[0]
    # Deur en wand zitten in hetzelfde deelmodel: geen geometrische relatie.
    assert not any({s, t} == {"D", "W"} for (soort, s, t) in rel if soort in ("intersects", "touches"))


def test_elke_relatiesoort_komt_voor(rel):
    assert {soort for (soort, _, _) in rel} == set(RELATIES)


def test_sleutels_uniek(testmodellen_tah):
    ids = [r["edge_id"] for r in _edges(testmodellen_tah)]
    assert len(ids) == len(set(ids))


# --- instellingen uit TOML ---------------------------------------------------

def test_zoekafstand_uit_config(testmodellen, tmp_path):
    from tah.convert import converteer

    cfg = tmp_path / "eigen.toml"
    cfg.write_text("[manifest]\nsearch_distance = 20.0\n", encoding="utf-8")
    uit = tmp_path / "x.tah"
    manifest = converteer(testmodellen["bestanden"], uit, config_pad=cfg)
    assert manifest["search_distance"] == 20.0
    assert not any(r["relation"] == "near" for r in _edges(uit))  # balk L ligt op 30 mm


def test_raaktolerantie_uit_config(testmodellen, tmp_path):
    from tah.convert import converteer

    cfg = tmp_path / "eigen.toml"
    cfg.write_text("[edges]\nraak_tolerantie = 40.0\n", encoding="utf-8")
    uit = tmp_path / "x.tah"
    converteer(testmodellen["bestanden"], uit, config_pad=cfg)
    L = testmodellen["ids"]["L"]
    soorten = {r["relation"] for r in _edges(uit) if L in (r["source"], r["target"]) and r["origin"] == "geometry"}
    assert soorten == {"touches"}  # 30 mm valt nu binnen de raaktolerantie


# --- simple-scene ------------------------------------------------------------

@pytest.fixture(scope="module")
def ss(simple_scene_tah):
    with zipfile.ZipFile(simple_scene_tah) as zf:
        nodes = {r["node_id"]: r for r in lees_tabel(zf, "nodes").to_pylist()}
        edges = lees_tabel(zf, "edges").to_pylist()
    return nodes, edges


def test_simple_scene_heeft_relaties_uit_ifc_en_geometrie(ss):
    _, edges = ss
    soorten = {(r["relation"], r["origin"]) for r in edges}
    assert {("contained_in", "ifc"), ("aggregates", "ifc")} <= soorten
    assert {("intersects", "geometry"), ("touches", "geometry"), ("supports", "geometry"), ("near", "geometry")} <= soorten


def test_simple_scene_fundering_draagt_wanden(ss):
    nodes, edges = ss
    gedragen = {
        nodes[r["target"]]["ifc_class"]
        for r in edges
        if r["relation"] == "supports" and nodes[r["source"]]["ifc_class"] == "IfcFooting"
    }
    assert {"IfcWall", "IfcSlab"} <= gedragen


def test_simple_scene_wanden_architectuur_en_constructie_raken_elkaar(ss):
    # De wanden in het architectuur- en het constructiemodel zijn verschillende
    # wanden (andere GlobalId's) die elkaar op de hoeken raken; geen dubbelingen.
    nodes, edges = ss
    paren = [
        r for r in edges
        if r["origin"] == "geometry"
        and nodes[r["source"]]["ifc_class"] == "IfcWall" and nodes[r["target"]]["ifc_class"] == "IfcWall"
    ]
    assert paren
    assert {r["relation"] for r in paren} == {"touches"}


def test_simple_scene_zelfde_globalid_is_doorsnijding(ss):
    # Nulpunt- en georeferentie-objecten staan met hetzelfde GlobalId op dezelfde
    # plek in alle vier deelmodellen (SPEC-PUNTEN S-18).
    nodes, edges = ss
    dubbel = [r for r in edges if r["cross_model"]
              and nodes[r["source"]]["global_id"] == nodes[r["target"]]["global_id"]]
    assert len(dubbel) == 12  # 2 objecten x 6 paren van deelmodellen
    assert {r["relation"] for r in dubbel} == {"intersects"}
    assert {r["status"] for r in dubbel} == {"doorsnijdt"}
