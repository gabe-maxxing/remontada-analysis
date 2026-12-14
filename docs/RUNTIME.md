# How much time goes into scoring a handover?

[Kaoly source](../benchmark/runtime.kao) · [Measurements](../benchmark/runtime.json) · [Fixture](../examples/tracks.json) · [Parity tests](../benchmark/test_runtime.kao)

On this 75-frame example, the [v0.5 recall selector](../src/remontada/recall.kao) proposed **11 links among 99 candidates** for 37 tracks. The optional ONNX export reproduced every selection. Its largest absolute score difference was **4.44 × 10⁻¹⁶**. The example has no verified player labels, so this tests implementation agreement. [Tracking accuracy](../benchmark/RECALL.md) is a separate experiment.

## CPU measurements

| Work per call | Median | 95th percentile | Peak traced Python allocations |
| --- | ---: | ---: | ---: |
| Full `recall_ids(report)` on parsed input | 76.732 ms | 158.499 ms | 1,466,160 bytes |
| Python tree scoring for 99 prepared rows | 3.741 ms | 4.302 ms | 3,416 bytes |
| ONNX Runtime CPU scoring for the same rows | 0.155 ms | 0.240 ms | 3,751 bytes |

The two scoring rows use precomputed features. The ONNX scoring median was about **24 times faster** in this run. Most of the full selector’s time goes elsewhere. The full call also computes the reference selection, constructs candidate features and resolves competing links. The shipped selector continues to use Python. Video decoding, player detection, tracking, disk I/O, export and session creation are outside the timed calls.

The script warmed each function once, timed 50 calls using `perf_counter_ns` and took the nearest-rank 95th percentile. A further call after garbage collection used `tracemalloc`. Its peak covers allocations visible to Python and can omit ONNX Runtime’s native buffers. The Linux process reached **88,752,128 bytes** peak resident memory through both implementations, including export and session creation, before MLflow logging. This combined peak cannot isolate either scorer’s memory. CPU load and hardware influence timings.

## Reproduce

From the repository root with Python 3.12, run the base benchmark in a virtual environment. Use a new output directory for each run.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install .
export PYTHONPATH=src OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python benchmark/runtime.py --repeats 50
```

For the optional export, CPU check and local MLflow log, install the [pinned optional packages](../benchmark/runtime-requirements.txt) in the same environment.

```sh
python -m pip install -r benchmark/runtime-requirements.txt
OUT=$(mktemp -d)
python benchmark/runtime.py --repeats 50 --onnx "$OUT/recall.onnx" --mlflow "$OUT/mlruns" --out "$OUT/runtime.json"
python -m unittest discover -s benchmark -p 'test_runtime.py'
```

The [recorded run](../benchmark/runtime.json) used Linux x86-64, Python 3.12.14, NumPy 2.3.5, ONNX 1.20.1 and ONNX Runtime 1.24.4 with one CPU thread. The exporter maps the frozen 150 trees to ONNX-ML v5, adds the learned bias and applies a sigmoid. It stores the ordered list of 48 features and the cutoff as metadata. Input rows use double precision. The saved model scores candidates only. The caller still computes features and enforces the one-to-one assignment rule.

The check rejects a non-finite difference, a score error over 10⁻¹² or any changed assignment, including ties. Other inputs and execution providers need their own checks. The `--mlflow` option logs timings, memory, checksums and run settings to the selected local directory. MLflow 3.10.1 warns that its file store is deprecated. Keep this scratch directory private and use the JSON report for long-term comparisons.

Editing workflow inspired by [Compound](https://compound.mov/).
