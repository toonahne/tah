# TAH 0.1 – Specificatie

Dec 8, 2026 · @Toon

## Doel en positionering

TAH (Topology, Adjacency & Hierarchy) is een open containerformaat met de extensie `.tah` dat vastlegt hoe objecten uit verschillende deelmodellen met elkaar samenhangen, inclusief verbindingen die er zouden moeten zijn maar ontbreken.

Het formaat heeft twee doelen:

- **Controleren:** clashes, ontbrekende verbindingen en voegen tussen deelmodellen in één bestand vastleggen.
- **Trainen:** dezelfde gegevens als gelabelde graaf aanbieden aan AI-modellen.

TAH vervangt IFC niet. De deelmodellen blijven IFC-bestanden uit de modelleersoftware. TAH is de laag erboven en verwijst naar die bronnen.

| Formaat | Legt vast | Legt niet vast |
| --- | --- | --- |
| IFC | Objecten, eigenschappen en relaties binnen één deelmodel | Relaties tussen deelmodellen |
| SMC | Samengevoegde deelmodellen, regels en checkresultaten (gesloten formaat) | Verwachte verbindingen als open, leesbare data |
| BCF | Losse issues met status en commentaar | De onderliggende relaties en geometrie |
| TAH | Waargenomen en verwachte relaties tussen deelmodellen, voegen en bevindingen met labels | De modelgeometrie zelf (optioneel als bijlage) |

## Begrippen

| Begrip | Betekenis |
| --- | --- |
| Topology | Hoe objecten met elkaar verbonden zijn, en waar een verbinding ontbreekt |
| Adjacency | Welke objecten elkaar raken of bijna raken, met de gemeten afstand |
| Hierarchy | De opbouw in deelmodellen, bouwlagen en samengestelde objecten |
| Knoop | Eén object uit een deelmodel, herkenbaar aan zijn GlobalId |
| Stabiel ID | Een sleutel die hetzelfde blijft als het GlobalId bij een nieuwe export verandert |
| Relatie | Een waargenomen verband tussen twee knopen, uit IFC of afgeleid uit de geometrie |
| Verwachting | Een regel die zegt welke relatie er tussen twee soorten objecten hoort te zijn |
| Voeg | Een relatie met een bewuste tussenruimte die gevuld wordt met kit of mortel |
| Oplegging | Het vlak waarmee een gedragen object op een dragend object rust |
| Verankering | Een stek, anker of ander verbindingsmiddel dat in een sparing van een ander object valt |
| Doorvoering | Een leiding, kanaal of kabelgoot die door een wand of vloer gaat |
| Eis | Een prestatie die een voeg, doorvoering of verbinding moet halen: brand, geluid, luchtdichtheid, waterdichtheid of warmte |
| Tolerantie | De toegestane maatafwijking van een object door productie en montage |
| Krachtsafdracht | De keten van dragende verbindingen van een object tot de fundering |
| Compartiment | Een brandcompartiment met de objecten, voegen en doorvoeringen die het omsluiten |
| Clash | Twee objecten die elkaar doorsnijden of binnen een verboden afstand liggen |
| TAH-gap | Iets dat verbonden, gedragen of gesloten hoort te zijn, maar dat niet is of buiten de tolerantie valt |
| Bevinding | Een clash of TAH-gap, met type, ernst en het oordeel van een mens |
| Detail | Een plek waar drie of meer objecten dicht bij elkaar samenkomen |
| Drukte | Hoe vol een detail is: het aantal objecten, het aantal verschillende profielen en het deel van de ruimte dat gevuld is |
| Inbrengrichting | De richting waarin een object naar zijn eindpositie wordt bewogen |
| Inbrengmarge | De kleinste vrije ruimte tussen een object en de al geplaatste objecten tijdens het inbrengen |
| Scenario | Eén mogelijke montagevolgorde van het hele project, om varianten te vergelijken |

## Containerstructuur

Een `.tah`-bestand is een zip-archief met een vaste indeling. Alle tabellen zijn Parquet, het manifest is JSON.

```
project.tah
├── manifest.json
├── nodes.parquet               niveau 1
├── edges.parquet               niveau 1
├── expectations.parquet        niveau 2
├── joints.parquet              niveau 2
├── bearings.parquet            niveau 2
├── anchors.parquet             niveau 2
├── penetrations.parquet        niveau 2
├── requirements.parquet        niveau 2
├── findings.parquet            niveau 2
├── tolerances.parquet          niveau 3
├── compartments.parquet        niveau 3
├── boundaries.parquet          niveau 3
├── sequence.parquet            niveau 3
├── provenance.parquet          niveau 3
├── details.parquet             niveau 4
├── detail_members.parquet      niveau 4
├── insertions.parquet          niveau 4
├── precedence.parquet          niveau 4
├── simulation_runs.parquet     niveau 4
├── simulation_results.parquet  niveau 4
└── geometry/                   glTF per object; verplicht op niveau 4, anders optioneel
```

Het manifest bevat:

- `tah_version`: de versie van deze specificatie, hier `0.1`.
- `conformance`: het niveau waaraan het bestand voldoet: 1, 2 of 3. Zie Validatie en niveaus.
- `project`: naam en eigen projectcode.
- `units`: lengte-eenheid, standaard millimeter.
- `origin`: het gedeelde nulpunt en de oriëntatie van de deelmodellen.
- `models`: per deelmodel de bestandsnaam, discipline, IFC-schema, exportdatum en een hash van het bronbestand.
- `search_distance`: de zoekafstand voor kandidaat-paren, standaard 50 mm.
- `work_clearance`: de vrije werkruimte die nodig is om een voeg te vullen, standaard 300 mm.
- `tolerance_method`: `som` (alle afwijkingen tellen op) of `wortel` (wortel uit de som van de kwadraten).
- `previous`: de hash van de vorige `.tah` van hetzelfde project, leeg bij de eerste versie.
- `created`: datum en de software die het bestand schreef.
- `bcf_status_map`: de koppeling tussen de BCF-statussen van het project en de waarden van `review`.
- `detail_radius`: de straal waarbinnen objecten tot hetzelfde detail horen, standaard 500 mm.
- `detail_min_members`: het kleinste aantal objecten dat samen een detail vormt, standaard 3.
- `insertion_travel`: de afstand waarover een object bij het inbrengen wordt gevolgd, standaard 1000 mm.
- `min_insert_margin`: de kleinste marge waarbij een object nog in te brengen is, standaard 5 mm.
- `tight_margin`: de marge waaronder een detail als knellend geldt, standaard 10 mm.
- `tolerance_distribution`: de verdeling van maatafwijkingen in simulaties: `uniform` of `normaal`.

De hash per deelmodel maakt controleerbaar bij welke modelversie de relaties en labels horen.

## Tabellen

De tabellen vormen samen de graaf. Elke tabel heeft een eigen sleutelkolom, en verwijzingen naar andere tabellen gebruiken die sleutel. Lengtes zijn in millimeter, tenzij het manifest iets anders aangeeft.

### nodes.parquet

