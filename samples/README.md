# Testmodellen

De IFC-bestanden zelf staan niet in git. Haal ze op met:

```bash
python scripts/fetch_samples.py
```

Het script leest [`bronnen.toml`](bronnen.toml), downloadt elk bestand naar `samples/<set>/` en controleert de sha256. Klopt de hash niet, dan stopt het.

| Set | Inhoud | Licentie | Gebruik |
|---|---|---|---|
| `simple-scene` | 1 huis, 4 deelmodellen (A, C, I, terrein), IFC4 | CC BY 4.0, buildingSMART | unit-tests, CI |
| `gni` (handmatig) | 7 gebouwen met architectuur + constructie | CC BY 4.0, TU München | realistische tests, voorbeelddata |

## Harde regel

Alleen openbare modellen met een open licentie. **Nooit** modellen van werkgevers, klanten of lopende projecten, ook niet tijdelijk en ook niet lokaal "om even te testen". De CI blokkeert commits met IFC-bestanden (`scripts/check_geen_ifc.py`).

Een nieuwe bron toevoegen kan via een pull request op `bronnen.toml`, met licentie, herkomst-URL en sha256.
