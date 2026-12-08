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
