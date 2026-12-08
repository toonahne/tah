# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (c) 2026 Toon Jonah Ahne
"""Kolommen en types van de TAH-tabellen, exact volgens spec/TAH-0.1.md.

Vertaling van de spec-types naar Parquet (zie docs/SPEC-PUNTEN.md, S-02):

    tekst       -> string
    ja/nee      -> bool
    getal       -> float64
    6 getallen  -> list<float64> met precies 6 waarden
    datum       -> date32

Alle kolommen mogen leeg (null) zijn, behalve de sleutelkolommen.
"""
from __future__ import annotations

import pyarrow as pa

TEKST = pa.string()
JANEE = pa.bool_()
GETAL = pa.float64()
ZES_GETALLEN = pa.list_(pa.float64())

NODES = pa.schema(
    [
        ("node_id", TEKST),
        ("stable_id", TEKST),
        ("global_id", TEKST),
        ("model", TEKST),
        ("discipline", TEKST),
        ("ifc_class", TEKST),
        ("object_type", TEKST),
        ("material", TEKST),
        ("storey", TEKST),
        ("load_bearing", JANEE),
        ("is_foundation", JANEE),
        ("grounded", JANEE),
        ("fire_rating_min", GETAL),
        ("bbox", ZES_GETALLEN),
        ("volume", GETAL),
        ("weight", GETAL),
        ("unmet_expectations", GETAL),
    ]
)

EDGES = pa.schema(
    [
        ("edge_id", TEKST),
        ("source", TEKST),
        ("target", TEKST),
        ("relation", TEKST),
        ("origin", TEKST),
        ("cross_model", JANEE),
        ("gap_min", GETAL),
        ("contact_area", GETAL),
        ("status", TEKST),
    ]
)

# Tabel -> (schema, sleutelkolom)
TABELLEN: dict[str, tuple[pa.Schema, str]] = {
    "nodes": (NODES, "node_id"),
    "edges": (EDGES, "edge_id"),
}

# Verplichte bestanden per niveau (alleen niveau 1 is in deze versie uitgewerkt).
NIVEAU_BESTANDEN: dict[int, list[str]] = {
    1: ["manifest.json", "nodes.parquet", "edges.parquet"],
}

DISCIPLINES = ("bouwkundig", "constructief", "installaties", "prefab")

# Toegestane waarden in edges.parquet (spec, hoofdstuk edges.parquet en Statuswaarden).
RELATIES = (
    "aggregates", "contained_in", "connects", "voids", "fills",
    "touches", "intersects", "near", "supports", "penetrates",
)
HERKOMST = ("ifc", "geometry")
STATUSSEN = (
    "verbonden", "voeg_ok", "risico_te_smal", "risico_te_breed", "te_smal",
    "te_breed", "ontbreekt", "onbereikbaar", "doorsnijdt", "geen_regel",
)
