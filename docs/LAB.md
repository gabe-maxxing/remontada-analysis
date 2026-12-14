# Remontada Lab · five experiments in Kaoly

[Download the offline lab](https://raw.githubusercontent.com/gabe-maxxing/remontada-analysis/main/downloads/Remontada-Lab.zip), unzip the whole folder and open `lab.html`. Keep the files together. To reproduce the experiments or bring your own data, follow the commands below.

[Kaoly commands](../src/remontada/delivery.kao) · [Tracking CLI](../src/remontada/cli.kao) · [Python library](../LIBRARY.md)

To [rebuild the public ZIP](../tools/lab.kao) from the checked-in examples, use `python tools/lab.py --out my-lab.zip` from the repository root. The packer reads a fixed file list and includes no raw events or local tracking data.

## Local setup

Run these commands from a fresh repository checkout in a POSIX shell. Use a new output directory for each run. The package includes the Python build of the Kaoly sources.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install .
mkdir lab
remontada --help
```

For a container on Linux, build the [Dockerfile](../Dockerfile) from the same directory. The image includes the core CLI and FFmpeg. Supply your own files through the writable mount at `/work`. The two demos below run offline after the build.

```sh
mkdir -p lab
docker build -t remontada-kao:local .
docker run --rm --network none --user "$(id -u):$(id -g)" -v "$PWD/lab:/work" remontada-kao:local vision --out docker-vision.html
docker run --rm --network none --user "$(id -u):$(id -g)" -v "$PWD/lab:/work" remontada-kao:local twin --out docker-twin.html
```

The remaining commands use the local Python environment. Open each generated HTML file directly in your browser.

## 1 and 2 · Messi Vision and Football Multiverse

```sh
remontada vision --trials 2000 --seed 10 --out lab/vision.html
remontada vision --trials 2000 --seed 10 --out lab/vision.json
```

Compare the receivers in the fictional scene. Switch to a release half a second later or shift a defender by two metres. Check which passing lanes remain open. The completion fractions come from seeded simulations. Their intervals describe sampling noise. Real-match predictive accuracy remains unknown.

To try a measured scene, put the path to your snapshot after `vision`. The [input format and assumptions](../benchmark/VISION.md) cover positions in metres, player velocities and the direction of attack.

For a case with observed positions, explore [Messi’s five shots at Wembley](SHOTS.md). The pass alternatives are hypothetical. The snapshots come from a different source than the simulated drill above.

## 3 · 3D Digital Twin

```sh
remontada twin --out lab/twin.html
remontada enhance examples/tracks.json --out lab/tracks.kaog
remontada twin lab/tracks.kaog --out lab/clip.html
remontada select lab/tracks.kaog --hybrid --fast --out lab/links.kaog
```

Compare the simulated drill in `twin.html` with the tracked clip in `clip.html`. The viewer needs projected player positions in metres. Its virtual camera illustrates a viewpoint. The tracker cannot measure the player's gaze.

[TrackPlus](TRACKPLUS.md) chooses a ball path within each shot and labels observations, missing points and interpolations. The maximum separation for interpolation is 0.16 seconds. Shirt and motion evidence can suggest links across gaps longer than 0.84 seconds and up to three seconds. Review those proposals separately. The source IDs stay unchanged. A report packet supplied as input must contain exactly one JSON file.

The [prepared selector](PREPARED.md) uses `--fast` with `--hybrid` to share feature calculations. On the supplied report, check for 11 selected links. This measures agreement with the regular path. Player identities have no verified labels in this clip.

### Calibrate your own clip

Supply a constant-frame-rate video called `wide.mp4` with a steady, uncut side view of the full 105 × 68 m pitch. Install the [video tracker dependencies](../README.md#track-your-own-clip) first. Use a fresh working directory or save any existing `tracks.json` and `review.mp4` before running the tracker.

```sh
ffmpeg -i wide.mp4 -frames:v 1 lab/wide.png
remontada calibrate lab/wide.png --frame 0 --out lab/pitch.json
PITCH=lab/pitch.json CLIP=wide.mp4 FRAMES=150 python generated/trace.py --enrich
remontada enhance tracks.json --out lab/own.kaog
remontada twin lab/own.kaog --out lab/own.html
```

[Automatic calibration](CALIBRATION.md) checks the boundary, penalty areas, halfway line and centre circle on green turf. Use measured anchors for cropped views. Validate the projection against other visible landmarks and repeat after camera changes.

The [live tracker](LIVE.md) can publish the latest frame to a private local monitor and write a compact report with `--packet`. For [faster hybrid selection](PREPARED.md), try `remontada select tracks.kaog --hybrid --fast --out lab/links.kaog`.

## 4 · Kaoly Football Queries

Read the [StatsBomb Open Data terms](https://github.com/hudl/open-data/blob/master/LICENSE.pdf) before downloading. Use the data non-commercially, retain the attribution and logo, and keep source files and event exports local. The downloader verifies four source files against their SHA-256 digests.

```sh
python generated/data.py
MATCH=data/events/18236.json
remontada tactics "$MATCH" --out lab/tactics.html
remontada query "$MATCH" --player Messi --pressure --order xt_proxy --out lab/pressure.csv
remontada query "$MATCH" --player Messi --pressure --order xt_proxy --out lab/pressure.svg
remontada query "$MATCH" --player Messi --out lab/messi.kns
remontada listen lab/messi.kns --gain-db -4.5 --out lab/messi.wav
```

In the [tactical notebook](TACTICS.md), filter by team, player and minute. In the 2011 Champions League final at Wembley, 16 of Messi's 97 completed passes carry a pressure flag. Compare those passes on the SVG map, then listen to all 97 in match order. The `xt_proxy` ranking uses progress towards goal. The optional `--lines 2` filter requires explicit line-break counts, which these events lack.

## 5 · Camp Nou Orchestra

In the same shell, use both teams at Wembley to score the match.

```sh
remontada orchestra "$MATCH" --out lab/orchestra.kns
remontada orchestra "$MATCH" --out lab/orchestra.mid
remontada listen lab/orchestra.kns --gain-db -4.5 --out lab/orchestra.wav
```

The [score](FOOTBALL.md) turns 1,033 completed passes and 26 shots into 1,059 notes for 27 performers. KNS preserves the note events and requires a synthesizer. MIDI shares 15 pitched channels among the performers. The WAV renders all voices in 24-bit stereo at 48 kHz. None of these formats reconstructs stadium sound from the events.

## Route a smaller package

Use the outputs above to assemble a local dependency graph. This example declares the CSV as a required source for the SVG so an editor can check the values behind the map.

```sh
printf '%s\n' '{"pressure.svg":["pressure.csv"]}' > lab/needs.json
remontada pack lab/pressure.csv lab/pressure.svg lab/messi.kns --needs lab/needs.json --out lab/lab.kaog
remontada graph lab/lab.kaog --out lab/lab-graph.html
remontada route lab/lab.kaog --target pressure.svg --out lab/map.kaog
remontada unpack lab/map.kaog --out lab/map
```

Open `lab/lab-graph.html`. The map route extracts the CSV and SVG and leaves the score behind. See the [packet guide](PACKETS.md) for delta delivery, audio reconstruction and the optional `--crow` switch for English status notes.

To test a smaller video copy, install FFmpeg with libx264 and ffprobe.

```sh
remontada compact examples/compound/para-leo-vertical.mp4 --out lab/preview.mp4
```

On this sample, FFmpeg 7.1.5 reduced 3,218,885 bytes to 2,368,382 bytes (26.4% smaller). Mean luma SSIM was 0.9951 and the lowest frame scored 0.9935. Results vary by source and encoder. If the candidate misses the quality or stream checks or saves no space, the command copies the original and reports `changed=false`.

## Benchmark the scorer with ONNX and MLflow

Use a fresh Python 3.12 environment with the core package for the optional benchmark. Run from the repository root with `lab/` already created.

```sh
python -m pip install -r benchmark/runtime-requirements.txt
export PYTHONPATH=src OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python benchmark/runtime.py --repeats 50 --onnx lab/recall.onnx --mlflow lab/mlruns --out lab/runtime.json
python -m unittest discover -s benchmark -p 'test_runtime.py'
```

The [runtime comparison](RUNTIME.md) times the complete recall selector and compares Python and ONNX scoring on the same prepared rows. It checks score differences and selected links. Detection and video decoding fall outside these timings. Keep the local MLflow log private and use the JSON report for comparisons.

## Credits

Match events from [StatsBomb Open Data](https://github.com/hudl/open-data).

<img src="../assets/statsbomb.png" width="210" alt="StatsBomb">

Editing workflow inspired by [Compound](https://compound.mov/).
