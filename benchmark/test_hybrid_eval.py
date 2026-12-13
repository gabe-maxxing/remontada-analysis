"""Exercise the actual hybrid selector on crossings without downloading data."""
from unittest import TestCase
from challenge import generate, REGIMES, REPEATS, pooled
from hybrid_eval import trial, START, FRESH
from recall_eval import frozen, read


class HybridBenchTests(TestCase):
    def test_crossing_smoke_with_and_without_shirt_samples(self):
        full,partial = [],[]
        for regime in REGIMES:
            report,truth = generate(regime,START)
            a,b,n,total = trial((regime,START,report,truth))
            self.assertTrue(0<n<total)
            full.append(a)
            partial.append(b)
        for group in (full,partial):
            methods = pooled(group)['methods']
            self.assertGreater(methods['hybrid']['tp'],methods['recall']['tp'])
            self.assertLess(methods['hybrid']['fp'],methods['recall']['fp'])
        self.assertGreater(pooled(partial)['methods']['hybrid']['tp'],
                           pooled(partial)['methods']['verified']['tp'])

    def test_frozen_corpora_and_counts(self):
        data = read('hybrid_eval')
        for k,v in frozen().items():
            self.assertEqual(data[k],v)
        original = read('recall_crossing')
        self.assertEqual(data['original']['corpus_sha256'],original['corpus_sha256'])
        for k,v in data['original']['methods']['recall'].items():
            self.assertEqual(v,original['total']['methods']['recall'][k])
        fresh = data['fresh_full']
        self.assertEqual(fresh['corpus_sha256'],FRESH)
        self.assertGreater(fresh['first_index'],read('verification')['last_index'])
        self.assertEqual(fresh['last_index'],START+REPEATS-1)
        partial = data['fresh_partial']
        self.assertEqual((partial['masked_tracks'],partial['tracks']),(1326,2640))
        self.assertEqual(fresh['methods']['recall'],partial['methods']['recall'])
        for group in (data['original'],fresh,partial):
            self.assertEqual((group['clips'],group['positives']),(120,1200))
            for row in group['methods'].values():
                self.assertEqual(row['tp']+row['fn'],group['positives'])
                self.assertEqual(row['tp']+row['fp'],row['count'])
                self.assertEqual(row['precision'],row['tp']/row['count'])
                self.assertEqual(row['recall'],row['tp']/group['positives'])
            self.assertGreater(group['methods']['hybrid']['f1'],group['methods']['recall']['f1'])

    def test_sportsmot_motion_only_counts(self):
        replay = read('hybrid_eval')['sportsmot']
        self.assertEqual((replay['clips'],replay['positives'],replay['changed_links']),(15,740,0))
        for mode in ('hybrid','recall'):
            self.assertEqual(replay['methods'][mode],read('recall_val')['total']['selected'])
