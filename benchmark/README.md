# Which football tracks can we trust?

[Preprint](../paper/identity.pdf) · [Kaoly ranker](../src/remontada/identity.kao) · [Frozen weights](../src/remontada/weights.json) · [Training results](train.json) · [Validation results](val.json)

**v0.6 hybrid selection** · [Compare motion and shirt checks on crossings](HYBRID.md), including a run with half of the tracks missing shirt information.

**v0.5 recall study** · [See why 205 handovers were recovered and one was lost](RECALL.md) across the same validation replays, six further noise draws and a separate synthetic stress test.

**v0.4 update** · [Compare the 11 benchmark reports](SUITE.md), including the high-precision selection, eight tracker configurations, review effort, robustness checks and synthetic crossings. The original paper and the experiments below retain their published definitions.

A tracker can give one player several IDs or keep one ID while switching from one player to another. This study asks two questions. Can we rank tracks by how consistently they follow one person? Can we suggest which track picks up where another ends?

**On 15 held-out football clips**, at 80% observation coverage, the learned ranking reduced the share of observations assigned to a track’s minority identities from **6.82% to 4.25%**. The learned continuation score reached **86.20% F1**, compared with **81.42%** for forward motion alone. These results come from a controlled replay of [SportsMOT](https://github.com/MCG-NJU/SportsMOT) annotations through ByteTrack. They describe this replay protocol.

The [interactive Bundesliga example](../examples/ids.html) is a separate case. In three seconds, its detector and tracker emitted 37 IDs and 1,339 observations. Discarding IDs seen at most ten times would remove nine IDs and 50 observations. Without verified identities, we cannot tell how many of those removals would be mistakes. The example was excluded from fitting and evaluation. The [ranker](../src/remontada/identity.kao) preserves every ID and returns proposed links for review.

## Read the results

### One ID can contain several people

An **observation** is one tracking ID in one frame. Each replay observation has a source identity available to the evaluator. If an ID follows one player for eight frames and another for four, its minority count is four. In general, for a track of length `n` with `m` observations of its most frequent source identity, the count is `n − m`. We divide the sum of minority counts by the number of retained observations. Lower is better. A one-frame track always has zero minority observations. Splitting a player into several pure fragments also incurs no penalty here, so we evaluate continuations separately.

| SportsMOT football split | Source videos | Clips | Frames | Annotated boxes | Emitted observations | Tracker IDs | Minority observations |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Training | 4 | 15 | 11,113 | 145,228 | 123,134 | 1,936 | 9,828 |
| Validation | 5 | 15 | 9,058 | 117,115 | 98,957 | 1,673 | 6,629 |

**Same number of IDs.** Within each clip, let `k` be the number of IDs with more than ten observations. Keep the top `k` by length or by model weight. Ties in this evaluation use ascending ID strings. The table pools validation counts across clips.

| Ranking | IDs kept | Observations kept | Retention | Minority count | Minority rate |
| --- | ---: | ---: | ---: | ---: | ---: |
| Length | 881 | 96,822 | 97.84% | 6,259 | 6.46% |
| Weight | 881 | 84,341 | 85.23% | 3,745 | 4.44% |

At the same ID budget, weight retains 12,481 fewer observations. That trade-off matters if the aim is to preserve as much footage as possible.

**Same observation coverage.** For each ranking, take the first 80% of each clip’s emitted observations in track order. If only a fraction of the last track fits, count the same fraction of its minority observations. This assigns constant risk within that track. A fractional count is an evaluation convention, never a partial frame in the data.

| Ranking | Equivalent observations | Equivalent minority count | Minority rate |
| --- | ---: | ---: | ---: |
| Length | 79,165.6 | 5,401.25 | 6.82% |
| Weight | 79,165.6 | 3,364.25 | 4.25% |

The difference is **−2.57 percentage points**. Weight had the lower rate on 13 of 15 validation clips.

### Does the next ID pick up the same player?

A candidate runs from the last observation of track A to the first of track B within the same shot. Let `Δ` be the difference in their frame numbers. Require `0 < Δ ≤ 0.84 × fps`, or at most 20 missing frames at 25 fps. A **positive handover** has the same source identity at both endpoints, with no emitted observation of that identity under any ID strictly between them. Endpoint identities determine the label even if other parts of either track are mixed. Each ordered pair counts once.

Validation had 15,750 candidate pairs, including 740 positives. Recall measures recovery of these eligible handovers. Longer breaks and returns that fail the candidate rule are outside its denominator.

| Selection rule | True positives | False positives | Missed positives | Precision | Recall | F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Nearest endpoint | 558 | 200 | 182 | 73.61% | 75.41% | 74.50% |
| Forward extrapolation | 631 | 179 | 109 | 77.90% | 85.27% | 81.42% |
| Learned pair score | 653 | 122 | 87 | 84.26% | 88.24% | 86.20% |

The learned score exceeded forward extrapolation by **4.79 F1 points** using unrounded values, and had higher F1 on all 15 validation clips. It still suggested 122 incorrect links. Review suggestions before joining tracks.

[Metrics](metrics.kao) pool counts before division. Precision is `TP / (TP + FP)`, recall is `TP / (TP + FN)` and F1 is `2TP / (2TP + FP + FN)`. A zero denominator returns zero. Each training and validation report includes pooled totals, individual clips and `leave_one_video_out`. The latter removes all clips of one source video at a time and recomputes three differences in percentage points, in this order.

1. Weight minus length minority rate at 80% coverage.
2. Learned minus nearest F1.
3. Learned minus forward F1.

With each validation source omitted in turn, the first difference ranged from −2.69 to −2.40 points and the third from +3.46 to +5.42 points. This sensitivity check keeps the model fixed. Five source videos offer limited evidence about other competitions, cameras or detectors. These ranges are descriptive, with no claim of statistical significance.

### Which links should a reviewer check first?

The [Kaoly audit](audit.kao) flags low-scoring links among the learned model’s existing greedy suggestions. It leaves every ID and assignment in place. On the 15 training clips, we tried every distinct suggested score as a cutoff, keeping ties together. We chose the cutoff that retained the most suggestions while reaching **at least 95% pooled precision**. Keeping scores `≥ 0.8528577412714227` retained 444 of 874 training links, of which 422 were correct (95.05%).

We froze that cutoff and applied it to the same 15 validation clips used above. This exploratory analysis counts flagged correct links as missed when scoring the retained set. Recall still uses all 740 eligible handovers. We did not simulate a reviewer correcting links.

| Validation set | Links | Correct | Incorrect | Precision | Recall | F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| All suggestions | 775 | 653 | 122 | 84.26% | 88.24% | 86.20% |
| Retained | 399 | 369 | 30 | 92.48% | 49.86% | 64.79% |

Reviewing the **376 flagged links** first would surface 92 of 122 errors (75.41%) alongside 284 correct links. The retained set still contains 30 errors and falls short of the training precision target. In the [per-source results](audit.json), retained precision ranges from 90.43% to 100% across five validation videos. The 100% result covers just 16 links. Use the cutoff to prioritise review. It offers no guarantee that a link is safe to merge.

### Exploratory sensitivity

After validation, we repeated the replay four times with new noise on the **same 15 clips**. The [script](sensitivity.kao) checks the frozen model digest, takes draw zero from [val.json](val.json) and changes only the seed input to `val-r{r}/{name}` for draws 1 through 4. It keeps all coefficients and thresholds fixed. Each [draw](sensitivity.json) pools its own clip counts.

| Metric across five draws | Baseline range | Learned range | Within-draw change |
| --- | ---: | ---: | ---: |
| Minority rate at 80% coverage, versus length | 5.06–6.82% | 2.59–4.25% | 2.48–2.86 percentage points lower |
| Handover F1, versus forward motion | 79.69–82.55% | 86.20–88.48% | 4.77–7.33 F1 points higher |

These post hoc ranges describe sensitivity to simulated noise. The videos repeat, so the five draws provide no additional independent footage.

## Reproduce the study

Run the following from the repository root in a fresh checkout. The commands use Python 3.12 on Linux, the generated Python alongside the Kaoly sources, and the [benchmark dependencies](requirements.txt). The replay runs on CPU without video or a detector. Review the [dataset terms](https://github.com/MCG-NJU/SportsMOT#license) before downloading labels.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install . -r benchmark/requirements.txt
export PYTHONPATH=src
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m unittest discover -s benchmark
python benchmark/sportsmot.py --fetch
python benchmark/sportsmot.py
```

The [loader](sportsmot.kao) checks each annotation file against [30 SHA-256 digests](labels.sha256). The second call verifies the local files offline. Keep `data/sportsmot/` and `data/replay/` local. The next steps replace the corresponding replay files and JSON reports. Fitting also replaces `src/remontada/weights.json`.

**To reproduce fitting**, run this block first. To evaluate only the published model, skip this block and use the shipped weights.

```sh
python benchmark/replay.py --split train
python benchmark/study.py fit
sha256sum src/remontada/weights.json
```

**To validate**, leave coefficients and thresholds fixed and run the following.

```sh
python benchmark/replay.py --split val
python benchmark/study.py validate
git diff -- src/remontada/weights.json benchmark/train.json benchmark/val.json
```

[Training commit d1b7aef](https://github.com/gabe-maxxing/remontada-analysis/commit/d1b7aef9687df704074bc95f9d59ff80d942070a) fixed the model before validation. Both reports record the same model SHA-256 digest, `d26992251f3ef5bd704f434ccf1623b9e8ac5aff1c7b274637888ab87bbb35af`. The [study script](study.kao) checks that the two splits share no source video prefix. It fits on training clips only. Validation reads the saved model without fitting. If a local refit differs, check library versions, numerical precision and the model digest before comparing results.

**Optional link audit.** Use the environment and verified SportsMOT labels from the setup above, the shipped weights and the original `train.json` and `val.json` reports. The repository excludes the local replays. Run each replay command below unless its 15 files already exist under `data/replay/train/` or `data/replay/val/`. If you cannot access the labels, you can still inspect [the published audit](audit.json) and run the [audit tests](test_audit.kao) with the unit test command above.

```sh
python benchmark/replay.py --split train
python benchmark/audit.py fit
python benchmark/replay.py --split val
python benchmark/audit.py validate
git diff -- benchmark/audit.json
```

`fit` replaces `benchmark/audit.json` with the training results and cutoff. It runs without validation data and leaves the model unchanged. `validate` reads that saved cutoff and adds the validation results. Both stages check the model digest and original pooled counts against the corresponding study report.

**Optional exploratory replay.** Once the verified labels, published model and validation report are in place, run the following to regenerate `benchmark/sensitivity.json` in two CPU processes. The additional observations stay in memory.

```sh
python benchmark/sensitivity.py
```

## How the replay works

[Replay code](replay.kao) starts a fresh Supervision 0.26.1 ByteTrack instance per clip at 25 fps, with activation threshold 0.25 and other defaults. Each clip is treated as one shot. Frames start at one. The replay uses the annotated 1280 × 720 image coordinates.

1. Seed NumPy PCG64 with the first eight bytes of SHA-256 of `split/clip_name`, interpreted as an unsigned big-endian integer. Process frames in order.
2. Independently drop each box with probability 0.12. Shuffle the remaining rows within each frame. Translate each box in both axes with independent zero-mean Gaussian noise of standard deviation 0.06 times its height. Keep its size and assign confidence 0.9.
3. Give ByteTrack boxes and scores. A shuffled row index allows the evaluator to recover the source label after tracking. Source IDs never enter the tracker’s features or the ranker’s input.
4. Save the bottom centre of every returned detection, including the first two observations of each track. The replay omits the pitch and trail filters from [the video pipeline](../trace.kao). It adds no fabricated false positives.

The primary results use one seed per clip. All draws use the same corruption process. Real detector confidence, missed detections during occlusion, camera cuts and spurious detections can behave differently. The experiment evaluates emitted tracks and possible links. It cannot establish end-to-end detector accuracy, HOTA, IDF1 or performance on the Bundesliga example.

## What the two weights mean

The [Kaoly model](../src/remontada/identity.kao) estimates track consistency and pair compatibility separately. Both scores use `sigmoid(bias + dot(features, coef))` with the linear predictor clipped to [−40, 40]. Higher values get priority. Scores are useful for ranking and have no independent calibration guarantee. The method is offline because it uses observations on both sides of a point or gap.

### Track features

Divide both pixel coordinates by image width to preserve relative distances. Let `z` denote a normalised foot point, `r = fps / 25`, `g` the frame difference between consecutive observations, `s = r × ‖Δz‖ / g`, and `L(x) = ln(1 + 100x)`. At each observation, `d` is the distance to the closest other ID in that frame, or 1 if alone. Define `q(d) = d / (d + 0.012)`. At each interior observation, `e` is the distance from the point to the time-weighted linear interpolation of its preceding and following observations.

| Feature | Definition |
| --- | --- |
| `support` | `n / (n + 5r)` |
| `coverage` | `n / (last − first + 1)` |
| `continuity` | Mean of `1 / (1 + (e / 0.006)²)`, or 0.5 without an interior point |
| `distinctness` | Mean of `q(d)` |
| `worst_jump`, `worst_residual` | `L(max ‖Δz‖)` and `L(max e)` |
| `close_fraction` | Fraction of observations with `d < 0.02` |
| `worst_gap`, `log_count` | `ln(1 + (max g − 1) / r)` and `ln(1 + n / r)` |
| `mean_speed`, `peak_speed` | `L(mean s)` and `L(max s)` |
| `edge_support` | Mean of `q(d)` at the two endpoints |

Missing jump, residual, gap and speed features default to zero. Mean detection confidence appears in the output for inspection and is excluded from fitting.

### Pair features and selection

For a candidate A → B, fit velocities `v` and `w` by least squares over at most the last six observations of A and the first six of B, using actual frame indices. A single observation gives zero velocity. Write `u` for the displacement from A’s end to B’s start. Set `D = ‖u‖`, `F = ‖u − vΔ‖`, `B = ‖u − wΔ‖` and `M = ‖u − (v + w)Δ/2‖`.

| Feature | Definition |
| --- | --- |
| `log_distance`, `log_forward`, `log_backward`, `log_midpoint` | `L(D)`, `L(F)`, `L(B)`, `L(M)` |
| `log_velocity` | `L(‖v − w‖ × fps / 5)` |
| `gap_seconds` | `Δ / fps`. The output field `gap` counts missing frames, `Δ − 1` |
| `shorter`, `longer` | Smaller and larger track support |
| `competition_out`, `competition_in` | `L(best rival cost) − L(current cost)` for the same source or target, respectively. Cost is `(D + F + B + M) / 4`. Use 0.20 if no rival exists |

The [training routine](study.kao) standardises features on training data and fits two logistic models with Newton updates. The intercept is unpenalised. The slope penalty is `10 × ‖β‖² / 2` on the summed negative log likelihood. Each track contributes `m + 1` successes in `n + 2` trials, a smoothed estimate of its dominant share. Each candidate pair contributes one binary trial. The stored coefficients are converted back to raw feature units and rounded to ten decimal places.

All three link methods sort candidates by descending score, then by smaller gap and source and target ID. Greedy selection permits at most one outgoing and one incoming link per track. Each method uses its own training threshold, chosen to maximise pooled training F1 over distinct selected scores. Ties keep the highest threshold. A score equal to the threshold qualifies.

| Method | Score | Frozen threshold, rounded |
| --- | --- | ---: |
| Nearest endpoint | `1 / (1 + D)` | 0.945287 |
| Forward extrapolation | `1 / (1 + F)` | 0.939548 |
| Learned pair score | Pair model output | 0.293388 |

## Sources and reuse

[Cui et al., SportsMOT, ICCV 2023](https://arxiv.org/abs/2304.05170) provide the [football split lists](https://huggingface.co/datasets/MCG-NJU/SportsMOT/tree/1b0b418ea611a8e934f1e773313e719e4fa1265e/splits_txt) and [reference annotations](https://github.com/MCG-NJU/SportsMOT/tree/b06cfb4aacb0bb16c5778ac4ddb0d70ec6835444/codes/evaluation/TrackEval/data/ref). SportsMOT data are licensed under [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). Use this study for non-commercial research, credit the source and identify modifications. The repository distributes the manifest, code, fitted coefficients and evaluation summaries. It excludes SportsMOT footage, raw annotations and per-observation replay files.

[Zhang et al., ByteTrack](https://arxiv.org/abs/2110.06864) describe the tracker. This experiment uses [Supervision’s implementation](https://github.com/roboflow/supervision/tree/0.26.1). The separate demonstration uses the [Roboflow Sports football sample](https://github.com/roboflow/sports/blob/main/examples/soccer/setup.sh).

Editing workflow inspired by [Compound](https://compound.mov/).
