# TAH — Topology, Adjacency & Hierarchy

Een open bestandsformaat dat vastlegt hoe objecten uit verschillende IFC-deelmodellen met elkaar samenhangen: relaties, voegen, opleggingen en verbindingen die er zouden moeten zijn maar ontbreken.

Twee doelen:
1. **Bouwmodellen controleren** over de grenzen van deelmodellen heen.
2. **Trainingsdata voor AI**: dezelfde relaties als gestructureerde graaf (Parquet).

*An open file format for cross-model relations between IFC discipline models. Specification: CC BY 4.0. Code: Apache 2.0.*

## Status

| Onderdeel | Status |
|---|---|
| Specificatie TAH 0.1 | concept, zie [`spec/`](spec/) |
| Converter niveau 1 (`tah convert`) | in ontwikkeling |
| Validator niveau 1 (`tah validate`) | in ontwikkeling |
| Niveau 2 (regels, voegen, opleggingen, doorvoeringen, bevindingen) | gepland |

Zie [`docs/ROADMAP.md`](docs/ROADMAP.md).

## Snel beginnen

```bash
pip install -e ".[test]"
python scripts/fetch_samples.py          # haalt de publieke testmodellen op
tah convert samples/simple-scene/*.ifc -o simple-scene.tah
tah validate simple-scene.tah
pytest
```

## Testmodellen

In deze repository staan **geen** IFC-bestanden. Testmodellen komen uitsluitend uit openbare bronnen met een open licentie en worden gedownload met `scripts/fetch_samples.py`. Zie [`samples/README.md`](samples/README.md).

## Licenties

- **Specificatie en documentatie** (`spec/`, `docs/`): [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.nl). Iedereen mag het formaat vrij gebruiken en implementeren. Zie `LICENSE-SPEC`.
- **Code** (`src/`, `tests/`, `scripts/`): [AGPL-3.0](LICENSE), of een commerciële licentie via licensing@tah.nl.
- **De naam TAH**: niet vrij te gebruiken als productnaam of keurmerk. Zie [`TRADEMARKS.md`](TRADEMARKS.md).

Uitleg: [`LICENSING.md`](LICENSING.md). Bijdragen vallen onder de [CLA](CLA.md); wie een pull request indient, gaat daarmee akkoord. Regie over de specificatie: [`GOVERNANCE.md`](GOVERNANCE.md).

© 2026 Toon Jonah Ahne. TAH is een persoonlijk project, ontwikkeld in eigen tijd en met eigen middelen.