| Kolom | Type | Inhoud |
| --- | --- | --- |
| `node_id` | tekst | Unieke sleutel: modelnummer plus GlobalId |
| `stable_id` | tekst | Sleutel die tussen modelversies gelijk blijft, zie Versies vergelijken |
| `global_id` | tekst | GlobalId uit het IFC-bestand |
| `model` | tekst | Het deelmodel waar het object uit komt |
| `discipline` | tekst | Bouwkundig, constructief, installaties of prefab |
| `ifc_class` | tekst | Bijvoorbeeld `IfcBeam` of `IfcSlab` |
| `object_type` | tekst | Typenaam, bijvoorbeeld TT-plaat |
| `material` | tekst | Hoofdmateriaal: beton, staal, hout |
| `storey` | tekst | Bouwlaag |
| `load_bearing` | ja/nee | Dragend of niet |
| `is_foundation` | ja/nee | Of het object een fundering is: het eindpunt van de krachtsafdracht |
| `grounded` | ja/nee | Of de krachtsafdracht van dit object de fundering bereikt; leeg bij niet-dragende objecten |
| `fire_rating_min` | getal | Brandwerendheid in minuten, leeg als onbekend |
| `bbox` | 6 getallen | Omhullende doos: minimum en maximum in x, y en z |
| `volume` | getal | Volume in m³ |
| `weight` | getal | Gewicht in kg, leeg als onbekend |
| `unmet_expectations` | getal | Aantal verwachtingen waaraan het object niet voldoet |

### edges.parquet

Elke rij is een waargenomen relatie tussen twee knopen. Paren die elkaar niet raken maar binnen de zoekafstand liggen, worden ook opgeslagen.

| Kolom | Type | Inhoud |
| --- | --- | --- |
| `edge_id` | tekst | Unieke sleutel |
| `source`, `target` | tekst | De twee `node_id`'s |
| `relation` | tekst | Soort relatie, zie de lijst hieronder |
| `origin` | tekst | `ifc` (expliciet in het bronmodel) of `geometry` (afgeleid) |
| `cross_model` | ja/nee | Of de twee knopen uit verschillende deelmodellen komen |
| `gap_min` | getal | Kleinste afstand; negatief bij doorsnijding |
| `contact_area` | getal | Raakvlak in mm², 0 als er geen contact is |
| `status` | tekst | Zie Statuswaarden |

Toegestane waarden voor `relation`: `aggregates`, `contained_in`, `connects`, `voids`, `fills`, `touches`, `intersects`, `near`, `supports`, `penetrates`.

De richting van een relatie ligt vast. Bij `supports` is `source` het dragende object en `target` het gedragen object. Bij `penetrates` is `source` het doorvoerende object en `target` het doorboorde object. Bij `aggregates` en `contained_in` is `source` het onderdeel en `target` het geheel. De overige relaties hebben geen richting.

### joints.parquet

Elke rij is een voeg: een relatie met een bewuste tussenruimte.

| Kolom | Type | Inhoud |
| --- | --- | --- |
| `joint_id` | tekst | Unieke sleutel |
| `edge_id` | tekst | De relatie waar de voeg bij hoort |
| `rule_id` | tekst | De regel die op deze voeg van toepassing is |
| `gap_min`, `gap_max`, `gap_mean` | getal | Smalste, breedste en gemiddelde voegbreedte, nominaal |
| `gap_worst_min`, `gap_worst_max` | getal | Smalste en breedste voegbreedte in het slechtste geval, zie Toleranties |
| `length`, `depth` | getal | Lengte en diepte van de voeg |
| `material_pair` | tekst | Bijvoorbeeld `beton-beton` of `staal-beton` |
| `expected_fill` | tekst | `kit`, `mortel` of `geen` |
| `fire_required` | ja/nee | Of de voeg brandwerend moet zijn |
| `fire_minutes` | getal | Vereiste brandwerendheid in minuten |
| `fire_source` | tekst | Waar de brandeis vandaan komt, zie Brandwerendheid |
| `modelled_fill` | ja/nee | Of de vulling als object in een deelmodel aanwezig is |
| `fill_step` | getal | De montagestap waarin de voeg gevuld wordt, zie Bouwvolgorde |
| `accessible` | ja/nee | Of de voeg op dat moment bereikbaar is; leeg als de bouwvolgorde onbekend is |
| `status` | tekst | Zie Statuswaarden |

Brand staat als kolommen op de voeg zelf, omdat bijna elke controle die eis gebruikt. De overige eisen staan in `requirements.parquet`.

### expectations.parquet

Elke rij is een regel. De regels zijn projectgebonden en kunnen per project worden aangepast.

| Kolom | Type | Inhoud |
| --- | --- | --- |
| `rule_id` | tekst | Unieke sleutel |
| `source_filter`, `target_filter` | tekst | Welke objecten: klasse, type of materiaal |
| `relation` | tekst | De verwachte relatie, bijvoorbeeld `supports` |
| `gap_low`, `gap_high` | getal | Toegestane tussenruimte; beide 0 bij direct contact. Bij `penetrates` is dit de ruimte rondom de doorvoering |
| `context` | tekst | Voorwaarde, bijvoorbeeld `op_brandscheiding` |
| `expected_fill` | tekst | `kit`, `mortel` of `geen` |
| `fire_required` | ja/nee | Of de vulling brandwerend moet zijn |
| `min_bearing_length` | getal | Minimale opleglengte, alleen bij `supports` |
| `min_embed_length` | getal | Minimale insteeklengte van een anker, alleen bij verankeringen |
| `required_count` | getal | Minimaal aantal keer dat de relatie moet voorkomen, bijvoorbeeld 2 opleggingen per balk |
| `severity` | tekst | De ernst van een bevinding op deze regel: `laag`, `midden` of `hoog` |

### findings.parquet

Elke rij is een bevinding, met het oordeel van een mens als label.

| Kolom | Type | Inhoud |
| --- | --- | --- |
| `finding_id` | tekst | Unieke sleutel, stabiel tussen versies |
| `kind` | tekst | `hard_clash`, `soft_clash`, `duplicate` of `tah_gap` |
| `subtype` | tekst | Bij een TAH-gap: `verbinding`, `voeg`, `oplegging`, `verankering`, `doorvoering`, `eis`, `krachtsafdracht`, `compartiment` of `volgorde` |
| `subject_type` | tekst | De tabel waar de bevinding over gaat: `edge`, `joint`, `bearing`, `anchor`, `penetration`, `node` of `compartment` |
| `subject_id` | tekst | De sleutel van de rij in die tabel |
| `rule_id` | tekst | De geschonden regel, als die er is |
| `caused_by` | tekst | De `finding_id` van de oorzaak, als deze bevinding een gevolg is van een andere |
| `severity` | tekst | `laag`, `midden` of `hoog` |
| `review` | tekst | `open`, `relevant`, `ruis`, `geaccepteerd` of `opgelost` |
| `reviewer`, `reviewed_on` | tekst, datum | Wie het oordeel gaf en wanneer |
| `lifecycle` | tekst | `nieuw`, `blijvend`, `opgelost` of `heropend`, ten opzichte van de vorige versie |
| `first_seen` | tekst | De hash van de `.tah` waarin de bevinding voor het eerst voorkwam |
| `bcf_guid` | tekst | Koppeling met een BCF-issue, als die bestaat |

### bearings.parquet

Elke rij is een oplegging: een `supports`-relatie met het vlak waarop het gedragen object rust.

