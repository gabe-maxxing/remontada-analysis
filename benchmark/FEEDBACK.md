# Which links should a reviewer see first?

[Kaoly source](../src/remontada/feedback.kao) · [Study script](feedback_study.kao) · [Results by source video](feedback_study.json) · [SportsMOT setup](README.md)

On the 15 controlled SportsMOT validation replays, sorting by the **lowest new selection score** found 64 of 122 wrong links in 86 reviews. If the immediate goal is to catch mistakes, start there. Sampling uncertain cases serves a second purpose, gathering examples around the decision boundary for a local model update.

| Order over the same 775 original suggestions | Errors in 86 reviews | Errors per review | Share of 122 errors |
| --- | ---: | ---: | ---: |
| Lowest original score | 37 | 43.02% | 30.33% |
| Lowest new selection score | 64 | 74.42% | 52.46% |
| Closest to 0.5, frozen score | 26 | 30.23% | 21.31% |
| Closest to 0.5, with feedback | 41 | 47.67% | 33.61% |

## Try a local review round

Use a tracking report and the matching JSON saved in the [inspector](https://para-leo-remontada.lithenoodle8.chatgpt.site/ids/). The example assumes you saved at least one **Same** and one **Different** decision in `labels.json`.

```python
import json
from pathlib import Path
from remontada.feedback import fit_feedback, review_queue

report = json.loads(Path('examples/tracks.json').read_text())
labels = json.loads(Path('labels.json').read_text())
weakest = review_queue(report, decisions=labels, order='lowest')
adapter = fit_feedback([(report, labels)])
uncertain = review_queue(report, adapter)
print(weakest[:3], uncertain[:3])
```

Open the indicated source and target IDs to compare them. Download the updated labels and fit again using the complete review history. Pass multiple `(report, labels)` pairs to pool sessions. Repeated decisions count once. Resolve contradictory **Same** and **Different** labels before fitting. **Unsure** rows stay out of training and leave the pending queue. Keep adapter JSON local. It contains fitted coefficients, counts, a model version and SHA-256 keys for previously reviewed pairs. No decision merges IDs or changes the selector.

The [adapter](../src/remontada/feedback.kao) fits a logistic correction with L2 penalty 2 on every coefficient. The frozen selection score supplies the base log odds after clipping to [0.000001, 0.999999]. Inputs are an intercept, the score rescaled to [−1, 1], the gap in seconds, endpoint distance and the larger of the two prediction errors. The last two use image widths and the transform `d / (d + 0.01)`. The queue's uncertainty priority is `1 − |2s − 1|` for estimated score `s`. Scores lack probability calibration.

## Reproduce the comparison

Follow the [replay setup](README.md) for both splits, install Remontada, then run from the project root.

```sh
PYTHONPATH=src python benchmark/feedback_study.py
PYTHONPATH=src python -m unittest discover -s benchmark -p 'test_feedback_study.py'
```

We used a review budget of 10% of the original suggestions per clip, rounded up. On the 15 training clips, simulated reviewers answered the 52 most uncertain queries across clips in round one, then 44 after refitting. Each query used the replay's immediate-handover truth. These 96 labels contained 51 matches and 45 mismatches. We froze the refitted adapter before scoring the validation clips. Training and validation have disjoint video sources.

On validation, each method ranks the same original suggestions and receives the same budget per clip. The script pools counts before taking rates. It shifts replay frames and truth together from one-based to zero-based for the inspector. The study measures error discovery in the original suggestion pool, separately from the precision of newly selected links. It reuses the known validation clips and assumes perfect binary feedback. It does not test the effect of human disagreement or establish that a local update improves tracking accuracy.

Editing workflow inspired by [Compound](https://compound.mov/).
