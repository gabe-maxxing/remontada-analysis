# Compact football tracks in Kaoly

[Kaoly source](../src/remontada/routes.kao) · [Round-trip tests](../tests/test_routes.kao) · [Control rule and focus trails](TOUCH.md)

KRT1 stores the track stream for offline review in a `.messi` container. Decode a whole clip to recover the players, ball and control hypotheses. The stream contains coordinates and labels. Keep the original video and detector reports separately for editing, recalibration and model evaluation.

## Try it

Run from the repository root with the package installed.

```python
import json
from pathlib import Path
import zlib

from remontada import routes, touch

raw = json.loads(Path("examples/tracks.json").read_text())
review = touch.analyse(raw, focus="1.24")
packed = routes.encode_tracks(review)
restored = routes.decode_tracks(packed)
print(restored["focus"]["measured_steps"])
assert routes.encode_tracks(restored) == packed

projection = dict(width=raw["width"], height=raw["height"], fps=raw["fps"],
                  frames=[{k: f[k] for k in ("frame", "shot", "people")}
                          for f in raw["frames"]])
assert routes.decode_tracks(routes.encode_tracks(raw)) == projection
for report in (raw, projection, touch.analyse(raw), review):
    data = json.dumps(report, ensure_ascii=False, separators=(",", ":")).encode()
    print(len(data), len(zlib.compress(data, 9)), len(routes.encode_tracks(report)))
```

## Measured sizes

The [example](../examples/tracks.json) has 75 frames and 1,339 player observations. Sizes below are bytes, excluding the container. Compression results can vary with the zlib version.

| Input | Compact JSON | JSON + zlib 9 | KRT1 |
| --- | ---: | ---: | ---: |
| Original report, including fields omitted by KRT1 | 100,217 | 16,861 | 7,657 |
| Same fields as decoded from the original report | 96,530 | 15,927 | 7,657 |
| Control review, all tracks | 140,464 | 13,996 | 5,647 |
| Control review, focus on 1.24 | 140,716 | 14,149 | 5,664 |

KRT1 uses **51.9% fewer bytes** than zlib on the same JSON fields in the second row. All projected values for that example survive exactly. The last two rows contain selected ball positions and omit detector confidences, so compare sizes within each row. The results describe one clip and do not predict video bitrate.

## What survives

- Width, height, frame rate, illustrative flag when supplied, frame numbers, shots and local IDs. Identical IDs on opposite sides of a cut never share a motion predictor.
- Foot positions, player boxes, metre coordinates, detector confidence, team and team confidence when supplied. Missing fields and explicit nulls remain distinct.
- Ball status and position, optional airborne flag and uncertainty radius, possible owner, reason and uncertain focus intervals. A suggested owner is a hypothesis. Run the decision rule on the original evidence before encoding.
- Focus segments reference decoded player positions. Distance and measured step count come from the original analysis. Rounding can make the distance recomputed from decoded coordinates differ slightly.

### Reading the ball source

Both `touch.analyse` and KRT1 preserve `ball.source` when supplied. The [click-guided tracer](SEEDBALL.md) marks a human anchor as `manual`, a template match as `optical` and a missing position as `none`. An observed position can also carry an explicit `detector` tag. An untagged observation remains untagged. Status alone cannot tell you how an observation was made. Existing KRT1 records retain their original untagged status codes. Use the updated reader for tagged clips.

`airborne` and `uncertainty_px` travel with the selected observation when provided, including an explicit null radius. Keep the enriched report for the anchor frame number and the tracer's explanation for discarded matches. The frame-level `reason` in the review explains the control decision.

Extra fields such as raw ball candidates, appearance embeddings, camera offsets, detector internals and summary counters are omitted. Use `touch.analyse` before packing when you need ball selection, illustrative labelling or possible control. Treat decoded strings as untrusted text when displaying them.

| Quantity | Grid | Maximum absolute error per component |
| --- | ---: | ---: |
| Image position, box edge, ball uncertainty radius | 0.25 px | 0.125 px |
| Pitch coordinates | 0.01 m | 0.005 m |
| Confidence | 0.001 | 0.0005 |

## Format and limits

A four-byte ASCII `KRT1` signature precedes one zlib stream. Frame rate and focus distance use little-endian binary64. The first occurrence of an ID defines a table entry. Later occurrences refer to its index. Coordinates are rounded before subtraction, predicted from the previous observation of the same field and ID within the shot, then encoded as signed differences using ZigZag and unsigned base-128 integers. Frame gaps also use base-128 integers. A shot change resets coordinate history. No prediction inserts observations in gaps.

The reader rejects malformed streams, trailing bytes, noncanonical integers, duplicate IDs within a frame, invalid owner references, inconsistent focus intervals and boxes that collapse under rounding. It accepts dimensions from 1 to 65,535 pixels, nonnegative 31-bit frame and shot numbers, printable strings up to 255 UTF-8 bytes, 65,535 IDs, 50,000 frames, 128 people per frame, 250,000 observations and 32 MiB of inflated binary records. Decoded objects need additional memory. The zlib checksum detects accidental damage. Verify provenance separately before sharing data.

```sh
python -m unittest discover -s tests -p 'test_routes.py'
```

Editing workflow inspired by [Compound](https://compound.mov/).
