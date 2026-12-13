# Which IDs would you trust in a match?

[Run the suite in Kaoly](suite.kao) · [Combined report](suite.json) · [Validation counts](selection_val.json) · [Try the inspector](https://para-leo-remontada.lithenoodle8.chatgpt.site/ids/)

The question behind this release was whether we could make fewer wrong joins while recovering at least a quarter of the available handovers. We set two requirements for the **pooled selection**. At least 95% of the links we choose should be correct, and we should recover at least 25% of eligible handovers. We count all misses, including abstentions.

On 15 SportsMOT football replays, **513 of 529** proposed links were correct. We missed **227 of 740** eligible handovers. That works out to **96.98% precision and 69.32% recall**. The scorer sees positions and timestamps with constant confidence. There are no images in these replays. The 15 validation clips have appeared in earlier work on this project. A fresh test on independently annotated match footage remains open.

## One report, three different questions

The [suite](suite.py) checks 11 reports against the saved models and input manifests. It compares all methods on the same examples within each evaluation. The report keeps whole-trajectory tracking, handovers, review effort and synthetic stress tests separate. Averaging these rates into one number would mix different denominators.

### 1 · How reliable is a proposed handover?

| SportsMOT validation | Correct | Wrong | Missed | Precision | Recall | F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Nearest position | 558 | 200 | 182 | 73.61% | 75.41% | 74.50% |
| Forward motion | 631 | 179 | 109 | 77.90% | 85.27% | 81.42% |
| v0.2 suggestions | 653 | 122 | 87 | 84.26% | 88.24% | 86.20% |
| v0.3 above the audit cutoff | 369 | 30 | 371 | 92.48% | 49.86% | 64.79% |
| **v0.4 selected** | **513** | **16** | **227** | **96.98%** | **69.32%** | **80.85%** |

The 740 eligible cases are immediate same-person handovers present in the candidate set. Candidates go forward within one shot, up to 0.84 seconds from endpoint to endpoint. A missed player detection outside that set cannot count as a handover here. [Whole-trajectory tracking](TRACKING.md) includes missed boxes.

**When is lower recall worth it?** Against the v0.3 audit, v0.4 improved both precision and recall. Compared with the broader v0.2 suggestions, it avoids 106 errors at the price of 140 additional misses. Count a missed handover as one unit. If a wrong link costs more than 140/106 ≈ **1.32 units**, v0.4 has the lower total cost. At twice the cost the total falls from 331 to 259. If both cost the same, the old suggestions win 209 to 243. These are counts under a stated cost assumption. Reviewers may value those errors differently.

**How the cutoff was chosen.** We fit two L2-regularised logistic models on [15 training clips from four videos](selection_train.json). The track target uses the fraction of observations belonging to the most frequent source identity, smoothed with one success and one failure. The link target is a true immediate handover. The [training code](selection_study.kao) sweeps distinct scores after greedy one-to-one assignment, keeping ties together. We allowed three percentage points of training headroom because the previous audit lost 2.57 points on validation. We maximise retained count at 98% training precision and ≥25% recall, reducing that headroom one point at a time only if necessary. The first target worked. The frozen score threshold **0.8822210142604177** retained 574 correct and 11 wrong links in training. The score is uncalibrated. A score of 0.95 would have no intrinsic 95% guarantee.

**How stable is it?** Four of five validation source videos reached both floors. The smallest retained set had 18 correct and one wrong link (94.74%). Leaving each source out in turn gave 96.51–97.64% pooled precision. All five [noise draws](robustness.json), including the original, passed both floors with 96.98–98.72% precision and 69.31–70.93% recall. Those draws perturb the same footage and share source labels. They do not increase the number of independent videos.

### 2 · Does a better handover make a better track?

At 80% observation coverage, ordering by track length leaves 6.82% minority observations. The v0.2 track weight reaches **4.25%** and the new temporal identity weight reaches **4.36%**. The older ranking is slightly better on this measure. Keep it available for prioritising internally consistent tracks. Use the new selector for a stricter handover decision. See the [weight definitions](../LIBRARY.md) and [original study](README.md).

[TrackEval](TRACKING.md) evaluates eight online configurations and three virtual joining rules on the same 9,058 frames and 103,197 perturbed detections. No source footage, detector latency, camera estimator or kit model is involved. The offline rows assign aliases for measurement only.

| Trajectory experiment | HOTA | IDF1 | ID switches |
| --- | ---: | ---: | ---: |
| Supervision ByteTrack | 41.84% | 50.52% | 2,378 |
| Ultralytics BoT-SORT, motion only | 40.59% | 48.35% | 2,543 |
| ByteTrack + v0.2 suggestions | 45.57% | 57.90% | 1,707 |
| ByteTrack + v0.3 audit | 44.19% | 55.07% | 2,007 |
| ByteTrack + v0.4 selection | 45.00% | 56.55% | 1,871 |

The broader assignment has the best trajectory scores in this comparison. The strict selection avoids more false links. The [full tracker table](tracking.json) includes DetA, AssA, LocA, ID precision, ID recall, MOTA, timings and per-clip results.

**Review budget.** In [86 simulated reviews](FEEDBACK.md) of the original 775 proposals, sorting by lowest new selection score surfaced **64 of 122** mistakes, compared with 37 by the previous score. For active learning, sampling near 0.5 found 26 mistakes before adaptation and 41 after two training rounds. The inspector starts with the lowest new score. An optional local adapter can reorder pending examples without rewriting either model.

### 3 · What happens when two players cross?

| Synthetic corpus | Decision rule | Correct | Wrong | Precision | Recall |
| --- | --- | ---: | ---: | ---: | ---: |
| [120 development clips](CHALLENGE.md) | Selector with all cues | 349 | 224 | 60.91% | 29.08% |
| [240 new draws](VERIFICATION.md) | Same selector | 691 | 452 | 60.45% | 28.79% |
| Same 240 draws | Forward motion | 1,990 | 513 | 79.50% | 82.92% |
| Same 240 draws | Experimental visual check | 2,388 | 0 | 100.00% | 99.50% |

**The main selector fails the synthetic precision target.** The challenge tests close crossings, moving cameras, longer gaps, similar shirts and combinations. Simulated occlusion hurt this selector. Removing that signal increased F1 from 39.37% to 46.42%. The [ablation table](CHALLENGE.md) shows the separate effects.

We then designed a [second rule](../src/remontada/verification.kao) using longer two-sided velocity fits, kit agreement, a margin over rivals and mutual best matches. We froze it before scoring 240 additional draws. This simulator favours the rule. Motion is predictable, the false entrant wears a different kit and the crops are simulated. The result measures that generator only. Two people wearing the same kit with identical trajectories can still defeat the check. For that reason it stays opt-in and never merges tracks.

## Run it yourself

Read and check the published results from the repository root using Python 3.10+ and the standard library. Choose a fresh output name.

```sh
python benchmark/suite.py --out my-suite.json
```

For a complete regeneration of validation, follow the [SportsMOT data terms and setup](README.md) and [TrackEval environment](TRACKING.md). Use Python 3.12 with a compatible PyTorch and torchvision build. Allow several minutes on CPU.

```sh
python -m pip install . -r benchmark/tracking-requirements.txt
python benchmark/sportsmot.py --fetch
python benchmark/suite.py --rerun --out fresh-suite.json
python -m unittest discover -s tests
python -m unittest discover -s benchmark
```

The rerun works in a temporary directory, verifies the labels and rebuilds the replay, validation, audit, sensitivity, tracking, review, crossing and visual verification reports. It preserves the training logs and weights. The optional feedback adapter is refitted only on training examples. Timing and environment fields can differ between machines. Source labels and individual replays remain local.

To reproduce the selector fit itself, use a separate checkout with the verified training replays from the [original setup](README.md). The following commands replace the local selection weights and study reports. Use the pinned numerical environment to check the published digest.

```sh
export PYTHONPATH=src OPENBLAS_NUM_THREADS=1
python benchmark/selection_study.py fit
python benchmark/selection_study.py validate
python benchmark/robustness.py
```

[SportsMOT by Cui et al.](https://github.com/MCG-NJU/SportsMOT) · [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) · [TrackEval](https://github.com/JonathonLuiten/TrackEval)

Editing workflow inspired by [Compound](https://compound.mov/).
