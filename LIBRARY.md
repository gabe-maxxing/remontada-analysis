# Remontada for Python

[Listen to Para Leo](https://para-leo-remontada.lithenoodle8.chatgpt.site) · [Code](https://github.com/gabe-maxxing/remontada-analysis) · [Release](https://github.com/gabe-maxxing/remontada-analysis/releases/tag/v0.8.0)

Make a pass audible, draw the same score on paper and on screen, then render a video. The source of this package is Kaoly 1.2 (`.kao`). The Python files beside it are compiler output. Python users need no Kaoly installation, accounts, API keys or GPU.

Editing workflow inspired by [Compound](https://compound.mov/).

## Messi 10

[Download the demo](https://raw.githubusercontent.com/gabe-maxxing/remontada-analysis/main/downloads/Messi-10.zip) and open `follow.html` in a recent browser. The video is an anonymous simulation. The [format and CLI guide](https://github.com/gabe-maxxing/remontada-analysis/blob/main/docs/MESSI.md) includes the football compression benchmark and four display palettes.

```sh
remontada follow examples/drill.messi --player 1.10 --out follow.html
remontada unmessi examples/drill.messi --out match-review
remontada unmessi examples/drill.messi --out positions.messi
```

```python
from remontada import MessiClip, make_clip
clip = MessiClip.open("examples/drill.messi")
print(clip.frames, clip.rate)
print(sum(f["owner"] is not None for f in clip.tracks["frames"]))
```

The Python layer decodes review data without a model or compiler. Encoding needs FFmpeg with libsvtav1 or libaom-av1 and ffprobe. The video filter and guided ball tracing additionally use OpenCV. Keep edits and measurements on the original. A `.messi` file may contain video, tactical data, or both. The projected review excludes the original shirt descriptors and full detection records.

## Kaoly Lab

Try [five offline experiments](https://github.com/gabe-maxxing/remontada-analysis/blob/main/docs/LAB.md) with the [downloadable lab](https://raw.githubusercontent.com/gabe-maxxing/remontada-analysis/main/downloads/Remontada-Lab.zip). Extract it and open `lab.html`. Use the included files with the CLI from the same directory.

```sh
remontada graph para-leo.kaog --out mine.html
remontada unpack audio.kaog --mix --out studio
remontada listen orchestra.kns --gain-db -4.5 --out orchestra.wav
```

The [packet guide](https://github.com/gabe-maxxing/remontada-analysis/blob/main/docs/PACKETS.md) describes the binary graph format, score recipes and optional Crowzip status lines. Inspect a route before sending any files.

```python
from remontada import Packet
packet = Packet.open("para-leo.kaog")
print(packet.route(["audio.json"]))
# ['credit.json', 'score.kns', 'audio.json']
```

Run `docker build -t remontada-kao .` from the repository root for a CPU image with the core library and FFmpeg. Try `docker run --rm remontada-kao --help`. Mount a dedicated writable folder at `/work` to retain output. The optional tracker, Crowzip and benchmark runtimes have separate dependencies.

## Install

Use Python 3.10+ and run `python -m pip install .` from the repository root or install the wheel from the release. Import the package as `remontada`. The library needs Pillow, NumPy and fontTools. Media commands additionally need local FFmpeg and ffprobe binaries with libx264, AAC and libmp3lame support. The tribute uses DejaVu Sans, Mono, Sans Condensed Bold and Serif Italic. On Debian or Ubuntu install `ffmpeg fonts-dejavu-core fonts-dejavu-extra`.

## Rank football tracks

[Kaoly source](src/remontada/identity.kao) · [Reproduce the study](benchmark/README.md) · [Open the paper](paper/identity.pdf)

```python
import json
from pathlib import Path
from remontada import rank_ids

report = json.loads(Path('examples/tracks.json').read_text())
result = rank_ids(report)
for track in result['tracks'][:3]:
    print(track['rank'], track['id'], track['weight'])
for link in result['links']:
    if link['suggested']:
        print(link['source'], link['target'], link['gap'], link['score'])
```

The equivalent CLI command is `remontada rank examples/tracks.json --out my-ranking.json`. Choose a fresh file. The report needs `width`, `fps` and ordered `frames` with integer `frame` and `shot` values and a `people` array. Each observation has an `id`, a foot point `xy` in pixels and optional `confidence` in [0, 1]. Confidence is shown for reference. Each shot starts a separate ID space.

Higher weights favour keeping a track. The offline model looks both ways in time. Suggested continuations span up to 0.84 seconds between endpoints. A gap counts the missing frames. Scores are uncalibrated. Inspect the footage before joining IDs. All points remain in the input report.

## Recover missed handovers

```sh
remontada select examples/tracks.json --recall --out my-recall.json
```

In Python, call `from remontada import recall_ids` and then `result = recall_ids(report)`. The optional [Kaoly model](src/remontada/recall.kao) uses the relative motion of nearby tracks and the evidence on each side of a gap. It re-scores the same candidate links and leaves the track weights intact. Compare each link’s `selected` and `selection_score` with `previous_selected` and `previous_score`. The top-level `previous_model` and `previous_threshold` identify the reference rule. The new scores are uncalibrated. No IDs are merged.

Choose one of `--recall`, `--verify` and `--hybrid` per run. The recall model ignores kit and appearance priors in its own scores. On [controlled SportsMOT replays](benchmark/RECALL.md), it found 717 of 740 eligible handovers. On synthetic crossings it made many false links, so review the footage before accepting a match. The default `select_ids` stays at v0.4.

## Choose links for high precision

[Read the Kaoly code](src/remontada/selection.kao) · [Inspect all 11 benchmark reports](benchmark/SUITE.md) · [Review the model weights](src/remontada/selection.json)

```sh
remontada select examples/tracks.json --out my-selection.json
```

```python
from remontada import select_ids

result = select_ids(report)
for track in sorted(result['tracks'], key=lambda t: t['identity_rank'])[:3]:
    print(track['id'], track['identity_weight'], track['information_value'])
for pair in result['links']:
    if pair['selected']:
        print(pair['source'], pair['target'], pair['selection_score'])
```

### How the weights work

**One observation.** The model looks at the previous and next observation of the same ID in one shot. At a boundary it uses the one available neighbour. It measures displacement in image widths after subtracting the supplied camera translation. For each neighbour, novelty is `1 − exp(−displacement / 0.004)`. Take the mean of these one or two values, or zero for a singleton. Let `d` be the distance to the nearest other track in the same frame, in image widths, defaulting to one if alone. The code computes

```text
value = (0.05 + 0.95 × novelty) × confidence × (1 − overlap)
        × (0.5 + 0.5 × d / (d + 0.012))
```

A stationary player still contributes a small amount. A fully obscured observation contributes zero. Motion alone can also come from jitter or a bad detection. The track model measures those risks separately. `observation_weights` follows observation order within the ID. `information_value` is the mean and `effective_observations` the sum. These are heuristic evidence scores, unrelated to an information-theory unit such as bits.

**One track.** A fitted logistic model estimates consistency using 15 features. They include coverage, duration, jumps, prediction residuals, nearby tracks, mean observation value, saturated effective support and the weaker endpoint. `identity_weight` is its score. `identity_rank` orders high scores first. Equal values are possible and ties are resolved by shot and ID. Results retain the original fields, including `weight`, `rank` and the original array order, for compatibility.

**One handover.** A second fitted model uses 27 inputs, including local velocities, forward and backward prediction errors, the gap, nearby alternatives at both ends and other tracks inside the gap. It estimates endpoint velocities over up to eight observations per side, weighted by confidence and visibility. With optional kit data, a bounded adjustment uses cosine similarity, agreement between kit groups and overlap. These visual terms are explicit heuristics. The fitted weights come from position-only replays. The selector orders candidates by `selection_score` and takes those at or above the training cutoff with an available predecessor and successor slot. A track can have at most one of each. `selected` is independent of the old `suggested` field. No IDs are renamed, merged or discarded.

The sample tracks `1.24` and `1.47` both have nine observations. Their information averages are 0.230 and 0.135. Their identity weights are 0.765 and 0.077. Their handover still scores 0.942 because two compatible endpoints do not establish that either track followed the right person throughout. Inspect the clip whenever a decision matters.

### Add camera and shirt evidence

Install the video tracking dependencies described in the [README](README.md). Run from a fresh output directory with a local clip you can use. The tracker writes `tracks.json` and `review.mp4` in its working directory. Supply the actual repository and video paths.

```sh
CLIP=/path/to/clip.mp4 FRAMES=150 python /path/to/remontada-analysis/generated/trace.py --enrich
remontada select tracks.json --verify --out checked.json
```

The [vision module](src/remontada/vision.kao) estimates cumulative camera translation from optical flow and a RANSAC homography. Each shot starts at zero. This helps with panning. Zoom and parallax can remain. Provide a `camera` pair in image pixels for every frame in a shot or omit it throughout. Each observation can carry a 64-dimensional `embedding` from a soft RGB histogram of the shirt, tentative local kit group `team` (A, B or unknown), `team_confidence` and `occlusion` in [0, 1]. Overlap is a box-area proxy with unknown depth ordering. Kit grouping can abstain. A and B have no club names and can change between shots.

`--verify` calls [verify_ids](src/remontada/verification.kao). It adds an independent **experimental** `verified` flag. The method asks for at least six usable shirt vectors per side, fits up to 0.8 seconds per endpoint and requires agreement on motion and appearance, a mutual best match and separation from competitors. Missing evidence leads to abstention. A positive flag only means the rule passed. Similar kits, substitutes and camera changes remain hard. The [synthetic test](benchmark/VERIFICATION.md) uses idealised trajectories. This rule has no measured accuracy on independently labelled real images.

### Combine shirt checks with motion

Run `remontada select tracks.json --hybrid --out hybrid.json` on a report from `trace.py --enrich`, or call `remontada.hybrid_ids(report)`. The [Kaoly policy](src/remontada/hybrid.kao) reserves mutually verified links first. It sends supported but conflicting pairs to review. Where either endpoint lacks sufficient evidence, it keeps an existing motion pick only if both slots remain free. Without shirt vectors, it preserves every v0.5 recall decision.

Read `selected` for the final proposal and `decision` for the reason. The fields `motion_selected`, `selection_model`, `selection_score` and `selection_threshold` describe v0.5 motion alone. `decision_policy` identifies the hybrid rule. A high motion score can still lead to review. The [crossing benchmark](benchmark/HYBRID.md) shows why missing shirt data matters. No tracks are merged.

If local team labels survive a missing shirt vector, add `--team-guard` to `--hybrid` or pass `team_guard=True` to `hybrid_ids`. The option also works with `--fast`. Strong opposing team votes at the two ends of a motion link set `decision` to `team_conflict` and `selected` to false. The original motion score and pick remain available for review. The [paired experiment](benchmark/HYBRID.md#optional-team-conflict-check) describes the thresholds and limitations.

## Review a handover offline

[Open the 37-ID demo](https://para-leo-remontada.lithenoodle8.chatgpt.site/ids/) · [Kaoly review module](src/remontada/review.kao) · [Threshold study](benchmark/README.md)

```sh
remontada review examples/tracks.json --out my-review.html
```

Open the file in a browser. **Selected** cycles through v0.4 picks. **Start review** opens the original suggestion with the lowest new selection score. The review pool stays compatible with existing decision files. Candidates outside that pool are view-only. Jump from the last observation of the first ID to the first of the next. Use **Same**, **Different** or **Unsure**, then **Next**. **Below cutoff** uses the v0.3 score and narrows the sample to six of the ten suggestions. **Undecided** hides all labeled pairs, including those marked **Unsure**.

Labels stay in the tab until you close or reload it. Choose **Download JSON** to save them as `labels.json` and **Load JSON** to resume. To validate a saved file and count labels by category, run

```sh
remontada review examples/tracks.json --decisions labels.json
```

The same functions work in Python with the report loaded above.

```python
from remontada import review_html, review_summary

page = review_html(report)
labels = json.loads(Path('labels.json').read_text(encoding='utf-8'))
counts = review_summary(report, labels)
print(counts['total'], counts['belowCutoff'])
```

The inspector needs a positive image `height`, consecutive frames starting at zero, at least one observation and numeric `shot.track` strings such as `1.24` in shot 1. This is the format produced by [the tracker](trace.kao). The HTML contains positions, confidence values, frame information and scores. Share it only if you can share those data. No footage or server is required.

The smaller JSON records the schema, a SHA-256 fingerprint of the ordered observations, shots and image settings, the model version and each labeled pair. Both import paths reject foreign reports, unknown or duplicate suggestions and unsupported labels. Decisions never change the input or merge IDs. `belowCutoff` is a subset of `total`. Both include `pending` for unlabeled suggestions. The cutoff prioritises human review. Even a high-scoring link may be incorrect.

### Learn from local reviews

Use **Same** and **Different** at least once each. Keep **Unsure** for ambiguous pairs. Only the two decisive classes train the adapter. A review round can use more than one report by repeating the `--sample` option.

```sh
remontada queue examples/tracks.json --order lowest --out first-pass.json
remontada feedback --sample examples/tracks.json labels.json --out adapter.json
remontada queue examples/tracks.json --decisions labels.json --adapter adapter.json --order uncertainty --out pending.json
```

`fit_feedback([(report, labels)])` fits an L2-regularised correction locally. `review_queue(report, adapter, decisions=labels)` prioritises scores near 0.5 and skips reviewed pairs. Refit with all reviewed examples after each round. The CLI defaults to lowest scores first for error finding. The Python API defaults to uncertainty sampling for label collection. Neither changes the frozen selection. Keep the labels and adapter private if the clips are private. See the [review experiment](benchmark/FEEDBACK.md).

## Draw once

```python
from remontada import Scene

poster = Scene(600, 400, '#101f3a')
poster.line(60, 315, 500, 94, '#ffcc67', 7).circle(60, 315, 14, '#8ce1cc')
poster.text(42, 72, 'La zurda del 10', 34, '#fcf1d9')
poster.save('pass.svg').save('pass.png', scale=2)
pil_image = poster.image()
```

All primitives return the same scene. Coordinates start at the upper left. Use RGB hex strings and positive sizes. The renderer supports rectangles, circles, lines, polylines, polygons, baseline text and embedded Pillow images. `text` takes a TrueType font path and a start, middle or end anchor. SVG exports outline Latin glyphs for portability when the font file is accessible. The fallback uses browser text. Complex scripts may need shaping outside this renderer. Raster scale does not affect the SVG viewBox.

## Listen to a match

Run `python generated/data.py` from a checkout after reading [StatsBomb’s terms](https://github.com/hudl/open-data/blob/master/LICENSE.pdf). It downloads and verifies the four source files. Keep them local.

```python
import json
from pathlib import Path
from remontada import score, render_audio, write_wav, write_midi

events = json.loads(Path('data/events/18236.json').read_text(encoding='utf-8'))
notes = score(events, player_id=5503, bpm=100)
write_wav('wembley.wav', render_audio(notes))
write_midi('wembley.mid', notes, bpm=100)
```

The example counts 97 passes without an explicit outcome from 104 recorded attempts, including restarts. The other seven include one unknown outcome. The 97 completed passes reached 11 teammates. Xavi received 33 and Iniesta 26. The score preserves event order, uses a swing pattern and adds a break between halves. The timing is a composition. Pass endpoints map from a 120 × 80 pitch to D minor pentatonic notes and stereo pan. A stable harmonic colour identifies each recipient and longer passes generally play louder. The WAV synthesizer uses no sampled recordings. The MIDI arrangement uses General MIDI instruments, so it will sound different. MIDI supports 15 pitched channels and can share panning between overlapping notes of one voice.

## Make and verify a video

```python
from remontada import Scene, encode, probe, soundtrack, contact_sheet

def frames():
    for index in range(90):
        yield Scene(640, 360, '#101f3a').circle(50 + index*6, 180, 15, '#ffcc67').image()

encode(frames(), 'three-seconds.mp4', fps=30)
soundtrack('three-seconds.mp4', 'wembley.wav', 'mix.mp4')
print(probe('mix.mp4'))
contact_sheet('mix.mp4', count=6, width=240).save('inspection.png')
```

The encoder streams frames, pads odd dimensions, uses H.264 with CRF 16, YUV420p and fast start, and checks the output before publishing the local file. It rejects mixed frame sizes. Video writes require `overwrite=True` to replace an existing file. Soundtrack export pads or trims audio to the video. The contact sheet uses average frame rate to seek. Timestamps can be approximate on variable-frame-rate input. Use trusted local files. Other exports, including the demo, replace files with the same names.

## CLI and development

```sh
remontada tribute --out renders
remontada song data/events/69299.json 5503 clasico.mid
remontada probe renders/para-leo.mp4
remontada sheet renders/para-leo.mp4 review.png --count 9
python -m unittest discover -s tests -v
```

The tribute command expects the match files under `data/events` and the logo under `assets/statsbomb.png` in the current directory. Override with `--events` and `--logo`. It also produces an offline HTML player. Use `--no-video` to skip MP4 creation. The MP3 still requires FFmpeg.

Edit the Kaoly sources in `src/remontada` and `tests`. Rebuild each changed file with Kaoly 1.2.0, for example `kaoly build src/remontada/score.kao -o /tmp/score.py`, inspect the diff and replace its generated sibling. The static player template uses HTML, CSS and JavaScript. No private compiler or skill source is distributed.

The review process grew out of the author’s jiu-jitsu editing skills. The export checks also draw on [Kaoly Cluster Atlas](https://github.com/gabe-maxxing/kaoly-cluster-atlas). Kaoly and FFmpeg generate the tribute locally. The tracks, artwork and diagrams are independent fan analyses of [StatsBomb Open Data](https://github.com/hudl/open-data), matches 18236 and 69299. Keep them non-commercial and retain the credit. No club, player or UEFA endorsement is implied.
