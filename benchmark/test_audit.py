"""Check the cutoff policy and shipped totals without downloading any labels."""
import hashlib
import json
from pathlib import Path
import unittest
from audit import choose_threshold, measure


class AuditTests(unittest.TestCase):
    def test_max_count_after_temporary_precision_dip(self):
        # A miss at the top recovers to exactly 95%. Stopping early would miss it.
        rows = [(0.8,True)] * 19 + [(1.0, False), (0.7, False)]
        self.assertEqual(choose_threshold(rows), 0.8)
        self.assertEqual(choose_threshold(reversed(rows)), 0.8)

    def test_ties_are_indivisible(self):
        rows = [(0.9,True)] * 18 + [(0.8,True), (0.8,False), (0.8,False)]
        self.assertEqual(choose_threshold(rows),0.9)
        self.assertEqual(choose_threshold(reversed(rows)),0.9)
        for group in ([], [(1,False)], [(0.9,True),(0.9,False)]):
            with self.assertRaises(ValueError):
                choose_threshold(group)

    def test_pool_and_keep_equality(self):
        clips = [(2,[(0.8,True), (0.9,False)]), (3,[(0.4,False),(0.8,True),(0.7,True)])]
        result = measure(clips,0.8)
        self.assertEqual(result['retained']['count'],3)
        self.assertEqual(result['retained']['precision'],2/3)
        self.assertEqual(result['retained']['recall'],2/5)
        self.assertEqual(result['retained']['f1'],4/8)
        self.assertEqual(result['original']['fn'],2)
        self.assertEqual(result['flagged'],dict(count=2,tp=1,fp=1,share_of_original_fp=0.5))

    def test_no_predictions_or_no_errors(self):
        for clips in [[(0,[])],[(1,[(0.7,True)])]]:
            result = measure(clips,0.8)
            self.assertEqual(result['retained']['count'],0)
            for k in ('precision','recall','f1'):
                self.assertEqual(result['retained'][k],0.0)
            self.assertEqual(result['flagged']['share_of_original_fp'],0.0)

    def test_frozen_model_and_count_conservation(self):
        here = Path(__file__).resolve().parent
        audit = json.loads((here/'audit.json').read_text())
        model = (here.parent/'src/remontada/weights.json').read_bytes()
        self.assertEqual(audit['model_sha256'],hashlib.sha256(model).hexdigest())
        self.assertGreaterEqual(audit['train']['total']['retained']['precision'],0.95)
        for split in ('train','val'):
            if split not in audit:
                continue  # fit can run before validation
            reference = json.loads((here/(split+'.json')).read_text())['total']['links']
            total = audit[split]['total']
            self.assertEqual(total['positives'],reference['positives'])
            for field in ('tp','fp','fn','precision','recall','f1'):
                self.assertEqual(total['original'][field],reference['suggested'][field])
            for field in ('count','tp','fp'):
                self.assertEqual(total['retained'][field]+total['flagged'][field],total['original'][field])
                for bucket in ('original','retained','flagged'):
                    subtotal = sum(row[bucket][field] for row in audit[split]['sources'].values())
                    self.assertEqual(total[bucket][field],subtotal)
