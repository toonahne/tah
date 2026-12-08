# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (c) 2026 Toon Jonah Ahne
"""Meetkunde tussen twee objecten: kleinste tussenruimte, doorsnijding en raakvlak.

Alle maten in millimeter. Een object is een verzameling driehoeken (de
buitenkant zoals IfcOpenShell die levert), als numpy-array met vorm (n, 3, 3).

Wat hier gemeten wordt (stap 1.3):

* **Kleinste tussenruimte** (`gap_min`): de kortste afstand tussen de
  buitenkanten. Exact: het minimum over hoekpunt-tegen-vlak en
  rib-tegen-rib.
* **Doorsnijding**: de buitenkanten snijden elkaar, of het ene object ligt
  helemaal in het andere. De diepte is de kleinste verschuiving langs een
  van de vlaknormalen waarmee de twee omhullende vormen loskomen. Voor
  rechthoekige bouwdelen (wanden, vloeren, balken) is dat precies de
  overlap; bij grillige vormen is het een benadering.
* **Raakvlak** (`contact_area`): de oppervlakte waar een zijvlak van het ene
  object tegen een zijvlak van het andere ligt (vlakken in hetzelfde vlak,
  tegengesteld gericht, binnen de raaktolerantie).
* **Draagvlak**: het deel van het raakvlak dat horizontaal ligt, met het
  onderste object als drager.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from shapely.geometry import Polygon

# Hoeveel paren (punt x driehoek, rib x rib) per keer in het geheugen.
_BLOK = 400_000
_EPS = 1e-9
# Hoogstens zoveel richtingen bij het bepalen van de indringdiepte.
_MAX_ASSEN = 64


# --------------------------------------------------------------------------
# Hulpfuncties op arrays
# --------------------------------------------------------------------------

def driehoeken(verts: np.ndarray, faces: np.ndarray) -> np.ndarray:
    """(n, 3, 3)-array met driehoeken uit losse hoekpunten en vlakindexen."""
    verts = np.asarray(verts, dtype=float).reshape(-1, 3)
    faces = np.asarray(faces, dtype=np.int64).reshape(-1, 3)
    return verts[faces]


def omhullende(tris: np.ndarray) -> np.ndarray:
    """[xmin, ymin, zmin, xmax, ymax, zmax] van een set driehoeken."""
    p = tris.reshape(-1, 3)
    return np.concatenate([p.min(axis=0), p.max(axis=0)])


def _normalen(tris: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Eenheidsnormalen en oppervlaktes van driehoeken."""
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    lengte = np.linalg.norm(n, axis=1)
    veilig = np.where(lengte > _EPS, lengte, 1.0)
    return n / veilig[:, None], lengte / 2.0


def _in_doos(tris: np.ndarray, doos: np.ndarray) -> np.ndarray:
    """Masker: welke driehoeken overlappen de doos."""
    mn = tris.min(axis=1)
    mx = tris.max(axis=1)
    return np.all(mx >= doos[:3], axis=1) & np.all(mn <= doos[3:], axis=1)


def _ribben(tris: np.ndarray) -> np.ndarray:
    """Unieke ribben (m, 2, 3) van een set driehoeken."""
    r = np.concatenate([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]])
    # Elke rib komt meestal twee keer voor (in beide buurdriehoeken); sorteer de
    # eindpunten zodat de dubbelen gelijk worden en haal ze weg.
    sleutel = np.round(r, 6)
    a, b = sleutel[:, 0], sleutel[:, 1]
    wissel = (a[:, 0] > b[:, 0]) | ((a[:, 0] == b[:, 0]) & ((a[:, 1] > b[:, 1]) | ((a[:, 1] == b[:, 1]) & (a[:, 2] > b[:, 2]))))
    r = np.where(wissel[:, None, None], r[:, ::-1], r)
    _, idx = np.unique(np.round(r, 6).reshape(len(r), 6), axis=0, return_index=True)
    return r[np.sort(idx)]


