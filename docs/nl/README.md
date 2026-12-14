# Kaoly (.kao) · Remontada Analysis

[![Built in Kaoly](../../assets/kaoly.svg)](../../KAOLY.md)

[English](../../README.md) · [Español](../es/README.md) · [Català](../ca/README.md) · [简体中文](../zh-CN/README.md) · [Français](../fr/README.md) · [Nederlands](README.md)

> Ik ben Gabriel. Ik heb dit project gebouwd in **Kaoly**, mijn eigen programmeertaal. **Wil je .kao proberen?** [Vertel me wat je ermee zou maken](https://github.com/gabe-maxxing/remontada-analysis/issues/new?title=I%27d%20like%20to%20try%20Kaoly&body=I%27d%20use%20Kaoly%20for%20). Eén zin is genoeg.

*Cada passada, una nota.* Luister naar Messi’s 97 geslaagde passes op Wembley, volg de aanval die Villa vrijspeelde voor de 4–0 of bekijk wat er gebeurt wanneer de trackingsoftware een speler uit het oog verliest.

[Beluister Para Leo](https://para-leo-remontada.lithenoodle8.chatgpt.site) · [Download v0.8.0](https://github.com/gabe-maxxing/remontada-analysis/releases/tag/v0.8.0) · [Kaoly-gids](../../KAOLY.md) · [Python-bibliotheek](../../LIBRARY.md)

## Programmeertaal en techstack

| Programmeertaal | [**Kaoly (`.kao`)**](../../KAOLY.md) |
| --- | --- |
| Runtime | Python 3 |
| Spelers volgen | YOLO11n · ByteTrack |
| Geluid en muziek | NumPy · MIDI |
| Beeld en video | Pillow · SVG · FFmpeg |

## Messi 10 · volg één speler

**[Download Messi 10](https://raw.githubusercontent.com/gabe-maxxing/remontada-analysis/main/downloads/Messi-10.zip)**, pak het zipbestand uit en open `follow.html`. Volg `1.10` of een andere ID in een simulatie met anonieme spelers. De witte pijl toont wie de bal mogelijk onder controle heeft.

Installeer de CLI en [open een .messi-bestand](../../docs/MESSI.md) vanuit de hoofdmap van de repo.

```sh
remontada follow examples/drill.messi --player 1.10 --out follow.html
```

[Kalibreer de twee tenues](../../docs/SHIRTREF.md) op de originele beelden. De [vier contrastpaletten](../../docs/KITVIEW.md) veranderen alleen de weergave. Pauzeer de video om [de bal handmatig te markeren](../../docs/SEEDBALL.md), [mogelijke balcontrole te bekijken](../../docs/TOUCH.md) of de [gecomprimeerde looplijnen](../../docs/ROUTES.md) te onderzoeken.

De [trackingtests](../../benchmark/ID-GAPS.md) laten zien hoe HOTA detectie en tracking combineert en hoe IDF1 meet of elke speler de juiste ID behoudt. [Gids voor Claude Code](../../CLAUDE.md)

## Vijf experimenten in Kaoly

[Download het offline lab](https://raw.githubusercontent.com/gabe-maxxing/remontada-analysis/main/downloads/Remontada-Lab.zip), pak het zipbestand uit en open `lab.html`.

Met [Messi Vision en Football Multiverse](../../benchmark/VISION.md) rangschik je passopties. Verplaats een verdediger en kijk welke pass nu bovenaan staat. Bekijk een gesimuleerde oefening vanaf het veld in **3D Digital Twin**. Met [Kaoly Football Queries en Camp Nou Orchestra](../../docs/FOOTBALL.md) filter je passes en zet je de Wembleyfinale van 2011 om in 1.059 noten.

[Handleiding voor het lab](../../docs/LAB.md) · [Verstuur alleen de bestanden die je nodig hebt](../../docs/PACKETS.md)

[Vijf schoten op Wembley](../../docs/SHOTS.md) · [Live tracking](../../docs/LIVE.md) · [Snellere selectie](../../docs/PREPARED.md)

## Voetbaltracking · rangschik de ID’s

Een Bundesliga-fragment van drie seconden leverde **37 tijdelijke ID’s** op. Als de software iemand uit het oog verliest, kan die persoon bij terugkeer een nieuw ID krijgen. Welke sporen horen bij elkaar?

**[Bekijk de 37 ID’s in de interactieve demo](https://para-leo-remontada.lithenoodle8.chatgpt.site/ids/)**

Klik op **Start review** om de sporen te vergelijken, te beginnen bij de laagste score. Kies **Below cutoff** om alleen voorstellen onder de drempel te zien. Horen beide sporen bij dezelfde persoon? Kies **Same** (ja), **Different** (nee) of **Unsure** (ik twijfel). Je labels voegen geen ID’s samen.

[Download het interactieve voorbeeld](https://raw.githubusercontent.com/gabe-maxxing/remontada-analysis/main/examples/ids.html) en open `ids.html` lokaal. Bewaar je labels met **Download JSON** vóór je het tabblad sluit. Via **Load JSON** kun je later verdergaan met hetzelfde rapport.

### Waarom negen beelden per ID toch een ander gewicht opleveren

De ID’s `1.24` en `1.47` komen elk in negen beelden voor. Hun gemiddelde informatiewaarde (`information_value`) is respectievelijk **0,230** en **0,135**. Een herhaalde positie voegt weinig toe. Het gewicht van een waarneming hangt af van de beweging ten opzichte van de omliggende beelden, de zichtbaarheid en de afstand tot andere sporen.

Het model combineert die informatie met de dekking, onderbrekingen en beweging om te schatten hoe consequent elke ID dezelfde persoon volgt. De scores voor `identity_weight` zijn **0,765** en **0,077**. Een tweede model vergelijkt het einde van het ene spoor met het begin van het volgende en geeft de koppeling een `selection_score` van **0,942**. De scores zijn ongekalibreerd. De identiteit van de speler is nog niet bevestigd.

Zo maak je de rangschikking in **Kaoly** (`.kao`).

```kao
from remontada.selection import select_ids
import json
from pathlib import Path
let report = json.loads(Path('examples/tracks.json').read_text())
let result = select_ids(report)
for track in result['tracks']:
    if track['id'] in ('1.24', '1.47'):
        show(track['id'], track['information_value'], track['identity_weight'])
for link in result['links']:
    if link['selected']:
        show(link['source'], link['target'], link['selection_score'])
```

Voer de volgende opdrachten uit in de projectmap met Python 3.10 of hoger in een virtuele omgeving. De Kaoly-compiler is privé. Het pakket bevat de originele broncode en de gegenereerde Python-bestanden, zodat je de opdrachten zonder compiler kunt uitvoeren.

```sh
python -m pip install .
remontada rank examples/tracks.json --out my-ranking.json
remontada select examples/tracks.json --out my-selection.json
remontada review examples/tracks.json --out my-review.html
```

Vergelijk je resultaat met [de voorbeeldrangschikking](../../examples/ranking.json). De **SportsMOT-benchmark** is een apart experiment. We laten ByteTrack de gemarkeerde spelers volgen nadat we een deel van de detectiekaders hebben weggelaten of verschoven. Met 15 voetbalfragmenten voor training en 15 voor validatie testen we hoe de rangschikking reageert op gecontroleerde fouten. Voor het voorbeeld met 37 ID’s zijn de spelersidentiteiten niet geverifieerd.

### v0.6 · Als spelers elkaar kruisen

Met shirtgegevens controleert `--hybrid` zowel het uiterlijk als de beweging. Het markeert twijfelgevallen voor controle en gebruikt alleen beweging als er te weinig beeldinformatie is. [Vergelijk de resultaten met volledige en gedeeltelijke shirtgegevens](../../benchmark/HYBRID.md)

### v0.5 · Meer koppelingen terugvinden op SportsMOT

In dezelfde gecontroleerde SportsMOT-validatie vond het optionele model `--recall` **717 van de 740** mogelijke vervolgen terug (**96,89% recall**). Van de 731 geselecteerde koppelingen waren er 14 fout (**98,08% precisie**). Het model vond 205 van de 227 vervolgen die v0.4 had gemist en miste er één die v0.4 wel vond.

In een aparte simulatie met kruisende spelers steeg de recall naar 44,67% en daalde de precisie naar 56,36%. Controleer de voorgestelde koppelingen voor je sporen samenvoegt.

```sh
remontada select examples/tracks.json --recall --out my-recall.json
```

[Vergelijk beide modellen op deze fragmenten](../../benchmark/RECALL.md)

### v0.4 · 96,98% precisie en 69,32% recall op SportsMOT

Op dezelfde 15 validatiefragmenten als in de preprint selecteerde v0.4 met alleen bewegingsgegevens **529 koppelingen**. Daarvan waren er **513 juist** en **16 fout**. Het model vond 513 van de 740 mogelijke vervolgen terug. Over alle fragmenten samen haalden we beide doelen ruimschoots (95% precisie en minstens 25% recall). Bij één bronvideo bleef de precisie onder 95%.

Bij 120 gesimuleerde fragmenten met kruisende spelers haalde de selectie met alle optionele signalen **60,91% precisie en 29,08% recall**. Op basis van die fouten bouwden we een aparte controle voor beweging en shirtkleur. De [resultaten op nieuwe simulaties](../../benchmark/VERIFICATION.md) gelden alleen voor die simulator. De visuele nauwkeurigheid in echte wedstrijden is nog onbekend.

[Selectie in Kaoly](../../src/remontada/selection.kao) · [Alle benchmarks en methodes](../../benchmark/SUITE.md)

#### Eerdere resultaten

**v0.2** · Bij **80% dekking** daalde het aandeel waarnemingen dat bij een andere persoon hoorde dan de meest voorkomende persoon binnen elke ID van **6,82% naar 4,25%** ten opzichte van sorteren op lengte. Van de 775 voorgestelde koppelingen waren er 653 juist en 122 fout.

**v0.3** · Met de drempel uit de trainingsfragmenten kwamen **376 van de 775** koppelingen uit de validatie op de controlelijst. Daar zaten **92 van de 122 fouten** en 284 juiste koppelingen tussen. De overige 30 fouten bleven buiten beeld.

[Broncode van de rangschikking](../../src/remontada/identity.kao) · [Engelstalige preprint](../../paper/identity.pdf) · [Benchmark herhalen](../../benchmark/README.md) · [SportsMOT van Cui en collega’s](https://github.com/MCG-NJU/SportsMOT) (CC BY-NC 4.0)

## Para Leo · 97 passes, 97 noten

Op Wembley ontvingen in 2011 elf ploegmaats een pass van Messi. In de compositie heeft elk van hen een eigen klank. De tweede illustratie toont de twee assists die Messi met links gaf aan David Villa in de Clásico die Barça met 5–0 won.

<img width="20%" alt="Messi houdt zijn shirt met nummer 10 omhoog op 23 april 2017." src="https://github.com/user-attachments/assets/92e1fbe9-ebe8-411e-9b68-d05df38dee4d" />
<a href="https://para-leo-remontada.lithenoodle8.chatgpt.site"><img width="38%" src="../../examples/para-leo/para-leo.png" alt="Para Leo, een plaat met 97 gekleurde markeringen voor de geslaagde passes van Messi."></a>
<a href="../../examples/para-leo/antes-del-gol.svg"><img width="38%" src="../../examples/para-leo/antes-del-gol.png" alt="Twee passes van Messi naar Villa in de Clásico van 2010."></a>

[Spaanse opdracht aan Messi](../../examples/para-leo/) · [Wembley-onderzoek](../../WEMBLEY.md) · [MP4, MP3, MIDI en illustraties](../../downloads/README.md) · [Kaoly-broncode](../../src/remontada/)

### Para Leo · De laatste 46 noten

Ik heb deze verticale montage van 20,5 seconden voorbereid met Kaoly, Pillow en FFmpeg. De prompt hieronder staat klaar om in Compound op de Mac te plakken. De afwerking in Compound moet nog gebeuren.

**[Bekijk de video en kopieer de prompt](https://para-leo-remontada.lithenoodle8.chatgpt.site/compound/)** · [Download de voorbereide MP4](https://raw.githubusercontent.com/gabe-maxxing/remontada-analysis/main/examples/compound/para-leo-vertical.mp4) · [Voorbereiding en credits](../../examples/compound/) · [Promptbestand](../../examples/compound/prompt.txt) · [Montagepakket voor Compound](https://raw.githubusercontent.com/gabe-maxxing/remontada-analysis/main/downloads/Para-Leo-Compound.zip)

<details>
<summary>Kopieer de prompt voor Compound</summary>

```text
Finish para-leo-vertical.mp4 as a 9:16 tribute to Leo Messi in the style of a printed record sleeve. Warm the paper slightly, add a faint print texture to the blank margins and keep the navy disc crisp. Preserve all 615 frames in order, the pass colours, names, credits and original stereo mix in sync. Hold the existing “Gràcies, Leo.” ending. Add no footage, captions, logos, voice or music. Export 20.5 seconds at 1080 × 1920, 30 fps, H.264 with stereo AAC.
```

</details>

Editing workflow inspired by [Compound](https://compound.mov/).

### Teken een pass in Python

Na installatie kun je één tekening als SVG en PNG exporteren.

```python
from remontada import Scene

scene = Scene(600, 400, '#101f3a')
scene.line(60, 315, 500, 94, '#ffcc67', 7).circle(60, 315, 14, '#8ce1cc')
scene.text(42, 72, 'La zurda del 10', 34, '#fcf1d9')
scene.save('pass.svg').save('pass.png', scale=2)
```

Bekijk de [handleiding van de bibliotheek](../../LIBRARY.md) voor voorbeelden met Pillow, FFmpeg en muziek.

## Verken de wedstrijden

| Barcelona 5–0 Real Madrid · vierde goal | Videotracking · afzonderlijk Bundesliga-fragment |
| --- | --- |
| ![Laatste pass van Messi naar Villa in goud](../../examples/goal-4.png) | ![Geschatte voetposities en korte sporen op het veld](../../examples/pitch.png) |
| [1–0](../../examples/goal-1.png) · [2–0](../../examples/goal-2.png) · [3–0](../../examples/goal-3.png) · [4–0](../../examples/goal-4.png) · [5–0](../../examples/goal-5.png) | [Waarnemingen](../../examples/tracks.json) · [IJkpunten](../../sample.json) |

[Architectuur en techstack](../../ARCHITECTUUR.md) · [Voetbalskill](../../SKILL.md) · [Videotracking](../../trace.kao) · [Wedstrijdanalyse](../../barca.kao)

### Begin met de veldkaart

Voer deze opdrachten uit in de hoofdmap van het project. De kaart en het tactiekbord hebben naast de standaardbibliotheek van Python alleen Pillow nodig. Getest op Linux met Python 3.12 en DejaVu Sans Bold. Op Debian en Ubuntu zit dat lettertype in `fonts-dejavu-core`.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install Pillow==13.0.0
python generated/map.py
```

Open `pitch.png`. Met `FRAME=39 python generated/map.py` kies je een ander beeld uit de 75 voorbeeldframes.

### Barça-tactiekbord

Lees de [StatsBomb-voorwaarden](https://github.com/hudl/open-data/blob/master/LICENSE.pdf) voor je de data ophaalt. De download controleert de SHA-256 van vier bestanden en stopt bij een afwijking.

```sh
python generated/data.py
python generated/barca.py
python generated/board.py
python generated/check.py
```

Open `Barca.html` in een lokale browser. Kies de Clásico van 2010 of de Champions League-finale van 2011. Volg de bal met de schuifregelaar en klik bij het schot op een speler. Deze posities komen uit de wedstrijdregistraties. De videotracking draait afzonderlijk.

### Analyseer je eigen fragment

Installeer FFmpeg met libx264 en de juiste versie van [PyTorch en torchvision](https://pytorch.org/get-started/locally/) voor je hardware. De CPU-test gebruikte torch 2.15.0 en torchvision 0.29.2. Neem een fragment met een constante beeldsnelheid. De eerste keer kan de software de gewichten voor YOLO11n downloaden. Laat `MODEL` naar een vertrouwd lokaal bestand verwijzen om die download over te slaan.

```sh
python -m pip install -r requirements.txt
CLIP=/path/to/attack.mp4 FRAMES=150 python generated/trace.py
```

Bewaar eerdere resultaten voor je het script opnieuw uitvoert. Het schrijft een stille `review.mp4` en `tracks.json` in de werkmap. ID’s gelden binnen één camerashot. Ook scheidsrechters kunnen een ID krijgen. De software markeert mogelijke balposities. Voor de ploeg, spelersnaam, het balbezit en de koppeling met de wedstrijdklok zijn aanvullende gegevens nodig.

Voeg `--enrich` toe aan `generated/trace.py` om camerabeweging te compenseren, shirtkleuren te beschrijven, shirts voorlopig te groeperen en overlap te schatten. De [feedbackmodule](../../src/remontada/feedback.kao) leert uit je antwoorden **Same** en **Different** om twijfelgevallen eerst te tonen. De selectie blijft ongewijzigd.

Voor een **veldprojectie** geef je per ijkbeeld minstens vier overeenkomstige punten op. Spreid ze over het veld en vermijd punten op één rechte lijn. Koppel de beeldpixels na schaling naar 960 pixels breed aan de afstanden in meters vanaf de linkerbovenhoek van een veld van 105 × 68 meter. De meegeleverde `sample.json` geldt alleen voor het Roboflow-fragment. Zet in `CUTS` het eerste framenummer van elk nieuw shot. De telling begint bij nul. Kalibreer opnieuw na iedere camerawissel en controleer of de projectie verschuift of spelers van ID wisselen.

```sh
CLIP=/path/to/attack.mp4 PITCH=pitch.json CUTS='[80]' FRAMES=150 python generated/trace.py
TRACKS=tracks.json FRAME=40 python generated/map.py
```

### Werken met Kaoly

De bestanden in `generated/` zijn de uitvoer van Kaoly 1.2.0. Bewerk de bijbehorende `.kao`-bronnen in de hoofdmap. Met toegang tot de compiler kun je `kaoly run <naam>.kao` gebruiken met dezelfde omgevingsvariabelen. Kies bij het compileren een vrije bestandsnaam, want de compiler maakt alleen nieuwe bestanden aan.

```sh
kaoly run map.kao
kaoly build map.kao -o /tmp/remontada-map.py
diff generated/map.py /tmp/remontada-map.py
```

## Verificatie en bronnen

- De [controles](../../check.kao) omvatten vijf kaarten, negen goals, de veldprojectie en de opgeslagen waarnemingen. Voer Python uit zonder optimalisatie, zodat de assertions actief blijven.
- Het [Roboflow Sports-voorbeeld](https://github.com/roboflow/sports/blob/main/examples/soccer/setup.sh) gebruikt de eerste 75 frames van `2e57b9_0.mp4` bij 25 fps. Met `PITCH=sample.json FRAMES=75` registreerde de tracker 1.339 waarnemingen van zichtbare personen. Een persoon kan in veel frames voorkomen. De nauwkeurigheid vergt een afzonderlijke evaluatie.
- De gegevens van wedstrijden 69299 en 18236 komen van [StatsBomb Open Data](https://github.com/hudl/open-data). Gebruik de analyses uitsluitend voor niet-commerciële doeleinden, behoud het [logo](https://github.com/hudl/open-data/tree/master/img) en volg de datavoorwaarden. Bewaar de gedownloade JSON-bestanden en het HTML-bord met ingebedde data lokaal.
- Wedstrijdbeelden, de gewichten van de YOLO-detector en de Kaoly-compiler zijn niet meegeleverd. Controleer de [Ultralytics-licentie](https://www.ultralytics.com/license) en de rechten op je beelden voor hergebruik.

<img src="../../assets/statsbomb.png" width="210" alt="StatsBomb">
