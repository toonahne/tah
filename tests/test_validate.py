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
