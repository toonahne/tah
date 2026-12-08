# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (c) 2026 Toon Jonah Ahne
"""Meetkunde tussen twee blokken, zonder IFC."""
import numpy as np
import pytest

from tah.geometrie import driehoeken, kleinste_afstand, meet_paar, punt_in_vorm


def blok(mn, mx):
    x0, y0, z0 = mn
    x1, y1, z1 = mx
    v = [[x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0],
         [x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]]
    f = [[0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7], [0, 1, 5], [0, 5, 4],
         [1, 2, 6], [1, 6, 5], [2, 3, 7], [2, 7, 6], [3, 0, 4], [3, 4, 7]]
    return driehoeken(np.array(v, float), np.array(f))


VLOER = blok((0, 0, 0), (1000, 1000, 200))


def meet(b, zoek=50.0, tol=1.0):
    return meet_paar(VLOER, b, zoek, tol, 5.0)


def test_kolom_op_vloer_draagt():
    m = meet(blok((100, 100, 200), (300, 300, 3000)))
    assert m.gap_min == 0 and not m.snijdt
    assert m.contact_area == pytest.approx(200 * 200)
    assert m.a_draagt_b == pytest.approx(200 * 200) and m.b_draagt_a == 0


def test_vloer_op_kolom_omgekeerd():
    m = meet(blok((100, 100, -500), (300, 300, 0)))
    assert m.b_draagt_a == pytest.approx(200 * 200) and m.a_draagt_b == 0


def test_tussenruimte_recht():
    m = meet(blok((1020, 0, 0), (2000, 1000, 200)))
    assert m.gap_min == pytest.approx(20) and m.contact_area == 0


def test_tussenruimte_schuin_rib_tegen_rib():
    # Hoek tegen hoek: afstand = wortel(20² + 20² + 10²) = 30.
    m = meet(blok((1020, 1020, 210), (1500, 1500, 400)))
    assert m.gap_min == pytest.approx(30)


def test_buiten_zoekafstand():
    assert meet(blok((1100, 0, 0), (2000, 1000, 200))) is None
    assert meet(blok((1030, 1030, 250), (1500, 1500, 400))) is None  # 65,6 mm schuin


def test_doorsnijding_diepte():
    m = meet(blok((100, 100, 100), (300, 300, 3000)))
    assert m.snijdt and m.gap_min == pytest.approx(-100)


def test_dubbel_object():
    m = meet(VLOER.copy())
    assert m.snijdt and m.gap_min == pytest.approx(-200)


def test_helemaal_binnen():
    m = meet(blok((100, 100, 50), (200, 200, 150)))
    assert m.snijdt and m.gap_min < 0


def test_kruisend_zonder_hoekpunt_binnen():
    # Balk steekt aan twee kanten door de vloer; geen hoekpunt ligt in de ander.
    m = meet(blok((-100, 400, 50), (1100, 600, 150)))
    assert m.snijdt and m.gap_min == pytest.approx(-100)


def test_overlap_binnen_raaktolerantie_is_raken():
    m = meet(blok((100, 100, 199.5), (300, 300, 3000)), tol=1.0)
    assert not m.snijdt and m.gap_min == 0


def test_punt_in_vorm():
    assert punt_in_vorm(np.array([500.0, 500.0, 100.0]), VLOER)
    assert not punt_in_vorm(np.array([1500.0, 500.0, 100.0]), VLOER)


def test_kleinste_afstand_symmetrisch():
    b = blok((1020, 1020, 210), (1500, 1500, 400))
    assert kleinste_afstand(VLOER, b) == pytest.approx(kleinste_afstand(b, VLOER))
