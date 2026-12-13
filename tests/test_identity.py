"""Regression tests for shot-local ranking. No network, footage or training data."""
from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from remontada import identity, rank_ids
from remontada.cli import main


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def frame(t, *ids, shot=1):
    return dict(frame=t, shot=shot, people=[dict(id=k, xy=[2*t, 3*t]) for k in ids])


def report(*frames, fps=25):
    return dict(width=100, fps=fps, frames=list(frames))


def tied_model():
    """Equal scores make the threshold and tie breaks observable."""
    def component(features):
        return dict(features=list(features), bias=0, coef=[0] * len(features))
    return dict(version="ties", threshold=0.5, track=component(identity.TRACK),
                pair=component(identity.PAIR))


class IdentityTests(unittest.TestCase):
    def test_empty_and_singleton(self):
        empty = rank_ids(report(frame(0)))
        self.assertEqual((empty["tracks"], empty["links"]), ([], []))
        result = rank_ids(report(frame(1, 0), fps=29.97))
        self.assertEqual(result["links"], [])
        row, = result["tracks"]
        self.assertEqual((row["id"], row["first"], row["last"], row["count"]), ("0", 1, 1, 1))
        self.assertEqual((row["coverage"], row["mean_confidence"], row["rank"]), (1, 1, 1))
        json.dumps(result, allow_nan=False)

    def test_variable_timing_and_scale(self):
        sample = report(frame(0, "a"), frame(2, "a"), frame(7, "a"),
                        frame(10, "b"), frame(12, "b"))
        sample["frames"][1]["people"][0]["confidence"] = 0.1
        result = rank_ids(sample)
        row = next(x for x in result["tracks"] if x["id"] == "a")
        self.assertAlmostEqual(row["mean_confidence"], 0.7)
        self.assertAlmostEqual(row["coverage"], 3/8)
        self.assertAlmostEqual(row["continuity"], 1)
        link, = result["links"]
        self.assertEqual(link["gap"], 2)
        self.assertAlmostEqual(link["distance"], (6**2 + 9**2)**0.5 / 100)
        self.assertAlmostEqual(link["forward"], 0)
        self.assertAlmostEqual(link["backward"], 0)
        sample["width"] *= 2
        for item in sample["frames"]:
            person, = item["people"]
            person["xy"] = [2*x for x in person["xy"]]
        self.assertEqual(rank_ids(sample), result)

    def test_horizon_depends_on_fps(self):
        for fps, frames in [(25, 21), (50, 42), (29.97, 25)]:
            for delta in [frames, frames + 1]:
                result = rank_ids(report(frame(1, 3), frame(1+delta, 4), fps=fps))
                self.assertEqual(len(result["links"]), int(delta == frames))

    def test_no_overlap_or_links_across_cuts(self):
        sample = report(frame(0, "a"), frame(1, "b"), frame(2, "a", "c"),
                        frame(3, "a", shot=2), frame(4, "c", shot=2))
        result = rank_ids(sample)
        ids = [(t["shot"], t["id"]) for t in result["tracks"]]
        self.assertCountEqual(ids, [(1,"a"), (1,"b"), (1,"c"), (2,"a"), (2,"c")])
        links = [(e["shot"], e["source"], e["target"]) for e in result["links"]]
        self.assertCountEqual(links, [(1,"b","c"), (2,"a","c")])

    def test_ties_one_to_one_and_threshold(self):
        sample = report(frame(0, "b", "a"), frame(1, "d", "c"), frame(2, "e"))
        model = tied_model()
        with patch.object(identity, "_model", return_value=model):
            result = rank_ids(sample)
            self.assertEqual([x["id"] for x in result["tracks"]], list("abcde"))
            chosen = [(x["source"], x["target"]) for x in result["links"] if x["suggested"]]
            self.assertCountEqual(chosen, [("a","c"), ("b","d"), ("c","e")])
            self.assertEqual(len(result["links"]), 8)
            model["threshold"] = 0.51
            self.assertFalse(any(x["suggested"] for x in rank_ids(sample)["links"]))
            model["pair"]["features"].reverse()
            with self.assertRaises(ValueError):
                rank_ids(sample)

    def test_invalid_structure_and_duplicate_ids(self):
        bad = [None, {}, report(None), dict(report(), frames={}),
               report(dict(frame=0, shot=0, people=None)), report(frame(-1)),
               report(frame(1), frame(1)), report(frame(2), frame(0)),
               report(frame(True)), report(frame(1, shot=-1)), report(frame(1, shot=False)),
               report(frame(1), frame(2, shot=2), frame(3)),
               report(frame(1, "")), report(frame(1, 1, "1")), report(frame(1, True)),
               report(frame(1, None)), report(frame(1, 2.5))]
        for item in bad:
            with self.subTest(item=item), self.assertRaises(ValueError):
                rank_ids(item)

    def test_invalid_numeric_fields(self):
        invalid = [True, None, "1", 10**1000, 1e308, float("inf"), float("-inf"), float("nan")]
        for key in ["width", "fps", "xy", "confidence"]:
            values = invalid + ([-1, 0, 1e-315] if key in ("width", "fps") else [])
            if key == "confidence":
                values += [-0.01, 1.01]
            if key == "xy":
                values = [[0, x] for x in invalid] + [[0], [1,2,3], None]
            for value in values:
                sample = report(frame(0, 1))
                obj = sample if key in sample else sample["frames"][0]["people"][0]
                obj[key] = value
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    rank_ids(sample)

    def test_sample_preserves_observations_and_bounds(self):
        data = json.loads((EXAMPLES / "tracks.json").read_text())
        original = deepcopy(data)
        result = rank_ids(data)
        self.assertEqual(original, data)
        for item in data["frames"]:
            item["people"].reverse()
        self.assertEqual(rank_ids(data), result)
        json.dumps(result, allow_nan=False)
        counts = Counter((f["shot"], p["id"]) for f in original["frames"] for p in f["people"])
        rows = result["tracks"]
        self.assertEqual((len(rows), len(counts), sum(counts.values())), (37, 37, 1339))
        self.assertEqual({(r["shot"], r["id"]): r["count"] for r in rows}, dict(counts))
        self.assertEqual([r["rank"] for r in rows], list(range(1, 38)))
        weights = [r["weight"] for r in rows]
        self.assertEqual(weights, sorted(weights, reverse=True))
        for row in rows:
            for key in ["weight","coverage","support","continuity","distinctness","mean_confidence"]:
                self.assertTrue(0 <= row[key] <= 1, (key, row))
        endpoints = {(r["shot"], r["id"]): r for r in rows}
        outgoing, incoming, pairs = set(), set(), set()
        self.assertTrue(result["links"])
        for edge in result["links"]:
            a = (edge["shot"], edge["source"])
            b = (edge["shot"], edge["target"])
            self.assertNotIn((a,b), pairs)
            pairs.add((a,b))
            self.assertTrue(0 <= edge["score"] <= 1)
            gap = endpoints[b]["first"] - endpoints[a]["last"] - 1
            self.assertEqual(edge["gap"], gap)
            self.assertGreaterEqual(gap, 0)
            if edge["suggested"]:
                self.assertGreaterEqual(edge["score"], result["threshold"])
                self.assertNotIn(a, outgoing)
                self.assertNotIn(b, incoming)
                outgoing.add(a)
                incoming.add(b)

    def test_saved_ranking_matches_model(self):
        saved = json.loads((EXAMPLES / "ranking.json").read_text())
        result = rank_ids(json.loads((EXAMPLES / "tracks.json").read_text()))
        self.assertEqual(result["model"], saved["model"])
        self.assertEqual(result["threshold"], saved["threshold"])
        for section in ("tracks", "links"):
            for actual, expected in zip(result[section], saved[section], strict=True):
                self.assertEqual(actual.keys(), expected.keys())
                for key, value in expected.items():
                    if type(value) is float:
                        self.assertAlmostEqual(actual[key], value, places=10)
                    else:
                        self.assertEqual(actual[key], value)

    def test_cli_writes_once(self):
        with TemporaryDirectory() as folder:
            output = Path(folder) / "ranking.json"
            source = EXAMPLES / "tracks.json"
            args = ["remontada", "rank", str(source), "--out", str(output)]
            with patch("sys.argv", args), redirect_stdout(StringIO()):
                main()
            self.assertEqual(json.loads(output.read_text()), rank_ids(json.loads(source.read_text())))
            output.write_bytes(b"keep me")
            with patch("sys.argv", args), redirect_stderr(StringIO()), self.assertRaises(SystemExit) as exc:
                main()
            self.assertEqual(exc.exception.code, 2)
            self.assertEqual(output.read_bytes(), b"keep me")


if __name__ == "__main__":
    unittest.main()
