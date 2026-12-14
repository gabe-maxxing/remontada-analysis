# Follow a track and inspect possible control

[Kaoly source](../src/remontada/touch.kao) · [Rule tests](../tests/test_touch.kao) · [Ball paths](TRACKPLUS.md)

Use the local ID from your tracking report. From the repository root with the package installed, choose a fresh output path.

```sh
remontada follow examples/tracks.json --player 1.24 --out report.json
```

Omit `--player` for the whole scene. The result always includes all frames and all visible people so a viewer can switch between tracks. The same analysis works from Python.

```python
import json
from pathlib import Path
from remontada import touch

report = json.loads(Path("examples/tracks.json").read_text())
scene = touch.analyse(report, focus="1.24")
print(scene["focus"]["intervals"])
print(scene["focus"]["distance_m"], scene["focus"]["measured_steps"])
```

## Reading a trail

Each segment contains consecutive foot positions in image pixels. Both `start` and `end` are inclusive frame numbers. A skipped frame or invisible player ends that segment. An ID reused across separate shots cannot identify a single subject, so the focus request then raises an error. Use distinct shot-prefixed IDs such as `1.24`.

`distance_m` sums straight-line distances between consecutive positions measured in metres on the 105 × 68 pitch. Check `measured_steps` for coverage. A gap or a missing measurement contributes no distance. A track with zero measured steps returns `null`. Detector jitter and calibration drift can inflate the distance. Avoid using it as a fitness or sprint statistic.

The [sample](../examples/tracks.json) retains all 1,339 player observations over 75 frames. Track `1.24` has 7 measured steps adding up to 8.68 m. The ball has 11 selected detections outside reach, two interpolated positions and 62 missing positions. The rule leaves control undecided throughout. This clip has no ground truth for possession.

## When the rule suggests control

- A supplied `ball` has a `status` of `observed`, `interpolated` or `missing`, plus `xy` in pixels or `null` when missing. Optional fields are `airborne` and `uncertainty_px`. Frames without a ball record use [TrackPlus](TRACKPLUS.md) on the candidate boxes. Only observed positions qualify.
- Each person's `xy` is the foot position. The optional person `box` gives left, top, right and bottom in pixels. Body height sets the distance scale. Older reports fall back to 10% of image height, which can misrepresent perspective.
- The ball must be within 0.35 body heights of the foot and no more than 0.24 heights above or 0.18 below. An airborne flag or uncertainty radius above 0.16 heights rules out control. The nearest player must beat the next by at least 0.13 heights plus the normalized uncertainty radius.
- An incoming ball moving faster than five body heights per second between consecutive frames rules out control. Supplied camera translations are removed for this test. The same player must qualify in at least two consecutive frames in one shot. No control carries across cuts, missing observations or interpolations.

A frame's `owner` is the suggested local ID or `null`. Read `reason` alongside it. Each focus interval marks one uninterrupted period of possible control and carries `uncertain: true`. These intervals are review prompts. Single touches can be missed, a ball passing overhead can appear beside a foot and two players can compete for the same ball. A single camera cannot establish ball height from these coordinates.

The analysis passes through `team` and `team_confidence` when available. It leaves absent fields unknown and omits appearance vectors. A team label alone never establishes player identity.

```sh
python -m unittest discover -s tests -p 'test_touch.py'
```

Editing workflow inspired by [Compound](https://compound.mov/).