def _blokken(n: int, m: int):
    """Verdeel n rijen in blokken zodat blok x m binnen _BLOK blijft."""
    stap = max(1, _BLOK // max(m, 1))
    for i in range(0, n, stap):
        yield slice(i, min(n, i + stap))


# --------------------------------------------------------------------------
# Afstanden
# --------------------------------------------------------------------------

def _punt_segment(p: np.ndarray, a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Afstand van punten p tot segmenten a-b (alles met gelijke vorm (..., 3))."""
    ab = b - a
    t = np.einsum("...k,...k->...", p - a, ab) / np.maximum(np.einsum("...k,...k->...", ab, ab), _EPS)
    t = np.clip(t, 0.0, 1.0)
    return np.linalg.norm(p - (a + t[..., None] * ab), axis=-1)


def punt_driehoek_afstand(punten: np.ndarray, tris: np.ndarray) -> np.ndarray:
    """Matrix (n, m) met de afstand van elk punt tot elke driehoek."""
    p = punten[:, None, :]
    a, b, c = tris[None, :, 0], tris[None, :, 1], tris[None, :, 2]
    n = np.cross(b - a, c - a)
    nn = np.einsum("...k,...k->...", n, n)
    geldig = nn > _EPS
    nn = np.where(geldig, nn, 1.0)
    # Projectie op het vlak, en barycentrische coördinaten van die projectie.
    afst_vlak = np.einsum("...k,...k->...", p - a, n) / np.sqrt(nn)
    q = p - (np.einsum("...k,...k->...", p - a, n) / nn)[..., None] * n
    v0, v1, v2 = b - a, c - a, q - a
    d00 = np.einsum("...k,...k->...", v0, v0)
    d01 = np.einsum("...k,...k->...", v0, v1)
    d11 = np.einsum("...k,...k->...", v1, v1)
    d20 = np.einsum("...k,...k->...", v2, v0)
    d21 = np.einsum("...k,...k->...", v2, v1)
    noemer = np.where(np.abs(d00 * d11 - d01 * d01) > _EPS, d00 * d11 - d01 * d01, 1.0)
    v = (d11 * d20 - d01 * d21) / noemer
    w = (d00 * d21 - d01 * d20) / noemer
    binnen = geldig & (v >= 0) & (w >= 0) & (v + w <= 1)
    rand = np.minimum(
        np.minimum(_punt_segment(p, a, b), _punt_segment(p, b, c)), _punt_segment(p, c, a)
    )
    return np.where(binnen, np.abs(afst_vlak), rand)


def segment_segment_afstand(s1: np.ndarray, s2: np.ndarray) -> np.ndarray:
    """Matrix (n, m) met de kortste afstand tussen segmenten s1 (n,2,3) en s2 (m,2,3).

    Volgens Ericson, Real-Time Collision Detection, 5.1.9.
    """
    p1, q1 = s1[:, None, 0], s1[:, None, 1]
    p2, q2 = s2[None, :, 0], s2[None, :, 1]
    d1, d2 = q1 - p1, q2 - p2
    r = p1 - p2
    a = np.einsum("...k,...k->...", d1, d1)
    e = np.einsum("...k,...k->...", d2, d2)
    f = np.einsum("...k,...k->...", d2, r)
    c = np.einsum("...k,...k->...", d1, r)
    b = np.einsum("...k,...k->...", d1, d2)
    a, e, f, c, b = np.broadcast_arrays(a, e, f, c, b)
    noemer = a * e - b * b
    s = np.where(noemer > _EPS, np.clip((b * f - c * e) / np.where(noemer > _EPS, noemer, 1.0), 0, 1), 0.0)
    t = (b * s + f) / np.where(e > _EPS, e, 1.0)
    # t buiten [0, 1]: klem t en bereken s opnieuw.
    s = np.where(t < 0, np.clip(-c / np.where(a > _EPS, a, 1.0), 0, 1), s)
    s = np.where(t > 1, np.clip((b - c) / np.where(a > _EPS, a, 1.0), 0, 1), s)
    t = np.clip(t, 0, 1)
    c1 = p1 + s[..., None] * d1
    c2 = p2 + t[..., None] * d2
    return np.linalg.norm(c1 - c2, axis=-1)


def segment_snijdt_driehoek(seg: np.ndarray, tris: np.ndarray, eps: float = 1e-6) -> bool:
    """Of een van de segmenten (n,2,3) door een van de driehoeken (m,3,3) gaat (Möller–Trumbore)."""
    for blok in _blokken(len(seg), len(tris)):
        o = seg[blok, None, 0]
        d = seg[blok, None, 1] - o
        v0, v1, v2 = tris[None, :, 0], tris[None, :, 1], tris[None, :, 2]
        e1, e2 = v1 - v0, v2 - v0
        h = np.cross(d, e2)
        a = np.einsum("...k,...k->...", e1, h)
        niet_evenwijdig = np.abs(a) > _EPS
        f = 1.0 / np.where(niet_evenwijdig, a, 1.0)
        s = o - v0
        u = f * np.einsum("...k,...k->...", s, h)
        q = np.cross(s, e1)
        v = f * np.einsum("...k,...k->...", d, q)
        t = f * np.einsum("...k,...k->...", e2, q)
        raak = niet_evenwijdig & (u >= -eps) & (v >= -eps) & (u + v <= 1 + eps) & (t >= -eps) & (t <= 1 + eps)
        if raak.any():
            return True
    return False


def punt_in_vorm(punt: np.ndarray, tris: np.ndarray) -> bool:
    """Of een punt binnen een gesloten vorm ligt (straal tellen: oneven = binnen)."""
    richting = np.array([0.5773502, 0.5773503, 0.5773504])  # schuin, om ribben te ontwijken
    v0, v1, v2 = tris[:, 0], tris[:, 1], tris[:, 2]
    e1, e2 = v1 - v0, v2 - v0
    h = np.cross(richting, e2)
    a = np.einsum("ij,ij->i", e1, h)
    ok = np.abs(a) > _EPS
    f = 1.0 / np.where(ok, a, 1.0)
    s = punt - v0
    u = f * np.einsum("ij,ij->i", s, h)
    q = np.cross(s, e1)
    v = f * (q @ richting)
    t = f * np.einsum("ij,ij->i", e2, q)
    raak = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > _EPS)
    return bool(raak.sum() % 2 == 1)


def _min_punt_driehoek(punten: np.ndarray, tris: np.ndarray) -> float:
    if len(punten) == 0 or len(tris) == 0:
        return np.inf
    return min(float(punt_driehoek_afstand(punten[b], tris).min()) for b in _blokken(len(punten), len(tris)))


def _min_segment_segment(s1: np.ndarray, s2: np.ndarray) -> float:
    if len(s1) == 0 or len(s2) == 0:
        return np.inf
    return min(float(segment_segment_afstand(s1[b], s2).min()) for b in _blokken(len(s1), len(s2)))


def _unieke_punten(tris: np.ndarray) -> np.ndarray:
    p = tris.reshape(-1, 3)
    _, idx = np.unique(np.round(p, 6), axis=0, return_index=True)
    return p[np.sort(idx)]


def kleinste_afstand(ta: np.ndarray, tb: np.ndarray) -> float:
    """Kortste afstand tussen twee driehoeksnetten die elkaar niet snijden."""
    pa_, pb_ = _unieke_punten(ta), _unieke_punten(tb)
    return min(
        _min_punt_driehoek(pa_, tb),
        _min_punt_driehoek(pb_, ta),
        _min_segment_segment(_ribben(ta), _ribben(tb)),
    )


def indringdiepte(ta: np.ndarray, tb: np.ndarray) -> float:
    """Kleinste verschuiving langs een vlaknormaal waarmee de twee vormen loskomen.

    Voor bolle (convexe) vormen zoals wanden, vloeren en balken is dit de
    werkelijke overlap; voor grillige vormen een benadering via de omhullende.
    """
    na, aa = _normalen(ta)
    nb, ab = _normalen(tb)
    n = np.concatenate([na[aa > _EPS], nb[ab > _EPS]])
    opp = np.concatenate([aa[aa > _EPS], ab[ab > _EPS]])
    if len(n) == 0:
        return 0.0
    # Richting en tegengestelde richting zijn dezelfde as.
    teken = np.where(
        (np.abs(n[:, 0]) > 1e-9), np.sign(n[:, 0]),
        np.where(np.abs(n[:, 1]) > 1e-9, np.sign(n[:, 1]), np.sign(n[:, 2])),
    )
    n = n * teken[:, None]
    assen, terug = np.unique(np.round(n, 4), axis=0, return_inverse=True)
    if len(assen) > _MAX_ASSEN:
        # Grillige vorm (bijv. terrein): alleen de richtingen met de grootste
        # oppervlakte, zodat het geheugengebruik begrensd blijft.
        gewicht = np.bincount(terug.ravel(), weights=opp, minlength=len(assen))
        assen = assen[np.argsort(gewicht)[::-1][:_MAX_ASSEN]]
    assen = assen / np.linalg.norm(assen, axis=1)[:, None]
    pa_ = ta.reshape(-1, 3) @ assen.T
    pb_ = tb.reshape(-1, 3) @ assen.T
    overlap = np.minimum(pa_.max(axis=0), pb_.max(axis=0)) - np.maximum(pa_.min(axis=0), pb_.min(axis=0))
    return float(max(0.0, overlap.min()))


# --------------------------------------------------------------------------
# Raakvlak
# --------------------------------------------------------------------------

def _vlakbasis(n: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    hulp = np.array([1.0, 0.0, 0.0]) if abs(n[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
    u = np.cross(n, hulp)
    u /= np.linalg.norm(u)
    return u, np.cross(n, u)


def raakvlakken(ta: np.ndarray, tb: np.ndarray, tol: float, hoek_graden: float) -> tuple[float, float, float]:
    """Raakvlak tussen twee objecten, in mm².

    Geeft (totaal, a_draagt_b, b_draagt_a): het hele raakvlak en de delen die
    horizontaal liggen met A onder B, of B onder A.
    """
    if len(ta) == 0 or len(tb) == 0:
        return 0.0, 0.0, 0.0
    na, aa = _normalen(ta)
    nb, ab = _normalen(tb)
    cos_tol = np.cos(np.radians(hoek_graden))
    tegengesteld = (na @ nb.T) < -cos_tol
    # Afstand van het zwaartepunt van elke B-driehoek tot het vlak van elke A-driehoek.
    zb = tb.mean(axis=1)
    vlakafstand = np.abs(np.einsum("ik,jk->ij", na, zb) - np.einsum("ik,ik->i", na, ta[:, 0])[:, None])
    # Grove doos-test zodat alleen overlappende driehoeken naar shapely gaan.
    mna, mxa = ta.min(axis=1), ta.max(axis=1)
    mnb, mxb = tb.min(axis=1), tb.max(axis=1)
    doos = np.all(mxa[:, None] + tol >= mnb[None], axis=2) & np.all(mxb[None] + tol >= mna[:, None], axis=2)
    kandidaten = np.argwhere(tegengesteld & (vlakafstand <= tol) & doos & (aa[:, None] > _EPS) & (ab[None] > _EPS))
    totaal = a_onder = b_onder = 0.0
    for i, j in kandidaten:
        u, v = _vlakbasis(na[i])
        pa2 = Polygon(np.stack([ta[i] @ u, ta[i] @ v], axis=1))
        pb2 = Polygon(np.stack([tb[j] @ u, tb[j] @ v], axis=1))
        if not (pa2.is_valid and pb2.is_valid):
            continue
        opp = pa2.intersection(pb2).area
        if opp <= 0:
            continue
        totaal += opp
        if na[i][2] >= cos_tol:  # bovenkant van A tegen onderkant van B
            a_onder += opp
        elif nb[j][2] >= cos_tol:
            b_onder += opp
    return float(totaal), float(a_onder), float(b_onder)


# --------------------------------------------------------------------------
# Alles samen voor één paar
# --------------------------------------------------------------------------

@dataclass
class Meting:
    gap_min: float  # mm; negatief bij doorsnijding
    snijdt: bool  # True als de vormen elkaar echt doorsnijden (dieper dan de raaktolerantie)
    contact_area: float  # mm²
    a_draagt_b: float  # mm² horizontaal raakvlak met A onder B
    b_draagt_a: float  # mm² horizontaal raakvlak met B onder A


def meet_paar(
    ta: np.ndarray,
    tb: np.ndarray,
    zoekafstand: float,
    raak_tolerantie: float,
    hoek_graden: float,
) -> Meting | None:
    """Meet de verhouding tussen twee objecten. None als ze verder dan de zoekafstand uit elkaar liggen."""
    doos_a, doos_b = omhullende(ta), omhullende(tb)
    rek = np.array([-zoekafstand] * 3 + [zoekafstand] * 3)
    # Alleen driehoeken die bij het andere object in de buurt liggen tellen mee:
    # ligt het kortste verbindingsstuk binnen de zoekafstand, dan liggen beide
    # eindpunten in de vergrote doos van het andere object.
    fa = ta[_in_doos(ta, doos_b + rek)]
    fb = tb[_in_doos(tb, doos_a + rek)]
    if len(fa) == 0 or len(fb) == 0:
        return None

    kruisen = segment_snijdt_driehoek(_ribben(fa), fb) or segment_snijdt_driehoek(_ribben(fb), fa)
    binnen = False
    if not kruisen:
        # Ligt het ene object helemaal in het andere?
        binnen = punt_in_vorm(ta[0, 0], tb) or punt_in_vorm(tb[0, 0], ta)

    if kruisen or binnen:
        diepte = indringdiepte(ta, tb)
        if diepte > raak_tolerantie:
            totaal, a_onder, b_onder = raakvlakken(fa, fb, raak_tolerantie, hoek_graden)
            return Meting(-diepte, True, totaal, a_onder, b_onder)
        gap = 0.0
    else:
        gap = kleinste_afstand(fa, fb)
        if gap > zoekafstand:
            return None

    if gap <= raak_tolerantie:
        totaal, a_onder, b_onder = raakvlakken(fa, fb, raak_tolerantie, hoek_graden)
    else:
        totaal = a_onder = b_onder = 0.0
    return Meting(gap, False, totaal, a_onder, b_onder)
