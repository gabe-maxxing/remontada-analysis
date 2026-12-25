# Do appearance and longer motion fits resolve the simulated crossings?

[Verifier in Kaoly](../src/remontada/verification.kao) · [Evaluation code](verification.kao) · [Counts and hashes](verification.json) · [Original challenge](CHALLENGE.md)

The [first crossing experiment](CHALLENGE.md) exposed false matches when an unrelated player entered an empty lane. We used those findings to design a second decision rule. **The verifier was designed for this simulator.** The 240 clips below use fresh random draws from the same five scenarios. They measure performance under those assumptions. There is no new camera footage or evidence of equivalent accuracy in a match.

The verifier uses the same candidate pairs as the selector and can choose a different assignment. It fits motion for up to 0.8 seconds at both boundaries. It needs at least six usable kit vectors per side. It rejects weak motion fits, incompatible kit evidence and ambiguous alternatives. An accepted link has to be the best remaining option in both directions. The original selector and forward-motion baseline keep their published thresholds.

## Fresh synthetic draws

| Method | Correct | Wrong | Decoy links | Precision | Recall | F1 | Meets both floors |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Forward motion | 1990 | 513 | 217 | 79.50% | 82.92% | 81.17% | No |
| Selector, all cues | 691 | 452 | 214 | 60.45% | 28.79% | 39.01% | No |
| Visual verification | 2388 | 0 | 0 | 100.00% | 99.50% | 99.75% | Yes |

### Verification by scenario

| Regime | Correct | Wrong | Decoy links | Precision | Recall | F1 | Meets both floors |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Crossing | 474 | 0 | 0 | 100.00% | 98.75% | 99.37% | Yes |
| Moving camera | 477 | 0 | 0 | 100.00% | 99.38% | 99.69% | Yes |
| Long gap | 477 | 0 | 0 | 100.00% | 99.38% | 99.69% | Yes |
| Similar kits | 480 | 0 | 0 | 100.00% | 100.00% | 100.00% | Yes |
| Combined | 480 | 0 | 0 | 100.00% | 100.00% | 100.00% | Yes |

**Both goals were met on these synthetic clips.** Across 2,400 simulated handovers, the verifier accepted 2,388 correct links and missed 12. It rejected all 240 unrelated departure and arrival pairs. We count a method as meeting the goals if its pooled precision reaches 95% and its pooled recall reaches 25%, inclusive, before rounding. An abstention on a genuine handover counts as a miss. No predictions means zero precision and recall.

### Why these rates are unusually high

The generator gives each returning player a stable horizontal velocity and a limited change in vertical velocity. Crossing rivals move in opposite horizontal directions. The unrelated arrival always wears a different kit from the departing player. Even in the similar-kit scenarios, the mixture templates differ. Many simulated observations per endpoint let the verifier average out the transient colour errors. Every track fragment follows a single person. The environment is particularly favourable to a verifier that checks both velocity and averaged kit evidence.

Real footage can contain same-kit substitutions, players changing speed together, mixed identities within one track, overlapping bodies, lighting changes and unreliable camera estimates. The simulator supplies noisy descriptors directly. It does not evaluate detection, decoding, camera tracking or actual jersey crops. A separate, independently annotated video study is needed before interpreting the target as met on real matches. The [SportsMOT replay](README.md) has no jersey pixels and cannot validate this visual rule.

### Evaluation protocol

1. Keep the original synthetic experiment and its results as development evidence. Use the same frozen generator, replacing indices 0–23 with 10,000–10,047 in each regime. This yields 48 new clips per scenario.
2. Fix the new corpus digest and verifier before scoring. The evaluator checks the generator source and compiled Python digests, hashes the generated reports and separate truth labels, and records the model and code digests. Only reports reach the algorithms.
3. Derive the denominator from the ten true handovers in each clip, independently of candidates, and pool counts over clips. The decoy column counts the particular unrelated departure → arrival error once per clip at most.
4. Resample clips with replacement within regimes for 2,000 paired draws. The central 95% resampling interval for the verifier’s recall is 99.21% to 99.75%. Its F1 advantage over forward motion spans 16.79 to 20.30 percentage points. No clip contains a false verification, so this resampling method cannot estimate the risk of a false match outside these clips.

