"""Post hoc noise sensitivity on the same 15 SportsMOT validation clips.

Use the published coefficients and thresholds for every run. Only the
seed prefix changes. No fitting and no per-observation files on disk.
"""
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json

from metrics import measure, summarize
from replay import replay
from sportsmot import _labels, _verified
from study import HERE, MODEL, METHODS, _baseline, save
from remontada.identity import _features, _score, _select


FROZEN = "d26992251f3ef5bd704f434ccf1623b9e8ac5aff1c7b274637888ab87bbb35af"


def score_clip(job):
    model, prefix, name, relative, digest = job
    data = replay(_verified(relative, digest), prefix, name)
    out = _score(_features(data["report"]), model)
    links = out["links"]
    _baseline(links)
    for field, cutoff in model["baselines"].items():
        _select(links, METHODS[field], cutoff, field)
    return measure(out["tracks"], links, data["truth"])


def run():
    raw = MODEL.read_bytes()
    base = json.loads((HERE / "val.json").read_text(encoding="utf-8"))
    labels = list(_labels("val"))
    if hashlib.sha256(raw).hexdigest() != FROZEN or base["model_sha256"] != FROZEN:
        raise ValueError("Restore the published model and validation report before replay")
    if base["split"] != "val" or set(base["clips"]) != {name for name,_,_ in labels}:
        raise ValueError("Validation clips differ from the published split")
    model = json.loads(raw)
    draws = [dict(r=0, prefix="val", total=base["total"])]
    with ProcessPoolExecutor(max_workers=2) as pool:
        for r in range(1,5):
            prefix = "val-r" + str(r)
            jobs = [(model, prefix, *label) for label in labels]
            total = summarize(pool.map(score_clip, jobs))
            draws.append(dict(r=r, prefix=prefix, total=total))
            print(prefix, total["clips"], "clips", flush=True)
    save(HERE / "sensitivity.json", dict(model_sha256=FROZEN, split="val", draws=draws))


if __name__ == "__main__":
    run()
