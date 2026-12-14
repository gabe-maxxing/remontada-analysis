# Calibrate two kits from examples in your clip

[Kaoly source](../src/remontada/shirtref.kao) · [Generated shirt tests](../tests/test_shirtref.kao) · [Torso descriptors](../src/remontada/vision.kao) · [Display colours](KITVIEW.md)

Use the original footage to choose two distinct outfield kits. Inspect the start, middle and end of each reference track. Choose players whose shirts stay visible across several frames. Avoid officials, goalkeepers with different shirts and any track that changes person.

## Run locally

Follow the [video setup](../README.md#track-your-own-clip) and run the tracker with `--enrich`. This saves a 64-bin shirt descriptor in each usable observation. The public coordinate-only example has no descriptors. Keep your report and reference IDs local.

In `teams.json`, list the shot number as a string and use local IDs from that shot. Replace the illustrative IDs below with yours. At least one reference per kit is required. Multiple examples can cover different parts of the pitch.

```json
{
  "1": {
    "A": ["1.10", "1.11"],
    "B": ["1.20", "1.21"]
  }
}
```

```sh
remontada teams tracks.json --seeds teams.json --out teams.kaog
```

The command creates a new report. Use `--out calibrated.json` for a plain JSON report. In Python, compare how many observations have a label before and after calibration.

```python
import json
from collections import Counter
from pathlib import Path
from remontada.shirtref import calibrate_teams

raw = json.loads(Path("tracks.json").read_text())
seeds = json.loads(Path("teams.json").read_text())
calibrated = calibrate_teams(raw, seeds)
for report in (raw, calibrated):
    print(Counter(p.get("team") for f in report["frames"] for p in f["people"]))
```

Coverage can fall when the rule withholds guesses. Measuring accuracy requires independent shirt labels. The optional [display filter](KITVIEW.md) reads the results and changes colours for viewing. No recoloured pixels enter the calibration.

## How a shirt gets a label

1. Each seed needs at least three descriptors with less than 25% box overlap and detector confidence of at least 0.20. A median histogram represents each seed ID. A second median gives each ID equal influence on the kit reference. Inconsistent, missing or indistinguishable references raise an error. Recheck the IDs or omit the affected shot.
2. A shirt is compared to both references using the overlap of their square-root RGB histograms. The rule also estimates mean RGB from the squared bins and divides each channel by mean brightness, with a floor of 12 on the 0–255 scale. This lets a similar shirt survive a moderate brightness change. An exposure ratio above 1.55 or a normalized channel difference above 0.16 rules the comparison out.
3. A vote needs similarity of at least 0.78 and a lead of 0.18. Missing descriptors, overlap of 40% or more and weak detections get no vote. A track needs at least three votes for one kit and at least 65% support among usable descriptors. Two votes on each side suggest an ID switch and suppress the whole track. Each labelled frame also needs a matching vote in an adjacent frame.
4. Unknown shirts get `team: null` and zero confidence. Confidence is a heuristic capped at 0.90 before reducing it for overlap. Existing labels keep their previous score as an upper bound. Only `team` and `team_confidence` change in the selected shots. The input report and all unseeded shots stay intact.

The rule cannot distinguish teammates wearing the same colours. It can miss a swap between teammates, shared sponsor patterns, harsh shadows or a bad reference. A perfectly consistent pair of reversed seed lists also reverses the output labels. Review each shot separately.

## Check the lighting example

```sh
python -m unittest discover -s tests -p 'test_shirtref.py'
```

The synthetic fixture varies red and blue shirt brightness from 70% to 100%. All 24 target observations retain their expected kit and all 12 yellow observations stay unknown. The tests also exercise heavy shadows, an identity switch, missing evidence and a camera cut. These controlled patches do not establish accuracy on match footage.

Editing workflow inspired by [Compound](https://compound.mov/).