| Kolom | Type | Inhoud |
| --- | --- | --- |
| `bearing_id` | tekst | Unieke sleutel |
| `edge_id` | tekst | De `supports`-relatie waar de oplegging bij hoort |
| `rule_id` | tekst | De regel die de minimale opleglengte geeft |
| `bearing_length` | getal | Opleglengte: de overlap in de overspanningsrichting van het gedragen object, nominaal |
| `bearing_width` | getal | Breedte van het oplegvlak |
| `bearing_area` | getal | Oppervlak van het oplegvlak in mm² |
| `bearing_length_worst` | getal | Opleglengte in het slechtste geval, zie Toleranties |
| `required_length` | getal | Minimale opleglengte uit de regel |
| `bearing_material` | tekst | `rubber`, `vilt`, `mortel`, `staal`, `geen` of `onbekend` |
| `status` | tekst | `oplegging_ok`, `risico_te_kort`, `te_kort` of `geen_oplegging` |

De status volgt uit drie vergelijkingen. `te_kort`: `bearing_length` is kleiner dan `required_length`. `risico_te_kort`: nominaal voldoende, maar `bearing_length_worst` is kleiner dan `required_length`. `geen_oplegging`: het gedragen object heeft minder opleggingen dan `required_count` in de regel.

### anchors.parquet

Elke rij is een verankering: een stek, anker of verbindingsmiddel uit het ene object dat in een sparing, gain of ankerrail van het andere object hoort te vallen. Dit werkt alleen voor ankers die als object gemodelleerd zijn.

| Kolom | Type | Inhoud |
| --- | --- | --- |
| `anchor_id` | tekst | Unieke sleutel |
| `edge_id` | tekst | De relatie tussen de twee objecten die verankerd worden |
| `anchor_node` | tekst | De `node_id` van het anker of de stek |
| `receiver_node` | tekst | De `node_id` van de sparing of gain; leeg als er geen gevonden is |
| `offset` | getal | Afstand tussen het hart van het anker en het hart van de sparing, gemeten in het vlak van de verbinding |
| `clearance` | getal | Kleinste speling tussen anker en sparingwand; negatief als het anker de wand raakt |
| `clearance_worst` | getal | Speling in het slechtste geval, zie Toleranties |
| `embed_length` | getal | Lengte waarover het anker in de sparing steekt |
| `required_embed` | getal | Minimale insteeklengte uit de regel |
| `status` | tekst | `past`, `risico_past_niet`, `past_niet`, `te_kort` of `mist_sparing` |

`mist_sparing`: er is geen sparing binnen de zoekafstand. `past_niet`: `clearance` is negatief. `risico_past_niet`: nominaal passend, maar `clearance_worst` is negatief. `te_kort`: `embed_length` is kleiner dan `required_embed`.

### penetrations.parquet

Elke rij is een doorvoering: een `penetrates`-relatie tussen een leiding, kanaal of kabelgoot en een wand of vloer.

| Kolom | Type | Inhoud |
| --- | --- | --- |
| `penetration_id` | tekst | Unieke sleutel |
| `edge_id` | tekst | De `penetrates`-relatie |
| `service_node` | tekst | De `node_id` van het doorvoerende object |
| `host_node` | tekst | De `node_id` van de doorboorde wand of vloer |
| `opening_node` | tekst | De `node_id` van de sparing; leeg als er geen sparing gemodelleerd is |
| `annular_min`, `annular_max` | getal | Kleinste en grootste ruimte tussen doorvoering en sparingrand |
| `fire_required` | ja/nee | Of de doorvoering brandwerend afgedicht moet worden |
| `fire_minutes` | getal | Vereiste brandwerendheid in minuten |
| `fire_source` | tekst | Waar de brandeis vandaan komt, zie Brandwerendheid |
| `seal_modelled` | ja/nee | Of de afdichting als object aanwezig is |
| `status` | tekst | `doorvoering_ok`, `geen_sparing`, `sparing_te_krap`, `sparing_te_ruim` of `afdichting_ontbreekt` |

`geen_sparing`: `opening_node` is leeg, de leiding gaat door massief materiaal. `sparing_te_krap` en `sparing_te_ruim`: de ruimte rondom valt buiten `gap_low` en `gap_high` van de regel. `afdichting_ontbreekt`: `fire_required` is ja en `seal_modelled` is nee.

### requirements.parquet

Elke rij is één eis aan een voeg, doorvoering, oplegging of relatie, anders dan brand.

| Kolom | Type | Inhoud |
| --- | --- | --- |
| `requirement_id` | tekst | Unieke sleutel |
| `subject_type` | tekst | `joint`, `penetration`, `bearing` of `edge` |
| `subject_id` | tekst | De sleutel van de rij in die tabel |
| `aspect` | tekst | `geluid`, `luchtdicht`, `waterdicht` of `thermisch` |
| `required_value` | getal | De vereiste waarde; leeg als de eis alleen ja of nee is |
| `unit` | tekst | Eenheid van de waarde, bijvoorbeeld dB |
| `actual_value` | getal | De waarde van de gemodelleerde vulling of afdichting; leeg als onbekend |
| `source` | tekst | `eigenschap` (uit de aangrenzende objecten), `regel` (uit de context van de regel) of `handmatig` |
| `status` | tekst | `voldoet`, `voldoet_niet` of `onbekend` |

`voldoet`: `actual_value` is minstens `required_value`, of bij een ja-nee-eis is de vulling aanwezig. `onbekend`: `actual_value` ontbreekt. Net als bij brand telt `onbekend` nooit als voldoende.

### tolerances.parquet

Elke rij geeft voor een soort object aan hoe ver een vlak van zijn nominale plek mag afwijken, productie en montage samen.

| Kolom | Type | Inhoud |
| --- | --- | --- |
| `tolerance_id` | tekst | Unieke sleutel |
| `filter` | tekst | Welke objecten: klasse, type of materiaal |
| `axis` | tekst | `lengte`, `breedte` of `hoogte` van het object |
| `outward` | getal | Hoe ver een eindvlak in deze richting naar buiten mag liggen |
| `inward` | getal | Hoe ver een eindvlak in deze richting naar binnen mag liggen |
| `source` | tekst | De norm, het leveranciersblad of de projectafspraak waar de waarde uit komt |

### compartments.parquet

Elke rij is een brandcompartiment.

| Kolom | Type | Inhoud |
| --- | --- | --- |
| `compartment_id` | tekst | Unieke sleutel |
| `name` | tekst | Naam uit het model |
| `required_minutes` | getal | Vereiste brandwerendheid van de omhulling in minuten |
| `source` | tekst | `zone` (een IFC-zone), `ruimte` (eigenschap op de ruimtes) of `handmatig` |
| `status` | tekst | `gesloten`, `lek` of `onbekend` |

### boundaries.parquet

Elke rij is één onderdeel van de omhulling van een compartiment.

| Kolom | Type | Inhoud |
| --- | --- | --- |
| `compartment_id` | tekst | Het compartiment |
| `subject_type` | tekst | `node` (wand, vloer, deur), `joint` of `penetration` |
| `subject_id` | tekst | De sleutel van de rij in die tabel |
| `actual_minutes` | getal | De brandwerendheid van dit onderdeel; leeg als onbekend |
| `result` | tekst | `voldoet`, `voldoet_niet` of `onbekend` |

