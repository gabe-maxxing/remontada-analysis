# Kaoly (.kao) · Remontada Analysis

[![Built in Kaoly](assets/kaoly.svg)](KAOLY.md)

[English](README.md) · [Español](docs/es/README.md) · [Català](docs/ca/README.md) · [简体中文](docs/zh-CN/README.md) · [Français](docs/fr/README.md) · [Nederlands](docs/nl/README.md)

> I’m Gabriel. I built this project in **Kaoly**, my own programming language. **Want to try .kao?** [Tell me what you’d build](https://github.com/gabe-maxxing/remontada-analysis/issues/new?title=I%27d%20like%20to%20try%20Kaoly&body=I%27d%20use%20Kaoly%20for%20). One sentence is enough.

*Cada passada, una nota.* Hear Messi’s 97 completed passes at Wembley, trace the move that put Villa through for 4–0, or inspect what happens when a football tracker loses a player.

[Listen to Para Leo](https://para-leo-remontada.lithenoodle8.chatgpt.site) · [Download v0.3.0](https://github.com/gabe-maxxing/remontada-analysis/releases/tag/v0.3.0) · [Kaoly guide](KAOLY.md) · [Python library](LIBRARY.md)

## Language & tech stack

| Source language | [**Kaoly (`.kao`)**](KAOLY.md) |
| --- | --- |
| Runtime | Python 3 |
| Player tracking | YOLO11n · ByteTrack |
| Sound and music | NumPy · MIDI |
| Artwork and video | Pillow · SVG · FFmpeg |

## Football tracking · rank the IDs

A three-second Bundesliga clip produced **37 temporary IDs**. One person can pick up several IDs when the tracker loses sight of them. Which paths belong together?

**[Explore all 37 IDs live](https://para-leo-remontada.lithenoodle8.chatgpt.site/ids/)**

Choose **Start review** to compare paths, lowest score first. Select **Below cutoff** to focus on weaker suggestions. Do both paths belong to the same person? Choose **Same**, **Different** or **Unsure**. Your labels never merge IDs.

[Download the interactive example](https://raw.githubusercontent.com/gabe-maxxing/remontada-analysis/main/examples/ids.html) and open `ids.html` locally. Use **Download JSON** before closing the tab and **Load JSON** to resume on the same report.

Here is the ranking in **Kaoly** (`.kao`).

```kao
from remontada import rank_ids
import json
from pathlib import Path
let report = json.loads(Path('examples/tracks.json').read_text())
let result = rank_ids(report)
show(result['tracks'][0])
```

To run it from a checkout, use Python 3.10+ in a virtual environment. The Kaoly compiler is private. The package includes the original sources and generated Python, so these commands work without the compiler.

```sh
python -m pip install .
remontada rank examples/tracks.json --out my-ranking.json
remontada review examples/tracks.json --out my-review.html
```

Compare your output with [the example ranking](examples/ranking.json). The **SportsMOT benchmark** is a separate experiment. It replays annotated player boxes through ByteTrack with some boxes removed and others shifted. It uses 15 football clips for training and 15 for validation. This tests how the ranking behaves under controlled errors. The 37-ID example has no verified player identities.

At **80% observation coverage**, the share of observations assigned to a different person from the most frequent one within each ID fell from **6.82% to 4.25%** versus ranking by length. The model proposed 775 links. Of those, 653 were correct and 122 were wrong.

We set the cutoff on the training clips. On validation, it flagged **376 of 775** links for review, including **92 of the 122 errors** and 284 correct links. It missed 30 errors.

[Ranking source](src/remontada/identity.kao) · [English preprint](paper/identity.pdf) · [Reproduce the benchmark](benchmark/README.md) · [SportsMOT by Cui et al.](https://github.com/MCG-NJU/SportsMOT) (CC BY-NC 4.0)

## Para Leo · 97 passes, 97 notes

At Wembley in 2011, eleven teammates received Messi’s passes. Each has a distinct sound in the score. The second print follows his two left-footed assists for David Villa in the 5–0 Clásico.

<img width="20%" alt="Messi holds up his No. 10 shirt on 23 April 2017." src="https://github.com/user-attachments/assets/92e1fbe9-ebe8-411e-9b68-d05df38dee4d" />
<a href="https://para-leo-remontada.lithenoodle8.chatgpt.site"><img width="38%" src="examples/para-leo/para-leo.png" alt="Para Leo, a record with 97 coloured marks for Messi’s completed passes."></a>
<a href="examples/para-leo/antes-del-gol.svg"><img width="38%" src="examples/para-leo/antes-del-gol.png" alt="Two passes from Messi to Villa in the 2010 Clásico."></a>

[Spanish dedication](examples/para-leo/) · [Wembley research](WEMBLEY.md) · [MP4, MP3, MIDI and artwork](downloads/README.md) · [Kaoly sources](src/remontada/)

Editing workflow inspired by [Compound](https://compound.mov/).

### Draw a pass in Python

After installation, draw one scene and export it as both SVG and PNG.

```python
from remontada import Scene

scene = Scene(600, 400, '#101f3a')
scene.line(60, 315, 500, 94, '#ffcc67', 7).circle(60, 315, 14, '#8ce1cc')
scene.text(42, 72, 'La zurda del 10', 34, '#fcf1d9')
scene.save('pass.svg').save('pass.png', scale=2)
```

See the [library guide](LIBRARY.md) for Pillow, FFmpeg and music examples.

## Explore the matches

| Barcelona 5–0 Real Madrid · fourth goal | Video tracking · separate Bundesliga clip |
| --- | --- |
| ![Messi’s final pass to Villa in gold](examples/goal-4.png) | ![Estimated foot positions and short trails on the pitch](examples/pitch.png) |
| [1–0](examples/goal-1.png) · [2–0](examples/goal-2.png) · [3–0](examples/goal-3.png) · [4–0](examples/goal-4.png) · [5–0](examples/goal-5.png) | [Observations](examples/tracks.json) · [Calibration points](sample.json) |

[Architecture and stack](ARCHITECTUUR.md) · [Football skill](SKILL.md) · [Video tracking](trace.kao) · [Match analysis](barca.kao)

### Start with the pitch map

Run these commands from the repository root. The map and tactical board need only Pillow beyond the Python standard library. Tested on Linux with Python 3.12 and DejaVu Sans Bold, available in `fonts-dejavu-core` on Debian and Ubuntu.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install Pillow==13.0.0
python generated/map.py
```

Open `pitch.png`. To inspect another of the 75 sample frames, try `FRAME=39 python generated/map.py`.

### Barça tactical board

Read the [StatsBomb terms](https://github.com/hudl/open-data/blob/master/LICENSE.pdf) before fetching the data. The downloader checks four SHA-256 digests and stops on a mismatch.

```sh
python generated/data.py
python generated/barca.py
python generated/board.py
python generated/check.py
```

Open `Barca.html` in a local browser. Choose the 2010 Clásico or the 2011 Champions League final. Use the slider to follow the ball, then select a player at the shot. These positions come from recorded match events. The video tracker runs independently.

### Track your own clip

Install FFmpeg with libx264 and [PyTorch and torchvision](https://pytorch.org/get-started/locally/) for your hardware. The CPU test used torch 2.15.0 and torchvision 0.29.2. Use a constant-frame-rate clip. The first run may download YOLO11n weights. Set `MODEL` to a trusted local file to skip that download.

```sh
python -m pip install -r requirements.txt
CLIP=/path/to/attack.mp4 FRAMES=150 python generated/trace.py
```

Save any earlier results before running again. The script writes a silent `review.mp4` and `tracks.json` in the working directory. IDs are local to a camera segment and may include officials. Ball detections are candidates. Team assignment, player names, possession and match clock synchronisation require separate evidence.

For a **pitch projection**, supply at least four matching points per calibration frame. Spread them across the pitch and avoid collinear points. Pair pixel locations after scaling to 960 px wide with metres from the top left of a 105 × 68 m pitch. The supplied `sample.json` applies only to the Roboflow clip. List the first frame of each new shot in `CUTS`, starting from frame zero. Recalibrate after each cut and check for drift and ID switches.

```sh
CLIP=/path/to/attack.mp4 PITCH=pitch.json CUTS='[80]' FRAMES=150 python generated/trace.py
TRACKS=tracks.json FRAME=40 python generated/map.py
```

### Work with Kaoly

The files in `generated/` are Kaoly 1.2.0 output. Edit the corresponding `.kao` sources in the project root. With compiler access, use `kaoly run <name>.kao` and the same environment variables. Build into a fresh path because the compiler only creates new files.

```sh
kaoly run map.kao
kaoly build map.kao -o /tmp/remontada-map.py
diff generated/map.py /tmp/remontada-map.py
```

## Verification and credits

- [Checks](check.kao) cover five maps, nine goals, the pitch projection and recorded observations. Run Python without optimisation so assertions stay active.
- The [Roboflow Sports sample](https://github.com/roboflow/sports/blob/main/examples/soccer/setup.sh) uses the first 75 frames of `2e57b9_0.mp4` at 25 fps. With `PITCH=sample.json FRAMES=75`, the tracker recorded 1,339 visible person observations. A person can appear in many frames. Accuracy requires a separate evaluation.
- [StatsBomb Open Data](https://github.com/hudl/open-data) supplied matches 69299 and 18236. Keep analyses non-commercial, retain the [logo](https://github.com/hudl/open-data/tree/master/img) and follow the data terms. Keep downloaded JSON files and the HTML board with embedded data local.
- The repository excludes match footage, YOLO detector weights and the Kaoly compiler. Check the [Ultralytics licence](https://www.ultralytics.com/license) and your footage rights before reuse.

<img src="assets/statsbomb.png" width="210" alt="StatsBomb">
