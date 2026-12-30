# Following a loose ball and reviewing a returning ID

[Kaoly source](../src/remontada/trackplus.kao) · [Synthetic trials](../tests/test_trackplus.kao) · [Tracker input](../trace.kao)

Use a local tracking report. The optional `--enrich` switch on the video tracker supplies camera offsets and shirt descriptors. The example below runs with the regular library dependencies and leaves the input unchanged.

```python
import json
from pathlib import Path
from remontada.trackplus import enhance

report = json.loads(Path("examples/tracks.json").read_text())
result = enhance(report)
print(result["frames"][0]["ball"])
print(result["reid_proposals"])
```

## Ball path

Each frame can contain several `ball_candidates` in pixel coordinates, each a box ordered left, top, right, bottom. The ball is a single path per shot with breaks. Dynamic programming compares a new path against short hops between detections. The path rewards repeated compact boxes and penalizes unlikely movement, size changes and long gaps. A standalone detection does not start a path. Camera offsets, when present, are subtracted before estimating motion.

Each frame gets a `ball` record. Its `status` is `observed` for a selected detector box, `interpolated` for a point between linked boxes or `missing` if no supported estimate exists. `xy` gives the image position in the original frame and `candidate` the zero-based box index when observed. Interpolation only fills supplied frames between endpoints separated by at most 0.16 seconds within a shot. The uncertainty radius in pixels starts at half the detection diagonal and grows with time from the closest endpoint. It is a heuristic for review, without a statistical coverage guarantee.

On the public 75-frame example there are 11 selected detections, two interpolated points and 62 missing positions. No ground truth for that ball is available.

## Long gaps

The ordinary candidate window ends at 0.84 seconds. The extra review list considers gaps above 0.84 through 3.0 seconds between endpoint frames. Each endpoint needs at least six visible shirt descriptors and a stable motion estimate. The rule compares appearance, kit votes, displacement, velocity and direction of travel. It requires a mutual best match with a margin over other candidates, including short ones. No proposed pair crosses a camera cut. IDs stay local and unchanged. These suggestions are independent of any short-gap selector, so review conflicts before joining anything.

Each proposal records the shot, source ID, target ID, elapsed seconds, cosine similarity, motion residual in image widths and matching cost. Shirt similarities cannot establish a player's name. When teammates look alike or a player changes direction, the estimate can be wrong.

### Three-second boundary

TrackPlus searches integer frame numbers and checks the elapsed time before scoring a rival. Previously, adding a fractional frame interval to the last frame number could round the upper bound up. A player arriving just after three seconds could then appear in the review list or suppress an earlier return. The cutoff now uses the frame difference divided by the frame rate. A return at exactly three seconds still counts.

The [boundary test](../tests/test_trackplus.kao) places a candidate 75 frames after the source ends, alone or alongside an earlier return at 26 frames. It runs at 24.95 fps, 25 fps and the adjacent floating-point values on both sides of 25. Each case starts at frame 0, 1,000 and 2⁵². An equally good eligible rival requires abstention.

| 24 synthetic boundary cases | Correct proposals | Wrong proposals | Missed proposals |
| --- | ---: | ---: | ---: |
| [`bf20552`](https://github.com/gabe-maxxing/remontada-analysis/tree/bf20552f93110e50eee9305cce45386a09e3ca65) | 9 | 3 | 3 |
| Elapsed-time check | 12 | 0 | 0 |

These cases test the timing rule at numerical extremes. They do not estimate how often the error occurs in match footage.

TrackPlus also reuses the validated positions when no frame supplies a camera offset. It only builds motion fits for tracks with shirt evidence near either end. The 0.8-second windows still include positions with missing shirts, and reports with camera offsets still undergo both raw and stabilised coordinate checks.

## Check a pitch projection

Supply corresponding image pixels and known 105 × 68 metre landmarks on the same frame. A normalized direct linear transform estimates the homography and checks for degeneracy, a horizon inside the pitch and reprojection errors. Include separate landmarks to measure error beyond the fit. Four anchors alone can give near-zero fit error on a wrong correspondence.

```python
from remontada.trackplus import calibrate

fit = calibrate(
    [[0, 0], [210, 0], [210, 136], [0, 136]],
    [[0, 0], [105, 0], [105, 68], [0, 68]],
    check_pixels=[[105, 68]], check_metres=[[52.5, 34]],
    tolerance=1.0,
)
print(fit["matrix"], fit["fit_max_m"], fit["check_max_m"])
```

The example is synthetic. In a real frame, label the field landmarks first. This tool validates supplied correspondences. The tracker still uses its `PITCH` anchors and camera estimates. A missing independent check leaves `check_max_m` unset.

## Reproduce the stress test

```sh
python -m pip install .
python tests/test_trackplus.py
python -m unittest discover -s tests -p test_trackplus.py
```

The fixture runs 64 synthetic sequences of 49 frames. Each scene includes a camera pan, a moving ball with noisy boxes, extra false candidates, a forced three-frame gap and random dropouts. The return test compares 64 true handovers using four cases equally often. The decoy wears a different shirt, the returning player lacks descriptors, both options are indistinguishable, or an identical shirt returns 20 pixels off course.

| Result | Count |
| --- | ---: |
| Selected ball observations | 2,533 |
| Interpolated ball positions | 548 |
| Missing ball positions | 55 |
| Within 8 pixels of the simulated ball | 3,029 of 3,136 |
| Wrong by more than 8 pixels | 52 |
| Correct return proposals | 32 of 64 |
| False return proposals | 0 |

All 32 remaining returns were missed. The smooth paths and simple shirt vectors make the fixture easier than match footage. Its results test the specific generator. They do not measure performance on real video.

Editing workflow inspired by [Compound](https://compound.mov/).