### sequence.parquet

Elke rij legt vast wanneer een object gemonteerd wordt.

| Kolom | Type | Inhoud |
| --- | --- | --- |
| `scenario_id` | tekst | Het scenario; `basis` is de volgorde waarop de controles draaien |
| `node_id` | tekst | Het object |
| `phase` | tekst | Bouwfase |
| `step` | getal | Volgnummer van de montage; een lager nummer komt eerder |
| `detail_id` | tekst | Het detail dat de plek in de volgorde bepaalde; leeg als geen detail meespeelde |
| `direction` | tekst | De inbrengrichting, zie `insertions.parquet`; leeg als onbekend |
| `insert_margin` | getal | De inbrengmarge bij deze stap in het slechtste geval; leeg als onbekend |
| `source` | tekst | `planning` (uit een gekoppelde planning), `afgeleid` (van onder naar boven uit de krachtsafdracht), `detail` (uit de montagevolgorde van de details) of `handmatig` |

De sleutel is de combinatie van `scenario_id` en `node_id`.

### provenance.parquet

Elke rij legt vast hoe een afgeleide waarde tot stand is gekomen. De tabel is verplicht voor statussen, eisen en verwachte vullingen, en optioneel voor de rest.

| Kolom | Type | Inhoud |
| --- | --- | --- |
| `table` | tekst | De tabel van de waarde |
| `row_id` | tekst | De sleutel van de rij |
| `column` | tekst | De kolom |
| `method` | tekst | `ifc_eigenschap`, `geometrie`, `regel`, `handmatig` of `model` (voorspeld door een AI-model) |
| `confidence` | getal | Zekerheid van 0 tot 1; 1 bij handmatig en bij expliciete IFC-eigenschappen |
| `tool` | tekst | De software en versie die de waarde berekende |

Een waarde met `method` = `model` telt nooit als label voor training, zodat een model niet op zijn eigen voorspellingen leert.

### details.parquet

Elke rij is een detail: een plek waar drie of meer objecten dicht bij elkaar samenkomen.

| Kolom | Type | Inhoud |
| --- | --- | --- |
| `detail_id` | tekst | Unieke sleutel |
| `storey` | tekst | Bouwlaag |
| `center` | 3 getallen | Middelpunt van het detail |
| `box` | 6 getallen | Omhullende doos van het detail |
| `member_count` | getal | Aantal objecten in het detail |
| `profile_count` | getal | Aantal verschillende objecttypes in het detail |
| `fill_ratio` | getal | Deel van de doos dat door objecten gevuld is, van 0 tot 1 |
| `min_gap` | getal | Kleinste tussenruimte tussen twee objecten in hun eindpositie |
| `min_insert_margin` | getal | Kleinste inbrengmarge in de gekozen montagevolgorde, in het slechtste geval |
| `forced_steps` | getal | Aantal stappen waarin maar één object geplaatst kon worden |
| `status` | tekst | `vrij`, `knellend` of `onmonteerbaar` |

### detail\_members.parquet

Elke rij koppelt een object aan een detail. Een object kan bij meerdere details horen, bijvoorbeeld een balk met een detail aan elk uiteinde.

| Kolom | Type | Inhoud |
| --- | --- | --- |
| `detail_id` | tekst | Het detail |
| `node_id` | tekst | Het object |
| `detail_step` | getal | De plek van het object in de montagevolgorde van dit detail |
| `direction` | tekst | De gekozen inbrengrichting |
| `insert_margin` | getal | De inbrengmarge bij die stap, in het slechtste geval |
| `forced` | ja/nee | Of dit object op dat moment het enige was dat geplaatst kon worden |

### insertions.parquet

Elke rij geeft voor één object, één inbrengrichting en één ander object in het detail aan hoeveel ruimte er tijdens het inbrengen overblijft.

| Kolom | Type | Inhoud |
| --- | --- | --- |
| `detail_id` | tekst | Het detail |
| `node_id` | tekst | Het object dat ingebracht wordt |
| `direction` | tekst | De bewegingsrichting: `+x`, `-x`, `+y`, `-y`, `+z`, `-z` in de assen van het project, of `+as`, `-as` langs de lengteas van het object. `-z` is van boven laten zakken |
| `other_node` | tekst | Het andere object |
| `sweep_clearance` | getal | Kleinste afstand tussen de baan van het object en het andere object, nominaal; negatief als de baan het andere object raakt |
| `sweep_clearance_worst` | getal | Dezelfde afstand in het slechtste geval, zie Toleranties |

### precedence.parquet

Elke rij is een voorrangsregel: het ene object moet geplaatst zijn voordat het andere komt.

| Kolom | Type | Inhoud |
| --- | --- | --- |
| `scenario_id` | tekst | Het scenario waar de regel bij hoort |
| `before_node` | tekst | Het object dat eerst komt |
| `after_node` | tekst | Het object dat daarna komt |
| `reason` | tekst | `draagt` (drager vóór gedragen object), `blokkeert_inbrengen` (het latere object zou de baan van het eerdere versperren), `planning` of `handmatig` |
| `detail_id` | tekst | Het detail waar de regel uit volgt; leeg bij `draagt` en `planning` |
| `hard` | ja/nee | Of de regel nooit geschonden mag worden |

### simulation\_runs.parquet

Elke rij is één uitgevoerde simulatie, met alles wat nodig is om hem te herhalen.

| Kolom | Type | Inhoud |
| --- | --- | --- |
| `run_id` | tekst | Unieke sleutel |
| `kind` | tekst | `montage`, `tolerantie` of `scenario` |
| `scenario_id` | tekst | Het scenario waarop de simulatie draaide |
| `iterations` | getal | Aantal trekkingen; 1 bij een montagesimulatie |
| `seed` | getal | Startwaarde van de toevalsgenerator |
| `settings` | tekst | De gebruikte instellingen uit het manifest, als JSON |
| `tool` | tekst | De software en versie |
| `created` | datum | Wanneer de simulatie draaide |

### simulation\_results.parquet

Elke rij is de uitkomst van een simulatie voor één voeg, oplegging, verankering, detail of object.

| Kolom | Type | Inhoud |
| --- | --- | --- |
| `run_id` | tekst | De simulatie |
| `subject_type` | tekst | `joint`, `bearing`, `anchor`, `detail` of `node` |
| `subject_id` | tekst | De sleutel van de rij in die tabel |
| `metric` | tekst | De gemeten grootheid, bijvoorbeeld `gap_min`, `bearing_length`, `clearance` of `insert_margin` |
| `p05`, `p50`, `p95` | getal | De waarde die in 5%, 50% en 95% van de trekkingen niet overschreden wordt |
| `fail_rate` | getal | Het deel van de trekkingen waarin de status afwijkend was, van 0 tot 1 |

## Statuswaarden en beslisregels

De status van een relatie of voeg volgt uit de vergelijking van de gemeten tussenruimte met de regel die op het paar van toepassing is.

