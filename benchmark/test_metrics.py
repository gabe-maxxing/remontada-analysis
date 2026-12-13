"""Small labelled fixtures for the offline metrics. No download or detector required."""
import unittest
from metrics import measure, positives, summarize


def tracks(truth, weights):
    return [dict(id=k, first=min(map(int,g)), last=max(map(int,g)),
                 count=len(g), weight=weights[k]) for k,g in truth.items()]


def edge(a, b, suggested=False):
    return dict(source=a, target=b, nearest=True, one_way=False, suggested=suggested)


class MetricsTests(unittest.TestCase):
    def setUp(self):
        # A ends on person 0 even though its dominant label is 1. D appears
        # before B, but is a different person. B and C have equal weights.
        self.truth = {"A": {str(i): int(i <= 8) for i in range(1,13)},
                      "C": {"17": 0}, "B": {"15": 0, "16": 0}, "D": {"13": 1}}
        self.tracks = tracks(self.truth, {"A":0.1, "B":0.9, "C":0.9, "D":0.3})
        self.links = [edge("A","B",True), edge("A","B",True), edge("B","C"),
                      edge("A","C"), edge("A","C"), edge("A","D"), edge("C","B")]

    def test_immediate_endpoint_handover(self):
        correct = positives(self.tracks, self.links, self.truth)
        self.assertEqual(correct, {("A","B"), ("B","C")})
        # The intervening B blocks A -> C even when B is not a candidate.
        self.assertEqual(positives(self.tracks, [edge("A","C")], self.truth), set())

    def test_duplicate_edges_count_once(self):
        links = measure(self.tracks, self.links, self.truth)["links"]
        self.assertEqual((links["candidates"],links["positives"]), (5,2))
        self.assertEqual(links["nearest"]["fp"], 3)
        self.assertEqual(links["suggested"]["tp"], 1)
        self.assertEqual(links["suggested"]["fn"], 1)
        self.assertEqual(links["one_way"]["fn"], 2)

    def test_budgets_and_fractional_risk(self):
        result = measure(self.tracks, self.links, self.truth)
        old, new = (result["id_budget"][k] for k in ("length","weight"))
        self.assertEqual((old["ids"],old["obs"],old["minority"]), (1,12,4))
        self.assertEqual((new["ids"],new["obs"],new["minority"]), (1,2,0))
        left, right = (result["coverage80"][k] for k in ("length","weight"))
        self.assertEqual((left["obs"],right["obs"]), (12.8,12.8))
        self.assertEqual(left["minority"], 4)
        # Take all four observations from B, C and D, then 8.8 of A's 12.
        self.assertAlmostEqual(right["minority"], 8.8 * (4/12))

    def test_pool_counts_before_rates(self):
        other = {"E": {str(i):9 for i in range(1,21)},
                 "F": {str(i):9 for i in range(21,31)}, "G":{"31":9}}
        second = tracks(other, {"E":0.9, "F":0.3, "G":0.2})
        links = [edge("E","F",True), edge("F","G",True), edge("E","G",True)]
        result = summarize([measure(self.tracks, self.links, self.truth),
                            measure(second, links, other)])
        self.assertEqual((result["clips"],result["obs"],result["ids"]), (2,47,7))
        old = result["id_budget"]["length"]
        self.assertEqual(old["ids"], 2)  # Exactly ten observations do not qualify.
        self.assertAlmostEqual(old["minority_rate"], 4/32)
        self.assertAlmostEqual(old["retention"], 32/47)
        self.assertAlmostEqual(result["coverage80"]["length"]["minority_rate"], 4/37.6)
        chosen = result["links"]["suggested"]
        self.assertEqual((chosen["tp"],chosen["fp"],chosen["fn"]), (3,1,1))
        self.assertEqual(chosen["precision"], 3/4)
        self.assertEqual(result["links"]["nearest"]["f1"], 2/3)

    def test_empty_and_zero_denominators(self):
        for result in [summarize([]), measure([],[],{}), measure(
                tracks({"X":{"1":0}}, {"X":1}), [], {"X":{"1":0}})]:
            self.assertEqual(result["id_budget"]["length"]["retention"], 0)
            self.assertEqual(result["coverage80"]["weight"]["minority_rate"], 0)
            for name in ("precision","recall","f1"):
                self.assertEqual(result["links"]["suggested"][name], 0)
