# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (c) 2026 Toon Jonah Ahne
import subprocess
import sys

import pytest

from tah.cli import main, maak_parser


def test_opdrachten_bestaan():
    parser = maak_parser()
    for opdracht in ("convert", "validate", "info"):
        with pytest.raises(SystemExit) as e:
            parser.parse_args([opdracht, "--help"])
        assert e.value.code == 0


def test_tah_staat_op_de_opdrachtregel():
    uit = subprocess.run([sys.executable, "-m", "tah.cli", "--help"], capture_output=True, text=True)
    assert uit.returncode == 0
    assert "convert" in uit.stdout


def test_cli_end_to_end(simple_scene_bestanden, tmp_path, capsys):
    doel = tmp_path / "ss.tah"
    assert main(["convert", *map(str, simple_scene_bestanden), "-o", str(doel)]) == 0
    assert main(["validate", str(doel)]) == 0
    assert main(["info", str(doel)]) == 0
    assert "Knopen:" in capsys.readouterr().out


def test_discipline_via_opdrachtregel(simple_scene_bestanden, tmp_path):
    import zipfile, json

    doel = tmp_path / "ss.tah"
    landschap = next(b for b in simple_scene_bestanden if "Landscaping" in b.name)
    main(["convert", str(landschap), "-o", str(doel), "--discipline", f"{landschap.name}=bouwkundig"])
    with zipfile.ZipFile(doel) as zf:
        manifest = json.loads(zf.read("manifest.json"))
    assert manifest["models"][0]["discipline"] == "bouwkundig"


def test_info_toont_relaties_per_soort_en_tien_voorbeelden(simple_scene_tah):
    from tah.info import samenvatting

    tekst = samenvatting(simple_scene_tah)
    assert "Relaties per soort:" in tekst
    for soort in ("contained_in", "aggregates", "intersects", "touches", "supports", "near"):
        assert soort in tekst
    assert "10 voorbeelden van relaties tussen deelmodellen" in tekst
    regels = tekst.splitlines()
    begin = next(i for i, r in enumerate(regels) if "voorbeelden van relaties" in r)
    voorbeelden = regels[begin + 1:]
    assert sum(1 for r in voorbeelden if r.strip().startswith("source:")) == 10
    # Elk voorbeeld heeft GlobalId's van beide objecten, uit verschillende deelmodellen.
    assert "0pFmhV8oD1dB40_b4pscr8" in tekst  # de fundering uit het constructiemodel
