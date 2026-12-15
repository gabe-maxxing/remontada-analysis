# Kaoly (.kao) · Remontada Analysis

[![Built in Kaoly](assets/kaoly.svg)](KAOLY.md)

[English](README.md) · [Español](docs/es/README.md) · [Català](docs/ca/README.md) · [简体中文](docs/zh-CN/README.md) · [Français](docs/fr/README.md) · [Nederlands](docs/nl/README.md)

> I’m Gabriel. I built this project in **Kaoly**, my own programming language. **Want to try .kao?** [Tell me what you’d build](https://github.com/gabe-maxxing/remontada-analysis/issues/new?title=I%27d%20like%20to%20try%20Kaoly&body=I%27d%20use%20Kaoly%20for%20). One sentence is enough.

*Cada passada, una nota.* Hear Messi’s 97 completed passes at Wembley, trace the move that put Villa through for 4–0, or inspect what happens when a football tracker loses a player.

[**Explore La Masia XI**](https://barca.corvus.gent/) · [Projection source and measurements](tools/masia/)

[Listen to Para Leo](https://barca.corvus.gent/para-leo/) · [Download v0.8.0](https://github.com/gabe-maxxing/remontada-analysis/releases/tag/v0.8.0) · [Kaoly guide](KAOLY.md) · [Python library](LIBRARY.md)

## Language & tech stack

| Source language | [**Kaoly (`.kao`)**](KAOLY.md) |
| --- | --- |
| Runtime | Python 3 |
| Player tracking | YOLO11n · ByteTrack |
| Sound and music | NumPy · MIDI |
| Artwork and video | Pillow · SVG · FFmpeg |

## Messi 10 · follow one player

**[Download Messi 10](https://raw.githubusercontent.com/gabe-maxxing/remontada-analysis/main/downloads/Messi-10.zip)**, unzip it and open `follow.html`. Follow `1.10` or any other ID in an anonymous simulation. The white pointer suggests who might control the ball.

[Open a .messi file](docs/MESSI.md) from the repository root after installing the CLI.

```sh
remontada follow examples/drill.messi --player 1.10 --out follow.html
```

[Calibrate the two kits](docs/SHIRTREF.md) on original footage. [Four contrast palettes](docs/KITVIEW.md) change the display only. Pause the video to [mark the ball manually](docs/SEEDBALL.md), [review possible control](docs/TOUCH.md) or inspect the [compact tracks](docs/ROUTES.md).

[Tracking benchmarks](benchmark/ID-GAPS.md) explain how HOTA balances detection and tracking, and how IDF1 measures whether each player keeps the right ID. [Claude Code guide](CLAUDE.md)

## Five experiments in Kaoly

[Download the offline lab](https://raw.githubusercontent.com/gabe-maxxing/remontada-analysis/main/downloads/Remontada-Lab.zip), unzip it and open `lab.html`.

[Messi Vision and Football Multiverse](benchmark/VISION.md) let you rank passing options, move a defender and see how the ranking changes. Explore a simulated drill from pitch level in **3D Digital Twin**. Use [Kaoly Football Queries and Camp Nou Orchestra](docs/FOOTBALL.md) to filter passes and turn the 2011 Wembley final into 1,059 notes.

[Lab guide](docs/LAB.md) · [Send only the files you need](docs/PACKETS.md)

[Five shots at Wembley](docs/SHOTS.md) · [Live tracking](docs/LIVE.md) · [Faster selection](docs/PREPARED.md)

## Football tracking · rank the IDs

A three-second Bundesliga clip produced **37 temporary IDs**. One person can pick up several IDs when the tracker loses sight of them. Which paths belong together?

**[Explore all 37 IDs live](https://barca.corvus.gent/ids/)**

Choose **Start review** to compare paths, lowest score first. Select **Below cutoff** to focus on weaker suggestions. Do both paths belong to the same person? Choose **Same**, **Different** or **Unsure**. Your labels never merge IDs.

[Download the interactive example](https://raw.githubusercontent.com/gabe-maxxing/remontada-analysis/main/examples/ids.html) and open `ids.html` locally. Use **Download JSON** before closing the tab and **Load JSON** to resume on the same report.

### Why nine frames can carry different weights

IDs `1.24` and `1.47` each appear in nine frames. Their average `information_value` is **0.230** and **0.135** respectively. Repeated positions add little. Each observation draws on movement relative to its neighbours, visibility and nearby tracks.

The model combines this evidence with coverage, gaps and motion to estimate how consistently each ID follows one person. Their `identity_weight` scores are **0.765** and **0.077**. A separate model compares the two ends of the paths and gives the proposed handover a `selection_score` of **0.942**. These are uncalibrated scores. The player’s identity remains unverified.

Here is the ranking in **Kaoly** (`.kao`).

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

To run it from a checkout, use Python 3.10+ in a virtual environment. The Kaoly compiler is private. The package includes the original sources and generated Python, so these commands work without the compiler.

```sh
python -m pip install .
remontada rank examples/tracks.json --out my-ranking.json
remontada select examples/tracks.json --out my-selection.json
remontada review examples/tracks.json --out my-review.html
```

Compare your output with [the example ranking](examples/ranking.json). The **SportsMOT benchmark** is a separate experiment. It replays annotated player boxes through ByteTrack with some boxes removed and others shifted. It uses 15 football clips for training and 15 for validation. This tests how the ranking behaves under controlled errors. The 37-ID example has no verified player identities.

### v0.6 · When players cross

With shirt data, `--hybrid` checks both appearance and motion. It flags ambiguous matches for review and uses motion alone when evidence is missing. [Compare full and partial shirt data](benchmark/HYBRID.md)

### v0.5 · Recovering more handovers on SportsMOT

In the same controlled SportsMOT validation replay, the optional `--recall` model found **717 of 740** eligible handovers (**96.89% recall**). Of 731 selected links, 14 were wrong (**98.08% precision**). It recovered 205 of the 227 handovers v0.4 missed and lost one that v0.4 found.

On a separate synthetic test with crossing players, recall rose to 44.67% and precision fell to 56.36%. Review suggested links before joining tracks.

```sh
remontada select examples/tracks.json --recall --out my-recall.json
```

[Compare both models on this replay](benchmark/RECALL.md)

### v0.4 · 96.98% precision and 69.32% recall on SportsMOT

Using motion data alone on the same 15 validation clips as the preprint, v0.4 selected **529 links**. Of these, **513 were correct** and **16 were wrong**. The selector recovered 513 of 740 eligible handovers. Pooled results exceeded both targets (95% precision and at least 25% recall). One source video fell short of 95% precision.

In a separate test on 120 synthetic clips with crossing players, the same selector with all optional cues reached **60.91% precision and 29.08% recall**. We developed a separate, optional kit and motion check after seeing these failures. Its [new simulation results](benchmark/VERIFICATION.md) describe that generator only. Real-match visual accuracy remains unknown.

[Kaoly selector](src/remontada/selection.kao) · [All benchmarks and methods](benchmark/SUITE.md)

#### Earlier results

**v0.2** · At **80% observation coverage**, the share of observations assigned to a different person from the most frequent one within each ID fell from **6.82% to 4.25%** versus ranking by length. The model proposed 775 links. Of those, 653 were correct and 122 were wrong.

**v0.3** · We set the cutoff on the training clips. On validation, it flagged **376 of 775** links for review, including **92 of the 122 errors** and 284 correct links. It missed 30 errors.

[Ranking source](src/remontada/identity.kao) · [English preprint](paper/identity.pdf) · [Reproduce the benchmark](benchmark/README.md) · [SportsMOT by Cui et al.](https://github.com/MCG-NJU/SportsMOT) (CC BY-NC 4.0)

## Para Leo · 97 passes, 97 notes

At Wembley in 2011, eleven teammates received Messi’s passes. Each has a distinct sound in the score. The second print follows his two left-footed assists for David Villa in the 5–0 Clásico.

<img width="20%" alt="Messi holds up his No. 10 shirt on 23 April 2017." src="https://github.com/user-attachments/assets/92e1fbe9-ebe8-411e-9b68-d05df38dee4d" />
<a href="https://barca.corvus.gent/para-leo/"><img width="38%" src="examples/para-leo/para-leo.png" alt="Para Leo, a record with 97 coloured marks for Messi’s completed passes."></a>
<a href="examples/para-leo/antes-del-gol.svg"><img width="38%" src="examples/para-leo/antes-del-gol.png" alt="Two passes from Messi to Villa in the 2010 Clásico."></a>

[Spanish dedication](examples/para-leo/) · [Wembley research](WEMBLEY.md) · [MP4, MP3, MIDI and artwork](downloads/README.md) · [Kaoly sources](src/remontada/)

### Para Leo · The final 46 notes

I preprocessed this 20.5-second vertical cut in Kaoly, Pillow and FFmpeg. I prepared the prompt below for the finishing pass in Compound on Mac. That step is still pending.

**[Watch the cut and copy the prompt](https://barca.corvus.gent/compound/)** · [Download the input MP4](https://raw.githubusercontent.com/gabe-maxxing/remontada-analysis/main/examples/compound/para-leo-vertical.mp4) · [Preparation and credits](examples/compound/) · [Prompt file](examples/compound/prompt.txt) · [Compound edit kit](https://raw.githubusercontent.com/gabe-maxxing/remontada-analysis/main/downloads/Para-Leo-Compound.zip)

<details>
<summary>Copy the Compound prompt</summary>

```text
Finish para-leo-vertical.mp4 as a 9:16 tribute to Leo Messi in the style of a printed record sleeve. Warm the paper slightly, add a faint print texture to the blank margins and keep the navy disc crisp. Preserve all 615 frames in order, the pass colours, names, credits and original stereo mix in sync. Hold the existing “Gràcies, Leo.” ending. Add no footage, captions, logos, voice or music. Export 20.5 seconds at 1080 × 1920, 30 fps, H.264 with stereo AAC.
```

</details>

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

Add `--enrich` to `generated/trace.py` for camera compensation, shirt colour descriptors, tentative kit groups and overlap estimates. The [feedback module](src/remontada/feedback.kao) can learn from **Same** and **Different** to prioritise uncertain pairs for review. The selection stays fixed.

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

**Gràcies, professor.** I studied Algorithms and Data Structures with **Prof. Gunnar Brinkmann**. In my football tracking experiments, I used the [Brinkmann graph](https://en.wikipedia.org/wiki/Brinkmann_graph) to choose which frames to compare. Gunnar Brinkmann and Markus Meringer published the graph in 1997.

- [Checks](check.kao) cover five maps, nine goals, the pitch projection and recorded observations. Run Python without optimisation so assertions stay active.
- The [Roboflow Sports sample](https://github.com/roboflow/sports/blob/main/examples/soccer/setup.sh) uses the first 75 frames of `2e57b9_0.mp4` at 25 fps. With `PITCH=sample.json FRAMES=75`, the tracker recorded 1,339 visible person observations. A person can appear in many frames. Accuracy requires a separate evaluation.
- [StatsBomb Open Data](https://github.com/hudl/open-data) supplied matches 69299 and 18236. Keep analyses non-commercial, retain the [logo](https://github.com/hudl/open-data/tree/master/img) and follow the data terms. Keep downloaded JSON files and the HTML board with embedded data local.
- The repository excludes match footage, YOLO detector weights and the Kaoly compiler. Check the [Ultralytics licence](https://www.ultralytics.com/license) and your footage rights before reuse.

<img src="assets/statsbomb.png" width="210" alt="StatsBomb">