| Status | Voorwaarde | Bevinding |
| --- | --- | --- |
| `verbonden` | Contact, en de regel vraagt direct contact | Geen |
| `voeg_ok` | Tussenruimte ligt over de hele lengte binnen `gap_low` en `gap_high`, ook in het slechtste geval | Geen |
| `risico_te_smal` | Nominaal goed, maar `gap_worst_min` ligt onder `gap_low` | TAH-gap, ernst een stap lager dan de regel aangeeft |
| `risico_te_breed` | Nominaal goed, maar `gap_worst_max` ligt boven `gap_high` | TAH-gap, ernst een stap lager dan de regel aangeeft |
| `te_smal` | `gap_min` ligt onder `gap_low` | TAH-gap: voeg is niet te vullen |
| `te_breed` | `gap_max` ligt boven `gap_high` | TAH-gap: voeg of verbinding klopt niet |
| `ontbreekt` | De regel verwacht een relatie, maar er is geen object binnen de zoekafstand | TAH-gap: verbinding ontbreekt |
| `onbereikbaar` | De voeg is goed, maar op het moment van vullen niet bereikbaar | TAH-gap: volgorde |
| `doorsnijdt` | `gap_min` is negatief | Hard clash |
| `geen_regel` | Er is geen regel voor dit paar | Geen; kandidaat voor een nieuwe regel |

Bij meerdere geldige statussen geldt de zwaarste, in deze volgorde: `doorsnijdt`, `ontbreekt`, `te_smal`, `te_breed`, `risico_te_smal`, `risico_te_breed`, `onbereikbaar`.

De zoekafstand voor kandidaat-paren is standaard 50 mm en staat in het manifest.

### Voorbeeldregels voor prefab

De breedtes in deze tabel zijn voorbeeldwaarden. De definitieve waarden komen uit de projectnormen en de verwerkingsvoorschriften van de leverancier.

| Bron | Doel | Tussenruimte | Context | Vulling | Brandwerend |
| --- | --- | --- | --- | --- | --- |
| TT-plaat | TT-plaat | 10–30 mm | geen brandscheiding | mortel | nee |
| TT-plaat | TT-plaat | 10–30 mm | op brandscheiding | mortel | ja |
| Staal | TT-plaat | 10–40 mm | geen brandscheiding | mortel | nee |
| Staal | TT-plaat | 10–40 mm | op brandscheiding | mortel | ja |
| Gevelelement | Kozijn | 5–15 mm | buitenschil | kit | nee |
| Balk | Kolom of wand | 0 mm | altijd | geen | n.v.t. |
| Kolom | Vloer of fundering | 0 mm | altijd | geen | n.v.t. |

Als meerdere regels op een paar passen, wint de regel met de meest specifieke filters en context.

## Brandwerendheid

De brandeis van een voeg wordt afgeleid uit het IFC-model waar die informatie aanwezig is, en anders handmatig ingevuld. De kolom `fire_source` legt per voeg vast welke bron is gebruikt.

| Volgorde | `fire_source` | Werkwijze | Betrouwbaarheid |
| --- | --- | --- | --- |
| 1 | `compartiment` | De voeg ligt op de grens tussen twee brandcompartimenten (ruimtes of zones in het IFC) | Hoog |
| 2 | `eigenschap` | De `FireRating` van de twee aangrenzende objecten; de hoogste waarde geldt | Midden |
| 3 | `handmatig` | Een mens vult de eis in | Hoog, maar arbeidsintensief |
| 4 | `onbekend` | Geen van de bronnen levert een waarde | Geen; de voeg wordt gemarkeerd voor beoordeling |

Drie situaties leveren een eigen bevinding op:

- **Tegenstrijdige bronnen:** de compartimentgrens zegt brandwerend, maar de objecten hebben geen `FireRating`, of omgekeerd.
- **Ongelijke objecten:** het ene object heeft een brandwerendheid en het andere niet.
- **Onbekend op een dragende verbinding:** een voeg tussen dragende elementen zonder enige brandinformatie.

Omdat brandinformatie niet in elk model volledig is, telt `onbekend` nooit als "niet brandwerend".

## Toleranties

Elke voeg, oplegging en verankering wordt twee keer getoetst: op de nominale maat uit het model en op het slechtste geval, waarin beide objecten maximaal afwijken.

De berekening per paar objecten A en B:

1. Bepaal voor elk object welke as (`lengte`, `breedte` of `hoogte`) loodrecht op het raakvlak staat.
2. Zoek voor die as de rij in `tolerances.parquet` die op het object past. Dat geeft `outward` en `inward` voor A en voor B.
3. Tel de afwijkingen op volgens `tolerance_method` in het manifest: bij `som` is de gezamenlijke afwijking A + B, bij `wortel` is het de wortel uit A² + B².
4. Pas de gezamenlijke afwijking toe volgens de tabel hieronder.

| Waarde | Berekening |
| --- | --- |
| `gap_worst_min` | `gap_min` min de gezamenlijke afwijking naar buiten |
| `gap_worst_max` | `gap_max` plus de gezamenlijke afwijking naar binnen |
| `bearing_length_worst` | `bearing_length` min de gezamenlijke afwijking naar binnen |
| `clearance_worst` | `clearance` min de gezamenlijke afwijking, waarbij per object de grootste van `outward` en `inward` telt |

Past er geen rij in `tolerances.parquet` op een object, dan is zijn afwijking 0 en is het slechtste geval gelijk aan de nominale maat.

Voorbeeld met aangenomen waarden: twee TT-platen met een nominale voeg van 20 mm, een toegestane voeg van 10 tot 30 mm en per plaat 8 mm afwijking naar buiten. Met `som` is de smalste voeg 20 − 16 = 4 mm. Met `wortel` is dat 20 − 11,3 = 8,7 mm. In beide gevallen krijgt de voeg de status `risico_te_smal`.

## Graafcontroles

Drie controles kijken niet naar één paar objecten maar naar een keten of een gesloten geheel in de graaf.

### Krachtsafdracht

De controle toetst of elk dragend object via een doorlopende keten van draagrelaties op de fundering uitkomt.

1. Neem alle knopen met `load_bearing` = ja.
2. Neem alle `supports`-relaties waarvan de status niet `ontbreekt` of `te_breed` is. Dit zijn de geldige draagrelaties.
3. Zet `grounded` op ja voor elke knoop met `is_foundation` = ja.
4. Zet `grounded` op ja voor elke dragende knoop die via een geldige draagrelatie gedragen wordt door een knoop die al `grounded` is. Herhaal deze stap tot er niets meer verandert.
5. Elke dragende knoop die dan nog niet `grounded` is, krijgt een bevinding met `subtype` = `krachtsafdracht`.
6. Een knoop zonder enige geldige draagrelatie onder zich is de oorzaak. De knopen daarboven verwijzen met `caused_by` naar de dichtstbijzijnde oorzaak onder zich.

Deze controle toetst alleen of de keten doorloopt. Het is geen sterkteberekening en zegt niets over horizontale stabiliteit.

### Gesloten brandcompartimenten

De controle toetst of de omhulling van elk compartiment overal de vereiste brandwerendheid haalt.

