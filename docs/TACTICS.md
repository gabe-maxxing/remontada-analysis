# Match notebook · Kaoly football analytics

[Kaoly source](../src/remontada/tactics.kao) · [Offline viewer](../src/remontada/tactics.template.html) · [Tests](../tests/test_tactics.kao)

Choose Barcelona and Lionel Andrés Messi Cuccittini in the Wembley final. He completed **97 of 104 passes**. Select **Shots** to see where he took five attempts, or **Pressure** to see his 14 recorded pressure events. The minute sliders update the map, table and totals together.

## Open a local report

Read the [StatsBomb Open Data terms](https://github.com/hudl/open-data/blob/master/LICENSE.pdf) first. Use the data non-commercially, keep the attribution and logo, and keep downloaded files and generated reports local. Run from the repository root in an environment with Python 3.10 or later.

```sh
python -m pip install .
python generated/data.py
```

The downloader verifies all four source files by SHA-256. After that step the notebook runs offline. Save the following code locally or run it in a Python shell.

```python
import json
from pathlib import Path
from remontada.tactics import tactics, tactics_html

events = json.loads(Path("data/events/18236.json").read_text(encoding="utf-8"))
summary = tactics(events)
with Path("tactics.html").open("x", encoding="utf-8") as output:
    output.write(tactics_html(events))
```

Open `tactics.html` in your browser. The page embeds selected names, positions, times and statistics. It uses no remote scripts, fonts or data calls. Choose a new filename if one already exists. To explore the 2010 Clásico, use `69299.json` instead.

## Read the numbers

| Wembley 2011 | Barcelona | Manchester United |
| --- | ---: | ---: |
| Completed / attempted passes | 731 / 827 | 302 / 395 |
| Goals / shots | 3 / 22 | 1 / 4 |
| Recorded xG | 1.932 | 0.303 |
| Pressure events | 143 | 246 |
| Pressure groups | 101 | 170 |

**Pass network.** A completed pass has no outcome field. A directed link also needs a recorded recipient. Each link aggregates one passer and one receiver. The map shows up to eight links from mean origin to mean reception. Dots mark reception. Choose a numbered pair in the table to display all its completed passes. Choose it again to return to the network. The JSON summary includes every link. A player filter selects the player performing the action.

**Recorded xG.** Only `shot.statsbomb_xg` contributes to expected goals. The viewer shows how many shots carry a value. A recorded zero counts. Missing xG stays unknown. Goals count shot outcomes marked Goal. Other event types such as own goals are outside this metric.

**xT proxy.** This untrained heuristic measures how much closer a completed pass gets to the centre of the opponent’s goal at (120, 40). Subtract the endpoint’s distance from the origin’s distance and divide by the distance from (0, 0) to (120, 40). Movement away from goal is negative. The notebook sums these values. The total can exceed one and has no scoring-probability interpretation. Positions up to one unit over the boundary are clipped to the pitch, which handles a recorded reception at y = 80.4 in match 69299.

**Pressing sequences.** Consecutive Pressure starts for one team up to five seconds apart belong together within a period and possession. A single event forms a group. If possession IDs are missing, consecutive unknown IDs can still group together. The start and end fields report the first and last onset in seconds from that period’s start. They do not measure continuous pressing time or prove a turnover.

The viewer recomputes groups after filtering. Minute bounds are inclusive. It uses the event timestamp plus the nominal period offset, so first-half stoppage time may share a minute with the start of the next half. The period boundary always separates pressure groups.

![StatsBomb Open Data](../assets/statsbomb.png)

Editing workflow inspired by [Compound](https://compound.mov/).
