# Which ID changes can the linker repair?

**Only 740 of 3,014 ID changes (24.55%) fit the current handover rule.** The [v0.5 selector](RECALL.md) found 717 of those 740 (96.89% recall) and proposed 14 incorrect links. Lowering its score threshold cannot reach the other 2,274 changes because the selector never sees them as eligible handovers.

## Where the other changes occur

At commit [ad57e07](https://github.com/gabe-maxxing/remontada-analysis/commit/ad57e07), 15 controlled [SportsMOT football validation replays](README.md#how-the-replay-works) yielded 98,957 ByteTrack observations and 1,673 clip-local tracker IDs. **504 IDs contained observations of more than one annotated person.**

For each annotated person in each clip, order the tracker outputs by frame. Count a change when two successive observations carry different tracker IDs, even if frames are missing between them. Classify each change once, in this order.

| First applicable condition | Changes | Share |
| --- | ---: | ---: |
| The old ID continues after this observation, the new ID started earlier, or both | 2,087 | 69.24% |
| Both endpoints align, but the elapsed time exceeds 0.84 seconds | 187 | 6.20% |
| The old ID ends and the new one starts within the window | 740 | 24.55% |

The first row includes 56 changes that also exceed the time limit. Widening the window alone could expose at most 187 additional true handovers on this replay. The larger opportunity is to test where an ID should split before trying to join whole tracks. A correct endpoint match can still connect two tracks containing other people.

## Whole-track comparison

[TrackEval](TRACKING.md#reading-the-numbers) evaluates the same boxes against clean annotations. Its CLEAR identity switches (IDSW) count changes in matched IDs at a box overlap threshold of 0.50. The 3,014 changes above come directly from the source labels of emitted observations, before any aliases. The two counts use different matching rules.

| Offline policy | Temporary joins | HOTA | IDF1 | IDSW ↓ |
| --- | ---: | ---: | ---: | ---: |
| [v0.4 selection](tracking.json) | 529 | 45.00% | 56.55% | 1,871 |
| [v0.5 motion](recall_val.json) | 731 | 45.74% | 58.27% | 1,674 |

The [v0.6 hybrid](HYBRID.md) and [v0.7 prepared path](../docs/PREPARED.md) chose the same pairs as v0.5 here. The replay has no shirt information. On a separate [simulated crossing test with partial shirt data](HYBRID.md#controls-and-limitations), hybrid precision fell short of 95% at **75.32%**, with 234 false links and 59.50% recall.

## Reproduction notes

1. Follow the [tracking setup](TRACKING.md#reproduce) and generate local replays with `python benchmark/replay.py --split val`. Group each replay's `truth` entries by annotated person for scoring only. Compare each change with the first and last frame of its two IDs, then apply the [21-frame limit at 25 fps](../src/remontada/identity.kao). Cross-check eligible pairs with [positives](metrics.kao).
2. For the paired rows, use [tracking.kao](tracking.kao) to run Supervision ByteTrack once per clip on the same [noisy boxes](replay.kao). Build a report with `report_for` and shot-prefixed IDs. Pass each policy's selected pairs to `join_ids`, score the unchanged boxes with `evaluate` and pool sequences with `combine`. The stock tracking command reports v0.4. The v0.5 row comes from this separate paired run.

These reused validation clips simulate box drops and jitter without adding false detections. The aliases use future frames and exist only for evaluation. Independent match footage is needed to assess real-world performance. Keep the [SportsMOT annotations](https://github.com/MCG-NJU/SportsMOT#license) and replays local.

Editing workflow inspired by [Compound](https://compound.mov/).
