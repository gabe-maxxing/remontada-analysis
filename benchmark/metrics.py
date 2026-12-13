"""Offline evaluation only. Never pass a source label to the ranker.

Rates are fractions and default to zero on an empty denominator. Evaluate
each clip independently, then pool counts before calculating rates.
"""
from bisect import bisect_right
from collections import Counter, defaultdict


def positives(tracks, links, truth):
    """Immediate handovers within the candidate set, using endpoint labels.

    Search all emitted frames for that person, including other tracker IDs.
    A later return cannot skip a distinct intervening observation.
    """
    starts = {t["id"]: t["first"] for t in tracks}
    ends = {t["id"]: t["last"] for t in tracks}
    seen = defaultdict(list)
    for labels in truth.values():
        for frame, person in labels.items():
            seen[person].append(int(frame))
    for frames in seen.values():
        frames.sort()
    result = set()
    for link in links:
        a, b = link["source"], link["target"]
        end, start = ends[a], starts[b]
        person = truth[a][str(end)]
        if end < start and truth[b][str(start)] == person:
            frames = seen[person]
            if frames[bisect_right(frames,end)] == start:
                result.add((a,b))
    return result


def _ratio(n, d):
    return n / d if d else 0.0


def _coverage(order, minority, total):
    """Take 80% of observations. Prorate the boundary track's total risk.

    Fifths avoid rounding the target or accidentally including a further ID.
    No ordering within that track can improve its score.
    """
    remaining = 4 * total
    risk = 0.0
    for t in order:
        count = t["count"]
        take = min(5 * count, remaining)
        risk += minority[t["id"]] * (take / (5 * count))
        remaining -= take
        if not remaining:
            break
    return dict(obs=4 * total / 5, minority=risk)


def measure(tracks, links, truth):
    """Compute one clip's results, breaking ranking ties by ascending ID."""
    n = sum(t["count"] for t in tracks)
    k = sum(t["count"] > 10 for t in tracks)
    minority = {}
    for t in tracks:
        key = t["id"]
        labels = truth[key]
        if key in minority or not labels or len(labels) != t["count"]:
            raise ValueError(f"Inconsistent labels for {key}")
        minority[key] = len(labels) - max(Counter(labels.values()).values())
    if minority.keys() != truth.keys():
        raise ValueError("Tracking IDs and source labels disagree")
    budget, coverage = {}, {}
    for name, field in (("length","count"), ("weight","weight")):
        order = sorted(tracks, key=lambda t: (-t[field],t["id"]))
        budget[name] = dict(ids=k, obs=sum(t["count"] for t in order[:k]),
                            minority=sum(minority[t["id"]] for t in order[:k]))
        coverage[name] = _coverage(order, minority, n)
    correct = positives(tracks, links, truth)
    candidates = {(x["source"],x["target"]) for x in links}
    counts = dict(candidates=len(candidates), positives=len(correct))
    for field in ("nearest","one_way","suggested"):
        chosen = {(x["source"],x["target"]) for x in links if x[field]}
        counts[field] = dict(tp=len(chosen & correct), fp=len(chosen - correct),
                             fn=len(correct - chosen))
    return summarize([dict(clips=1, ids=len(tracks), obs=n, minority=sum(minority.values()),
                           id_budget=budget, coverage80=coverage, links=counts)])


def summarize(results):
    """Pool per-clip counts, never average per-clip rates."""
    results = list(results)
    totals = {k:sum(r[k] for r in results) for k in ("clips","ids","obs","minority")}
    for section, keys in (("id_budget",("ids","obs","minority")), ("coverage80",("obs","minority"))):
        totals[section] = {}
        for name in ("length","weight"):
            row = {k:sum(r[section][name][k] for r in results) for k in keys}
            row["minority_rate"] = _ratio(row["minority"],row["obs"])
            if section == "id_budget":
                row["retention"] = _ratio(row["obs"],totals["obs"])
            totals[section][name] = row
    counts = {k:sum(r["links"][k] for r in results) for k in ("candidates","positives")}
    for name in ("nearest","one_way","suggested"):
        tp, fp, fn = (sum(r["links"][name][k] for r in results) for k in ("tp","fp","fn"))
        counts[name] = dict(tp=tp, fp=fp, fn=fn, precision=_ratio(tp,tp+fp),
                            recall=_ratio(tp,tp+fn), f1=_ratio(2*tp,2*tp+fp+fn))
    return dict(**totals, links=counts)
