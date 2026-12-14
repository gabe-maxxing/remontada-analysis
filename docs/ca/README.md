# Kaoly (.kao) · Remontada Analysis

[![Desenvolupat en Kaoly](../../assets/kaoly.svg)](../../KAOLY.md)

[English](../../README.md) · [Español](../es/README.md) · [Català](README.md) · [简体中文](../zh-CN/README.md) · [Français](../fr/README.md) · [Nederlands](../nl/README.md)

> Soc en Gabriel. He creat aquest projecte amb **Kaoly**, el meu propi llenguatge de programació. **Vols provar .kao?** [Explica’m què hi faries](https://github.com/gabe-maxxing/remontada-analysis/issues/new?title=I%27d%20like%20to%20try%20Kaoly&body=I%27d%20use%20Kaoly%20for%20). Amb una frase n’hi ha prou.

*Cada passada, una nota.* Escolta les 97 passades que Messi va completar a Wembley, ressegueix la jugada que va deixar Villa sol davant del porter en el 4–0 o descobreix què passa quan un sistema de seguiment perd de vista un jugador.

[Escolta Para Leo](https://para-leo-remontada.lithenoodle8.chatgpt.site) · [Descarrega la versió 0.8.0](https://github.com/gabe-maxxing/remontada-analysis/releases/tag/v0.8.0) · [Guia de Kaoly](../../KAOLY.md) · [Biblioteca de Python](../../LIBRARY.md)

## Llenguatge i tecnologies

| Llenguatge de programació | [**Kaoly (`.kao`)**](../../KAOLY.md) |
| --- | --- |
| Entorn d’execució | Python 3 |
| Seguiment de jugadors | YOLO11n · ByteTrack |
| So i música | NumPy · MIDI |
| Gràfics i vídeo | Pillow · SVG · FFmpeg |

## Messi 10 · segueix un jugador

**[Descarrega Messi 10](https://raw.githubusercontent.com/gabe-maxxing/remontada-analysis/main/downloads/Messi-10.zip)**, descomprimeix el fitxer i obre `follow.html`. Segueix l’ID `1.10` o qualsevol altre en una simulació amb jugadors anònims. La fletxa blanca indica qui podria controlar la pilota.

Un cop instal·lada l’eina de línia d’ordres, [obre un fitxer .messi](../../docs/MESSI.md) des de l’arrel del repositori.

```sh
remontada follow examples/drill.messi --player 1.10 --out follow.html
```

[Calibra les dues equipacions](../../docs/SHIRTREF.md) amb el vídeo original. [Les quatre paletes de contrast](../../docs/KITVIEW.md) només canvien la visualització. Posa el vídeo en pausa per [marcar la pilota a mà](../../docs/SEEDBALL.md), [revisar el possible control](../../docs/TOUCH.md) o examinar les [trajectòries comprimides](../../docs/ROUTES.md).

[Les proves de seguiment](../../benchmark/ID-GAPS.md) expliquen com HOTA combina detecció i seguiment i com IDF1 mesura si cada jugador conserva l’ID correcte. [Guia de Claude Code](../../CLAUDE.md)

## Cinc experiments en Kaoly

[Descarrega el laboratori sense connexió](https://raw.githubusercontent.com/gabe-maxxing/remontada-analysis/main/downloads/Remontada-Lab.zip), descomprimeix el fitxer i obre `lab.html`.

Amb [Messi Vision i Football Multiverse](../../benchmark/VISION.md) pots comparar opcions de passada, moure un defensa i veure com canvia l’ordre de preferència. Explora un exercici simulat arran de gespa amb **3D Digital Twin**. Fes servir [Kaoly Football Queries i Camp Nou Orchestra](../../docs/FOOTBALL.md) per filtrar passades i convertir la final de Wembley del 2011 en 1.059 notes.

[Guia del laboratori](../../docs/LAB.md) · [Envia només els fitxers que necessites](../../docs/PACKETS.md)

[Cinc xuts a Wembley](../../docs/SHOTS.md) · [Seguiment en directe](../../docs/LIVE.md) · [Selecció més ràpida](../../docs/PREPARED.md)

## Seguiment de futbolistes · com ordenar els identificadors

En tres segons de vídeo de la Bundesliga, el sistema va assignar **37 identificadors temporals**. Si perd de vista algú, li pot assignar un altre ID quan reapareix. Quines trajectòries corresponen a la mateixa persona?

**[Explora els 37 identificadors en línia](https://para-leo-remontada.lithenoodle8.chatgpt.site/ids/)**

Prem **Start review** per comparar les trajectòries, començant per la proposta amb la puntuació més baixa. Amb **Below cutoff** veuràs només les propostes per sota del llindar. Les dues trajectòries corresponen a la mateixa persona? Tria **Same** (sí), **Different** (no) o **Unsure** (en dubto). Les etiquetes no fusionen els ID.

[Descarrega l’exemple interactiu](https://raw.githubusercontent.com/gabe-maxxing/remontada-analysis/main/examples/ids.html) i obre `ids.html` a l’ordinador. Desa les etiquetes amb **Download JSON** abans de tancar la pestanya. Per reprendre la revisió del mateix informe, prem **Load JSON**.

### Per què nou fotogrames poden tenir pesos diferents

Els ID `1.24` i `1.47` apareixen en nou fotogrames cadascun. El valor mitjà d’informació (`information_value`) és **0,230** i **0,135**, respectivament. Repetir una posició aporta poca informació. El pes de cada observació depèn del moviment entre fotogrames, la visibilitat i la proximitat d’altres trajectòries.

El model combina aquestes dades amb la cobertura, les interrupcions i el moviment per estimar fins a quin punt cada ID segueix la mateixa persona. Els valors d’`identity_weight` són **0,765** i **0,077**. Un altre model compara el final d’una trajectòria amb l’inici de la següent i assigna a la unió un `selection_score` de **0,942**. Les puntuacions no estan calibrades. La identitat del jugador encara no s’ha verificat.

Així s’obté la classificació en **Kaoly** (`.kao`).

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

Per provar-ho en una còpia local del repositori, fes servir Python 3.10 o posterior en un entorn virtual. El compilador de Kaoly és privat. El paquet inclou el codi font original i el codi Python generat, de manera que pots executar aquestes ordres sense el compilador.

```sh
python -m pip install .
remontada rank examples/tracks.json --out my-ranking.json
remontada select examples/tracks.json --out my-selection.json
remontada review examples/tracks.json --out my-review.html
```

Compara el resultat amb [la classificació d’exemple](../../examples/ranking.json). L’**avaluació amb SportsMOT** és un experiment independent. A partir de les anotacions, s’eliminen alguns dels requadres que delimiten els jugadors i se’n desplacen d’altres abans de passar la seqüència a ByteTrack. Es fan servir 15 clips de futbol per a l’entrenament i 15 més per a la validació. Així s’estudia com respon la classificació a errors controlats. En l’exemple dels 37 ID no s’ha verificat a quin jugador correspon cadascun.

### v0.6 · Quan els jugadors es creuen

Si hi ha dades de les samarretes, `--hybrid` compara l’aspecte i el moviment. Marca les coincidències dubtoses per revisar-les i només fa servir el moviment quan falten dades visuals. [Compara les dades completes i parcials de les samarretes](../../benchmark/HYBRID.md)

### v0.5 · Més unions recuperades a SportsMOT

En la mateixa simulació controlada de validació amb SportsMOT, el model opcional `--recall` va recuperar **717 de les 740** continuacions possibles (**96,89 % de sensibilitat**). De les 731 unions seleccionades, 14 van ser errònies (**98,08 % de precisió**). El model va recuperar 205 de les 227 continuacions que la versió 0.4 havia passat per alt i en va ometre una que aquella versió sí que havia detectat.

En una simulació separada amb jugadors que es creuen, la sensibilitat va pujar al 44,67 % i la precisió va baixar al 56,36 %. Revisa els enllaços proposats abans d’unir trajectòries.

```sh
remontada select examples/tracks.json --recall --out my-recall.json
```

[Compara els dos models en aquesta simulació](../../benchmark/RECALL.md)

### v0.4 · 96,98 % de precisió i 69,32 % de sensibilitat a SportsMOT

Amb dades exclusivament de moviment, la versió 0.4 va seleccionar **529 unions** en els mateixos 15 clips de validació de la prepublicació. Hi va haver **513 encerts** i **16 errors**. El selector va detectar 513 de les 740 continuacions possibles. En conjunt es van superar tots dos objectius (95 % de precisió i almenys un 25 % de sensibilitat). En un dels vídeos d’origen, la precisió va quedar per sota del 95 %.

En una altra prova amb 120 clips sintètics de jugadors que es creuen, el selector amb tots els senyals opcionals va assolir un **60,91 % de precisió i un 29,08 % de sensibilitat**. Després de veure aquests errors, vam desenvolupar una comprovació opcional del moviment i la samarreta. Els [resultats amb noves simulacions](../../benchmark/VERIFICATION.md) només descriuen aquest generador. Encara cal mesurar la precisió visual en partits reals.

[Selector en Kaoly](../../src/remontada/selection.kao) · [Totes les avaluacions i els mètodes](../../benchmark/SUITE.md)

#### Resultats anteriors

**v0.2** · En conservar el **80 % de les observacions**, la proporció que corresponia a una persona diferent de la més freqüent de cada identificador va baixar del **6,82 % al 4,25 %** en comparació amb la classificació per durada. De les 775 unions proposades, 653 van ser correctes i 122 errònies.

**v0.3** · Vam fixar el llindar amb els clips d’entrenament. En la validació, van quedar **376 de les 775** unions per revisar, entre les quals hi havia **92 de les 122 unions errònies** i 284 de correctes. Les altres 30 unions errònies van quedar fora de la llista.

[Codi de la classificació](../../src/remontada/identity.kao) · [Prepublicació en anglès](../../paper/identity.pdf) · [Reprodueix l’avaluació](../../benchmark/README.md) · [SportsMOT, de Cui i col·laboradors](https://github.com/MCG-NJU/SportsMOT) (CC BY-NC 4.0)

## Para Leo · 97 passades, 97 notes

A Wembley, el 2011, onze companys van rebre passades de Messi. Cadascun té un timbre propi a la partitura. La segona làmina ressegueix les dues assistències que Messi va fer amb l’esquerra a David Villa al clàssic del 5–0.

<img width="20%" alt="Messi aixeca la samarreta amb el 10 el 23 d’abril del 2017." src="https://github.com/user-attachments/assets/92e1fbe9-ebe8-411e-9b68-d05df38dee4d" />
<a href="https://para-leo-remontada.lithenoodle8.chatgpt.site"><img width="38%" src="../../examples/para-leo/para-leo.png" alt="Para Leo, un disc amb 97 marques de colors que representen les passades que va completar Messi."></a>
<a href="../../examples/para-leo/antes-del-gol.svg"><img width="38%" src="../../examples/para-leo/antes-del-gol.png" alt="Dues passades de Messi a Villa al clàssic del 2010."></a>

[Dedicatòria en castellà](../../examples/para-leo/) · [Estudi de la final de Wembley](../../WEMBLEY.md) · [MP4, MP3, MIDI i làmines](../../downloads/README.md) · [Codi font en Kaoly](../../src/remontada/)

### Para Leo · Les últimes 46 notes

He preparat aquest tall vertical de 20,5 segons amb Kaoly, Pillow i FFmpeg. He deixat a punt la instrucció següent per fer l’acabat final amb Compound per a Mac. Aquest pas encara està pendent.

**[Mira el vídeo i copia el prompt](https://para-leo-remontada.lithenoodle8.chatgpt.site/compound/)** · [Descarrega l’MP4 de partida](https://raw.githubusercontent.com/gabe-maxxing/remontada-analysis/main/examples/compound/para-leo-vertical.mp4) · [Preparació i crèdits](../../examples/compound/) · [Fitxer d’instruccions](../../examples/compound/prompt.txt) · [Paquet de muntatge per a Compound](https://raw.githubusercontent.com/gabe-maxxing/remontada-analysis/main/downloads/Para-Leo-Compound.zip)

<details>
<summary>Copia la instrucció per a Compound</summary>

```text
Finish para-leo-vertical.mp4 as a 9:16 tribute to Leo Messi in the style of a printed record sleeve. Warm the paper slightly, add a faint print texture to the blank margins and keep the navy disc crisp. Preserve all 615 frames in order, the pass colours, names, credits and original stereo mix in sync. Hold the existing “Gràcies, Leo.” ending. Add no footage, captions, logos, voice or music. Export 20.5 seconds at 1080 × 1920, 30 fps, H.264 with stereo AAC.
```

</details>

Editing workflow inspired by [Compound](https://compound.mov/).

### Dibuixa una passada en Python

Un cop instal·lada la biblioteca, dibuixa una escena i exporta-la en dos formats, SVG i PNG.

```python
from remontada import Scene

scene = Scene(600, 400, '#101f3a')
scene.line(60, 315, 500, 94, '#ffcc67', 7).circle(60, 315, 14, '#8ce1cc')
scene.text(42, 72, 'La zurda del 10', 34, '#fcf1d9')
scene.save('pass.svg').save('pass.png', scale=2)
```

A la [guia de la biblioteca](../../LIBRARY.md) trobaràs exemples d’ús de Pillow i FFmpeg, a més d’exemples musicals.

## Explora els partits

| Barcelona 5–0 Reial Madrid · quart gol | Seguiment en vídeo · clip independent de la Bundesliga |
| --- | --- |
| ![Última passada de Messi a Villa, en daurat](../../examples/goal-4.png) | ![Posicions estimades dels peus i trams curts de les trajectòries sobre el camp](../../examples/pitch.png) |
| [1–0](../../examples/goal-1.png) · [2–0](../../examples/goal-2.png) · [3–0](../../examples/goal-3.png) · [4–0](../../examples/goal-4.png) · [5–0](../../examples/goal-5.png) | [Observacions](../../examples/tracks.json) · [Punts de calibratge](../../sample.json) |

[Arquitectura i tecnologies](../../ARCHITECTUUR.md) · [Guia d’anàlisi de futbol](../../SKILL.md) · [Seguiment en vídeo](../../trace.kao) · [Anàlisi de partits](../../barca.kao)

### Comença pel mapa del camp

Executa aquestes ordres des de l’arrel del repositori. Per al mapa i la pissarra tàctica només cal Pillow, a més de la biblioteca estàndard de Python. S’han provat en Linux amb Python 3.12 i el tipus de lletra DejaVu Sans Bold, disponible al paquet `fonts-dejavu-core` de Debian i Ubuntu.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install Pillow==13.0.0
python generated/map.py
```

Obre `pitch.png`. Per examinar un altre dels 75 fotogrames de la mostra, prova amb `FRAME=39 python generated/map.py`.

### Pissarra tàctica del Barça

Llegeix les [condicions de StatsBomb](https://github.com/hudl/open-data/blob/master/LICENSE.pdf) abans de descarregar les dades. El programa de descàrrega comprova quatre sumes de verificació SHA-256 i s’atura si alguna no coincideix.

```sh
python generated/data.py
python generated/barca.py
python generated/board.py
python generated/check.py
```

Obre `Barca.html` al navegador de l’ordinador. Tria el clàssic del 2010 o la final de la Lliga de Campions del 2011. Mou el control lliscant per seguir la pilota i selecciona un jugador en el moment de la rematada. Les posicions provenen de les accions registrades durant el partit. El seguiment en vídeo funciona per separat.

### Analitza el teu propi vídeo

Instal·la FFmpeg amb libx264 i les versions de [PyTorch i torchvision](https://pytorch.org/get-started/locally/) adequades per al teu equip. Per a la prova amb CPU es van fer servir torch 2.15.0 i torchvision 0.29.2. Fes servir un vídeo amb una freqüència de fotogrames constant. La primera vegada, el programa pot descarregar els pesos de YOLO11n. Per evitar la descàrrega, indica a `MODEL` el camí d’un fitxer local de confiança.

```sh
python -m pip install -r requirements.txt
CLIP=/path/to/attack.mp4 FRAMES=150 python generated/trace.py
```

Desa els resultats anteriors abans de tornar a executar el programa. Al directori de treball hi trobaràs un vídeo sense so, `review.mp4`, i el fitxer `tracks.json`. Cada ID només és vàlid dins d’un mateix pla i també pot correspondre a un àrbitre. Les deteccions de la pilota són provisionals. Per determinar els equips, els noms dels jugadors i la possessió, i per sincronitzar les dades amb el rellotge del partit, calen altres fonts.

Afegeix `--enrich` a `generated/trace.py` per compensar el moviment de la càmera, extreure descriptors del color de les samarretes, agrupar-les provisionalment i estimar els solapaments. El [mòdul d’aprenentatge](../../src/remontada/feedback.kao) fa servir les respostes **Same** i **Different** per donar prioritat als casos dubtosos en la revisió. La selecció es manté intacta.

Per **projectar les posicions sobre el camp**, indica almenys quatre parells de punts per fotograma de calibratge. Reparteix-los per tot el camp i evita que estiguin alineats. A cada posició en píxels de la imatge ajustada a 960 px d’amplada li correspon una posició en metres mesurada des del vèrtex superior esquerre d’un camp de 105 × 68 m. El fitxer `sample.json` inclòs només serveix per al clip de Roboflow. A `CUTS`, indica el primer fotograma de cada pla nou, comptant a partir de zero. Torna a calibrar el sistema després de cada tall i comprova si la projecció es desvia o si canvien els ID.

```sh
CLIP=/path/to/attack.mp4 PITCH=pitch.json CUTS='[80]' FRAMES=150 python generated/trace.py
TRACKS=tracks.json FRAME=40 python generated/map.py
```

### Treballa amb Kaoly

Kaoly 1.2.0 ha generat els fitxers de `generated/`. Per fer-hi canvis, edita els fitxers font `.kao` corresponents a l’arrel del projecte. Si tens accés al compilador, fes servir `kaoly run <name>.kao` amb les mateixes variables d’entorn. Quan compilis, tria un camí de sortida nou perquè el compilador només crea fitxers nous.

```sh
kaoly run map.kao
kaoly build map.kao -o /tmp/remontada-map.py
diff generated/map.py /tmp/remontada-map.py
```

## Verificació i crèdits

- Les [comprovacions](../../check.kao) abasten cinc mapes, nou gols, la projecció sobre el camp i les observacions registrades. Executa Python sense optimitzacions perquè les instruccions `assert` es mantinguin actives.
- La [mostra de Roboflow Sports](https://github.com/roboflow/sports/blob/main/examples/soccer/setup.sh) fa servir els primers 75 fotogrames de `2e57b9_0.mp4` a 25 fotogrames per segon. Amb `PITCH=sample.json FRAMES=75`, el sistema va registrar 1.339 observacions de persones visibles. Una mateixa persona pot aparèixer en molts fotogrames. Cal avaluar la precisió per separat.
- Les dades dels partits 69299 i 18236 provenen de [StatsBomb Open Data](https://github.com/hudl/open-data). Limita les anàlisis a fins no comercials, conserva el [logotip](https://github.com/hudl/open-data/tree/master/img) i respecta les condicions d’ús de les dades. Desa els fitxers JSON descarregats i la pissarra HTML amb les dades incorporades només al teu equip.
- El repositori exclou les gravacions dels partits, els pesos del detector YOLO i el compilador de Kaoly. Abans de reutilitzar el material, revisa la [llicència d’Ultralytics](https://www.ultralytics.com/license) i els teus drets sobre les imatges.

<img src="../../assets/statsbomb.png" width="210" alt="StatsBomb">
