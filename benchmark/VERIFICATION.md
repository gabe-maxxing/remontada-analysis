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
| Verifier in Kaoly | `fee42a30296a1a89df58f7aa2462e76532260a5f3176366b84bf770c85e77e9c` |

Editing workflow inspired by [Compound](https://compound.mov/).
