"""`tah validate`: eerste, beperkte validator.

Deze versie voert uit (nummers volgens de spec, hoofdstuk Validatie en niveaus):
  1. Structuur: alle bestanden van het opgegeven niveau zijn aanwezig.
  2. Kolommen: nodes en edges hebben de voorgeschreven kolommen met het juiste type.
  3. Sleutels: node_id en edge_id zijn gevuld en uniek.
  plus: bbox heeft precies 6 getallen, discipline komt uit de toegestane lijst.

De volledige validator (controles 4, 5, 6 en 8) is roadmap-stap 1.4.
"""
from __future__ import annotations

import zipfile
from dataclasses import dataclass, field
from pathlib import Path

import pyarrow.compute as pc

from .container import lees_manifest, lees_tabel
from .schema import DISCIPLINES, NIVEAU_BESTANDEN, TABELLEN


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

        for naam, (schema, sleutel) in TABELLEN.items():
            if f"{naam}.parquet" not in namen:
                continue
            tabel = lees_tabel(zf, naam)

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
    return uit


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
