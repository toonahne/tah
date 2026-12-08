# Werkafspraken voor agents (en mensen)

Dit bestand lezen Claude Code en andere agents automatisch bij elke taak. Het geldt voor elk werk in deze repository.

## Wat dit project is

TAH (Topology, Adjacency & Hierarchy) is een open bestandsformaat voor relaties tussen objecten uit verschillende IFC-deelmodellen. Deze repository bevat de specificatie (`spec/`) en een Python-pakket met een converter en een validator.

## De specificatie is leidend

- Volg kolomnamen, types en statuswaarden **exact** zoals in `spec/TAH-0.1.md`.
- Werkt iets uit de specificatie niet, is het onduidelijk of spreekt het zichzelf tegen? **Los het niet stilzwijgend op.** Voeg een punt toe aan `docs/SPEC-PUNTEN.md` (probleem + voorstel) en noem het in je pull request.
- Breid de specificatie niet uit met nieuwe onderdelen. Wijzig `spec/` nooit zelf. Dat doet alleen de maintainer.
- Niveau 3 en 4 (toleranties, krachtsafdracht, compartimenten, montagevolgorde, simulaties) vallen buiten scope tot de roadmap anders zegt.

## Data

- Gebruik alleen de testmodellen uit `samples/bronnen.toml` (openbaar, CC BY 4.0). Haal ze op met `python scripts/fetch_samples.py`.
- Voeg nooit IFC- of andere modelbestanden toe aan git. `scripts/check_geen_ifc.py` laat de CI falen als dat gebeurt.
- Voorbeeldwaarden uit de specificatie (voegbreedtes, toleranties, zoekafstanden) staan in een instelbaar TOML-bestand, nooit vast in de code.

## Techniek

- Python ≥ 3.10, IfcOpenShell voor IFC en geometrie, pyarrow voor Parquet.
- Pakket in `src/tah/`, opdrachtregel `tah convert …`, `tah validate …`, `tah info …`.
- Een `.tah` is een zip-archief met de indeling uit de specificatie.
- Elk nieuw bronbestand (`.py`) begint met de SPDX-header uit `LICENSING.md` (AGPL-3.0-only, Toon Jonah Ahne).
- Elke wijziging komt met tests in `tests/`. Draai `pytest` en de end-to-end-controle hieronder voordat je een PR opent:
  ```bash
  python scripts/fetch_samples.py simple-scene
  tah convert samples/simple-scene/*.ifc -o /tmp/ss.tah && tah validate /tmp/ss.tah
  ```

## Manier van werken

- Eén issue = één pull request. Houd PR's klein.
- Werk per niveau. Begin pas aan niveau 2 als niveau 1 groen is in de CI.
- Schrijf in de PR-beschrijving eerlijk wat getest is en wat niet. Meld het als een testmodel informatie mist die de specificatie verwacht.
- Leg uit in gewone taal. De maintainer komt uit de bouw en BIM, niet uit de softwareontwikkeling. Gebruik bouwtermen (oplegging, voeg, doorvoering, deelmodel) waar dat kan.
- Merge nooit zelf. De maintainer keurt elke PR goed.
