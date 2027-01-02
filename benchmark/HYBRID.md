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

## Optional team conflict check

A handover can have a high motion score even when the two tracks consistently report different teams. The default hybrid policy falls back to motion when a shirt vector is missing. The optional `--hybrid --team-guard` check can withhold that pick if independent team labels are available. The guard never adds links or reassigns a slot. It leaves verified pairs and raw IDs intact.

Each end gets a separate vote within 0.8 seconds of its own boundary, in the same shot. A vote needs both detection and team confidence of at least 0.4 and occlusion at most 0.55. The winning team needs six votes spanning at least 0.28 seconds and at least two thirds of all eligible votes. A conflict requires opposite winners. Sparse or ambiguous histories leave the decision unchanged. These fixed heuristics use the existing verifier's window and visibility conventions. No validation labels enter the decision.

### Paired results

The [experiment](team_guard.kao) compares the unchanged hybrid with the guard on identical inputs. The baseline at `cf94521` reproduced the published counts. Each synthetic sample has 120 clips and 1,200 true handovers. A and B use indices 20000–20023 and 40000–40023 per regime. B is another draw from the same simulator. Recall and misses are identical within each pair.

| Synthetic input | Precision before → after | Wrong before → after | Recall | Missed |
| --- | ---: | ---: | ---: | ---: |
| Complete, original, A and B, each | 100% → 100% | 0 → 0 | 99.83% | 2 |
| A, partial vectors | 75.32% → 85.20% | 234 → 124 | 59.50% | 486 |
| B, partial vectors | 76.65% → 86.52% | 219 → 112 | 59.92% | 481 |
| A, all vectors removed | 59.34% → 73.46% | 383 → 202 | 46.58% | 641 |
| B, all vectors removed | 55.33% → 68.50% | 423 → 241 | 43.67% | 676 |
| A, partial vectors without team hints | 75.32% → 75.32% | 234 → 234 | 59.50% | 486 |
| B, partial vectors without team hints | 76.65% → 76.65% | 219 → 219 | 59.92% | 481 |

In A with partial vectors, wrong links fell from 43 to 7 at crossings, 29 to 3 during camera movement and 66 to 21 across longer gaps. Similar kits barely benefited (37 to 35), as did the combined stress case (59 to 58). These are proposed handovers. No reduction in tracker ID switches has been established.

The simulator retains noisy team hints after removing shirt vectors. A real extractor may lose both together. Repeated misclassification could also veto a correct link. This is why the option stays off by default. The paired test reports per-regime counts and a control that removes team hints as well.

### Motion-only control

The guard preserved each selected pair across all 15 controlled SportsMOT validation clips on each draw. The two versions have the same results below. These draws reuse the same clips and contain no team information. They test the fallback only.

| Draw | Precision | Recall | Wrong | Missed |
| --- | ---: | ---: | ---: | ---: |
| val | 98.08% | 96.89% | 14 | 23 |
| val-r1 | 98.37% | 96.80% | 12 | 24 |
| val-r2 | 98.76% | 96.50% | 9 | 26 |
| val-r3 | 99.47% | 96.01% | 4 | 31 |
| val-r4 | 98.82% | 96.65% | 9 | 26 |
| recall-holdout-1 | 98.10% | 97.36% | 15 | 21 |
| recall-holdout-2 | 99.21% | 96.42% | 6 | 28 |

Run `PYTHONPATH=src python benchmark/team_guard.py` for the synthetic comparison or append `--sportsmot` for the verified label replays. Both commands print aggregates to standard output and preserve the published JSON files.

## Missing shirt vectors and team assignment

The comparisons above supply team hints directly. The [missing-shirt check](missing_kits.kao) removes those hints and calls [`assign_teams`](../src/remontada/vision.kao) on the remaining shirt data before running the hybrid selector with its optional team guard. Each of the five scenarios uses 24 clips from indices 60000–60023 and 240 true handovers. We apply the same whole-track mask as in the partial-vector study. The evaluator compares an omitted field, JSON `null`, an empty array `[]`, 64 zeros and two zeros. It requires identical team labels, confidence values and selected links, then counts each clip once.

