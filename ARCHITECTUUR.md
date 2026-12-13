# Architectuur van Remontada Analysis

Twee lokale analysepaden in Kaoly beantwoorden elk een andere vraag. `barca.kao` reconstrueert de balacties vóór de vijf goals in Barcelona–Real Madrid van 29 november 2010. `trace.kao` volgt zichtbare personen in een aangeleverd videofragment. Alle programma’s lezen en schrijven bestanden in de werkmap. Ze koppelen wedstrijdklok, videoseconden en spelersidentiteiten niet automatisch aan elkaar.

```mermaid
flowchart TB
  subgraph Events["barca.kao · wedstrijdanalyse"]
    S["data.kao · download en SHA-256"] --> E["StatsBomb 69299.json"]
    S --> L["Events en opstellingen · 69299 en 18236"]
    L --> X["board.kao + HTML, CSS, JS en SVG"]
    X --> Y["Barca.html · lokaal tactiekbord"]
    E --> A["Selecteer balacties per doelpunt"]
    A --> G["goals.json"]
    G --> R["Pillow"]
    R --> P["Vijf tactische kaarten in PNG"]
  end
  subgraph Video["trace.kao · beeldanalyse"]
    V["CLIP"] --> F["OpenCV · frames van 960 px breed"]
    F --> D["YOLO11n · detecties"]
    F --> C["Camerabeweging en segmentgrenzen"]
    D -->|Personen| B["ByteTrack"]
    C -->|Reset| B
    B --> T["Voetpunten en korte sporen"]
    C -->|Beeldtransformatie| T
    K["PITCH · optionele ijkpunten"] --> T
    D -->|Balkandidaten| J["tracks.json"]
    T --> J
    J --> Z["map.kao · optionele PNG van veldposities"]
    T --> O["OpenCV · markeringen en optionele veldkaart"]
    O --> M["FFmpeg · review.mp4"]
  end
```

## Techstack

| Onderdeel | Rol |
| --- | --- |
| Kaoly 1.2 en Python 3.12 | Kaoly vertaalt de `.kao`-broncode naar Python. De runtime roept de libraries lokaal aan. |
| StatsBomb Open Data en Pillow | Geregistreerde balacties selecteren en met DejaVu Sans Bold op een veld tekenen. |
| Ultralytics YOLO11n en PyTorch | Per frame personen en mogelijke sportballen detecteren met de COCO-klassen 0 en 32. |
| Supervision en ByteTrack | Persoonsdetecties aan tijdelijke ID’s koppelen. |
| OpenCV en NumPy | Beelden lezen, camerabeweging schatten, coördinaten omrekenen en sporen tekenen. |
| FFmpeg en libx264 | De gemarkeerde beelden als stille H.264-video opslaan. |

## Montage en bronvermelding

