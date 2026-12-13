"""Use synthetic decisions on the public trajectories to test local adaptation."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

from remontada.feedback import fit_feedback, review_queue
from remontada.review import _prepare, SCHEMA
from remontada.selection import select_ids


class FeedbackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).resolve().parents[1]/'examples/tracks.json'
        cls.report = json.loads(path.read_text(encoding='utf-8'))
        data = _prepare(cls.report)
        cls.links = [e for e in data['links'] if e['suggested']]
        cls.doc = dict(schema=SCHEMA,model=data['model'],reportId=data['reportId'],decisions=[])

    def labels(self,indices):
        rows = []
        for i,label in indices:
            e = self.links[i]
            rows.append(dict(shot=e['shot'],source=e['source'],target=e['target'],decision=label))
        return dict(self.doc,decisions=rows)

    def test_baseline_and_uncertainty_order(self):
        before = select_ids(self.report)
        scores = {(e['shot'],e['source'],e['target']):e['selection_score']
                  for e in before['links'] if e['suggested']}
        queue = review_queue(self.report)
        self.assertEqual(len(queue),len(scores))
        self.assertEqual(queue,sorted(queue,key=lambda r:-r['priority']))
        for row in queue:
            p = scores.pop((row['shot'],row['source'],row['target']))
            self.assertEqual(row['estimated_score'],p)
            self.assertAlmostEqual(row['priority'],2*min(p,1-p))
        self.assertFalse(scores)
        weakest = review_queue(self.report,order='lowest')
        self.assertEqual(weakest,sorted(weakest,key=lambda r:r['estimated_score']))
        for row in weakest:
            self.assertAlmostEqual(row['priority'],1-row['estimated_score'])
        with self.assertRaises(ValueError):
            review_queue(self.report,order='typo')
        doc = self.labels([(i,'unsure') for i in range(len(self.links))])
        self.assertEqual(review_queue(self.report,decisions=doc),[])

    def test_learning_round_trip_and_review_filter(self):
        original = deepcopy(self.report)
        before = select_ids(self.report)
        doc = self.labels([(0,'different'),(1,'different'),(-1,'same'),(2,'unsure')])
        adapter = fit_feedback([(self.report,doc)])
        self.assertEqual(adapter['counts'],dict(same=1,different=2,unsure=1))
        saved = json.dumps(adapter,allow_nan=False)
        self.assertNotIn(self.doc['reportId'],saved)
        self.assertNotIn('"decisions"',saved)
        baseline = review_queue(self.report,decisions=doc)
        new = review_queue(self.report,json.loads(saved))
        self.assertEqual(len(new),len(self.links)-4)
        scores = {(r['source'],r['target']):r['estimated_score'] for r in baseline}
        diffs = [abs(scores[r['source'],r['target']]-r['estimated_score']) for r in new]
        self.assertGreater(max(diffs),1e-6)
        self.assertEqual(new,sorted(new,key=lambda r:-r['priority']))
        extra = self.labels([(3,'unsure')])
        self.assertEqual(len(review_queue(self.report,adapter,extra)),len(new)-1)
        self.assertEqual(self.report,original)
        self.assertEqual(select_ids(self.report),before)
        other = dict(self.report,height=self.report['height']+1)
        self.assertEqual(len(review_queue(other,adapter)),len(self.links))

    def test_fitting_multiple_snapshots(self):
        a = self.labels([(0,'different'),(2,'unsure')])
        b = self.labels([(1,'same')])
        samples = [(self.report,d) for d in (a,b,a)]
        fit = fit_feedback(samples)
        self.assertEqual(fit['counts'],dict(same=1,different=1,unsure=1))
        reverse = self.labels([(1,'same'),(0,'different')])
        single = fit_feedback((self.report,reverse))
        self.assertEqual(fit['coef'],single['coef'])
        with self.assertRaises(ValueError):
            fit_feedback(samples+[(self.report,self.labels([(0,'same')]))])

    def test_reject_bad_inputs(self):
        a = self.labels([(0,'same'),(1,'unsure')])
        b = self.labels([(0,'different'),(1,'same')])
        foreign = dict(a,reportId='foreign')
        for samples in [[],[(self.report,a)],[(self.report,foreign)]]:
            with self.assertRaises(ValueError):
                fit_feedback(samples)
        with self.assertRaises(ValueError):
            review_queue(self.report,decisions=foreign)
        fit = fit_feedback([(self.report,b)])
        for adapter in [{},dict(fit,schema='future'),dict(fit,selection_model='foreign'),
                        dict(fit,coef=[float('nan')]*len(fit['coef'])),dict(fit,coef=[]),
                        dict(fit,reviewed=[{}]),dict(fit,counts={'same':False})]:
            with self.assertRaises(ValueError):
                review_queue(self.report,adapter)
