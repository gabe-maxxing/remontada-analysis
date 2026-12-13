# What if only some players have shirt data?

[Kaoly decision rule](../src/remontada/hybrid.kao) · [Paired evaluation](hybrid_eval.kao) · [Full counts](hybrid_eval.json) · [Regression tests](test_hybrid_eval.kao)

On 120 new simulated clips, we removed shirt vectors from 1,326 of 2,640 tracks. Combining the existing visual check with v0.5 motion recovered **155 more correct links** and produced **149 fewer wrong ones**. Precision still fell short of 95% when visual data was incomplete. This is an optional review tool. No IDs are merged.

| Same 1,200 simulated handovers with partial shirt data | Correct | Wrong | Missed | Precision | Recall |
| --- | ---: | ---: | ---: | ---: | ---: |
| Motion only | 559 | 383 | 641 | 59.34% | 46.58% |
| Visual check alone | 289 | 0 | 911 | 100.00% | 24.08% |
| Hybrid | 714 | 234 | 486 | 75.32% | 59.50% |

## How to read a decision

Run `remontada select tracks.json --hybrid --out hybrid.json` after [extracting shirt data](../LIBRARY.md#add-camera-and-shirt-evidence). Compare `motion_selected` with the final `selected` flag. The score remains the original motion score. A different shirt can rule out a motion match even when the score exceeds 0.99.

- **verified** means the existing [visual check](VERIFICATION.md) sees enough evidence on both sides, a consistent appearance and motion, and a clear mutual best match. Reserve the outgoing and incoming slots for this link.
- **reserved** means another verified pair already uses one of those slots in the same shot.
- **review** means both ends have usable evidence but the comparison failed or was ambiguous. Leave the pair unselected.
- **motion** keeps a v0.5 pick where at least one endpoint lacks support and neither slot is reserved. The match has no visual confirmation.
- **rejected** covers the remaining unselected pairs.

Only verified and motion links are selected. Each track can still have a predecessor and a successor. Within a shot, the rule never chooses two predecessors or two successors for a track. The default selector, `--verify` and `--recall` are unchanged.

## Controls and limitations

- **Without shirt data**, all 15 [SportsMOT validation replays](RECALL.md) retained exactly the same chosen pairs as v0.5. Both approaches found 717 of 740 eligible handovers and made 14 errors. This verifies the fallback. It cannot measure visual accuracy.
- **With all simulated cues**, the verifier alone and hybrid each found 1,198 of 1,200 handovers with zero false links on the original 120 clips. Both achieved the same counts on 120 new clips. Motion alone made 415 and 383 errors respectively. The [simulator](CHALLENGE.md) favours visual checks through predictable trajectories and different shirts on unrelated players. Generalization to match footage is untested.
- **With partial cues**, the same new clips lose whole tracks’ shirt vectors when the first SHA-256 byte of `regime/index/id` is below 128. Team hints and camera data remain. Motion alone produced the same decisions by count. The hybrid still linked an unrelated departing and entering player in 91 of 120 clips.

The new clips use indices 20000–20023 in each of five regimes from the same generator. The evaluator checks the generator, corpus digests, v0.5 reference counts and original validation selections. No new model was fitted. The two versions of the new clips share the same underlying players.

## Run locally

From the repository root on Python 3.12, follow the [SportsMOT setup](RECALL.md#reproduce-the-numbers) through the validation replay step, then run the following.

```sh
export PYTHONPATH=src
python benchmark/hybrid_eval.py
python -m unittest discover -s tests -p 'test_hybrid*.py'
python -m unittest discover -s benchmark -p 'test_hybrid*.py'
```

The first command after export regenerates the JSON report. [GitHub Actions](../.github/workflows/tests.yml) runs the unit tests, checks saved reports and executes a small live crossing test on pushes to main and pull requests. The full SportsMOT rerun requires local annotations.

Editing workflow inspired by [Compound](https://compound.mov/).
