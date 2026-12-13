# Can the selector resist a false handover?

[Kaoly source](challenge.kao) · [Results and counts](challenge.json) · [Contract tests](test_challenge.kao) · [SportsMOT study](README.md)

A player disappears. A different player enters the same lane. A good system should consider leaving the tracks separate even when their ends line up. This synthetic challenge asks how often a selector makes that error while trying to rejoin five pairs of crossing players.

## Frozen design

Each clip contains ten returning players and one unrelated departure and arrival, giving **22 temporary IDs**. The returning players change ID during a short disappearance near a crossing. Some cross a teammate, others an opponent. The decoy pair wear different kits. Each regime has 24 independently seeded clips of 60 frames at 25 fps, with 1,280 × 720 image coordinates.

| Regime | Missing frames | Horizontal pan amplitude | Kits | Base position noise per axis |
| --- | ---: | ---: | --- | ---: |
| Crossing | 1–5 | 0 px | Distinct | ±2 px |
| Moving camera | 1–5 | 92 px | Distinct | ±2 px |
| Long gap | 9–17 | 0 px | Distinct | ±3 px |
| Similar kits | 1–5 | 0 px | Similar | ±2 px |
| Combined | 4–17 | 92 px | Similar | ±4 px |

The simulated camera follows a sinusoid with a smaller vertical component. Its estimated translation includes error. Nearby players make observations less reliable. Position noise grows with occlusion, some foot points repeat, and some players change direction. Occlusion is an imperfect estimate of proximity. The synthetic 64-element appearance vectors represent jersey colour mixtures with grass, trim and contamination by a second kit. Both the embedding and the team estimate use these colours, so the two cues are correlated. Some are missing and some team assignments are wrong.

This evaluates **decision rules given simulated evidence**. It bypasses detection, real crop extraction and camera estimation. The repeated decoy design deliberately penalises unwarranted joins. Each track fragment is internally pure. The task measures handovers only and says nothing about identifying named players or estimating within-track purity from video. Keep the results separate from the SportsMOT replay.

## Scoring

We generate truth separately and randomise track names and observation order. Every method receives the same positions and timestamps. All **1,200** genuine handovers remain in the recall denominator, including any pair a selector never proposes. The script checks the reference candidate set against the independent truth table and rejects any output that reuses a predecessor or successor. We pool counts before calculating precision, recall and F1. Empty predictions score zero.

We keep the original nearest-position and forward-motion baselines and their published thresholds. We also evaluate the learned suggestions before and after the [review cutoff](audit.json). The remaining rows use the current selector with its default settings. Each ablation removes only the named evidence from the same clips. Removing a kit embedding retains the separately supplied team prediction, and vice versa. A cue can change decisions without improving aggregate performance.

## Pooled synthetic results

| Selection | Correct | Wrong | Decoy links | Precision | Recall | F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Nearest position | 496 | 584 | 95 | 45.93% | 41.33% | 43.51% |
| Forward motion | 968 | 278 | 111 | 77.69% | 80.67% | 79.15% |
| Original suggestions | 437 | 119 | 107 | 78.60% | 36.42% | 49.77% |
| Previous cutoff | 61 | 83 | 83 | 42.36% | 5.08% | 9.08% |
| Selector, no optional cues | 304 | 238 | 101 | 56.09% | 25.33% | 34.90% |
| Selector, omit camera | 314 | 214 | 99 | 59.47% | 26.17% | 36.34% |
| Selector, omit appearance | 320 | 218 | 107 | 59.48% | 26.67% | 36.82% |
| Selector, omit team | 329 | 236 | 110 | 58.23% | 27.42% | 37.28% |
| Selector, omit occlusion | 435 | 239 | 106 | 64.54% | 36.25% | 46.42% |
| Selector, all cues | 349 | 224 | 105 | 60.91% | 29.08% | 39.37% |

### All cues by scenario

| Regime | Correct | Wrong | Decoy links | Precision | Recall | F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Crossing | 60 | 51 | 21 | 54.05% | 25.00% | 34.19% |
| Moving camera | 65 | 47 | 17 | 58.04% | 27.08% | 36.93% |
| Long gap | 87 | 27 | 21 | 76.32% | 36.25% | 49.15% |
| Similar kits | 58 | 58 | 22 | 50.00% | 24.17% | 32.58% |
| Combined | 79 | 41 | 24 | 65.83% | 32.92% | 43.89% |

**The full selector misses the 95% precision goal in this simulation.** Its recall reaches 29.08% overall and dips below 25% on similar kits. It links 105 of 120 unrelated departure and arrival pairs. These account for nearly half its 224 mistakes. An isolated track ending near the start of another track can look persuasive even when the people differ.

Adding all available cues to the selector raises F1 from 34.90% to 39.37%. The paired resampling interval for the gain is +2.90 to +5.90 percentage points. Removing occlusion alone improves both precision and recall in this setup. The simulator makes most genuine handovers happen near another player and leaves the decoy lane clear. That pattern can penalise true matches when low visibility reduces a score. A different occlusion model needs a fresh test.

The simple forward-motion baseline reaches the highest F1 here. Most simulated players carry a stable horizontal velocity through the crossing. It still accepts 111 decoys. This exposes a hard case for the system and gives a reason to keep human review. No selector coefficients or cutoffs were fitted to these clips.

The final JSON also counts correct links recovered and lost relative to the original suggestions. `changed_links` counts the symmetric difference in selected pairs against the full selector. Replacing a link contributes two changes. `decoy_links` counts only the specific unrelated departure → arrival error, which can occur once per clip.

For each method, `paired_resampling.full_minus_method_f1` stores a central 95% resampling interval for the difference in pooled F1, full selector minus that method. Each of 2,000 draws resamples clips with replacement within each regime while preserving the original regime sizes. Every method uses the same resampled clips. The intervals reflect uncertainty under this simulator, with no adjustment for multiple comparisons.

## Reproduce

From the repository root with the library dependencies installed, run

```sh
PYTHONPATH=src python benchmark/challenge.py
PYTHONPATH=src python -m unittest discover -s benchmark -p 'test_challenge.py'
git diff -- benchmark/challenge.json
```

The generator uses Python's seeded `random.Random`. The corpus SHA-256 covers ordered, compact, key-sorted JSON lines containing regime, index, input report and evaluator truth. We fixed the digest before running the comparisons. The script checks it before writing results. It requires no network access, footage or external annotations.

```text
33ba6b79a3d4cd4db866705d72875e0e07063df7bd68f30f9893dc88c37c0c95
```

Editing workflow inspired by [Compound](https://compound.mov/).