At [`94ccbc3`](https://github.com/gabe-maxxing/remontada-analysis/tree/94ccbc3f7da7d271f51073e30ef9ad613ec09ad1), explicit nulls interrupted team assignment on all 120 clips. Zero padding caused invalid normalization and suppressed all 13,302 team labels that the omitted-field control produced across 51 clips. After the fix, all 120 clips match that control under both encodings. A missing vector contributes no sample toward the minimum of three per track.

At [`ec9ed6d`](https://github.com/gabe-maxxing/remontada-analysis/tree/ec9ed6d155272d48ab4d201e10a92b4686d9fad5), team assignment accepted `[]`, but the selector rejected all 120 clips with that encoding. Both selection paths now treat an empty array as absent. It contributes no visual support and leaves independent team votes intact. All 120 clips completed with the same results as the omitted-field control below. The failed runs had no precision or recall score. [Regression tests](../tests/test_hybrid.kao) also check that malformed nonempty vectors still raise an error.

| Scenario | Assigned labels | Link precision | Link recall | Wrong | Missed |
| --- | ---: | ---: | ---: | ---: | ---: |
| Crossing | 4,351 | 78.97% | 64.17% | 41 | 86 |
| Moving camera | 4,364 | 78.53% | 62.50% | 41 | 90 |
| Long gap | 4,587 | 59.78% | 44.58% | 72 | 133 |
| Similar kits | 0 | 83.94% | 67.50% | 31 | 78 |
| Combined | 0 | 69.82% | 49.17% | 51 | 122 |
| **Pooled** | **13,302** | **74.54%** | **57.58%** | **236** | **509** |

Labels count individual observations with an anonymous A/B assignment. They measure coverage, not team accuracy. The grouper abstained throughout the similar-kit and combined scenarios. The selector could still use motion and shirt vectors. Wrong and missed link counts stayed unchanged from the omitted and zero-padded runs. The interrupted null runs have no baseline link scores.

Run `PYTHONPATH=src python benchmark/missing_kits.py` from the repository root to print aggregates without writing any report. The [motion-only draws](#motion-only-control) and [paired synthetic comparisons](#paired-results) remain separate controls. Neither exercises team assignment from shirt vectors.

### When padding has a different length

At [`0972dc4`](https://github.com/gabe-maxxing/remontada-analysis/tree/0972dc460c0b90953f8b4eac0fc5c8e1d7e02fc5), a placeholder such as `[0, 0]` could set the expected shirt length for an entire shot. One real 64-bin shirt in that shot then interrupted selection. Reversing the order also failed. The [selector](../src/remontada/selection.kao) now validates each nonempty array before dropping all-zero padding. It still rejects nonfinite entries, lengths outside 2–2,048 and inconsistent lengths among nonzero shirts in a shot.

We replaced the 37,158 missing shirt measurements with two zeros each and kept all 33,304 simulated shirt vectors. All 120 clips previously stopped with a validation error. All 120 now match the omitted-field control above in both selection paths. [TrackPlus](../tests/test_trackplus.kao) also returned the same long-gap proposals as that control. The 691 correct, 236 wrong and 509 missed links describe the hybrid selector with its team guard. The interrupted runs had no scores.

When every shirt contains 64 zeros, `hybrid_ids` now skips the visual support pass. On 15 synthetic clips (indices 60000–60002 in each scenario), median CPU time per clip fell from 93.5 to 74.9 ms and from 89.7 to 72.0 ms in a second run. Both runs used Python 3.12.14 on x86-64 with the team guard enabled. We timed four calls per version after warm-up, alternated versions and took the median of the 15 clip medians. The second run reversed clip and version order and used one fixed CPU core. Other benchmarks ran concurrently. Complete, partial and omitted shirt fields showed no consistent speedup. These timings cover selection alone.

### One kit vote per track

Within a shot, the tracker treats `101` and `"101"` as the same ID. Team assignment now uses that same key while preserving the input IDs. Previously, splitting four clear shirt samples into two groups of two could erase a vote. Splitting six into two groups of three could count one track twice.

The [missing-shirt check](missing_kits.kao) now makes a fourth pass over the same 120 clips. After masking, it converts each local ID such as `1.101` to `101` on even frames and `"101"` on odd frames. It maps the selected pairs back to the original keys and compares labels, confidence and pairs against the omitted-field control.

At [`0d364ae`](https://github.com/gabe-maxxing/remontada-analysis/tree/0d364ae19e646e94a5d924337f92f9d3e84b83b8), labels or confidence differed on 60 clips. Across frames, 1,836 observations lost a label, 2,124 gained one and 344 changed between anonymous A and B. With the fix, all 120 clips match exactly. These counts measure consistency across encodings. The team names are arbitrary. Selected links stayed identical in both versions (236 wrong, 509 missed). A separate [sparse-shirt test](../tests/test_hybrid.kao) checks that the optional guard rejects a cross-team handover and keeps a same-team one when only team hints survive.

### Does shirt magnitude change a team vote?

Multiplying every component of a shirt vector by a positive number preserves the colour proportions. Previously a large sample could dominate the track average and a small sample could miss the team threshold. [Team assignment](../src/remontada/vision.kao) now sums unit directions per track and scores each observation by cosine similarity. It leaves the input vectors intact. We use the verifier's roundoff allowance at the inclusive similarity and margin boundaries. Simultaneous support is still checked within one frame.

The [scale test](shirt_scale.kao) reuses the 120 missing-kit simulations above, with 1,200 true handovers. We remove the simulator's team hints and compare the original vectors with two changes. In the quarter run we divide all available vectors by four. In the mixed run we cycle through factors 0.25, 4 and 1 in observation order. Positions, identities and missing observations stay fixed within each comparison.

In the **vote-only** run we infer teams from all available shirt samples and then discard the vectors before linking. This isolates the effect of team hints on the motion fallback. The baseline is [`be49446`](https://github.com/gabe-maxxing/remontada-analysis/tree/be49446b82fb3d2384dd740ab1d2135b0d88b9c9).

| Vote-only input | Assigned observations | Wrong links | Precision | Recall | Missed |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original | 37,414 → 37,414 | 234 → 234 | 68.92% → 68.92% | 43.25% | 681 |
| Quarter | 0 → 37,414 | 414 → 234 | 55.63% → 68.92% | 43.25% | 681 |
| Mixed | 19,382 → 37,414 | 282 → 234 | 64.79% → 68.92% | 43.25% | 681 |

All six runs selected 519 correct links. With quarter-scale input, wrong links fell from 64 to 22 at crossings, 63 to 17 with camera motion and 142 to 50 after long gaps. Similar kits and combined stress still produced no team votes and retained 51 and 94 wrong links respectively.

In the **partial** run we mask whole tracks before grouping and retain the remaining vectors for linking. All three scales now reproduce the same 13,302 labels, confidence values and selected pairs. Both revisions returned 691 correct, 236 wrong and 509 missed links at every scale (74.54% precision, 57.58% recall).

We repeated the comparison after fixing the code on 120 additional draws from the same simulator (indices 80000–80023 per scenario). With only team votes, wrong links stayed at 239 on original inputs, fell from 402 to 239 at quarter scale and from 267 to 239 at mixed scales. All runs recovered 552 of 1,200 links (46% recall). With partial shirts, all runs recovered 716 links with 210 errors.

These are paired input-consistency checks. The built-in extractor already returns approximately unit-length vectors. On original inputs the team assignments and selected links stayed the same. Some confidence values changed by one unit in the fourth decimal place. Counts of anonymous labels measure coverage. SportsMOT replays contain no shirt evidence.

To reproduce, run the same new script with `PYTHONPATH` pointing to each revision's `src` in turn. It prints totals and per-scenario counts. The `changed_votes` and `changed_links` fields compare against the original scale within the same revision. For the additional draws, set the module's `START` to `80000` before calling `run(False)` and `run(True)`.

### When a nonzero shirt vector looks empty

The [selector](../src/remontada/selection.kao) compares shirt colours by direction. Squaring very small components can round every square to zero. A valid shirt then looks missing, so motion alone can link an opponent or miss a returning player. If the squared length falls below the smallest normal floating-point value, the selector now divides by the largest absolute component before computing the length. All-zero placeholders still count as missing.

The `tiny` case in [shirt_scale.kao](shirt_scale.kao) multiplies each available vector by 2⁻⁶⁰⁰. We mask whole tracks, infer teams again and enable the optional team guard. Each row covers the same 120 synthetic clips and 1,200 true handovers as its reference. Changed pairs count both additions and removals relative to ordinary scale.

| Partial shirts, indices per scenario | Correct | Wrong | Missed | Precision | Recall | Changed pairs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 60000–60023, tiny on [`1dcddba`](https://github.com/gabe-maxxing/remontada-analysis/tree/1dcddbad364863aa37eb6e23e2f6ed311e71801b) | 519 | 374 | 681 | 58.12% | 43.25% | 310 |
| 60000–60023, tiny after rescaling | 691 | 236 | 509 | 74.54% | 57.58% | 0 |
| 80000–80023, tiny on `1dcddba` | 552 | 366 | 648 | 60.13% | 46.00% | 320 |
| 80000–80023, tiny after rescaling | 716 | 210 | 484 | 77.32% | 59.67% | 0 |

Use the same script and `START` values as above with each revision's `src`. The corrected selections match ordinary scale in all five scenarios. The original, quarter, mixed and vote-only controls stayed unchanged across revisions. This tests numerical stability for external descriptors. The built-in extractor already produces near-unit vectors, and the SportsMOT replays have no shirts.

### Can an unusable shirt change a handover?

The [v0.4 selector](../src/remontada/selection.kao) weights endpoint observations by detection confidence times the uncovered fraction. When all weights vanish, it still estimates motion from the coordinates. Previously it also gave the shirts and team votes equal weight. That let an unsupported colour change a decision. The fallback now uses coordinates alone and preserves the overlap penalty.

The [regression test](../tests/test_selection.kao) moves the second track by 0–100 pixels in one-pixel steps. It sets detection confidence to zero on one side at a time, then compares a matching or opposing kit against omitted shirt and team evidence. All other inputs stay fixed.

| Compared with omitted evidence | Cases | Decisions changed at [`50e7e0c`](https://github.com/gabe-maxxing/remontada-analysis/tree/50e7e0c307066e263e87ecb37f8fe44a2ae10a61) | After fix |
| --- | ---: | ---: | ---: |
| Matching shirt and team | 202 | 32 added | 0 |
| Opposing shirt and team | 202 | 62 removed | 0 |

These are sensitivity checks on one constructed pair. They measure consistency, not accuracy on labelled matches. The hybrid motion decision is separate. Its `previous_score` and `previous_selected` fields report the corrected v0.4 result.

[Team assignment](../src/remontada/vision.kao) also excludes zero-confidence detections and discards non-finite shirt samples before averaging. One damaged sample on a four-sample track now leaves three usable samples. The [vision tests](../tests/test_vision.kao) check both sides of that minimum. On the 120 clips above, every team label and confidence matched the previous version across 70,462 observations, both before and after masking. The frozen verification and suite reports changed only in their implementation and report digests.

### Can a single visible point imply motion?

One position cannot establish a velocity. With seven covered observations in an eight-frame window, rounding the weighted mean time could leave a tiny positive variance. Dividing by that variance produced up to 60 pixels of vertical motion per frame in a [horizontal example](../tests/test_selection.kao) at confidence 0.8. The [endpoint fit](../src/remontada/selection.kao) now holds the one supported position fixed and keeps its shirt and team evidence. The all-covered fallback and the fit for two or more supported observations are unchanged.

We compared confidence 0.8 with its nearest smaller floating-point neighbour. Starting from `two_tracks()`, we kept one point three frames inside either boundary and covered the other seven. We placed the start of the second track 1–21 frames after the end of the first and set its x coordinate to `100 + 3 * frame + offset`, with offsets from 0 to 200 pixels in steps of two. This gives 2 × 21 × 101 = 4,242 pairs. The [hybrid regression test](../tests/test_prepared.kao) covers the adjacent case with a 38-pixel offset.

| Differences within the 4,242 confidence pairs | [34e8c7a](https://github.com/gabe-maxxing/remontada-analysis/tree/34e8c7a0d35140833820baaad5d52de522b7988b) | Fixed |
| --- | ---: | ---: |
| Midpoint distance changed by more than 1e-9 pixels | 4,242 | 0 |
| v0.4 decision changed | 181 | 0 |
| Hybrid decision changed | 4 | 0 |

These paired tests measure numerical stability on constructed tracks. They cannot establish a reduction in match ID switches.

### When another player covers the shirt

A 20 × 45 box covers just 22.5% of a 40 × 100 player box, yet it can hide the entire 20 × 30 shirt sample. During `--enrich`, [the tracker](../src/remontada/vision.kao) excludes overlapping person boxes and leaves a safety margin around them. The reported `occlusion` still measures the largest individual overlap with the whole box.

At least nine pixels in the original shirt crop must lie outside all other boxes. The tracker tries a three-pixel margin around those boxes, then two pixels, then one. At each margin it first checks the original crop. If fewer than nine pixels remain, it tries extending the crop horizontally or vertically by up to the margin on each side, within the frame and the player's box. At equal extension it picks the axis with more usable pixels. It extends both axes only if neither alone suffices. It omits the vector if every margin fails. The minimum crop size is 3 × 3. Boxes give no depth information, so this mask can also remove pixels from the player in front.

The [pixel test](shirt_overlap.kao) follows a stationary player for 12 frames, skips one frame, then shows either the same player or an opponent for 12 frames. A red box covers 1–19 columns of a blue shirt from either side. Each exact-box run tests 38 true continuations and 38 wrong alternatives. The shifted run repeats these trials with the reported red box displaced one pixel left and one pixel right while holding the image fixed. In the vote-only condition we remove the earlier shirt vector after assigning teams. Both hybrid implementations must agree with the team guard enabled. Any link to the blocker counts as an error.

| Partial overlap | Correct links | Wrong links | Missed links |
| --- | ---: | ---: | ---: |
| Exact box, both shirts | 0 → 38 | 0 → 0 | 38 → 0 |
| Exact box, earlier team vote only | 24 → 38 | 24 → 0 | 14 → 0 |
| Shifted box, both shirts | 0 → 76 | 0 → 0 | 76 → 0 |
| Shifted box, earlier team vote only | 48 → 76 | 48 → 0 | 28 → 0 |

The comparison uses [`7e917fa`](https://github.com/gabe-maxxing/remontada-analysis/tree/7e917fadac9a5fa484649d6959ccd7a3da563dcc) as the baseline. For a paired run, point `PYTHONPATH` at each checkout's `src` in turn while running the same new script.

Both versions chose correctly in the clear control. With complete coverage and both shirt vectors originally present, the old code visually confirmed the wrong player. The mask removes that confirmation. Motion alone still selects both the true and false continuation in separate trials.

The one-pixel test caught two false confirmations in a prototype without the margin. It is a development check on flat colours. Textured shirts and real depth ordering remain untested. These results cannot establish a change in match ID switches. The SportsMOT replays lack image pixels.

### When a small player moves by one pixel

For a ten-pixel player, the shirt starts 2.5 pixels below the top of the box and ends at 5.5 pixels. Rounding ties to even gave four rows at one position and two rows a pixel lower. The second crop failed the three-row minimum. With no colour evidence, motion could link an opponent to the previous player.

The crop now rounds half-pixels towards the higher coordinate on both edges. If the minimum size or pixel support is at risk, an exact tie at the top or left can use the equally close outer edge. The 3 × 3 minimum, nine visible pixels and at least one pixel of clearance still apply.

Run the current [pixel test](shirt_overlap.kao) with each checkout's `src` on `PYTHONPATH`. The source is 8 × 11 pixels. After one missing frame, either the same kit or an opponent appears with the same foot position. Each row tests eight vertical positions with both alternatives. Both hybrid selectors must agree with the team guard enabled.

| Returning height and source evidence | Correct links | Wrong links | Missed links |
| --- | ---: | ---: | ---: |
| 10 px, both vectors allowed | 8 → 8 | 4 → 0 | 0 → 0 |
| 10 px, source team vote only | 8 → 8 | 4 → 0 | 0 → 0 |
| 9 or 11 px, each height and evidence setting | 8 → 8 | 0 → 0 | 0 → 0 |

Compared with [`0692a71`](https://github.com/gabe-maxxing/remontada-analysis/tree/0692a71733c7f97a6d452a891166fe2bc444dd52), precision in the ten-pixel cases rose from 66.67% to 100% at 100% recall. These paired synthetic checks reuse the same geometry and flat colours. They measure a rounding error. The SportsMOT replay has no shirt pixels and cannot show whether this changes ID switches in real footage.

### Shirt extraction cost and input consistency

The [shirt benchmark](shirt_runtime.kao) times `observations` on four seeded 1280 × 720 frames with 22 boxes each. The small, normal and large boxes measure 16 × 40, 40 × 100 and 90 × 240 pixels. The crowded scene uses the normal size with ten overlapping pairs. It reports median and P95 time per frame, peak traced allocation and a checksum of the evidence rows. It excludes decoding, detection, team assignment and linking.

To compare with [`290bf87`](https://github.com/gabe-maxxing/remontada-analysis/tree/290bf87178b671d6ba156f390f26d66469816b4f), run the same new script twice with `PYTHONPATH` pointing to each checkout's `src`. Compare the hashes before comparing times. The histogram now reuses each pixel's base bin and red–green weights across neighbouring bins. All 88 rows matched the baseline exactly.

Direct callers of `kit_embedding` can pass a single-use stream of overlapping boxes. We keep the rounded rectangles for mask retries and use Python integers before adding the margin. The [regression tests](../tests/test_vision.kao) cover exhausted iterators, fixed-width coordinate overflow and a reference histogram. The video path already passed reusable floating-point arrays.

### Two pixels of box error

When the reported box misses a strip of the opposing shirt, that strip can dominate the colour comparison. We kept the image fixed and moved the reported box two pixels left or right. We ran the current [pixel test](shirt_overlap.kao) with `PYTHONPATH` set to each revision's `src`, starting from [`7907c48`](https://github.com/gabe-maxxing/remontada-analysis/tree/7907c4830f859c1e1221848c0ce4e035f1c20158). Both selectors use the team guard.

| Earlier evidence and covered columns | Correct | Wrong | Missed | Precision | Recall |
| --- | ---: | ---: | ---: | ---: | ---: |
| Both vectors, 1–19 | 0 → 76 | 6 → 0 | 76 → 0 | 0% → 100% | 0% → 100% |
| Earlier team vote only, 1–19 | 70 → 76 | 10 → 0 | 6 → 0 | 87.50% → 100% | 92.11% → 100% |
| Both vectors, 18–19 | 0 → 8 | 4 → 0 | 8 → 0 | 0% → 100% | 0% → 100% |
| Earlier team vote only, 18–19 | 4 → 8 | 6 → 0 | 4 → 0 | 40% → 100% | 50% → 100% |

The last two rows (`narrow_2px`) are subsets of the first two (`shifted_2px`). All six wrong links with both vectors had passed visual verification. Exact boxes, one-pixel shifts and the small-player controls kept their previous results. With the shirt fully hidden, motion still makes one wrong link per evidence setting.

These are constructed flat-colour tests. A wider crop may include sleeves or background. Small players, several blockers or the frame edge can limit clearance to one pixel. A [six-pixel-wide player](../tests/test_vision.kao) would lose usable evidence with a mandatory two-pixel margin. The experiment does not establish a gain on match footage or cover larger detector errors.

### Three pixels of box error

Two errors can change a player's apparent shirt colour. An inaccurate box can leave a strip of the opponent's shirt in the sample. Expanding the crop in both directions can bring in the collar or shorts even with an accurate box. The [regression tests](../tests/test_vision.kao) cover both orientations, including strips shorter than nine pixels.

We ran the same [pixel test](shirt_overlap.kao) with `PYTHONPATH` pointing first to the `src` directory at [`9c0d59e`](https://github.com/gabe-maxxing/remontada-analysis/tree/9c0d59e41b85b343cbf91eab0cfeb72919038955) and then to the updated code. In each scene a red strip covers 1–19 of 20 central blue columns from either side. The shifted runs move only the reported box three pixels left or right. The band runs add contrasting green rows above and below the shirt. Both hybrid implementations must agree with the team guard enabled.

| Scene and earlier evidence | Correct | Wrong | Missed | Precision | Recall |
| --- | ---: | ---: | ---: | ---: | ---: |
| Exact box, band, both vectors | 34 → 38 | 0 → 0 | 4 → 0 | 100% → 100% | 89.47% → 100% |
| Exact box, band, team vote only | 38 → 38 | 0 → 0 | 0 → 0 | 100% → 100% | 100% → 100% |
| Shifted, both vectors | 0 → 76 | 10 → 0 | 76 → 0 | 0% → 100% | 0% → 100% |
| Shifted, team vote only | 66 → 76 | 14 → 0 | 10 → 0 | 82.50% → 100% | 86.84% → 100% |

The two shifted scenes (`shifted_3px` and `band_3px`) gave identical counts **per scene**. All ten wrong picks with both vectors had passed visual verification. The earlier one- and two-pixel controls kept their counts. Full coverage still produced one wrong motion pick per evidence setting.

These trials use solid colours. A narrow strip can miss part of a patterned kit, and extra pixels can still include background. The [SportsMOT replay](RECALL.md) contains no image pixels and cannot show whether the change reduces ID switches in match footage.

## Run locally

From the repository root on Python 3.12, follow the [SportsMOT setup](RECALL.md#reproduce-the-numbers) through the validation replay step, then run the following.

```sh
export PYTHONPATH=src
python benchmark/hybrid_eval.py
python benchmark/shirt_scale.py
python benchmark/shirt_overlap.py
python benchmark/shirt_runtime.py --repeats 101
python -m unittest discover -s tests -p 'test_vision.py'
python -m unittest discover -s tests -p 'test_hybrid*.py'
python -m unittest discover -s benchmark -p 'test_hybrid*.py'
```

The first command after export regenerates the JSON report. [GitHub Actions](../.github/workflows/tests.yml) runs the unit tests, checks saved reports and executes a small live crossing test on pushes to main and pull requests. The full SportsMOT rerun requires local annotations.

Editing workflow inspired by [Compound](https://compound.mov/).
