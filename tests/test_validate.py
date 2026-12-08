# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (c) 2026 Toon Jonah Ahne
import json
import zipfile

import pyarrow as pa

from tah.container import schrijf_tah
from tah.schema import EDGES, NODES
from tah.validate import valideer


def _leeg_manifest():
    return {"tah_version": "0.1", "conformance": 1}


def _node(node_id, **extra):
    rij = {veld.name: None for veld in NODES}
    rij.update(node_id=node_id, stable_id=node_id, global_id=node_id.split(":")[-1])
    rij.update(extra)
    return rij


def test_simple_scene_is_geldig(simple_scene_tah):
    uitkomst = valideer(simple_scene_tah)
    assert uitkomst.geldig, [str(f) for f in uitkomst.fouten]


def test_ontbrekend_bestand(tmp_path):
    pad = tmp_path / "x.tah"
    with zipfile.ZipFile(pad, "w") as zf:
        zf.writestr("manifest.json", json.dumps(_leeg_manifest()))
    uitkomst = valideer(pad)
    assert not uitkomst.geldig
    assert {f.tabel for f in uitkomst.fouten} == {"nodes.parquet", "edges.parquet"}


def test_dubbele_sleutel_en_foute_bbox(tmp_path):
    pad = tmp_path / "x.tah"
    nodes = pa.Table.from_pylist(
        [_node("1:A", bbox=[0, 0, 0, 1, 1, 1]), _node("1:A"), _node("1:B", bbox=[0, 0, 0])],
        schema=NODES,
    )
    schrijf_tah(pad, _leeg_manifest(), {"nodes": nodes, "edges": pa.Table.from_pylist([], schema=EDGES)})
    controles = [f.controle for f in valideer(pad).fouten]
    assert controles.count("sleutels") == 1
    assert controles.count("kolommen") == 1


def test_fout_type(tmp_path):
    pad = tmp_path / "x.tah"
    schema = NODES.set(NODES.get_field_index("volume"), pa.field("volume", pa.string()))
    nodes = pa.Table.from_pylist([_node("1:A")], schema=schema)
    schrijf_tah(pad, _leeg_manifest(), {"nodes": nodes, "edges": pa.Table.from_pylist([], schema=EDGES)})
    fouten = valideer(pad).fouten
    assert len(fouten) == 1 and "volume" in fouten[0].melding


def test_onbekende_discipline(tmp_path):
    pad = tmp_path / "x.tah"
    nodes = pa.Table.from_pylist([_node("1:A", discipline="terrein")], schema=NODES)
    schrijf_tah(pad, _leeg_manifest(), {"nodes": nodes, "edges": pa.Table.from_pylist([], schema=EDGES)})
    fouten = valideer(pad).fouten
    assert [f.controle for f in fouten] == ["toegestane waarden"]


def test_geen_zip(tmp_path):
    pad = tmp_path / "x.tah"
    pad.write_text("geen zip")
    assert not valideer(pad).geldig


# --- controles op edges (stap 1.2/1.3) ---------------------------------------

def _edge(source, target, relation, origin="geometry", cross_model=True, gap_min=0.0,
          contact_area=0.0, status="geen_regel", edge_id=None):
    return {
        "edge_id": edge_id or f"{relation}|{source}|{target}",
        "source": source, "target": target, "relation": relation, "origin": origin,
        "cross_model": cross_model, "gap_min": gap_min, "contact_area": contact_area, "status": status,
    }


def _met_edges(tmp_path, edges):
    pad = tmp_path / "x.tah"
    nodes = pa.Table.from_pylist(
        [_node("1:A", model="a.ifc"), _node("1:B", model="a.ifc"), _node("2:C", model="b.ifc")], schema=NODES
    )
    manifest = dict(_leeg_manifest(), search_distance=50.0)
    schrijf_tah(pad, manifest, {"nodes": nodes, "edges": pa.Table.from_pylist(edges, schema=EDGES)})
    return valideer(pad).fouten


def test_goede_edges(tmp_path):
    fouten = _met_edges(tmp_path, [
        _edge("1:A", "2:C", "touches", contact_area=10.0),
        _edge("1:A", "2:C", "intersects", gap_min=-5.0, status="doorsnijdt"),
        _edge("2:C", "1:B", "near", gap_min=12.0),
        _edge("1:A", "1:B", "connects", origin="ifc", cross_model=False, gap_min=None, contact_area=None, status=None),
    ])
    assert fouten == []


def test_verwijzing_naar_onbekende_knoop(tmp_path):
    fouten = _met_edges(tmp_path, [_edge("1:A", "9:X", "touches")])
    assert [f.controle for f in fouten] == ["verwijzingen"]


def test_onbekende_relatie_herkomst_en_status(tmp_path):
    fouten = _met_edges(tmp_path, [_edge("1:A", "2:C", "rust_op", origin="schatting", status="prima")])
    assert [f.controle for f in fouten] == ["toegestane waarden"] * 3


def test_doorsnijdt_hoort_bij_negatieve_gap(tmp_path):
    fouten = _met_edges(tmp_path, [
        _edge("1:A", "2:C", "touches", gap_min=0.0, status="doorsnijdt"),
        _edge("1:B", "2:C", "intersects", gap_min=-3.0, status="geen_regel"),
    ])
    assert {f.controle for f in fouten} == {"samenhang van maten"}
    assert {f.rij for f in fouten} == {"touches|1:A|2:C", "intersects|1:B|2:C"}


def test_near_met_raakvlak_of_buiten_zoekafstand(tmp_path):
    fouten = _met_edges(tmp_path, [
        _edge("1:A", "2:C", "near", gap_min=10.0, contact_area=5.0),
        _edge("1:B", "2:C", "near", gap_min=80.0),
    ])
    assert len(fouten) == 2 and {f.controle for f in fouten} == {"samenhang van maten"}


def test_cross_model_moet_kloppen(tmp_path):
    fouten = _met_edges(tmp_path, [_edge("1:A", "1:B", "connects", origin="ifc", cross_model=True,
                                         gap_min=None, contact_area=None, status=None)])
    assert [f.controle for f in fouten] == ["samenhang van maten"]


def test_relatie_met_zichzelf_en_dubbel(tmp_path):
    fouten = _met_edges(tmp_path, [
        _edge("1:A", "1:A", "touches", cross_model=False),
        _edge("1:B", "2:C", "touches", edge_id="e1"),
        _edge("1:B", "2:C", "touches", edge_id="e2"),
    ])
    assert sorted(f.controle for f in fouten) == ["sleutels", "verwijzingen"]


def test_geometrische_relatie_zonder_maten(tmp_path):
    fouten = _met_edges(tmp_path, [_edge("1:A", "2:C", "touches", gap_min=None, contact_area=None)])
    assert len(fouten) == 2
