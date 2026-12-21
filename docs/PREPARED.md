# Prepare a tracking report once

[Kaoly source](../src/remontada/prepared.kao) · [Regression tests](../tests/test_prepared.kao) · [Hybrid policy](../benchmark/HYBRID.md) · [Model-only measurements](RUNTIME.md)

The optional `prepared_ids(report)` path runs the same v0.6 hybrid policy with shared calculations. In the [37-track example](../examples/tracks.json), median processing time fell from **69.88 ms to 23.00 ms** per parsed report. Both paths returned the same 99 candidate records and selected the same 11 links.

## What changes inside the call?

The selector groups observations by shot and track, prepares shirt and camera evidence once, and reuses the candidates across scoring steps. With camera offsets, it computes both the original image coordinates for the reference ranking and corrected coordinates for selection. It shares endpoint fits between checking the quality of visual evidence and comparing possible matches.

The implementation reuses the existing scoring, feature and assignment functions. Prepared data stays inside one call. The original weights, one-to-one assignment, confidence thresholds and reference outputs remain available. No ONNX installation or model conversion is required.

## CPU measurements

| Parsed report | Candidates | Original hybrid | Prepared hybrid | Ratio |
| --- | ---: | ---: | ---: | ---: |
| Public Bundesliga example | 99 | 69.88 ms | 23.00 ms | 3.04× |
| Simulated crossing with complete input | 121 | 95.27 ms | 31.29 ms | 3.04× |
| Same crossing without shirt vectors | 121 | 28.93 ms | 16.11 ms | 1.80× |

These are medians for 30 timed calls per method on one Linux x86-64 host with Python 3.12.14. Each method ran once before timing. Calls alternated order on successive rounds. Hardware and concurrent work affect timing. The measurements exclude file I/O, detection, tracking and video rendering. They cover the entire hybrid selection step, while the [ONNX experiment](RUNTIME.md) times scoring on previously extracted features separately.

We also checked exact JSON equality across 15 locally generated [SportsMOT validation replays](../benchmark/RECALL.md), covering 15,750 candidate pairs and 731 selected links. Equality shows that the two implementations agree on these inputs. It does not measure recognition accuracy. Keep the parity tests when updating any selector.

## Memory without camera offsets

The [cue parser](../src/remontada/selection.kao) now reuses a frame when its shot has no camera offsets. The scoring code treats these frames as read-only. Shots with offsets still get new coordinates. The [mixed-shot test](../tests/test_selection.kao) checks both cases in one report and verifies the input stays unchanged.

We compared [`ec9ed6d`](https://github.com/gabe-maxxing/remontada-analysis/tree/ec9ed6d155272d48ab4d201e10a92b4686d9fad5) with this change on the same 15 controlled SportsMOT validation replays. Peak Python allocations fell on all 15 clips. The complete JSON output of `prepared_ids` was byte-identical across revisions for all 15,750 candidates, including 731 selected links.

| Median peak per parsed clip | Before | After | Reduction |
| --- | ---: | ---: | ---: |
| Cue preparation alone (`_signals`) | 2,866,944 B | 513,936 B | 82.07% |
| Entire `prepared_ids` call, including cues | 7,564,868 B | 5,579,976 B | 26.24% |

To reproduce, generate the [validation replays](../benchmark/RECALL.md#reproduce-the-numbers) and read each file's `report` field. On Python 3.12.14 x86-64, warm up `prepared_ids` once per clip. For each row separately, call `gc.collect()`, start `tracemalloc`, run the function once and read `get_traced_memory()[1]` while retaining its result. Stop tracing before the next measurement. Take the median across clips. This measures temporary Python allocations including the result. It excludes input parsing, video processing and memory outside the Python allocator.

## Repeat the comparison

Run from the repository root with the package dependencies installed.

```sh
export PYTHONPATH=src:benchmark OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m unittest discover -s tests -p 'test_prepared.py'
python - <<'PY'
import json
from pathlib import Path
from statistics import median
from time import perf_counter_ns
from challenge import generate, ablate
from remontada.hybrid import hybrid_ids
from remontada.prepared import prepared_ids

example = json.loads(Path('examples/tracks.json').read_text())
crossing, _ = generate('combined', 30001)
methods = [hybrid_ids, prepared_ids]
for report in (example, crossing, ablate(crossing, 'without_embedding')):
    a, b = [method(report) for method in methods]
    assert json.dumps(a) == json.dumps(b)
    times = {method: [] for method in methods}
    for i in range(30):
        for method in methods if i % 2 == 0 else reversed(methods):
            start = perf_counter_ns()
            method(report)
            times[method].append((perf_counter_ns() - start) / 1e6)
    print(len(a['links']), *(median(times[f]) for f in methods))
PY
```

Editing workflow inspired by [Compound](https://compound.mov/).
