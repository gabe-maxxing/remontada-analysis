# Automatic pitch anchors for a full-field view

[Kaoly source](../src/remontada/pitchauto.kao) · [Test generator](../tests/test_pitchauto.kao) · [Independent projection checks](TRACKPLUS.md) · [Video tracker](../trace.kao)

Choose a wide frame where the entire white perimeter, both penalty areas, the halfway line and the centre circle are visible. The view must be from the side with the goals on the left and right. The model assumes a 105 × 68 metre pitch. The left edge in the image defines zero along the length of the pitch. It does not infer a team's attacking direction.

## Create anchors for frame zero

Install the video dependencies from the [main guide](../README.md#track-your-own-clip). The detector uses NumPy and lazily imports OpenCV. For a local video, read an unscaled BGR frame and keep the returned `trace_pixels` when writing the tracker input.

```python
import json
from pathlib import Path
import cv2
from remontada.pitchauto import detect_pitch

video = cv2.VideoCapture("wide.mp4")
ok, image = video.read()
video.release()
if not ok:
    raise ValueError("Cannot read the first frame")
result = detect_pitch(image)
anchors = {"0": [result["trace_pixels"], result["metres"]]}
with Path("pitch.json").open("x") as output:
    json.dump(anchors, output)
print(result["support"])
```

```sh
CLIP=wide.mp4 PITCH=pitch.json FRAMES=150 python generated/trace.py
```

`pixels` gives the corners at the original resolution and `matrix` maps original pixels to metres. `trace_pixels` and `trace_size` use the tracker's 960-pixel-wide frame and even height. To add anchors for another shot, repeat the detection on that frame and use its zero-based frame number as a string key. Calibrate after each cut. Check the projection against independent visible landmarks as described in [TrackPlus](TRACKPLUS.md#check-a-pitch-projection).

## When to abstain

The detector masks bright, low-saturation lines near green turf. It closes short breaks and proposes a quadrilateral, then robustly fits each sideline and intersects adjacent lines. It rectifies the view to check interior markings. The `support` fractions describe grass coverage and white-line agreement at expected locations. They are diagnostics without a probability interpretation.

The function raises `ValueError` on incomplete, ambiguous or unsupported views. For cropped broadcasts, obstructed lines, nonstandard dimensions or steep camera angles, use measured correspondences. A successful fit does not resolve team orientation, optical distortion or camera drift. The existing tracker accepts the resulting anchor file. Automatic detection is an optional preprocessing step.

## Reproduce the measurement

```sh
python -m pip install . -r benchmark/requirements.txt
python tests/test_pitchauto.py
python -m unittest discover -s tests -p test_pitchauto.py
```

We projected a synthetic marked pitch into 24 perspective views. Each was also tested with 34 randomly placed disks, a score caption and additive brightness noise. Each accepted view contributes five interior points outside the painted-line checks. The errors below compare their reconstructed positions with the known metre coordinates. The two rows reuse the same underlying views.

| Input | Accepted | Rejected | Checked points | Median error | Maximum error |
| --- | ---: | ---: | ---: | ---: | ---: |
| Synthetic clear | 24 | 0 | 120 | 0.165 m | 0.431 m |
| Synthetic clutter | 23 | 1 | 115 | 0.171 m | 0.465 m |

The test separately checks a cropped pitch, an absent centre circle, a blank frame and invalid dimensions. These results cover a controlled generator with a regulation pitch. Independent validation on labelled match footage remains open.

Editing workflow inspired by [Compound](https://compound.mov/).
