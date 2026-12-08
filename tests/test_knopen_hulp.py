# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (c) 2026 Toon Jonah Ahne
"""Tests zonder IFC-bestand: losse rekenregels en instellingen."""
import pytest

from tah.config import laad_config
from tah.convert import herken_discipline
from tah.knopen import brandwerendheid_minuten, maak_node_id


@pytest.mark.parametrize(
    "invoer, minuten",
    [
        ("REI30", 30.0),
        ("REI 60", 60.0),
        ("EI 90", 90.0),
        ("60 min", 60.0),
        ("F90", 90.0),
        ("WBDBO 60", 60.0),
        ("1h", 60.0),
        ("2 HR", 120.0),
        ("REI 60/30", 60.0),
        (30, 30.0),
        ("", None),
        ("onbekend", None),
        (None, None),
    ],
)
def test_brandwerendheid_minuten(invoer, minuten):
    assert brandwerendheid_minuten(invoer) == minuten


def test_node_id_is_modelnummer_plus_globalid():
    assert maak_node_id(2, "0pFmhV8oD1dB40_b4pscr8") == "2:0pFmhV8oD1dB40_b4pscr8"


def test_discipline_herkenning():
    regels = laad_config()["discipline"]["herkenning"]
    assert herken_discipline("Building-Architecture.ifc", regels) == "bouwkundig"
    assert herken_discipline("Building-Structural.ifc", regels) == "constructief"
    assert herken_discipline("Building-Hvac.ifc", regels) == "installaties"
    assert herken_discipline("Building-Landscaping.ifc", regels) is None


def test_standaardwaarden_uit_toml():
    m = laad_config()["manifest"]
    assert m["search_distance"] == 50.0
    assert m["work_clearance"] == 300.0
    assert m["detail_radius"] == 500.0
    assert m["detail_min_members"] == 3


def test_eigen_toml_vult_aan(tmp_path):
    eigen = tmp_path / "project.toml"
    eigen.write_text("[manifest]\nsearch_distance = 25.0\n", encoding="utf-8")
    m = laad_config(eigen)["manifest"]
    assert m["search_distance"] == 25.0
    assert m["work_clearance"] == 300.0  # niet overschreven
