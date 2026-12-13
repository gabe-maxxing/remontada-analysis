"""Alignment safeguards and checks for the published TrackEval run."""
import hashlib
from importlib.util import find_spec
import json
from pathlib import Path
import unittest

from tracking import (TRACKERS, JOINS, compact_ids, detail, evaluate, join_ids, metrics, project)

HERE = Path(__file__).resolve().parent


class TrackingTests(unittest.TestCase):
    def test_compaction_and_aliases(self):
        frames = [[0,12],[],[18,12],[12],[21,12]]
        self.assertEqual(compact_ids(frames),(4,[[0,1],[],[2,1],[1],[3,1]]))
        self.assertEqual(join_ids(frames,[(18,21),(0,18)]),[[0,12],[],[0,12],[12],[0,12]])
        self.assertEqual(frames[2],[18,12])
        self.assertEqual(join_ids(frames,[]),frames)
        with self.assertRaises(ValueError):
            compact_ids([[0,0]])

    def test_invalid_aliases(self):
        for edges in [[(3,1)],[(1,3),(1,4)],[(1,4),(3,4)],[(1,99)],[(1,2)],[(1,1)]]:
            with self.assertRaises(ValueError):
                join_ids([[1,2],[3],[4]],edges)

    def test_selector_input_contains_foot_points_and_opaque_ids(self):
        def choose(report):
            self.assertEqual(report['frames'],[
                dict(frame=1,shot=1,people=[dict(id='1.8',xy=[100.,220.],confidence=.9)]),
                dict(frame=2,shot=1,people=[]),
                dict(frame=3,shot=1,people=[dict(id='1.77',xy=[102.,221.],confidence=.9)])])
            return [('1.8','1.77')]
        ids = [[8],[],[77]]
        boxes = [[[80,100,120,220]],[],[[82,101,122,221]]]
        joined, count, _ = project(ids,boxes,choose)
        self.assertEqual(joined,[['1.8'],[],['1.8']])
        self.assertEqual(count,1)
        self.assertEqual(ids,[[8],[],[77]])

    @unittest.skipUnless(find_spec('trackeval'), 'Install tracking-requirements.txt for reference metric fixtures')
    def test_trackeval_perfect_and_fragmented(self):
        import numpy as np
        gt = [np.array([[0,4,8,2,7]])]*2
        boxes = [np.array([[4.,8.,6.,15.]])]*2
        perfect = detail(evaluate(metrics(),gt,[[77],[77]],boxes),2,0)
        fragmented = detail(evaluate(metrics(),gt,[[77],[83]],boxes),2,0)
        self.assertEqual((perfect['idf1'],perfect['hota'],perfect['switches']),(1,1,0))
        self.assertEqual((fragmented['idf1'],fragmented['switches']),(.5,1))
        self.assertAlmostEqual(fragmented['hota'],.5**.5)
        with self.assertRaises(ValueError):
            evaluate(metrics(),gt,[[1],[]],boxes)

    def test_published_results(self):
        study = json.loads((HERE/'tracking.json').read_text())
        model = HERE.parent/'src/remontada/selection.json'
        self.assertEqual(study['selection_sha256'],hashlib.sha256(model.read_bytes()).hexdigest())
        self.assertEqual(study['manifest_sha256'],hashlib.sha256((HERE/'labels.sha256').read_bytes()).hexdigest())
        self.assertEqual(set(study['clips']),set(json.loads((HERE/'val.json').read_text())['clips']))
        self.assertEqual(set(study['total']),set(TRACKERS+JOINS))
        self.assertEqual(study['frames'],9058)
        self.assertEqual(study['ground_truth'],117115)
        for k,r in study['total'].items():
            for field in ('idtp','idfp','idfn','joined','switches'):
                self.assertEqual(r[field],sum(clip[k][field] for clip in study['clips'].values()))
            self.assertAlmostEqual(r['idf1'],2*r['idtp']/(2*r['idtp']+r['idfp']+r['idfn']))
            self.assertEqual(r['idtp']+r['idfn'],study['ground_truth'])
            self.assertLessEqual(r['idtp']+r['idfp'],study['inputs'])
            self.assertGreater(r['ms_per_frame'],0)
            if k in JOINS:
                self.assertEqual(r['idtp']+r['idfp'],98957)
        self.assertEqual(study['total']['suggested']['joined'],775)
        self.assertEqual(study['total']['audit']['joined'],399)
        selection = json.loads((HERE/'selection_val.json').read_text())
        self.assertEqual(study['total']['selected']['joined'],selection['total']['count'])