Editing workflow inspired by [Compound](https://compound.mov/).

De naam, rol en link staan in [credit.json](src/remontada/credit.json). Het tactiekbord, de pdf’s en de speler lezen dezelfde vermelding bij het genereren. De code van [Para Leo](src/remontada/tribute.kao) tekent de credit op de hoezen en voegt ze toe aan de metadata van MP3, MP4 en MIDI. FFmpeg verzorgt de montage en export. De algemene Python-library schrijft deze credit alleen mee als de aanroeper ze opgeeft.

## Uitvoering

De `.kao`-bestanden bevatten de analysecode. De map `generated/` bevat de overeenkomstige compileruitvoer. Elke stap is een lokaal proces. Er is geen database, webserver of online inferentie vereist. Alleen het ophalen van data, pakketten en modelgewichten vereist netwerktoegang. `check.kao` test de gegenereerde rapporten en de meegeleverde voorbeeldmetingen.

## Wedstrijdgegevens

`data.kao` controleert de vier StatsBomb-bestanden met SHA-256. `board.kao` koppelt de spelers aan de opstellingen en voegt de geselecteerde acties en de momentopnames bij de schoten toe aan `assets/board.template.html`. De onafhankelijke weergave in HTML, CSS, JavaScript en SVG werkt offline. Het gegenereerde bord bevat wedstrijddata en is voor lokaal gebruik.

Als `data/events/69299.json` beschikbaar is, selecteert `barca.kao` per doelpunt de passes, balverplaatsingen en schoten van de scorende ploeg binnen hetzelfde balbezit, tot en met het schot. Anders leest het een bestaande selectie uit `goals.json`. Het schrijft de selectie en vijf kaarten naar de werkmap.

Elke actie bevat `id`, `clock`, `actor`, `kind`, `start` en `end`. De lijnen verbinden twee geregistreerde punten op de StatsBomb-schaal van 120 × 80. Goud markeert de laatste pass. De kaarten geven geen uitsluitsel over looplijnen zonder bal.

## Videotracking

- **Invoer** — `CLIP` wijst naar een lokale video met constante beeldsnelheid. `FRAMES` begrenst de analyse tot standaard 150 frames. `MODEL` selecteert de modelgewichten. `CUTS` bevat optionele frame-indexen van camerawissels, geteld vanaf nul.
- **Camerabeweging** — OpenCV volgt beeldpunten vooruit en achteruit. RANSAC schat de perspectieftransformatie tussen opeenvolgende frames. Bij een handmatige camerawissel, een grote beeldsprong of een onbetrouwbare schatting begint een nieuw segment. De tracker, de sporen en de veldkalibratie worden dan gewist.
- **Projectie** — Het midden van de onderrand van een detectiekader benadert het voetpunt. Met minstens vier overeenkomstige puntenparen uit `PITCH` projecteert de code dit punt op een veld van 105 × 68 meter. De kalibratie kan geleidelijk afwijken. Controleer ze na elke camerawissel.
- **Uitvoer** — `tracks.json` bewaart per frame de tijd in seconden, het segment, zichtbare personen en mogelijke ballen. `xy` gebruikt pixels in het geschaalde beeld. Zonder kalibratie is `metres` gelijk aan `null`. `review.mp4` toont sporen vanaf de derde opeenvolgende waarneming.

Een tracking-ID kan verspringen en kan ook bij een scheidsrechter horen. De software herkent geen teams of spelersnamen. `ball_candidates` bevat losse detectiekaders. Balbezit en passes vereisen afzonderlijke verificatie.

## Python-library en Para Leo

De library staat in `src/remontada/`. Kaoly 1.2 compileert iedere bron naar een gelijknamige Python-module. De wheel bevat beide versies en het HTML-sjabloon. De compiler is alleen nodig om aangepaste broncode opnieuw te bouwen.

```mermaid
flowchart LR
    E["Lokale events"] --> S["score.kao"]
    S --> N["Noten met tijd, toonhoogte, panorama en ontvanger"]
    N --> A["Stereo PCM en MIDI"]
    N --> T["tribute.kao"]
    T --> V["scene.kao"]
    V --> R["Pillow en SVG"]
    R --> M["media.kao · FFmpeg"]
    A --> M
    M --> C["MP4 en controleblad"]
    A --> P["Interactieve HTML-speler"]
    R --> P
```

Een muzikale tel staat los van de wedstrijdklok. De namen en tonen verschijnen in de oorspronkelijke volgorde van de geslaagde passes. De twee assists tegen Madrid staan op een afzonderlijke kaart. De totaalcontrole, de afspeelbare bestanden en de lokale herbouw staan in [de handleiding](LIBRARY.md).

## Gewogen ID’s en vervolgen

`remontada rank tracks.json --out ranking.json` verwerkt een volledig trackingrapport. De [Kaoly-module](src/remontada/identity.kao) groepeert voetpunten per shot en ID. Ze bekijkt voor elk binnenpunt de waarneming ervoor en erna en vergelijkt de afstand tot andere sporen. Een eerste logistisch model schat hoe consequent een ID dezelfde persoon volgt. Een tweede model vergelijkt het einde van een spoor met het begin van een volgend spoor binnen 0,84 seconde. Het gebruikt de beweging aan beide kanten van de onderbreking en de alternatieven in de buurt.

De uitvoer bevat alle ID’s met een gewicht, een rang en een lijst met mogelijke verbindingen. Per ID krijgt hoogstens één voorganger en één opvolger een aanbeveling. Het model voegt geen ID’s samen. De [interactieve demo](https://para-leo-remontada.lithenoodle8.chatgpt.site/ids/) laat de context voor en na een onderbreking zien. De [benchmark](benchmark/README.md) scheidt de gelabelde SportsMOT-simulatie van de ongelabelde Bundesliga-demonstratie.

### Koppelingen controleren

[review.kao](src/remontada/review.kao) maakt van dezelfde modeluitvoer en de waarnemingen één zelfstandige HTML-pagina. De [controlelijst](src/remontada/review_panel.html) toont de laagste scores eerst. Bij een camerawissel stopt de afstandsvergelijking. De selectie van de grenswaarde staat in [audit.kao](benchmark/audit.kao). Van de 775 voorstellen in de validatie vallen er 376 onder de grens. Daar zitten 92 fouten en 284 correcte koppelingen tussen. In de overige 399 zitten nog 30 fouten.

De labels blijven in het tabblad tot je ze als JSON opslaat. Het bestand bevat per beslissing het shot, beide ID’s en je oordeel. De browser en de CLI controleren de SHA-256-vingerafdruk van de waarnemingen en beeldinstellingen, de modelversie en de voorgestelde koppelingen. `remontada review tracks.json --decisions labels.json` telt de beoordelingen en openstaande voorstellen zonder de sporen te wijzigen.

## Selectie vanaf v0.4

`remontada select tracks.json --out selectie.json` bewaart de eerste ranking en berekent daarnaast drie waarden in [selection.kao](src/remontada/selection.kao).

1. **Waarde per waarneming.** De verandering tegenover de vorige en volgende positie bepaalt hoeveel nieuwe informatie een frame toevoegt. De score daalt bij overlap, een onzekere detectie of een ander spoor vlakbij. Het gemiddelde heet `information_value`.
2. **Gewicht per ID.** Een logistisch model met vijftien kenmerken gebruikt onder meer die informatiewaarde, de continuïteit en de gaten in het spoor. Een hoog `identity_weight` past bij een spoor dat consequent dezelfde persoon volgt.
3. **Score per koppeling.** Een tweede model voorspelt waar beide sporen elkaar zouden moeten raken. Het weegt ook de bewegingsrichting, de afstand en de alternatieven. De selectie neemt de hoogst scorende koppelingen boven de trainingsgrens, met maximaal één voorganger en één opvolger per ID.

In [de demo](https://para-leo-remontada.lithenoodle8.chatgpt.site/ids/) duren de sporen 1.24 en 1.47 allebei negen waarnemingen. Het eerste heeft een gewicht van 0,765 en het tweede 0,077. Toch passen de uiteinden bij elkaar met een score van 0,942. De sporen kunnen dus goed aansluiten, terwijl er binnen een van beide al een persoonswissel kan zitten.

Met `--enrich` schat [vision.kao](src/remontada/vision.kao) per shot de cameraverschuiving, twee mogelijke shirtgroepen en het risico op overlap. De 64 kleurkenmerken beschrijven de romp. De teamindeling kan onbekend blijven. Met `--verify` voegt [verification.kao](src/remontada/verification.kao) een experimentele controle op beweging en shirtkleur toe. [feedback.kao](src/remontada/feedback.kao) leert uit beoordelingen welke voorstellen prioriteit krijgen. De originele koppelingen en de vaste selectie blijven intact.

De [benchmarkbundel](benchmark/SUITE.md) onderscheidt de gecontroleerde SportsMOT-replays, volledige trajecten, de kosten van fouten en de gesimuleerde kruisingen. De [voorbewerking voor Compound](tools/compound.kao) gebruikt uitsluitend het bestaande Para Leo-materiaal. Op de [overdrachtspagina](https://para-leo-remontada.lithenoodle8.chatgpt.site/compound/) staan de verticale MP4 en de prompt voor de laatste bewerking op een Mac.
