import json
from pathlib import Path
from unittest import TestCase
from selection_study import choose,pool,TRAIN,VALID


class GateTests(TestCase):
    def test_margin_and_ties(self):
        good = [(.99,True)]*98+[(.99,False)]*2
        lower = [(.95,True)]*94+[(.95,False)]*6
        self.assertEqual(choose(good+lower,300)[:2],(.99,3))
        self.assertEqual(choose(good+lower,600)[:2],(.95,1))
        with self.assertRaises(ValueError):
            choose(good+lower,800)
        with self.assertRaises(ValueError):
            choose([(.9,True)]*94+[(.9,False)]*6,100)

    def test_published_counts_and_repeated_draws(self):
        frozen,valid = (json.loads(path.read_text()) for path in (TRAIN,VALID))
        self.assertEqual(valid['threshold'],frozen['threshold'])
        self.assertFalse(set(frozen['sources']) & set(valid['sources']))
        self.assertEqual(pool(valid['clips'].values()),valid['total'])
        rows = json.loads(Path(__file__).with_name('robustness.json').read_text())['draws']
        self.assertEqual(rows['val'],valid['total'])
        self.assertEqual(len(rows),5)
        for row in rows.values():
            self.assertGreaterEqual(row['precision'],.95)
            self.assertGreaterEqual(row['recall'],.25)
