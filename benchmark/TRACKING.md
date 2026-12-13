# Do the links improve entire trajectories?

[Kaoly source](tracking.kao) · [Pooled and per-clip results](tracking.json) · [Original study](README.md) · [Selection counts](selection_val.json) · [Tests](test_tracking.kao)

A correct handover joins the same person at two endpoints. A whole track can still switch people earlier or later. This experiment takes the extra step of scoring complete trajectories against every annotated box, including missed observations.

## Controlled replay

The evaluation uses all 15 football validation clips from [SportsMOT](https://github.com/MCG-NJU/SportsMOT) by Cui et al. (ICCV 2023), spanning five source videos. These are the same clips used for the earlier handover validation. They contain 9,058 frames and 117,115 annotated boxes. The shared [replay generator](replay.kao) drops boxes independently with probability 0.12, shuffles each frame and shifts each remaining box in both axes with Gaussian noise at 6% of box height per axis. All inputs have confidence 0.9. The resulting 103,197 detections are identical across trackers. Only frame-local rows, geometry, class and scores reach the trackers. The selectors receive anonymous track IDs, foot points and frame information.

This is a non-commercial controlled replay under the [data licence](https://creativecommons.org/licenses/by-nc/4.0/). The experiment neither runs a detector nor adds spurious detections. No imagery, appearance vectors, team cues or camera estimates are available. These results cannot establish performance on actual broadcasts or be compared directly to the SportsMOT leaderboard.

## Online tracking

[Supervision](https://supervision.roboflow.com/) ByteTrack uses the original study settings at 25 fps. The other seven configurations use the tracker YAML files shipped with [Ultralytics](https://docs.ultralytics.com/modes/track/) 8.4.236. We disable global motion compensation and visual re-identification everywhere. The native Ultralytics Tracker receives a 1/25 second step. We restart each tracker per clip. For every emitted ID we score its assigned **input** box, avoiding an advantage for implementations that report smoothed coordinates. This compares associations and detection retention. The two ByteTrack implementations have different output filtering and defaults.

| Configuration | HOTA | DetA | AssA | IDF1 | MOTA | Switches ↓ | ms/frame ↓ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ByteTrack (Supervision) | 41.84% | 60.28% | 29.06% | 50.52% | 76.36% | 2,378 | 1.187 |
| ByteTrack (Ultralytics) | 41.85% | 60.51% | 28.96% | 50.40% | 76.53% | 2,425 | 0.848 |
| BoT-SORT | 40.59% | 60.35% | 27.32% | 48.35% | 76.41% | 2,543 | 0.822 |
| OC-SORT | 41.42% | 60.34% | 28.46% | 50.20% | 76.50% | 2,514 | 1.653 |
| Deep OC-SORT | 41.42% | 60.34% | 28.46% | 50.20% | 76.50% | 2,514 | 1.628 |
| FastTracker | 41.44% | 60.40% | 28.45% | 49.85% | 76.44% | 2,464 | 1.078 |
| TrackTrack | 24.55% | 52.11% | 11.59% | 25.89% | 63.57% | 4,420 | 1.700 |
| Ultralytics Tracker | 37.43% | 58.27% | 24.07% | 44.39% | 72.06% | 4,324 | 1.269 |

The two ByteTrack configurations differ by less than 0.02 HOTA points. We have no evidence of a stable lead. OC-SORT and Deep OC-SORT yielded identical scores on every clip with appearance and motion compensation disabled.

## Offline handover experiment

Using Supervision's 98,957 observations in every row, we assign temporary aliases to chains of proposed handovers. We reject competing or backward links. All detections stay at their original coordinates, with no interpolation or deletion. The temporary aliases exist only in the evaluator. This step uses future frames and cannot be run as an online tracker.

| Configuration | Joins | HOTA | DetA | AssA | IDF1 | MOTA | Switches ↓ | ms/frame ↓ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ByteTrack (Supervision) | 0 | 41.84% | 60.28% | 29.06% | 50.52% | 76.36% | 2,378 | 1.187 |
| Original suggestions | 775 | 45.57% | 60.09% | 34.57% | 57.90% | 76.93% | 1,707 | 1.284 |
| Original cutoff | 399 | 44.19% | 60.19% | 32.45% | 55.07% | 76.68% | 2,007 | 1.274 |
| New selection | 529 | 45.00% | 60.25% | 33.63% | 56.55% | 76.79% | 1,871 | 1.539 |

**The new selection improves both HOTA and IDF1 on all 15 clips compared with the unmodified Supervision output.** It removes 507 measured switches overall. Compared with the old review cutoff, it adds 0.82 HOTA points and 1.49 IDF1 points using unrounded scores.

The original 775 suggestions still score higher on whole trajectories. They recover 653 correct handovers, including links the stricter rule skips. They also introduce 122 incorrect handovers. The new selection recovers 513 and introduces 16 errors. Use the stricter rule when a false join is costly. Keep the broader list available for human review when the aim is to recover more complete routes.

## Reading the numbers

- [TrackEval](https://pypi.org/project/trackeval/1.3.0/) computes all metrics per clip, then combines sequence statistics before reporting percentages. The JSON stores rates as fractions. IDs are local to each clip.
- [HOTA](https://doi.org/10.1007/s11263-020-01375-2) averages the geometric mean of detection accuracy (DetA) and association accuracy (AssA) over 19 IoU thresholds from 0.05 through 0.95. TrackEval uses global ID alignment during matching. Even with identical detections, changing ID aliases can slightly change DetA.
- IDF1 measures identity agreement after a global one-to-one assignment of identities. MOTA penalises missed detections, false positives and identity switches. Both use a box IoU threshold of 0.50. Switches are counts from CLEAR. The [JSON](tracking.json) also contains localisation accuracy, ID precision, ID recall and identity counts.
- The [handover benchmark](selection_val.json) measures precision and recall over 740 eligible transitions. Its precision is different from ID precision across all boxes. Its recall is different from detection recall.
- Time per frame is elapsed wall time for CPU processing divided by total input frames, after a 60-frame warm-up on fresh instances. The scripts rotate tracker order across clips. Timings include adapter conversions and updates. Offline times add report construction, scoring and alias assignment to the original tracker time. They exclude import, tracker initialisation, detection, image processing, replay generation, metric calculation and file operations. These single-run measurements on a shared x86-64 CPU vary with system load.

## Reproduce

Use the repository root and a Python 3.12 environment. Install a compatible PyTorch build and torchvision for your system. The reference run used torch 2.15.0+cpu and torchvision 0.29.2+cpu. The metric and tracker libraries are optional benchmark dependencies.

```sh
python -m pip install . -r benchmark/tracking-requirements.txt
python benchmark/sportsmot.py --fetch
export PYTHONPATH=src
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 YOLO_AUTOINSTALL=false
python benchmark/tracking.py --out tracking-local.json
python -m unittest discover -s benchmark -p 'test_tracking.py'
```

The [manifest](labels.sha256) pins each annotation file. Omit the fetch command if the labels are already present. The benchmark regenerates noisy boxes from those files in memory. It never writes raw detections or source identities to the report. Compare scores and counts independently of timing and environment metadata.

Editing workflow inspired by [Compound](https://compound.mov/).