### Endpoint regression at 25 fps

At 25 fps, eight consecutive observations span seven frame intervals, exactly 0.28 seconds. Multiplying the minimum duration by 25 yielded `7.000000000000001`. The verifier treated those tracks as too short and the hybrid rule could accept a motion match despite conflicting shirts. The verifier now compares elapsed seconds with the same inclusive minimum as the team vote.

In the [paired tests](../tests/test_hybrid.kao), the old rule accepted all three conflicting pairs at this boundary. The fix sends all three for review. All three matching pairs remain selected and now receive visual confirmation. The tests also cover shorter and longer spans, sparse samples at the 0.8-second cutoff and both directions of a track.

Each fit now stops at the first observation outside the window. On a 1,500-observation track at 25 fps, each end inspects at most 22 samples, including the first one outside the window. A local CPU microbenchmark took about 49 µs per pair of fits versus 295 µs previously (Python 3.12, linear motion, two-component shirt vectors, median of 16 alternating batches of 60 pairs). This measures the fit alone. The rest of the pipeline still reads the full track.

#### Paired replay

We reran [the previous revision](https://github.com/gabe-maxxing/remontada-analysis/tree/c6c84dcddaf5ec65866aab8c144efa531657ab4f) and the fix with the same frozen models and thresholds. All seven [SportsMOT draws](HYBRID.md#motion-only-control) reproduced the published counts. The main draw yielded 98.08% precision and 96.89% recall, with 14 wrong links and 23 misses. The 15 validation clips have no shirt vectors. They test the motion fallback.

The [synthetic comparisons](HYBRID.md#paired-results) also matched across revisions. Each cell below gives **precision / recall** and **wrong / missed links** for 240 handovers in sample A per scenario. The optional guard uses team hints when shirt vectors are missing. The columns compare policies on the same clips. No precision or recall gain on these draws is attributable to the boundary fix.

| Scenario | Full vectors | Partial vectors | Partial with guard |
| --- | ---: | ---: | ---: |
| Crossing | 100% / 99.58% · 0 / 1 | 78.61% / 65.83% · 43 / 82 | 95.76% / 65.83% · 7 / 82 |
| Moving camera | 100% / 99.58% · 0 / 1 | 85.43% / 70.83% · 29 / 70 | 98.27% / 70.83% · 3 / 70 |
| Long gap | 100% / 100% · 0 / 0 | 62.71% / 46.25% · 66 / 129 | 84.09% / 46.25% · 21 / 129 |
| Similar kits | 100% / 100% · 0 / 0 | 80.93% / 65.42% · 37 / 83 | 81.77% / 65.42% · 35 / 83 |
| Combined | 100% / 100% · 0 / 0 | 66.67% / 49.17% · 59 / 122 | 67.05% / 49.17% · 58 / 122 |

The 240-clip holdout above reproduced every count and interval. Only the two implementation digests and the resulting verification report digest changed. The [legacy scorecard](suite.json) still misses its precision floor on source `v_2QhNRucNC7E` and on the original selector in both synthetic sets.

### When a rival sits exactly on the boundary

Moving every player horizontally by the same amount could change a decision. At a width of 1,000 pixels, a 20 px residual sometimes rounded just above the inclusive limit. Dropping that candidate could leave a player at 16 px uncontested. The actual cost lead is only 0.20, below the required 0.25. Both players should go to review.

The verifier, its prepared path and TrackPlus now account for roundoff at inclusive geometric limits. The absolute tolerance is 64 times the spacing between 1.0 and the next float. For a difference of two costs, the allowance is 100 times that tolerance because each residual can be scaled by 1 / 0.02. The winning cost must still equal the exact minimum at both ends. Ties still fail. Shirt, team and time requirements are unchanged.

We compared [the previous revision](https://github.com/gabe-maxxing/remontada-analysis/tree/50262e0fcb283acae92d14d6f9d50f2579f3d50a) with the fix. Take the [two_tracks fixture](../tests/test_selection.kao) at 25 fps, set the width to 1,000 and hold each player still at y = 220. Sweep the first player's x from 0 to 950 px in one-pixel steps. Place the returning player and any rival at the offsets below, with the same kit and confidence. The handover spans two frame intervals for the short check and 25 for the [long-gap proposal](../tests/test_trackplus.kao). Each cell counts decisions that violated the stated rule across 951 positions.

| Test at width 1,000 px | Short before | Short after | Long before | Long after |
| --- | ---: | ---: | ---: | ---: |
| Uncontested match withheld at 20 or 40 px | 569 | 0 | 479 | 0 |
| Exact match withheld with a rival at 5 or 12 px (lead 0.25 or 0.30) | 430 | 0 | 394 | 0 |
| Ambiguous match released at 16 or 32 px with a rival at 20 or 40 px | 569 | 0 | 479 | 0 |

Moving the tested offset one pixel to either side gave the expected decision in all 11,412 controls on both revisions. The [short-gap tests](../tests/test_hybrid.kao) and long-gap tests also probe differences as small as a millionth of a pixel. These translations test numerical consistency. They do not count independent players or ID switches.

Both revisions produced identical link counts on all seven [SportsMOT draws](HYBRID.md#motion-only-control) and the [synthetic crossings](HYBRID.md#paired-results). The main draw still had 717 correct links, 14 wrong links and 23 misses. The controlled replay with those links still measured 45.74% HOTA, 58.27% IDF1 and 1,674 switches. The replay lacks shirt vectors, so it checks that the motion fallback remains intact.

### Shirt and team boundaries

Repeating the same shirt or team measurement could change a proposed handover. The weighted average sometimes rounded a team vote product just below −0.025 or a shirt cosine just below 0.985 (short gap) or 0.99 (long gap). A candidate at the inclusive limit would disappear. That could leave a weaker rival as the only choice.

The [short-gap verifier](../src/remontada/verification.kao) and [TrackPlus](../src/remontada/trackplus.kao) now allow the same absolute roundoff as the motion checks, `64 * ulp(1.0)` (about 1.42 × 10⁻¹⁴). The original scores, minimum winning margins and model weights remain unchanged. A close contest still goes to review.

We compared [`69e6a63`](https://github.com/gabe-maxxing/remontada-analysis/tree/69e6a637aae15474b674a6b9d18a3c407b064f05) with this revision. Each cell counts disagreements with the rule in 98 constructed cases. The table measures consistency at exact cutoffs. It cannot estimate a match error rate or a change in tracker ID switches.

| Boundary | Missed with no rival, before → after | Incorrect rival chosen, before → after |
| --- | ---: | ---: |
| Short gap, team product | 27 → 0 | 27 → 0 |
| Short gap, shirt cosine | 10 → 0 | 10 → 0 |
| Long gap, team product | 27 → 0 | 27 → 0 |
| Long gap, shirt cosine | 13 → 0 | 13 → 0 |

To reproduce the sweep, use the [stationary fixture](../tests/test_trackplus.kao) at 25 fps with 960 px width. Vary observations per track from 8 to 21 and detection confidence over 0.4, 0.5, 0.6, 0.7, 0.8, 0.9 and 1.0. Use 2 and 25 frame intervals between the last and first samples. Both players are at x = 100. When present, the rival has the original shirt and sits 17 px or 32 px to the right, respectively.

- For the team test, keep shirts identical and give opposite teams confidence 0.5 and 0.05. The stationary match should win.
- For the cosine test, set the second team confidence to zero and use shirts `(1, 0)` and `(q, sqrt(1 - q*q))` at the appropriate cosine limit `q`. The stationary match should win alone. With the rival, the cost lead falls below the required margin and neither candidate should win.

Across 784 boundary cases, discrepancies fell from 154 to zero. Both versions passed all 1,568 controls with the product or cosine moved 0.000001 to either side. The [240-clip synthetic holdout](verification.json) retained 2,388 correct links, zero wrong links and 12 misses.

### Reusing visual evidence

The [hybrid selector](../src/remontada/hybrid.kao) now checks the existing candidate list without calling the selector again. It fits each relevant track end once and compares all rivals before choosing a winner. The [prepared selector](../src/remontada/prepared.kao) shares the same decision rule. Motion-only calls release per-frame shirt evidence before scoring pairs.

On synthetic crossing 60000, 120 candidates needed 120 pair calculations instead of 240. The number of visual fits fell from 88 to 22. With [partial shirts](hybrid_eval.kao) it fell from 88 to 10. The [regression test](../tests/test_hybrid.kao) checks that two rivals share the source fit and that an unrelated continuous track needs no visual fit.

| CPU time per clip | Original shirts, before → after | Partial shirts, before → after |
| --- | ---: | ---: |
| Hybrid | 153.70 → 58.35 ms | 112.04 → 46.95 ms |
| Prepared hybrid | 62.45 → 58.15 ms | 47.53 → 44.69 ms |
| Verifier | 71.89 → 47.00 ms | 47.65 → 33.72 ms |

We used indices 60000–60002 in each of the five [crossing scenarios](CHALLENGE.md), with the original observations and then with the standard `mask_tracks` rule. For each clip and method we warmed both versions, compared their complete JSON, then timed four calls per version in alternating order with `process_time_ns`. Each cell reports the median of 15 clip medians on Linux x86-64 with Python 3.12.14. Other benchmarks ran concurrently. These timings cover selection on reports in memory and exclude video processing.

All 90 output comparisons matched [`69e6a63`](https://github.com/gabe-maxxing/remontada-analysis/tree/69e6a637aae15474b674a6b9d18a3c407b064f05). With the [team guard](HYBRID.md#optional-team-conflict-check) enabled, the entire hybrid output also matched across all 120 sample A clips in each of three conditions (original, partial and no shirt vectors). The time savings do not establish an accuracy gain on match footage.

On the 15 [SportsMOT replays](RECALL.md) without shirt vectors, the hybrid median changed from 217.07 to 225.24 ms. A second run pinned to one CPU core with reversed clip and method order and eight timed calls per version gave 189.42 to 186.74 ms. The runs show no consistent speed change without shirt data. Both retained the same 15,750 candidate records and 731 selected pairs. On [the public example](../examples/tracks.json), one warm `tracemalloc` measurement of the hybrid selector recorded 846,400 bytes of peak Python allocations, down from 851,112. Native allocations are excluded.

### Reproduce offline

Use the repository root with library dependencies installed.

```sh
PYTHONPATH=src python benchmark/verification.py
PYTHONPATH=src python -m unittest discover -s benchmark -p 'test_verification.py'
git diff -- benchmark/verification.json
```

| Frozen item | SHA-256 |
| --- | --- |
| Synthetic holdout | `9ed27f7eeb83029cf86a07afd39d60f8606c40cd142d42a536dbfc65c97459bf` |
| Verifier in Kaoly at `c6c84dc` | `fee42a30296a1a89df58f7aa2462e76532260a5f3176366b84bf770c85e77e9c` |
| Verifier in Kaoly after the boundary fix | `ffd3673a458164a87364ead855103b4a5e54e33a4a65e24409edf59ebdea1eca` |
| Verifier in Kaoly after the translation fix | `2e382a44f17ff817078da25ee8df983748daf65cd8a15a29d071dedabd1ba41e` |
| Verifier in Kaoly after the shirt and team fix | `d21c9280e9f4f198d35be3d7ecc428f77b6bb8c1eca65e15d86616507c55a6bb` |

Editing workflow inspired by [Compound](https://compound.mov/).
