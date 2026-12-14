# Trace a ball from a few clicks

[Kaoly source](../src/remontada/seedball.kao) · [Synthetic tests](../tests/test_seedball.kao) · [Control hypotheses](TOUCH.md)

A small ball can disappear from detector output while remaining visible in the original footage. The optional CPU tracer follows the appearance of the ball near manually chosen centres. It uses OpenCV and NumPy from the [tracking environment](../requirements.txt).

## Choose the clicks

Use `remontada follow tracks.json --out follow.html` and open the page. Select **Open local video** and load the matching original. Choose **Mark ball**, click its centre and step to another clear frame. **Save seeds.json** exports the points in report pixels. **Remove mark** undoes a point at the current frame. The local browser keeps your footage on this machine.

Use the original clip that produced the report. It must start at the same frame and have the same frame rate and aspect ratio. The report can cover a shorter prefix, with consecutive frames numbered from zero. The tracer checks dimensions, timing and readability. It cannot verify that two clips show the same scene.

Inspect a clear frame in each shot. Record the centre of the ball in **report pixels**, measured from the top left. For a 1920 × 1080 source and a 960 × 540 report, divide both coordinates by two. Save your clicks as a JSON object in `seeds.json`. This example uses invented coordinates.

```json
{"5": [312.5, 283], "22": [360, 279.5]}
```

With the package installed, choose a fresh output file and run the tracer before [reviewing possible control](TOUCH.md).

```sh
remontada ball input.mp4 tracks.json --seeds seeds.json --out enriched.json
remontada follow enriched.json --out review.json
```

From Python, call `remontada.seedball.trace_ball(source, report, seeds)` with a local path and two decoded JSON objects. The returned copy replaces every frame's `ball` and keeps the original candidate boxes and explicit airborne flags. Keep the enriched report for provenance. The viewer labels hand-marked and optical positions separately. The full report also gives the anchor frame.

## What a position means

| `status` | `source` | Interpretation |
| --- | --- | --- |
| observed | manual | The click itself, even if a person chose the wrong object |
| observed | optical | A local visual match, with `seed` giving its anchor frame |
| missing | none | No accepted match, so `xy` is null |

Each click supplies a fixed grayscale template. At 960 pixels wide, this patch is 9 × 9 pixels. Normalized cross-correlation searches near the previous match. Weak contrast, an ambiguous peak or a peak on the search boundary stops propagation. Each direction covers up to 15 frames at 25 fps, with a hard cap of 16 at higher rates. The reverse search uses a short buffer and the reported shot boundary resets both directions.

When two estimates agree, the closer click in time wins. If their distance exceeds one quarter of the template width the tracer abstains. Inspect gaps before adding a click on the far side of an occlusion. Rapid kicks, camera cuts missing from the report, pitch markings and large changes of scale can still cause drift. There is no calibrated uncertainty estimate. A nearby player may have had a chance to control the ball. A single camera view cannot establish possession.

## Local spot check

One three-second shot at 25 fps gave the following coverage in 960 × 540 report pixels.

| Method | Positions available | Missing |
| --- | --- | --- |
| [TrackPlus](TRACKPLUS.md) | 11 detections + 2 interpolations | 62 |
| Click-guided tracing | 5 clicks + 65 optical matches | 5 |

Of the 75 frames, 70 had a position after manual assistance. On 12 additional frames sampled every sixth frame starting at frame 3, all 12 estimates could be compared with separately hand-marked centres. The Euclidean differences averaged 0.27 report pixels, with a median of 0.25 and maximum of 0.68. These small differences are sensitive to where a reviewer places the centre of a blurred ball. The checks come from the same shot and have no independent ground truth. Coverage alone gives no estimate of recall.

The clip and click data remain local. To replay the synthetic regression tests with OpenCV installed, run the following command from the repository root.

```sh
python -m unittest discover -s tests -p 'test_seedball.py'
```

Editing workflow inspired by [Compound](https://compound.mov/).