1. Lees de compartimenten en hun `required_minutes` uit het model.
2. Verzamel de omhulling: elke wand, vloer, dak, deur en raam die aan de ene kant aan een ruimte van het compartiment grenst en aan de andere kant aan een ander compartiment of aan buiten. Gebruik de ruimtebegrenzingen uit IFC als die er zijn, en anders de geometrie.
3. Voeg elke voeg tussen twee omhullingsobjecten toe, en elke doorvoering door een omhullingsobject. Deze voegen en doorvoeringen krijgen `fire_required` = ja met `fire_source` = `compartiment`.
4. Bepaal per onderdeel het `result` in `boundaries.parquet`. Een object voldoet als `fire_rating_min` minstens `required_minutes` is. Een voeg voldoet als de status `voeg_ok` is en `fire_minutes` minstens `required_minutes`. Een doorvoering voldoet als de status `doorvoering_ok` is.
5. Bepaal de status van het compartiment: `lek` als één onderdeel niet voldoet, anders `onbekend` als van één onderdeel de waarde ontbreekt, anders `gesloten`.
6. Elk onderdeel dat niet voldoet, krijgt een bevinding met `subtype` = `compartiment`. Grenst een ruimte zonder scheidend object aan een ander compartiment, dan krijgt het compartiment zelf de bevinding.

### Bouwvolgorde

De controle toetst of objecten in een uitvoerbare volgorde geplaatst worden en of elke voeg bereikbaar is op het moment dat hij gevuld wordt.

1. Bepaal per object de `step`. Zonder planning wordt die afgeleid: de fundering is stap 0, en elk ander object krijgt de hoogste stap van zijn dragers plus 1.
2. Komt de `step` uit een planning, toets dan elke draagrelatie: het dragende object moet een lagere stap hebben dan het gedragen object. Zo niet, dan volgt een bevinding met `subtype` = `volgorde`.
3. Zet de `fill_step` van elke voeg op de hoogste stap van de twee objecten.
4. Bepaal de open zijden van de voeg: de zijden die niet door de twee objecten zelf zijn afgesloten.
5. Plaats voor elke open zijde een werkruimte met de diepte `work_clearance` uit het manifest.
6. Een zijde is geblokkeerd als een object met een stap kleiner dan of gelijk aan `fill_step` die werkruimte doorsnijdt.
7. Zijn alle open zijden geblokkeerd, dan is `accessible` = nee en krijgt de voeg de status `onbereikbaar`.

## Montagevolgorde bij knellende details

Bij een detail waar veel profielen samenkomen, bepaalt TAH de volgorde van plaatsen uit de marges in millimeters: een object komt eerder als latere objecten zijn weg naar binnen zouden versperren.

### Details herkennen

1. Neem alle paren objecten met een `gap_min` kleiner dan `search_distance`.
2. Bepaal per paar het punt midden tussen de twee dichtstbijzijnde punten van de objecten.
3. Groepeer deze punten: punten die binnen `detail_radius` van elkaar liggen, horen bij dezelfde groep.
4. Een groep waarin minstens `detail_min_members` verschillende objecten voorkomen, is een detail.

### Drukte meten

De drukte van een detail bestaat uit vier gemeten waarden in `details.parquet`: het aantal objecten (`member_count`), het aantal verschillende profielen (`profile_count`), het gevulde deel van de ruimte (`fill_ratio`) en de kleinste tussenruimte (`min_gap`). De waarden worden los opgeslagen en niet tot één cijfer samengevoegd, zodat een AI-model zelf kan leren welke combinatie een detail lastig maakt.

### Inbrengruimte berekenen

Voor elk object in het detail en elke inbrengrichting:

1. Zet het object op zijn eindpositie en schuif het over de afstand `insertion_travel` terug, tegen de inbrengrichting in. De ruimte die het object daarbij doorloopt, is zijn baan.
2. Meet voor elk ander object in het detail de kleinste afstand tot die baan. Dat is `sweep_clearance`.
3. Trek de gezamenlijke maatafwijking van de twee objecten ervan af, zoals bij Toleranties. Dat is `sweep_clearance_worst`.

Een object is via een richting in te brengen als `sweep_clearance_worst` voor alle al geplaatste objecten minstens `min_insert_margin` is. De inbrengmarge van die stap is de kleinste van die waarden.

### Volgorde bepalen

De volgorde wordt achterstevoren gevonden: het complete detail wordt stap voor stap uit elkaar gehaald, en de montagevolgorde is het omgekeerde daarvan.

1. Begin met alle objecten van het detail op hun eindpositie.
2. Zoek de objecten die uitneembaar zijn. Een object is uitneembaar als het geen van de overgebleven objecten draagt, en als er een richting is waarin het vrij is van alle overgebleven objecten.
3. Is er geen enkel object uitneembaar, dan stopt de berekening. Het detail krijgt de status `onmonteerbaar`, en de overgebleven objecten vormen samen het knelpunt.
4. Is er precies één object uitneembaar, dan is deze stap gedwongen: `forced` = ja.
5. Zijn er meerdere, kies dan het object met de grootste inbrengmarge. Een object dat nu krap zit, komt zo later aan de beurt bij het uitnemen en dus eerder in de montage, wanneer er minder objecten in de weg staan. Bij gelijke marge gaat het lichtste object voor.
6. Haal het gekozen object weg, leg zijn richting en marge vast en ga terug naar stap 2 tot het detail leeg is.
7. Draai de volgorde om. Het laatst uitgenomen object krijgt `detail_step` 1.

### Status van het detail

| Status | Voorwaarde | Bevinding |
| --- | --- | --- |
| `vrij` | Er is een volgorde, de kleinste inbrengmarge is minstens `tight_margin` en geen stap is gedwongen | Geen |
| `knellend` | Er is een volgorde, maar de kleinste inbrengmarge ligt onder `tight_margin` of minstens één stap is gedwongen | Geen; de volgorde gaat mee als werkinstructie |
| `onmonteerbaar` | Er is geen volgorde | TAH-gap met `subtype` = `volgorde` op de overgebleven objecten |

### Van detail naar projectvolgorde

1. Schrijf voor elk detail de voorrangsregels naar `precedence.parquet`: voor elk object X met gekozen richting komt X vóór elk object dat de baan van X in die richting versperd zou hebben. De reden is `blokkeert_inbrengen`.
2. Voeg voor elke `supports`-relatie in het project een regel toe met de reden `draagt`.
3. Sorteer alle objecten zo dat aan elke voorrangsregel is voldaan. Het resultaat is de `step` in `sequence.parquet`, met `source` = `detail` voor objecten die in een detail zitten.
4. Spreken regels uit verschillende details elkaar tegen, dan is er geen geldige sortering. De objecten in die kring krijgen een bevinding met `subtype` = `volgorde`.

Voorbeeld met aangenomen waarden: in een knoop komen een kolom, twee stalen liggers en een TT-plaat samen. De kolom draagt alles en is niet uitneembaar. De TT-plaat rust op beide liggers en is naar boven vrij met 40 mm marge. Ligger A is langs zijn as vrij met 6 mm, maar alleen zolang ligger B er niet is. De volgorde wordt: kolom, ligger A, ligger B, TT-plaat. Elke stap is gedwongen en de marge van 6 mm ligt onder `tight_margin`, dus het detail is `knellend`.

## Versies vergelijken

Twee `.tah`-bestanden van hetzelfde project worden vergeleken door eerst de objecten en daarna de bevindingen aan elkaar te koppelen.

