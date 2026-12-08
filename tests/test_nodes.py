# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (c) 2026 Toon Jonah Ahne
"""Stap 1.1: nodes.parquet op simple-scene."""
import json
import zipfile

import pyarrow as pa
import pytest

from tah.container import lees_tabel
from tah.schema import NODES


@pytest.fixture(scope="module")
def archief(simple_scene_tah):
    with zipfile.ZipFile(simple_scene_tah) as zf:
        yield zf


@pytest.fixture(scope="module")
def nodes(archief):
    return lees_tabel(archief, "nodes")


@pytest.fixture(scope="module")
def rijen(nodes):
    return {r["node_id"]: r for r in nodes.to_pylist()}


def test_archief_bevat_manifest_en_tabellen(archief):
    namen = set(archief.namelist())
    assert {"manifest.json", "nodes.parquet", "edges.parquet"} <= namen


def test_kolommen_en_types_exact_volgens_spec(nodes):
    assert nodes.schema.names == [
        "node_id", "stable_id", "global_id", "model", "discipline", "ifc_class",
        "object_type", "material", "storey", "load_bearing", "is_foundation",
        "grounded", "fire_rating_min", "bbox", "volume", "weight", "unmet_expectations",
    ]
    assert nodes.schema.equals(NODES)
    assert nodes.schema.field("load_bearing").type == pa.bool_()
    assert nodes.schema.field("bbox").type == pa.list_(pa.float64())


def test_alle_deelmodellen_leveren_knopen(nodes, archief):
    manifest = json.loads(archief.read("manifest.json"))
    modellen = {m["file"] for m in manifest["models"]}
    assert len(modellen) == 4
    assert set(nodes.column("model").to_pylist()) == modellen


def test_node_id_uniek_en_gevuld(nodes):
    ids = nodes.column("node_id").to_pylist()
    assert all(ids)
    assert len(ids) == len(set(ids))


def test_zelfde_globalid_in_twee_deelmodellen_geeft_twee_knopen(rijen):
    # Het nulpunt-object staat in elk deelmodel van simple-scene.
    nulpunt = [r for r in rijen.values() if r["global_id"] == "2F44QMqSH3TOkM$SZoqCBe"]
    assert len(nulpunt) == 4
    assert len({r["model"] for r in nulpunt}) == 4


def _zoek(rijen, model_deel, global_id):
    return next(r for r in rijen.values() if model_deel in r["model"] and r["global_id"] == global_id)


def test_fundering(rijen):
    poer = _zoek(rijen, "Structural", "0pFmhV8oD1dB40_b4pscr8")
    assert poer["ifc_class"] == "IfcFooting"
    assert poer["is_foundation"] is True
    assert poer["discipline"] == "constructief"
    assert poer["storey"] == "00 groundfloor"
    assert sum(r["is_foundation"] for r in rijen.values()) == 1


def test_vloer_eigenschappen_uit_pset(rijen):
    vloer = _zoek(rijen, "Architecture", "3zR0BOEcLADRKln4HYporH")
    assert vloer["ifc_class"] == "IfcSlab"
    assert vloer["object_type"] == "house - groundfloor"
    assert vloer["material"] == "concrete_reinforced_in-situ"
    assert vloer["load_bearing"] is False  # Pset_SlabCommon.LoadBearing
    assert vloer["fire_rating_min"] == 30.0  # Pset_SlabCommon.FireRating = REI30


def test_bbox_in_millimeters_en_volume_in_m3(rijen):
    balk = _zoek(rijen, "Structural", "0fqX614OH1YO1Njdxms2$Q")
    x0, y0, z0, x1, y1, z1 = balk["bbox"]
    assert x0 < x1 and y0 < y1 and z0 < z1
    # Balk is 2700 mm lang in y (Qto_BeamBaseQuantities.Length = 2700).
    assert y1 - y0 == pytest.approx(2700.0, abs=1.0)
    # Qto_BeamBaseQuantities.NetVolume = 0.054 m³
    assert balk["volume"] == pytest.approx(0.054, rel=1e-3)


def test_object_zonder_geometrie_heeft_lege_bbox(rijen):
    # De schoorsteen staat in het architectuurmodel zonder eigen geometrie.
    schoorsteen = _zoek(rijen, "Architecture", "3Fbgsvr8nAYfGs9y5keub0")
    assert schoorsteen["bbox"] is None
    assert schoorsteen["volume"] is None


def test_waarden_van_latere_niveaus_zijn_leeg(nodes):
    # grounded (niveau 3) en unmet_expectations (niveau 2) worden op niveau 1 niet bepaald.
    assert nodes.column("grounded").null_count == nodes.num_rows
    assert nodes.column("unmet_expectations").null_count == nodes.num_rows


def test_manifest(archief, simple_scene_bestanden):
    from tah.convert import sha256

    manifest = json.loads(archief.read("manifest.json"))
    assert manifest["tah_version"] == "0.1"
    assert manifest["conformance"] == 1
    assert manifest["units"]["length"] == "mm"
    assert manifest["search_distance"] == 50.0
    hashes = {m["file"]: m["sha256"] for m in manifest["models"]}
    for pad in simple_scene_bestanden:
        assert hashes[pad.name] == sha256(pad)
        assert next(m for m in manifest["models"] if m["file"] == pad.name)["ifc_schema"] == "IFC4"
