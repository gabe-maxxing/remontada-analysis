# How many missed handovers can we recover?

[Kaoly source](../src/remontada/recall.kao) · [Paired counts by clip](recall_val.json) · [Training record](recall_train.json) · [Repeated draws](recall_noise.json) · [Crossing stress test](recall_crossing.json)

When one player receives two tracker IDs, a handover links the end of the first track to the start of the next. In the same 15 SportsMOT validation replays, **v0.5 found 717 of 740 eligible handovers**. It recovered 205 of v0.4’s 227 misses and lost one previously correct link. That leaves **23 misses**, a net reduction of 204 (89.87%).

| Rule | Correct | Wrong | Missed | Recall | Precision | F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [v0.4 default](selection_val.json) | 513 | 16 | 227 | 69.32% | 96.98% | 80.85% |
| [v0.5 with `--recall`](recall_val.json) | **717** | **14** | **23** | **96.89%** | **98.08%** | **97.48%** |

The 27.57 percentage point gain in recall comes from comparing the same candidate pairs with the same labels. Ten new mistakes replaced twelve previous mistakes. Four wrong links persisted. Recall divides correct links by all 740 eligible links. Precision divides correct links by all selected links, 731 in the new run.

**Scope.** We reused the validation clips from earlier studies and examined their aggregate misses before development. These are controlled [ByteTrack replays of SportsMOT annotations](README.md#how-the-replay-works). The replay drops 12% of boxes in expectation and shifts the rest with Gaussian noise. It has no pixels and adds no false detections. Performance on independently annotated match footage remains unknown. **On synthetic player crossings, precision fell to 56.36%.** Review proposed joins before using them.

## Try it locally

```sh
python -m pip install .
remontada select examples/tracks.json --recall --out my-recall.json
```

The [Python API](../LIBRARY.md#recover-missed-handovers) exposes `recall_ids(report)`. Each link retains `previous_score` and `previous_selected` next to `selection_score` and `selected`. Track weights, observation scores and original IDs stay intact. The example contains 37 IDs without verified player labels. Its output illustrates the API only.

## Why a single frame matters

Of the 227 missed links, 219 still had both endpoints free. All 227 fell below the previous cutoff. In 139 misses, at least one of the two IDs appeared for just one frame. A single position gives no velocity, so predicting motion from that side alone can mislead the selector.

| Observations at the two ends | Eligible | v0.4 correct | v0.5 correct | Recall before | Recall after | Remaining misses |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| At least one ID seen once | 361 | 222 | 348 | 61.50% | 96.40% | 13 |
| Both seen at least twice | 379 | 291 | 369 | 76.78% | 97.36% | 10 |

The [recall model](../src/remontada/recall.kao) keeps the 27 earlier motion and context inputs and adds 21 measurements. It estimates shared movement from the median displacement of at least three tracks continuing across consecutive frames. This is a local approximation, since many players can run in the same direction. If a camera translation is supplied, the model removes that first.

The model fits a velocity near each end with up to eight observations within twelve frames. It shrinks noisy estimates toward zero. For the new prediction error it uses only the sides with a measurable slope. If neither has a slope, it uses the distance after correcting for shared movement. Other features compare horizontal and vertical errors, proximity to players during the gap and competing matches for each endpoint. The old appearance and team adjustments apply only to the reference score.

Of the **23 remaining misses**, 13 still have both endpoints available. The other ten conflict with a chosen link, four at the source and six at the target. Twenty of the 23 fall below the new cutoff, including some with a conflict. Simply lowering the cutoff cannot displace an already selected higher-scoring rival.

## How we fixed the decision rule

1. Keep the existing [candidate window](../src/remontada/identity.kao) of 0.84 seconds within one shot. The [evaluation rule](metrics.kao) requires the same person at both endpoints and no intervening observation of that person. The metric excludes handovers outside the candidate set.
2. Generate seven noisy versions of each of the 15 training clips, giving 124,849 candidate pairs with 5,861 positives. Hold out each of the four training source videos in turn, keeping all clips and draws of that source together. The five validation sources are disjoint.
3. Fit 150 histogram gradient boosting trees with at most 16 leaves each on the remaining sources for each fold. Compare feature sets on training folds. For each replay, rank links by score, then shorter gap and endpoint IDs. Greedily allow each ID at most one incoming and one outgoing link.
4. Choose the most true links with at least 98% precision pooled across training folds and at least 95% per training source. Keep equal scores together and prefer the higher cutoff if true counts tie. The [training folds](recall_train.json) yielded 97.18% recall at 98.00% precision.
5. Freeze the threshold at `0.48834322268658864` and refit on all training sources. The [fitter](recall_fit.kao) checks the [portable JSON trees](../src/remontada/recall.json) against scikit-learn scores to absolute tolerance 1e-12 on every training row. The scores are ranking signals without a probability calibration guarantee. The two models have different scales.

The [evaluator](recall_eval.kao) checks the model digests, disjoint sources, original candidate pairs, one-to-one assignments, v0.4 decisions and baseline metrics by clip. It pools counts before calculating rates. No threshold was chosen on the validation clips.

## Which results held up?

| Validation source | Eligible | v0.4 recall | v0.5 recall | v0.5 precision |
| --- | ---: | ---: | ---: | ---: |
| `v_2QhNRucNC7E` | 31 | 58.06% | 90.32% | 100.00% |
| `v_G-vNjfx1GGc` | 189 | 74.07% | 98.94% | 100.00% |
| `v_ITo3sCnpw_k` | 215 | 65.12% | 97.67% | 97.22% |
| `v_dw7LOz17Omg` | 85 | 71.76% | 98.82% | 100.00% |
| `v_i2_L4qquVg0` | 220 | 70.00% | 94.55% | 96.30% |

All five source videos met the 95% precision target after pooling their clips. Individual clips varied. One clip, `v_i2_L4qquVg0_c010`, had 94 correct links among 99 selected (94.95% precision) and seven misses.

The following draws repeat the same clips with different random drops and shifts. Different detections yield different candidate sets, so the eligible count changes between rows. Both methods always see the same candidates within a row. The final two seeds are new to this study. These draws share footage and offer no independent estimate of generalization to new matches.

| Noise seed prefix | Eligible | v0.4 recall | v0.5 recall | v0.5 precision |
| --- | ---: | ---: | ---: | ---: |
| `val` | 740 | 69.32% | 96.89% | 98.08% |
| `val-r1` | 750 | 70.93% | 96.80% | 98.37% |
| `val-r2` | 743 | 69.31% | 96.50% | 98.76% |
| `val-r3` | 776 | 69.85% | 96.01% | 99.47% |
| `val-r4` | 777 | 70.66% | 96.65% | 98.82% |
| `recall-holdout-1` | 796 | 69.85% | 97.36% | 98.10% |
| `recall-holdout-2` | 783 | 69.22% | 96.42% | 99.21% |

## Where the rule struggles

In the [120 synthetic crossing clips](CHALLENGE.md), ten players per clip reappear after a gap. Two unrelated players also pass through the same lane. On the same full inputs the [stress test](recall_crossing.kao) recovered 536 of 1,200 true links, up from 349. Recall rose from 29.08% to 44.67% while precision dropped from 60.91% to 56.36%. Wrong links increased from 224 to 415. The motion model chose the unrelated pair in 112 clips. Neither selector reaches the precision target here. The optional recall mode proposes links for review and never merges tracks automatically.

## Shared calculations

The [recall selector](../src/remontada/recall.kao) now reuses the v0.4 candidate features within a call. Both models keep their own scores, thresholds and one-to-one decisions. Shots without candidates skip motion scoring. When the camera moves, the original ID ranking still uses image coordinates and motion features use corrected coordinates. The [regression tests](../tests/test_recall.kao) compare the original ranking with `rank_ids` and count the feature calculations.

On [the sample](../examples/tracks.json), grouping ran once instead of eight times. The 99 candidate pairs required 99 feature calculations instead of 198. One warm `tracemalloc` measurement of `recall_ids` recorded 851,072 bytes of peak Python allocations, down from 1,013,280 bytes at [`4041372`](https://github.com/gabe-maxxing/remontada-analysis/tree/4041372a3f1436ab99082327ceda7f1c4b49c337). This excludes native allocations.

On the 15 validation replays, the full JSON output and motion inputs matched the previous revision for all 15,750 candidates, including the 731 selected links. Median CPU time for `recall_ids` fell from 627.94 to 252.46 ms per clip. Every clip used less CPU time. We warmed up both versions, alternated their order over four calls each per clip and took the median of the 15 clip medians. We used Python 3.12.14 on Linux x86-64 with other benchmarks running concurrently. This measures offline selection on reports already in memory. It excludes video decoding and detection.

We also timed the ordinary `hybrid_ids` call on 15 synthetic clips, indices 60000–60002 in each of the five [crossing scenarios](HYBRID.md), using the same protocol. We applied the existing `mask_tracks` rule for the partial case. Median CPU time per clip fell from 254.07 to 176.81 ms with complete shirts and from 214.19 to 151.00 ms with partial shirts. All 30 outputs matched the previous revision.

### Camera offsets and ball control

The [control estimator](../src/remontada/touch.kao) now enforces the same camera rule even if every ball position is already supplied. Include an offset for every frame of a shot or omit offsets throughout that shot. A cut can start a different mode. An incomplete shot raises `ValueError` before any control decisions are returned.

In the [30-frame drill](../tests/test_touch.kao), we simulated a pan of 20 pixels per frame using the setup in `test_compensated_motion` and removed one offset at a time. The previous version assumed zero at the missing frame. In 20 of the 30 trials this erased at least one possible control decision. All 30 invalid inputs are now rejected. Valid reports retained their decisions. This checks how the estimator handles incomplete inputs. Match possession accuracy remains unmeasured.

## Reproduce the numbers

Start with Python 3.12 on Linux in a fresh checkout. Review the [SportsMOT dataset terms](https://github.com/MCG-NJU/SportsMOT#license) before fetching annotations. Only fitting needs scikit-learn. The published wheel scores tracks without it.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install . -r benchmark/recall-requirements.txt
export PYTHONPATH=src OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python benchmark/sportsmot.py --fetch
python benchmark/sportsmot.py
python benchmark/replay.py --split val
python benchmark/recall_eval.py validate
python benchmark/recall_eval.py robustness
python benchmark/recall_crossing.py
python -m unittest discover -s benchmark -p 'test_recall*.py'
python -m unittest discover -s tests -p 'test_recall*.py'
```

To refit, run `python benchmark/recall_fit.py` after verifying the annotations and before validation. It generates training draws in memory and overwrites `src/remontada/recall.json` and `benchmark/recall_train.json`. The evaluation commands overwrite the corresponding JSON reports. Local annotations and replays stay outside Git.

Editing workflow inspired by [Compound](https://compound.mov/).