Objecten koppelen, in deze volgorde:

1. **Zelfde GlobalId** in hetzelfde deelmodel: het object neemt de `stable_id` van de vorige versie over.
2. **Zelfde kenmerken:** bij een onbekend GlobalId wordt gezocht naar een nog niet gekoppeld object met dezelfde `ifc_class` en `object_type`, een middelpunt van de omhullende doos binnen 50 mm en een volume dat hooguit 5% verschilt. Bij precies één kandidaat neemt het object diens `stable_id` over.
3. **Geen match:** het object krijgt een nieuwe `stable_id`. Objecten uit de vorige versie zonder match gelden als verwijderd.

Een koppeling via stap 2 krijgt in `provenance.parquet` een `confidence` lager dan 1.

Bevindingen koppelen: twee bevindingen zijn dezelfde als `kind`, `subtype` en `rule_id` gelijk zijn en ze over dezelfde `stable_id`'s gaan. De bevinding houdt dan zijn `finding_id`, `review`, `first_seen` en `bcf_guid`.

| `lifecycle` | Voorwaarde |
| --- | --- |
| `nieuw` | De bevinding komt niet voor in de vorige versie |
| `blijvend` | De bevinding komt in beide versies voor |
| `opgelost` | De bevinding kwam in de vorige versie voor en nu niet meer; de rij blijft bewaard |
| `heropend` | De bevinding was `opgelost` en komt weer voor |

Een bevinding met `review` = `ruis` of `geaccepteerd` houdt dat oordeel in volgende versies, zolang de gemeten waarden niet veranderen. Verandert de tussenruimte of de status, dan gaat `review` terug naar `open`.

## BCF-uitwisseling

Bevindingen gaan als BCF-issues naar de modelleurs en komen met hun reactie terug, zodat TAH aansluit op de bestaande werkwijze in Solibri, Revit en Tekla.

Export: elke bevinding met `review` = `open` of `relevant` wordt één BCF-issue. Bevindingen met een ingevulde `caused_by` gaan niet mee; alleen de oorzaak wordt gemeld.

| BCF-veld | Inhoud uit TAH |
| --- | --- |
| Titel | `subtype`, de twee objecttypes en de bouwlaag, bijvoorbeeld "Voeg te smal: TT-plaat – TT-plaat, 2e verdieping" |
| Beschrijving | De gemeten waarde, de toegestane waarde en de regel |
| Type | `kind` |
| Prioriteit | `severity` |
| Status | Afgeleid van `review`, volgens de statuslijst van het project |
| Componenten | De GlobalId's van de betrokken objecten |
| Aanzicht | Een camerastandpunt gericht op de omhullende doos van de betrokken objecten |
| GUID | Wordt opgeslagen in `bcf_guid` |

Import: bij het inlezen van een BCF-bestand wordt elk issue via `bcf_guid` aan zijn bevinding gekoppeld. De status en de laatste reactie werken `review`, `reviewer` en `reviewed_on` bij. Issues zonder bekende `bcf_guid` worden als nieuwe bevinding toegevoegd met `kind` naar het type van het issue, zodat ook handmatig gemelde clashes als label beschikbaar komen.

De statuslijst in BCF verschilt per project. De koppeling tussen BCF-status en `review` staat daarom als kleine tabel in het manifest onder `bcf_status_map`.

## Hoeveelheden

Hoeveelheden worden bij het lezen berekend uit `joints.parquet` en `penetrations.parquet` en niet apart opgeslagen, zodat ze nooit afwijken van de onderliggende voegen.

| Hoeveelheid | Berekening | Eenheid |
| --- | --- | --- |
| Mortel | `length` × `gap_mean` × `depth`, voor voegen met `expected_fill` = `mortel` | liter |
| Kit | `length`, voor voegen met `expected_fill` = `kit`, gegroepeerd per voegbreedte | meter |
| Brandwerende afdichtingen | Aantal doorvoeringen met `fire_required` = ja, gegroepeerd per sparingmaat | stuks |

Elke hoeveelheid wordt uitgesplitst naar bouwlaag, materiaalpaar en brandwerend of niet. Voegen met de status `te_smal`, `te_breed` of `ontbreekt` tellen niet mee en worden apart vermeld, omdat hun maat nog zal veranderen.

## Simulaties

Een `.tah` van niveau 4 bevat alles wat een simulatie nodig heeft: de geometrie per object, de volgorde, de inbrengrichtingen en de toleranties. Elke simulatie legt haar instellingen vast in `simulation_runs.parquet` en haar uitkomsten in `simulation_results.parquet`.

| Soort | Vraag | Invoer | Uitkomst |
| --- | --- | --- | --- |
| `montage` | Hoe verloopt de bouw stap voor stap, en waar is het krap? | `sequence`, `insertions`, `geometry` | Per stap de geplaatste objecten, de beweging van het nieuwe object en de marge |
| `tolerantie` | Hoe vaak gaat een voeg, oplegging of detail mis als de maten afwijken? | `tolerances` en de nominale maten | Per onderdeel de spreiding en de faalkans |
| `scenario` | Welke van meerdere volgordes is de beste? | Meerdere `scenario_id`'s in `sequence` en `precedence` | Per scenario het aantal knellende stappen en de kleinste marge |

### Montagesimulatie

De toestand van het project bij stap n bestaat uit alle objecten met een `step` kleiner dan of gelijk aan n. Dat geeft een simulatie drie bouwstenen:

- **Toestand:** de verzameling geplaatste objecten met hun geometrie.
- **Actie:** een object plaatsen via een inbrengrichting. De actie is toegestaan als alle harde voorrangsregels zijn vervuld en de inbrengmarge minstens `min_insert_margin` is.
- **Beweging:** het object legt in rechte lijn de afstand `insertion_travel` af naar zijn eindpositie.

Een afspeelprogramma of 4D-pakket kan hiermee de bouw stap voor stap tonen. Dezelfde drie bouwstenen vormen een leeromgeving voor een AI-model dat zelf een volgorde zoekt.

### Tolerantiesimulatie

1. Trek voor elk object en elke as een afwijking uit de verdeling in `tolerance_distribution`, begrensd door `inward` en `outward` uit `tolerances.parquet`.
2. Verschuif de vlakken van elk object met die afwijking.
3. Bereken alle tussenruimtes, opleglengtes, spelingen en inbrengmarges opnieuw, en bepaal de status van elk onderdeel.
4. Herhaal dit `iterations` keer met de vastgelegde `seed`.
5. Schrijf per onderdeel `p05`, `p50`, `p95` en de `fail_rate` weg.

Waar de toets op het slechtste geval alleen zegt dat iets mis kan gaan, zegt de `fail_rate` hoe vaak. Een voeg met `risico_te_smal` en een `fail_rate` van 0,02 vraagt minder aandacht dan een met 0,40.

### Scenario's vergelijken

Elk scenario heeft een eigen `scenario_id` met eigen rijen in `sequence.parquet` en `precedence.parquet`. Het scenario `basis` is de berekende volgorde. Een ander scenario kan bijvoorbeeld een handmatig aangepaste volgorde zijn, of een volgorde per kraanopstelling. Per scenario worden vier waarden vergeleken: het aantal stappen onder `tight_margin`, de kleinste inbrengmarge, het aantal geschonden zachte voorrangsregels en het aantal onbereikbare voegen.

