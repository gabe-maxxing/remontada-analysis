"""Check training constraints and the published replay comparison offline."""
import json
from unittest import TestCase
from recall_fit import assigned, choose, DRAWS, WEIGHTS
from recall_eval import frozen, pool, read


class RecallStudyTests(TestCase):
    def test_tie_groups_and_strictest_cutoff(self):
        rows = [(.99,1,'a')]*98+[(.95,1,'a'),(.95,0,'a'),(.9,0,'a')]
        self.assertEqual(choose(rows,{'a':99})['threshold'],.95)
        # Accepting just the first row in this tie would leak the labels.
        tie = [(.85,1,'a')]+[(.85,0,'a')]*2
        self.assertEqual(choose(rows+tie,{'a':100})['threshold'],.95)

    def test_pooled_success_cannot_hide_a_weak_source(self):
        high = [(.99,1,'a')]*99
        low = [(.91,1,'b')]*9+[(.91,0,'b')]
        with self.assertRaises(ValueError):
            choose(high+low,{'a':99,'b':9})
        with self.assertRaises(ValueError):
            choose(high,{'a':99,'b':9})

    def test_assignments_use_disjoint_slots_per_replay(self):
        def sample(prefix,a,b,gap,hit):
            return prefix+'/video_c001',dict(shot=1,source=a,target=b,gap=gap),(),hit
        rows = [sample('train','x','y',1,0),sample('train','x','z',0,1),
                sample('train','z','y',2,1),sample('train','q','z',3,0),
                sample('train-r1','x','y',1,1)]
        self.assertEqual(list(assigned(rows,[.9,.9,.8,.7,.6])),
                         [(s,1,'video') for s in (.9,.8,.6)])

    def test_frozen_records(self):
        train,val,noise = (read('recall_'+key) for key in ('train','val','noise'))
        self.assertEqual(DRAWS,train['draws'])
        self.assertEqual(json.loads(WEIGHTS.read_text())['threshold'],train['threshold'])
        self.assertGreaterEqual(train['total']['precision'],.98)
        self.assertTrue(all(v['precision']>=.95 for v in train['by_source'].values()))
        for key,digest in frozen().items():
            self.assertEqual(digest,val[key])
            self.assertEqual(digest,noise[key])
        self.assertEqual(pool(val['clips'].values()),val['total'])
        self.assertEqual(pool(val['sources'].values()),val['total'])
        baseline = read('selection_val')['total']
        baseline.pop('coverage80')
        self.assertEqual(val['total']['previous'],baseline)
        self.assertEqual(val['total']['eligible'],740)
        self.assertEqual(val['total']['selected']['tp'],717)
        self.assertEqual(val['total']['selected']['fp'],14)
        self.assertEqual(noise['draws']['val'],val['total'])
        self.assertEqual(len(noise['draws']),7)
        for group in (val['sources'],noise['draws']):
            for r in group.values():
                self.assertGreaterEqual(r['selected']['precision'],.95)
                self.assertGreater(r['selected']['recall'],r['previous']['recall'])
                self.assertEqual(r['selected']['tp']-r['previous']['tp'],r['gained_tp']-r['lost_tp'])
                self.assertEqual(r['selected']['fp']-r['previous']['fp'],r['added_fp']-r['removed_fp'])

    def test_crossing_baseline_and_tradeoff(self):
        stress = read('recall_crossing')
        base = read('challenge')
        self.assertEqual(stress['model_sha256'],frozen()['model_sha256'])
        self.assertEqual(stress['corpus_sha256'],base['corpus_sha256'])
        methods = stress['total']['methods']
        for field in ('tp','fp','fn'):
            self.assertEqual(methods['full'][field],base['total']['methods']['full'][field])
        self.assertGreater(methods['recall']['recall'],methods['full']['recall'])
        self.assertLess(methods['recall']['precision'],methods['full']['precision'])
