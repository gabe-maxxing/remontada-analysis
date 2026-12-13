"""Contract checks for the fresh synthetic verifier benchmark."""
import json
from pathlib import Path
import unittest

from challenge import REGIMES, REPEATS, CORPUS_SHA256
from verification import (START, STOP, CORPUS, GENERATOR, METHODS, check_generator,
                          digest, intervals, passed, pooled)


class VerificationStudyTests(unittest.TestCase):
    def test_source_and_seed_separation(self):
        check_generator()
        self.assertNotEqual(CORPUS,CORPUS_SHA256)
        self.assertFalse(set(range(REPEATS)) & set(range(START,STOP)))
        self.assertEqual(len(REGIMES)*(STOP-START),240)

    def test_target_boundaries(self):
        self.assertTrue(passed(19,1,76))
        self.assertFalse(passed(19,1,77))
        self.assertFalse(passed(18,1,72))
        self.assertFalse(passed(0,0,1))
        self.assertFalse(passed(0,0,0))

    def test_paired_resampling_and_abstention(self):
        row = dict(one_way=(10,0,0),selected=(0,0,0),verified=(10,0,0))
        result = intervals({'a':[row],'b':[row,row]},draws=100)
        self.assertEqual(result['verified']['precision'],[1.0,1.0])
        self.assertEqual(result['verified_minus_method_f1']['one_way'],[0.0,0.0])
        self.assertEqual(result['verified_minus_method_f1']['selected'],[1.0,1.0])
        empty = pooled([row])['methods']['selected']
        self.assertFalse(empty['passes'])
        self.assertEqual(empty['fn'],10)

    def test_shipped_verification(self):
        here = Path(__file__).resolve().parent
        data = json.loads((here/'verification.json').read_text())
        self.assertEqual(data['corpus_sha256'],CORPUS)
        self.assertEqual(data['generator_sha256'],GENERATOR)
        for name,expected in data['library_sha256'].items():
            self.assertEqual(digest(here.parent/'src/remontada'/name),expected)
        self.assertEqual(data['targets'],dict(precision=0.95,recall=0.25))
        self.assertEqual(set(data['regimes']),set(REGIMES))
        self.assertEqual(data['total']['positives'],2400)
        for group in [data['total'],*data['regimes'].values()]:
            self.assertEqual(group['positives'],group['clips']*10)
            self.assertEqual(set(group['methods']),set(METHODS))
            for method,m in group['methods'].items():
                tp,fp,fn = m['tp'],m['fp'],m['fn']
                self.assertEqual(tp+fp,m['count'])
                self.assertEqual(tp+fn,group['positives'])
                self.assertEqual(m['passes'],passed(tp,fp,tp+fn))
                self.assertLessEqual(m['decoy_links'],min(fp,group['clips']))
                if group is data['total']:
                    for key in ('tp','fp','fn','decoy_links'):
                        self.assertEqual(m[key],sum(r['methods'][method][key] for r in data['regimes'].values()))
                else:
                    self.assertEqual(group['clips'],STOP-START)
