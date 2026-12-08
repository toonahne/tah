# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (c) 2026 Toon Jonah Ahne
"""`tah validate`: eerste, beperkte validator.

Deze versie voert uit (nummers volgens de spec, hoofdstuk Validatie en niveaus):
  1. Structuur: alle bestanden van het opgegeven niveau zijn aanwezig.
  2. Kolommen: nodes en edges hebben de voorgeschreven kolommen met het juiste type.
  3. Sleutels: node_id en edge_id zijn gevuld en uniek.
  4. Verwijzingen: source en target van elke relatie bestaan in nodes.
  5. Toegestane waarden: discipline, relation, origin en status.
  6. Samenhang van maten, voor edges (zie SPEC-PUNTEN S-17):
     - doorsnijdt  <=>  gap_min negatief;
     - intersects/penetrates hebben een negatieve, touches/supports/near
       een niet-negatieve gap_min;
     - contact_area is niet negatief, en 0 bij near;
     - geometrische relaties hebben gap_min en contact_area ingevuld en
       liggen binnen de zoekafstand uit het manifest;
     - cross_model klopt met de deelmodellen van source en target.
  plus: bbox heeft precies 6 getallen, een relatie verbindt niet een knoop
  met zichzelf en komt niet twee keer voor.

Controle 8 (hash van de bronmodellen) is roadmap-stap 1.4.
"""
from __future__ import annotations

import zipfile
from dataclasses import dataclass, field
from pathlib import Path

import pyarrow as pa
import pyarrow.compute as pc

from .container import lees_manifest, lees_tabel
from .schema import DISCIPLINES, HERKOMST, NIVEAU_BESTANDEN, RELATIES, STATUSSEN, TABELLEN


@dataclass
class Fout:
    tabel: str
    rij: str | None
    controle: str
    melding: str

    def __str__(self) -> str:
        rij = f" rij {self.rij}" if self.rij is not None else ""
        return f"[{self.controle}] {self.tabel}{rij}: {self.melding}"


@dataclass
class Uitkomst:
    fouten: list[Fout] = field(default_factory=list)

    @property
    def geldig(self) -> bool:
        return not self.fouten


def valideer(pad: str | Path) -> Uitkomst:
    uit = Uitkomst()
    try:
        zf = zipfile.ZipFile(pad)
    except (zipfile.BadZipFile, FileNotFoundError) as e:
        uit.fouten.append(Fout("(archief)", None, "structuur", f"geen leesbaar zip-archief: {e}"))
        return uit

    with zf:
        namen = set(zf.namelist())
        if "manifest.json" not in namen:
            uit.fouten.append(Fout("manifest.json", None, "structuur", "ontbreekt"))
            return uit
        manifest = lees_manifest(zf)
        niveau = manifest.get("conformance")
        if niveau not in NIVEAU_BESTANDEN:
            uit.fouten.append(
                Fout("manifest.json", None, "structuur",
                     f"conformance {niveau!r} wordt door deze validator nog niet ondersteund")
            )
            return uit

        # 1. Structuur
        for bestand in NIVEAU_BESTANDEN[niveau]:
            if bestand not in namen:
                uit.fouten.append(Fout(bestand, None, "structuur", "ontbreekt"))

        tabellen = {}
        for naam, (schema, sleutel) in TABELLEN.items():
            if f"{naam}.parquet" not in namen:
                continue
            tabel = lees_tabel(zf, naam)
            tabellen[naam] = tabel

            # 2. Kolommen
            for veld in schema:
                if veld.name not in tabel.column_names:
                    uit.fouten.append(Fout(naam, None, "kolommen", f"kolom {veld.name} ontbreekt"))
                elif tabel.schema.field(veld.name).type != veld.type:
                    uit.fouten.append(
                        Fout(naam, None, "kolommen",
                             f"kolom {veld.name} heeft type {tabel.schema.field(veld.name).type}, "
                             f"verwacht {veld.type}")
                    )
            for kolom in tabel.column_names:
                if kolom not in schema.names:
                    uit.fouten.append(Fout(naam, None, "kolommen", f"onbekende kolom {kolom}"))

            # 3. Sleutels
            if sleutel in tabel.column_names:
                waarden = tabel.column(sleutel).to_pylist()
                gezien: set[str] = set()
                for i, w in enumerate(waarden):
                    if w is None or w == "":
                        uit.fouten.append(Fout(naam, str(i), "sleutels", f"{sleutel} is leeg"))
                    elif w in gezien:
                        uit.fouten.append(Fout(naam, w, "sleutels", f"{sleutel} komt dubbel voor"))
                    gezien.add(w)

            if naam == "nodes":
                _controleer_nodes(tabel, uit)
        if "edges" in tabellen and _kolommen_ok(tabellen["edges"], TABELLEN["edges"][0]):
            nodes = tabellen.get("nodes")
            if nodes is not None and not _kolommen_ok(nodes, pa.schema([("node_id", pa.string()), ("model", pa.string())])):
                nodes = None
            _controleer_edges(tabellen["edges"], nodes, manifest, uit)
    return uit


