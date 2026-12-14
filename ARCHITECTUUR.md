# Remontada Analysis · architectuur en techstack

**Versie 0.8.0** · [Overzicht v0.6 op één pagina (PDF)](downloads/Remontada-architectuur.pdf) · [Kaoly](KAOLY.md) · [Python-library en CLI](LIBRARY.md) · [Video bekijken](https://para-leo-remontada.lithenoodle8.chatgpt.site/compound/) · [Overdracht aan Compound](examples/compound/HANDOFF.md)

Remontada verwerkt twee soorten invoer. **Wedstrijdgegevens** leveren de namen en passes voor het tactiekbord en de muziek van *Para Leo*. De **videotracker** volgt personen met tijdelijke ID’s. De software koppelt die ID’s niet automatisch aan spelersnamen.

```mermaid
flowchart TB
  S["StatsBomb Open Data"] --> D["Acties en opstellingen"]
  D --> B["Tactiekbord en doelpuntkaarten"]
  D --> N["Wembley · 97 passes van Messi"]
  N --> P["Para Leo · muziek, hoes en speler"]
  P --> M["Verticale video · laatste 46 noten"]
  M -.-> C["Compound op Mac · afwerking nog open"]

  V["Lokale video"] --> Y["YOLO11n · detecties"]
  Y --> T["ByteTrack · tijdelijke ID’s"]
  T --> R["tracks.json"]
  T --> O["review.mp4 · gemarkeerde video"]
  R --> I["Kaoly · sporen wegen en koppelingen voorstellen"]
  I --> H["JSON en lokale controle"]
  E["SportsMOT en gesimuleerde kruisingen"] --> Q["Benchmark per methode"]
  I --> Q
  D --> F["Kaoly-query’s en tactisch dashboard"]
  D --> X["Schotmomenten en passimulaties"]
  F --> A["Orkest · 1.059 noten"]
  A --> K["KNS1 · partituur naar 24-bit PCM"]
  N --> K
  R --> L["Lokale monitor en 3D-weergave"]
  M --> V2["FFmpeg · gecontroleerde kopie"]
  V2 --> G["KAOG · graaf met SHA-256 per blok"]
  K --> G
  H --> G
  R --> CAL["Truikleuren ijken en bal markeren"]
  CAL --> KRT["KRT1 · spelerstrajecten en mogelijke balcontrole"]
  V --> AV["AV1 · grasfilter met vorige en volgende beelden"]
  CAL --> AV
  AV --> LM[".messi · video en tijdgebonden meetgegevens"]
  KRT --> LM
  LM --> REV["Lokale viewer · speler volgen en teamcontrast"]
  G --> U["Gekozen bestanden en ontbrekende blokken"]
```

## Techstack

| Laag | Technologie | Functie |
| --- | --- | --- |
| Broncode en distributie | **Kaoly 1.2** (`.kao`), Python 3.10+, setuptools, wheel | De privécompiler maakt de meegeleverde Python-bestanden. De [library](src/remontada/) en het commando `remontada` werken zonder compiler. |
| Wedstrijdanalyse | StatsBomb Open Data, JSON, SHA-256 | [data.kao](data.kao) controleert de bronbestanden voor de Clásico van 2010 en de Champions League-finale van 2011. |
| Videotracking | PyTorch, Ultralytics YOLO11n, Supervision ByteTrack, OpenCV, NumPy | [trace.kao](trace.kao) detecteert personen en mogelijke ballen, schat camerabeweging en volgt personen per shot. |
| Modellen | Logistische regressie, scikit-learn voor training, vaste JSON-gewichten | De [selectie](src/remontada/selection.kao) weegt observaties en sporen. Het [bewegingsmodel](src/remontada/recall.kao) gebruikt 48 kenmerken en 150 beslissingsbomen. |
| Beeld en geluid | Pillow, SVG, fontTools, NumPy, MIDI, FFmpeg en ffprobe | [Para Leo](src/remontada/tribute.kao) exporteert illustraties, stereomuziek en video. |
| Interactie | HTML, CSS, JavaScript en SVG | Het [tactiekbord](board.kao), de [muziekspeler](src/remontada/player.html) en de [ID-inspectie](src/remontada/review.kao) werken lokaal in de browser. |
| Evaluatie | SportsMOT, TrackEval, unittest en GitHub Actions | Afzonderlijke controles voor koppelingen, volledige trajecten, simulaties en softwarefouten. |

De analyse draait lokaal zodra pakketten, data en modelgewichten beschikbaar zijn. De Python-uitvoer van de hoofdscripts staat in [generated/](generated/). Bij de library, benchmarks en tests staat die naast de Kaoly-broncode.

## Messi 10

De [nieuwe videolaag](docs/MESSI.md) vergelijkt helderheid op het gras met het vorige en volgende frame. De geschatte cameraverschuiving helpt daarbij. Rond herkende spelers en balposities blijft die voorbewerking uit. AV1 comprimeert het beeld daarna. [KRT1](docs/ROUTES.md) bewaart de trajecten apart, zodat je een tactische weergave kunt delen zonder video.

De [teamkalibratie](docs/SHIRTREF.md) gebruikt de oorspronkelijke truitjes. De [contrastfilter](docs/KITVIEW.md) verandert alleen de weergave. [Handmatige balpunten](docs/SEEDBALL.md) ondersteunen de automatische schatting. De [volgviewer](docs/TOUCH.md) toont wie mogelijk controle heeft. [HOTA en IDF1](benchmark/ID-GAPS.md) beoordelen volledige trajecten.

## Van wedstrijd naar ontvanger

- **Analyse** · [Tactiek](docs/TACTICS.md) combineert geregistreerde xG met een aparte schatting van terreinwinst. [Vijf schotmomenten](docs/SHOTS.md) leveren 14 hypothetische passopties. Voor de [interactieve proef](benchmark/VISION.md) gebruiken we een fictieve situatie.
- **Tracking** · De [lokale monitor](docs/LIVE.md) leest telkens de nieuwste posities. [Veldkalibratie](docs/CALIBRATION.md) projecteert pixelcoördinaten op het veld. De [uitbreiding](docs/TRACKPLUS.md) markeert geschatte balposities en mogelijke ID-koppelingen. [Herbruikbare kenmerken](docs/PREPARED.md) versnellen de hybride selectie. [ONNX en MLflow](docs/RUNTIME.md) zijn optioneel voor lokale metingen.
- **Distributie** · [KNS1](src/remontada/scorepack.kao) bewaart de partituur. Een ontvanger met de synthesizer kan de stereomix opnieuw maken. [KAOG](docs/PACKETS.md) bewaart bestanden en hun afhankelijkheden, deelt identieke blokken en verstuurt desgewenst alleen wijzigingen. Crowzip kan korte Engelstalige statusberichten inkorten.
- **Uitvoering** · [De vijf experimenten](docs/LAB.md) werken lokaal. De [Docker-image](Dockerfile) bevat de Python-library en FFmpeg. De privécompiler blijft buiten het pakket.

## Van pass naar muziek

[barca.kao](barca.kao) tekent de balacties vóór de vijf goals tegen Real Madrid. Het tactiekbord toont ook de Wembley-finale tegen Manchester United. De lijnen verbinden geregistreerde posities op een veld van 120 × 80 eenheden. Voor het volgen van loopacties zonder bal is aanvullende beeldinformatie nodig.

[score.kao](src/remontada/score.kao) zet Messi’s **97 geslaagde passes op Wembley** in volgorde om naar 97 noten. Elk van de elf ontvangers krijgt een eigen klank. De eindpositie bepaalt de toonhoogte en de plaats in het stereobeeld. De compositie heeft haar eigen tempo.

[De verticale montage](tools/compound.kao) bevat passes 52 tot en met 97. De invoer voor Compound is klaar in 1080 × 1920, 30 fps en 20,5 seconden met H.264 en stereo AAC. **De afwerking in Compound op Mac staat nog open.** De [montage-instructies](examples/compound/HANDOFF.md) horen bij de [MP4](examples/compound/para-leo-vertical.mp4) en de [prompt](examples/compound/prompt.txt).

## Van video naar ID’s

Bij een gedetecteerde camerawissel begint een nieuw shot. Met ijkpunten uit `PITCH` projecteert de tracker voetpunten op een veld van 105 × 68 meter. De optie `--enrich` voegt [shirtkleur, overlap en cameraverschuiving](src/remontada/vision.kao) toe. Shirtgroepen A en B zijn lokale schattingen.

De software weegt afzonderlijke waarnemingen, schat hoe consequent elk spoor één persoon volgt en zoekt mogelijke vervolgen binnen **0,84 seconde** in hetzelfde shot. Per ID stelt ze hoogstens één voorganger en één opvolger voor. De oorspronkelijke ID’s blijven intact.

| Keuze bij `remontada select` | Beslissing |
| --- | --- |
| Standaard · v0.4 | Selecteer op basis van positie, beweging, nabije alternatieven en eventuele visuele aanwijzingen. |
| `--recall` · v0.5 | Beoordeel dezelfde kandidaten opnieuw met het bewegingsmodel, ook bij sporen van één frame. |
| `--verify` | Geef apart aan of de [visuele controle](src/remontada/verification.kao) aan beide kanten een duidelijke overeenkomst vindt. |
| `--hybrid` · v0.6 | Geef [visueel bevestigde koppelingen](src/remontada/hybrid.kao) voorrang. Laat twijfelgevallen open. Ontbreekt bruikbaar beeldmateriaal, behoud dan de bewegingskeuze als beide uiteinden vrij zijn. |

De [interactieve demo](https://para-leo-remontada.lithenoodle8.chatgpt.site/ids/) toont 37 tijdelijke ID’s uit een apart Bundesliga-fragment. Beoordelingen blijven lokaal en kunnen als JSON worden opgeslagen. [Feedback](src/remontada/feedback.kao) kan de volgorde van de controlelijst aanpassen.

## Kwaliteitscontrole en onderhoud

- **[SportsMOT](benchmark/RECALL.md)** test de koppelingen op 15 gecontroleerde validatiefragmenten. Zonder shirtgegevens vinden `--recall` en `--hybrid` dezelfde 717 van 740 geldige koppelingen. Beide stellen ook 14 foute koppelingen voor.
- **[Kruisingen](benchmark/HYBRID.md)** werden getest in 120 nieuwe simulaties. Bij ongeveer de helft van de sporen ontbraken shirtkleurkenmerken. De hybride modus maakte 234 fouten tegenover 383 bij alleen beweging. De nauwkeurigheid op onafhankelijke wedstrijdbeelden blijft een open vraag.
- **[TrackEval](benchmark/TRACKING.md)** meet volledige trajecten met onder meer HOTA, IDF1 en het aantal ID-wissels. De [benchmarkbundel](benchmark/SUITE.md) houdt die resultaten gescheiden van losse koppelingen.
- **[GitHub Actions](.github/workflows/tests.yml)** draait op elke push naar `main` en bij pull requests. De workflow test het pakket op Ubuntu met Python 3.12, controleert opgeslagen rapporten en voert een kleine kruisingstest uit.
- **Dagelijks onderhoud** is apart ingepland in Codex. De taak herhaalt benchmarks, onderzoekt regressies en pusht geteste verbeteringen. De volledige SportsMOT-test vereist de lokale annotaties.

Editing workflow inspired by [Compound](https://compound.mov/).
