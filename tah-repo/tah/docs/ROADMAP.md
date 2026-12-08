# Roadmap

Elke regel is een issue dat een agent kan oppakken. Maak ze aan met de template **Agent-taak**, en voeg het label `agent` toe als het vorige issue gemerged is. Zo werkt de agent stap voor stap en controleer jij elke stap.

## Fase 0: fundament
- [ ] **0.1** Spec als `spec/TAH-0.1.md` in de repo, tag `spec-0.1` *(maintainer)*
- [ ] **0.2** Bestaande converter-code in `src/tah/` plaatsen, `pyproject.toml` toevoegen, CI groen krijgen *(agent)*
- [ ] **0.3** Tests voor de zip-structuur en `manifest.json` op simple-scene *(agent)*

## Fase 1: niveau 1
- [ ] **1.1** Knopen (`nodes.parquet`) uit alle deelmodellen, kolommen exact volgens spec
- [ ] **1.2** Relaties uit IFC zelf (bevat, rust op, verbonden met, …)
- [ ] **1.3** Geometrisch afgeleide relaties tussen deelmodellen: raakt, doorsnijdt, dichtbij, draagt, inclusief paren binnen de zoekafstand
- [ ] **1.4** Validator, controles 1 t/m 6 en 8
- [ ] **1.5** `tah info`: aantallen per soort en tien controleerbare voorbeelden
- [ ] **1.6** Draaien op de GNI-set (handmatige download), bevindingen in een rapport

## Fase 2: niveau 2
- [ ] **2.1** Regels (instelbaar TOML)
- [ ] **2.2** Voegen
- [ ] **2.3** Opleggingen
- [ ] **2.4** Doorvoeringen
- [ ] **2.5** Bevindingen + validatiecontrole 7

## Later
- Spec 0.2 op basis van `docs/SPEC-PUNTEN.md`
- Dataset-export voor AI-training (graaf per gebouw)
- BCF-koppeling voor bevindingen