def _kolommen_ok(tabel, schema) -> bool:
    """Of alle kolommen uit het schema er zijn met het juiste type (anders zijn verdere controles zinloos)."""
    return all(
        veld.name in tabel.column_names and tabel.schema.field(veld.name).type == veld.type
        for veld in schema
    )


def _controleer_edges(edges, nodes, manifest: dict, uit: Uitkomst) -> None:
    model_van: dict[str, str] | None = None
    if nodes is not None:
        model_van = dict(zip(nodes.column("node_id").to_pylist(), nodes.column("model").to_pylist()))
    zoekafstand = manifest.get("search_distance")
    gezien: set[tuple] = set()

    def fout(rij, controle, melding):
        uit.fouten.append(Fout("edges", rij, controle, melding))

    for i, r in enumerate(edges.to_pylist()):
        rij = r["edge_id"] or str(i)
        bron, doel, soort = r["source"], r["target"], r["relation"]
        gap, opp, status = r["gap_min"], r["contact_area"], r["status"]

        # 4. Verwijzingen
        for kolom, waarde in (("source", bron), ("target", doel)):
            if waarde is None or waarde == "":
                fout(rij, "verwijzingen", f"{kolom} is leeg")
            elif model_van is not None and waarde not in model_van:
                fout(rij, "verwijzingen", f"{kolom} {waarde!r} bestaat niet in nodes")
        if bron is not None and bron == doel:
            fout(rij, "verwijzingen", "source en target zijn dezelfde knoop")
        drietal = (bron, doel, soort)
        if drietal in gezien:
            fout(rij, "sleutels", f"relatie {soort} tussen {bron} en {doel} staat er twee keer in")
        gezien.add(drietal)

        # 5. Toegestane waarden
        if soort not in RELATIES:
            fout(rij, "toegestane waarden", f"relation {soort!r} staat niet in de spec")
        if r["origin"] not in HERKOMST:
            fout(rij, "toegestane waarden", f"origin {r['origin']!r} staat niet in de spec")
        if status is not None and status not in STATUSSEN:
            fout(rij, "toegestane waarden", f"status {status!r} staat niet in de spec")

        # 6. Samenhang van maten
        if r["origin"] == "geometry":
            if gap is None:
                fout(rij, "samenhang van maten", "geometrische relatie zonder gap_min")
            if opp is None:
                fout(rij, "samenhang van maten", "geometrische relatie zonder contact_area")
            if gap is not None and isinstance(zoekafstand, (int, float)) and gap > zoekafstand:
                fout(rij, "samenhang van maten",
                     f"gap_min {gap} ligt buiten de zoekafstand {zoekafstand} uit het manifest")
        if opp is not None and opp < 0:
            fout(rij, "samenhang van maten", f"contact_area {opp} is negatief")
        if soort == "near" and opp not in (None, 0, 0.0):
            fout(rij, "samenhang van maten", f"near heeft contact_area {opp}, verwacht 0")
        if gap is not None:
            if soort in ("intersects", "penetrates") and gap >= 0:
                fout(rij, "samenhang van maten", f"{soort} met gap_min {gap}, verwacht negatief")
            if soort in ("touches", "supports", "near") and gap < 0:
                fout(rij, "samenhang van maten", f"{soort} met negatieve gap_min {gap}")
            if soort == "near" and gap == 0:
                fout(rij, "samenhang van maten", "near met gap_min 0; dat is raken")
            if gap < 0 and status != "doorsnijdt":
                fout(rij, "samenhang van maten", f"gap_min {gap} is negatief maar status is {status!r}, verwacht 'doorsnijdt'")
        if status == "doorsnijdt" and (gap is None or gap >= 0):
            fout(rij, "samenhang van maten", f"status doorsnijdt vraagt een negatieve gap_min, gevonden {gap}")

        # cross_model moet kloppen met de deelmodellen van de twee knopen.
        if model_van is not None and bron in model_van and doel in model_van and r["cross_model"] is not None:
            verwacht = model_van[bron] != model_van[doel]
            if r["cross_model"] != verwacht:
                fout(rij, "samenhang van maten",
                     f"cross_model is {r['cross_model']}, maar de knopen komen uit "
                     f"{'verschillende' if verwacht else 'hetzelfde'} deelmodel{'len' if verwacht else ''}")


def _controleer_nodes(tabel, uit: Uitkomst) -> None:
    if "bbox" in tabel.column_names and "node_id" in tabel.column_names:
        lengtes = pc.list_value_length(tabel.column("bbox")).to_pylist()
        for node_id, n in zip(tabel.column("node_id").to_pylist(), lengtes):
            if n is not None and n != 6:
                uit.fouten.append(Fout("nodes", node_id, "kolommen", f"bbox heeft {n} getallen, verwacht 6"))
    if "discipline" in tabel.column_names and "node_id" in tabel.column_names:
        for node_id, d in zip(tabel.column("node_id").to_pylist(), tabel.column("discipline").to_pylist()):
            if d is not None and d not in DISCIPLINES:
                uit.fouten.append(
                    Fout("nodes", node_id, "toegestane waarden", f"discipline {d!r} staat niet in de spec")
                )
