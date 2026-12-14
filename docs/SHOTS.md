# Messi Vision · five Wembley shots

[Kaoly source](../src/remontada/shots.kao) · [Simulation](../src/remontada/visionlab.kao) · [Tests](../tests/test_shots.kao) · [Experiment guide](LAB.md)

**Messi took a shot in each of these five situations.** StatsBomb recorded a partial snapshot at the instant of each shot during the 2011 Champions League final. We asked what a simple ground-pass simulation would produce if the ball were sent to each visible teammate instead. The five frames give 14 hypothetical targets.

| Shot event | Visible teammates | Visible opponents | Simulated completions for the highest-scoring pass out of 2,000 |
| ---: | ---: | ---: | ---: |
| 2170 | 1 | 5 | 0 |
| 2510 | 4 | 9 | 2,000 |
| 2604 | 3 | 9 | 2,000 |
| 2887 | 3 | 7 | 1,470 |
| 2980 | 3 | 7 | 1,827 |

At event 2604 Messi scored. The simulator also completed one hypothetical pass in all 2,000 trials. That says nothing about whether passing would have improved the outcome. It scores passes only. Reaching a teammate and scoring a goal are different targets.

## Reproduce the local report

Read the [StatsBomb Open Data conditions](https://github.com/hudl/open-data/blob/master/LICENSE.pdf) before fetching the verified event files. From the repository root, run the following in a fresh environment. Keep the report and downloaded data local.

```sh
python -m pip install .
python generated/data.py
remontada shot-options data/events/18236.json --player 5503 --out local.json
```

```python
from remontada.shots import options

report = options("data/events/18236.json", player=5503, trials=2000, seed=10)
for shot in report["shots"]:
    print(shot["event_index"], shot["status"], shot["observed_teammates"])
```

Each row reports an observed shot, a null `chosen_pass` and a list of hypothetical receivers. Missing snapshots appear separately from frames with zero visible teammates. The report excludes raw positions. To reproduce the table, take the first ranked option from each simulated shot. A larger `pass_score` combines the simulated completion share with heuristics for goal proximity and forward progress. It does not always select the highest completion share.

## What the simulation assumes

- Scale the 120 × 80 event grid to 105 × 68 metres and use the shot location as the origin. Aim at each teammate’s recorded position. Each player’s initial velocity is unknown. Unseen players, offside, gaze, body orientation and aerial passes are outside the model.
- Draw ball speed from 14–22 m/s, defender speed from 4–7 m/s and reaction time from 0.15–0.45 s. Perturb each target with distance-dependent Gaussian noise and check pitch boundaries, control radius and interception. See the [full assumptions](LAB.md).
- All receivers in a snapshot share the same 2,000 random conditions. The trial seed adds the event index to 10. This yields 28,000 simulated attempts across the five snapshots. The engine’s internal reference ID has no effect on ranks and is omitted from the report. The intervals measure sampling uncertainty only.
- These simulations cannot establish what Messi saw, which receiver he preferred, a real-world probability of completion or the value of a pass relative to shooting. The results are sensitive to missing defenders and model assumptions.

<img src="../assets/statsbomb.png" width="175" alt="StatsBomb">

Independent, non-commercial analysis using [StatsBomb Open Data](https://github.com/hudl/open-data), match 18236. No affiliation with the player, clubs or UEFA.

Editing workflow inspired by [Compound](https://compound.mov/).
