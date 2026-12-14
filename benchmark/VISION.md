# Messi Vision and Football Multiverse

[Save the offline demo](../examples/vision.html) · [Read the Kaoly code](../src/remontada/visionlab.kao) · [Inspect the checks](../tests/test_visionlab.kao)

**The example is fictional.** Messi Vision ranks passing options in one user-supplied snapshot. Football Multiverse repeats the comparison for changed release times or defender positions. The demo uses anonymous markers, with no reconstructed positions from Wembley or any other match.

```python
from pathlib import Path
from remontada.visionlab import analyse, demo_snapshot, vision_html

scene = demo_snapshot()
now = analyse(scene, trials=2000, seed=10)
later = analyse(scene, delay=0.5)
shifted = analyse(scene, defender_offsets={"D1": [0, 2]})
Path("passes.html").write_text(vision_html(scene), encoding="utf-8")
```

With seed 10, pass A completes in 602 of 2,000 simulated trials. C completes in 1,836 and ranks first despite moving less distance towards goal. Delaying by half a second changes the geometry. A now ranks first with 1,511 completions. These are counts from a toy model with assumed inputs. They cannot establish a real player's odds or what a different decision would have achieved.

## Inputs and scenarios

Supply `origin` as [x, y] in metres on a 105 × 68 pitch, attacking right towards [105, 34]. Positive y points down. Supply `teammates` and `opponents` as lists of objects with distinct string `id`, `xy` and optional `velocity` in metres per second. Set `chosen` to a teammate ID for comparison. Missing velocities default to zero. Set `illustrative` to false for an observed snapshot.

The passer stays fixed. A delay from −2 to +2 seconds shifts each player along the supplied velocity before release. Optional defender offsets are added afterwards. The offline page compares the base case, releases half a second earlier and later, and shifts of the first opponent in ID order by two metres up or down. It omits unchanged and invalid variations.

## How to read the ranking

- Each receiver is a stationary target after release. Each trial draws a constant ball speed uniformly from 14 to 22 m/s and adds independent Gaussian landing error on each axis with standard deviation 0.15 m plus 1.8% of pass length. A completion must land on the pitch within 1.75 m of the target.
- Each defender has 0.7 m of immediate reach, a uniform reaction time of 0.15–0.45 s and a uniform running speed of 4–7 m/s. If any expanding reach circle touches the ball anywhere on the straight pass, the trial fails. The minimum separation is computed continuously along the segment. The nominal margin uses 18 m/s, 0.30 s, 5.5 m/s and no landing error. A negative margin indicates interception. The open lane measures the shortest geometric distance between a defender and the pass segment.
- `probability` is the simulated completion fraction. A 95% Wilson interval describes sampling noise only. The same seeded PCG64 random draws are reused across receivers and scenarios to compare options under matching conditions.
- Goal threat is a heuristic, exp(−distance to goal centre / 23) × (1 − 0.4 × lateral distance from centre / 34). The score multiplies completion share by 0.35 + 0.45 × threat + 0.20 × forward progress, with progress divided by 35 m and clipped to [0, 1]. Trade-offs subtract the chosen option from the highest-ranked one.

The simulator has no learned match calibration, offside checks, ball spin, aerial passes or pressure on the passer. The tests verify mechanics and reproducibility. Predictive accuracy on real matches remains unmeasured.

Editing workflow inspired by [Compound](https://compound.mov/).