## Validatie en niveaus

Een `.tah`-bestand is geldig als het alle controles van zijn niveau doorstaat. De niveaus maken het mogelijk om klein te beginnen: een bestand van niveau 1 is een volwaardig TAH-bestand.

| Niveau | Naam | Verplichte bestanden | Wat ermee kan |
| --- | --- | --- | --- |
| 1 | Basis | `manifest`, `nodes`, `edges` | De graaf lezen, relaties tussen deelmodellen bekijken |
| 2 | Controle | Niveau 1 plus `expectations`, `joints`, `bearings`, `anchors`, `penetrations`, `requirements`, `findings` | Clashes en TAH-gaps vastleggen, BCF uitwisselen, hoeveelheden bepalen, trainen |
| 3 | Graaf | Niveau 2 plus `tolerances`, `compartments`, `boundaries`, `sequence`, `provenance` | Slechtste geval, krachtsafdracht, compartimenten, bouwvolgorde, versies vergelijken |
| 4 | Simulatie | Niveau 3 plus `details`, `detail_members`, `insertions`, `precedence`, `simulation_runs`, `simulation_results` en de map `geometry` | Montagevolgorde bij knellende details, montage- en tolerantiesimulaties, scenario's vergelijken |

Een tabel mag leeg zijn als het project dat onderdeel niet heeft, maar het bestand moet aanwezig zijn.

De validator voert deze controles uit:

1. **Structuur:** het archief bevat alle bestanden van het opgegeven niveau.
2. **Kolommen:** elke tabel heeft de voorgeschreven kolommen met het juiste type.
3. **Sleutels:** elke sleutelkolom is gevuld en uniek.
4. **Verwijzingen:** elke verwijzing naar een andere tabel wijst naar een bestaande rij.
5. **Toegestane waarden:** kolommen met een vaste lijst bevatten alleen waarden uit die lijst.
6. **Samenhang van maten:** `gap_min` ≤ `gap_mean` ≤ `gap_max`, en `gap_worst_min` ≤ `gap_min`.
7. **Samenhang van bevindingen:** elke rij met een afwijkende status heeft een bevinding, en elke bevinding verwijst naar een rij met een afwijkende status.
8. **Bronmodellen:** de hash van elk deelmodel in het manifest komt overeen met het bronbestand, als dat beschikbaar is.

De uitkomst is `geldig` of `ongeldig`, met per fout de tabel, de rij en de geschonden controle.

## Gebruik voor AI-training

Een `.tah`-bestand laadt direct als heterogene graaf: `nodes` zijn de knopen, `edges` en `joints` de verbindingen, `findings` de labels.

| Taak | Invoer | Label | Toepassing |
| --- | --- | --- | --- |
| Relevantie van bevindingen | Een bevinding met haar omgeving in de graaf | `review` uit `findings` | Ruis uit clashrapporten filteren |
| Ontbrekende verbindingen | Graaf van een model | Verbindingen in goedgekeurde modellen | Voorspellen waar een verbinding hoort te zitten |
| Voegtype | Een paar objecten met tussenruimte | `expected_fill` en `fire_required` | Vulling en brandeis voorstellen |
| Ontbrekende eisen | Een voeg of doorvoering met `onbekend` | Handmatig ingevulde eisen | Brand- en geluidseisen voorstellen waar het model ze mist |
| Afwijkende objecten | Een knoop met zijn buren | `unmet_expectations` en `grounded` | Zwevende of verkeerd geclassificeerde objecten vinden |
| Nieuwe regels | Paren met de status `geen_regel` | Regels die een mens later toevoegde | Verwachtingen voorstellen voor paren zonder regel |

Regels voor een betrouwbare dataset:

- **Splitsen per project.** Trainings- en testdata komen nooit uit hetzelfde project.
- **Alleen beoordeelde bevindingen als label.** Rijen met `review` = `open` tellen niet mee.
- **Scheve verdeling corrigeren.** Het grootste deel van de clashes is ruis; weeg of bemonster de klassen.
- **Modelversie vastleggen.** Labels horen bij de hash van het deelmodel in het manifest.
- **Gebruiksrecht vastleggen.** Per project staat vast of de modellen voor training gebruikt mogen worden.

## Open punten en vervolgstappen

Open punten:

- Deze specificatie is nog niet in software uitgevoerd. De rekenregels zijn zo geschreven dat ze te programmeren zijn, maar pas een werkende converter laat zien waar ze bijgesteld moeten worden.
- De voegbreedtes, opleglengtes en toleranties zijn voorbeeldwaarden en moeten uit de projectnormen en leveranciersbladen komen.
- De drempels voor het koppelen van objecten tussen versies (50 mm en 5%) zijn een eerste keuze en moeten op echte modellen getest worden.
- Verankeringen zijn alleen te controleren als ankers, stekken en gains als object gemodelleerd zijn. Onbekend is in hoeveel van de modellen dat zo is.
- De controle op bereikbaarheid werkt met een eenvoudige werkruimte en houdt geen rekening met gereedschap, steigers of werken van onderaf.
- Onbekend is of de extensie `.tah` al door andere software wordt gebruikt.
- Niet besloten is of de specificatie openbaar wordt of intern blijft.
- Niet vastgelegd is welke minimale informatie een deelmodel moet bevatten om op niveau 2 of 3 uit te komen.
- De montagevolgorde bij details rekent alleen met rechte bewegingen. Inkantelen, draaien en tijdelijk opzij schuiven van een object zijn uitgesteld naar een latere versie. Daarvoor is eerst per soort profiel en vloer nodig onder welke hoek en over welke afstand het gekanteld kan worden.
- De ruimte voor gereedschap bij bouten en lassen is niet meegenomen; alleen de objecten zelf tellen.
- De standaardwaarden voor detailstraal en marges zijn een eerste keuze en moeten op echte details getest worden.
- De tolerantiesimulatie verschuift objecten als geheel en houdt geen rekening met kromming of scheefstand.

Vervolgstappen:

- [ ] Voegbreedtes, opleglengtes en toleranties per objecttype vaststellen
- [ ] Converter niveau 1 bouwen: twee IFC-deelmodellen in, een `.tah` met `nodes` en `edges` uit
- [ ] Validator bouwen voor niveau 1
- [ ] Converter uitbreiden naar niveau 2: regels, voegen, opleggingen, doorvoeringen en bevindingen
- [ ] Testen op één project met constructie, prefab en installaties
- [ ] BCF-export en -import bouwen en BCF-issues uit afgeronde projecten inlezen als labels
- [ ] Converter uitbreiden naar niveau 3: toleranties, krachtsafdracht, compartimenten en bouwvolgorde
- [ ] Lezer bouwen die een `.tah` als graaf laadt voor training
- [ ] Eerste model trainen op de relevantie van bevindingen
- [ ] Converter uitbreiden naar niveau 4: details herkennen, inbrengrichtingen berekenen en de montagevolgorde bepalen
- [ ] De berekende volgorde op drie bekende knellende details vergelijken met hoe ze in de praktijk gemonteerd zijn
- [ ] Tolerantiesimulatie bouwen en de faalkansen naast de bevindingen van de bouwplaats leggen
