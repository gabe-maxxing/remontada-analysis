"""Bundle the Bundesliga review into a self-contained HTML file."""
from collections import Counter
import json
from html import escape
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
EXAMPLES = HERE.parent / "examples"


def build(tracks=EXAMPLES/"tracks.json", ranking=EXAMPLES/"ranking.json", output=EXAMPLES/"ids.html"):
    source = json.loads(Path(tracks).read_text(encoding="utf-8"))
    scores = json.loads(Path(ranking).read_text(encoding="utf-8"))
    points = []
    totals = Counter()
    for i, frame in enumerate(source["frames"]):
        if i != frame["frame"]:
            raise ValueError("Expected zero-based consecutive frames")
        points.append([[p["id"], *p["xy"], p["confidence"]] for p in frame["people"]])
        totals.update(p["id"] for p in frame["people"])
    ids = {row["id"]: row["count"] for row in scores["tracks"]}
    if not ids or totals != ids or len(ids) != len(scores["tracks"]):
        raise ValueError("Track counts and ranking disagree")
    if any(not re.fullmatch(r"[0-9]+[.][0-9]+", key) for key in ids):
        raise ValueError("Expected numeric shot.track IDs")
    if any(link[k] not in ids for link in scores["links"] for k in ("source", "target")):
        raise ValueError("Link references an unknown ID")
    data = {k:source[k] for k in ("width","height","fps")}
    data.update(frames=points, tracks=scores["tracks"], links=scores["links"])
    payload = json.dumps(data, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    html = (HERE / "inspect_ids.template.html").read_text(encoding="utf-8")
    credit = json.loads((HERE.parent / "src/remontada/credit.json").read_text(encoding="utf-8"))
    for key,value in credit.items():
        html = html.replace('@@CREDIT_'+key.upper()+'@@',escape(value))
    Path(output).write_text(html.replace("@@DATA@@", payload), encoding="utf-8")
    return Path(output)


if __name__ == "__main__":
    print(build())
