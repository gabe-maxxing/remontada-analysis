# Remontada Analysis

**[Listen to Para Leo](https://para-leo-remontada.lithenoodle8.chatgpt.site)** · [Python library](LIBRARY.md) · [Download MP4, MP3, MIDI and artwork](https://github.com/gabe-maxxing/remontada-analysis/releases/tag/v0.1.1) · [Wembley research](WEMBLEY.md)

<img width="736" height="1308" alt="image" src="https://github.com/user-attachments/assets/92e1fbe9-ebe8-411e-9b68-d05df38dee4d" />

Editing workflow inspired by [Compound](https://compound.mov/).

**Leo, vos jugás. Yo lo escucho así.** Each of Messi’s 97 completed passes at Wembley becomes a note. Eleven teammates give the melody eleven different sounds. The flip side shows two left-footed assists for David Villa in the 5–0 Clásico.

<a href="https://para-leo-remontada.lithenoodle8.chatgpt.site"><img width="48%" src="examples/para-leo/para-leo.png" alt="Para Leo. A record with 97 coloured marks for Messi’s 97 completed passes."></a>
<a href="examples/para-leo/antes-del-gol.svg"><img width="48%" src="examples/para-leo/antes-del-gol.png" alt="Two assists from Messi to Villa in the 2010 Clásico."></a>

[La dedicatoria en español](examples/para-leo/) · [Kaoly source](src/remontada/) · [StatsBomb Open Data](https://github.com/hudl/open-data)

## Python quick start

From a checkout, run `python -m pip install .`. The wheel includes Kaoly source and its generated Python modules. Use the same scene for SVG and Pillow.

```python
from remontada import Scene

scene = Scene(600, 400, '#101f3a')
scene.line(60, 315, 500, 94, '#ffcc67', 7).circle(60, 315, 14, '#8ce1cc')
scene.text(42, 72, 'La zurda del 10', 34, '#fcf1d9')
scene.save('pass.svg').save('pass.png', scale=2)
```

[Installation, FFmpeg and music examples](LIBRARY.md) · [Tactical board and tracking](#lokaal-starten)

## De wedstrijden

Hoe zet Messi Villa vrij voor de 4–0? Volg de passes op een interactief veld of analyseer een eigen clip met persoonsdetectie, korte loopsporen en een gekalibreerde minikaart. De analyse is geschreven in **Kaoly 1.2** (`.kao`). Een meegeleverde Python-build werkt zonder de Kaoly-compiler.

| Barcelona 5–0 Real Madrid · vierde goal | Videotracking · afzonderlijk Bundesliga-fragment |
| --- | --- |
| ![Laatste pass van Messi naar Villa in goud](examples/goal-4.png) | ![Geschatte voetpunten en korte sporen op het veld](examples/pitch.png) |
| [1–0](examples/goal-1.png) · [2–0](examples/goal-2.png) · [3–0](examples/goal-3.png) · [4–0](examples/goal-4.png) · [5–0](examples/goal-5.png) | [Voorbeeldmetingen](examples/tracks.json) · [IJkpunten](sample.json) |

[Architectuur en techstack](ARCHITECTUUR.md) · [Voetbalskill](SKILL.md) · [Videotracking](trace.kao) · [Wedstrijdanalyse](barca.kao)

## Lokaal starten

Voer de opdrachten uit in de projectmap. Getest op Linux met Python 3.12 en DejaVu Sans Bold. Voor kaartweergave en het tactiekbord volstaat Pillow naast de standaardbibliotheek. Op Debian en Ubuntu levert het pakket `fonts-dejavu-core` het lettertype.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install Pillow==13.0.0
python generated/map.py
```

Open `pitch.png` voor de voorbeeldprojectie. Je kunt met `FRAME=39 python generated/map.py` een ander frame uit de 75 voorbeeldframes kiezen.

### Barça-tactiekbord

Lees de [StatsBomb-voorwaarden](https://github.com/hudl/open-data/blob/master/LICENSE.pdf) voor je de data ophaalt. De download controleert de SHA-256 van vier bestanden en stopt bij een afwijking.

```sh
python generated/data.py
python generated/barca.py
python generated/board.py
python generated/check.py
```

Open `Barca.html` lokaal in een browser. Kies El Clásico van 2010 of de Champions League-finale van 2011. De schuifregelaar doorloopt de balacties. Bij het schot kun je op geregistreerde spelers klikken. De kaarten en het bord komen uit wedstrijdregistraties. De videotracking is apart getest.

### Eigen video

Installeer FFmpeg met libx264, [PyTorch en torchvision](https://pytorch.org/get-started/locally/) voor je hardware en de pakketten hieronder. De CPU-test gebruikte torch 2.15.0 en torchvision 0.29.2. Gebruik een clip met constante beeldsnelheid. De eerste run kan de YOLO11n-gewichten downloaden. Wijs `MODEL` naar een vertrouwd lokaal bestand om dit te vermijden.

```sh
python -m pip install -r requirements.txt
CLIP=/pad/naar/aanval.mp4 FRAMES=150 python generated/trace.py
```

Dit schrijft een stille `review.mp4` en `tracks.json` in de werkmap. Bewaar eerdere resultaten voor je opnieuw draait. De ID’s verwijzen naar personen binnen één segment. Ook scheidsrechters kunnen een ID krijgen. Balwaarnemingen zijn kandidaten. Teamherkenning, spelersnamen, automatisch balbezit en een koppeling met de wedstrijdklok ontbreken.

**Veldprojectie** vereist je eigen ijkpunten. Gebruik per frame-index twee lijsten met minstens vier overeenkomstige punten, verspreid over het veld en buiten één rechte lijn. Eerst komen beeldpixels na schaling naar 960 px breed, daarna meters vanaf linksboven op een veld van 105 × 68 m. Het voorbeeld `sample.json` hoort uitsluitend bij de Roboflow-clip. `CUTS` geeft de eerste frame-index van elk nieuw shot vanaf nul. Na een camerawissel zijn opnieuw ijkpunten nodig. Controleer drift en foutieve ID-wissels visueel.

```sh
CLIP=/pad/naar/aanval.mp4 PITCH=veld.json CUTS='[80]' FRAMES=150 python generated/trace.py
TRACKS=tracks.json FRAME=40 python generated/map.py
```

### Kaoly gebruiken

De bestanden in `generated/` zijn de ongewijzigde uitvoer van Kaoly 1.2.0. Bewerk de bronbestanden in de projectmap. Met de compiler geïnstalleerd kun je elk analysecommando hierboven vervangen door `kaoly run <naam>.kao` met dezelfde omgevingsvariabelen. De compiler schrijft alleen naar nieuwe bestanden.

```sh
kaoly run map.kao
kaoly build map.kao -o /tmp/remontada-map.py
diff generated/map.py /tmp/remontada-map.py
```

## Verificatie en bronnen

- `check.kao` controleert de vijf kaarten, de negen goals, de veldprojectie en de opgeslagen observaties. De controles gebruiken assertions. Draai zonder Python-optimalisatie.
- De videotest gebruikt de eerste 75 frames van [Roboflow Sports · 2e57b9_0.mp4](https://github.com/roboflow/sports/blob/main/examples/soccer/setup.sh), 25 fps. Met `PITCH=sample.json FRAMES=75` leverde dit 1.339 zichtbare persoonswaarnemingen op. Een persoon kan in veel frames meetellen. De meting is geen nauwkeurigheidsscore.
- De Barça-analyses gebruiken [StatsBomb Open Data](https://github.com/hudl/open-data) voor wedstrijden 69299 en 18236. Het [logo](https://github.com/hudl/open-data/tree/master/img) dient voor bronvermelding. Gebruik de data en afgeleide analyses alleen volgens de voorwaarden, waaronder de beperking op commercieel gebruik. Houd de lokale JSON-bestanden en het gegenereerde HTML-bestand met ingebedde data buiten de distributie.
- De repo bevat geen wedstrijdbeelden, modelgewichten of Kaoly-compiler. Controleer de [Ultralytics-licentie](https://www.ultralytics.com/license) en de rechten op eigen beeldmateriaal vóór verder gebruik.

<img src="assets/statsbomb.png" width="210" alt="StatsBomb">
