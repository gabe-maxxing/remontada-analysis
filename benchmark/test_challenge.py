"""Contract checks for the synthetic challenge. No downloads or video required."""
from hashlib import sha256
import json
from pathlib import Path
import unittest

from challenge import (REGIMES, REPEATS, MODES, FRAMES, CORPUS_SHA256,
                       _encoded, _chosen, _expected, ablate, generate, score_clip, contrasts, pooled)


class CrossingTests(unittest.TestCase):
    def test_fixed_samples_separate_truth(self):
        for regime in REGIMES:
            report,truth = generate(regime,0)
            self.assertEqual(len(_expected(truth)),10)
            self.assertEqual(len(truth),22)
            self.assertEqual(len(report['frames']),FRAMES)
            for f in report['frames']:
                self.assertEqual(set(f),{'frame','shot','people','camera'})
                for person in f['people']:
                    self.assertLessEqual(set(person),{'id','xy','confidence','team','team_confidence',
                                                       'embedding','occlusion'})
                    self.assertIn(str(f['frame']),truth[person['id']])
                    if 'embedding' in person:
                        self.assertEqual(len(person['embedding']),64)
                        self.assertAlmostEqual(sum(x*x for x in person['embedding']),1,places=5)
        report,truth = generate('combined',0)
        digest = sha256(_encoded('combined',0,report,truth)).hexdigest()
        self.assertEqual(digest,'a0fe2b17cdff7b437693707602df5f47353d04edf09a11cae9c269fca8b7c1b3')

    def test_ablations_only_remove_named_cues(self):
        report,_ = generate('combined',1)
        for mode,removed in MODES.items():
            altered = ablate(report,mode)
            for f,a in zip(report['frames'],altered['frames'],strict=True):
                self.assertEqual(set(a),set(f)-set(removed))
                for p,q in zip(f['people'],a['people'],strict=True):
                    self.assertEqual(q,{k:v for k,v in p.items() if k not in removed})
        self.assertEqual(report,ablate(report,'full'))

    def test_unique_assignments(self):
        a = dict(source='1.1',target='1.2',selected=True,score=0.8)
        for b in (a,dict(a,target='1.3'),dict(a,source='1.3')):
            with self.assertRaises(ValueError):
                _chosen([a,b],'selected')

    def test_shipped_results(self):
        document = json.loads(Path(__file__).with_name('challenge.json').read_text())
        self.assertEqual(document['corpus_sha256'],CORPUS_SHA256)
        policy = (Path(__file__).resolve().parents[1]/'src/remontada/selection.json').read_bytes()
        self.assertEqual(document['selection_sha256'],sha256(policy).hexdigest())
        self.assertEqual(document['selection_threshold'],json.loads(policy)['threshold'])
        self.assertEqual(document['total']['clips'],len(REGIMES)*REPEATS)
        self.assertEqual(set(document['regimes']),set(REGIMES))
        for group in [document['total'],*document['regimes'].values()]:
            self.assertEqual(group['positives'],group['clips']*10)
            self.assertEqual(set(group['methods']),set(MODES)|{'suggested','review_cutoff','nearest','one_way'})
            self.assertEqual(group['methods']['full']['changed_links'],0)
            for name,row in group['methods'].items():
                self.assertEqual(row['tp']+row['fn'],group['positives'])
                self.assertEqual(row['tp']+row['fp'],row['count'])
                self.assertLessEqual(row['decoy_links'],row['fp'])
                self.assertEqual(group['methods']['suggested']['tp']+row['recovered_tp']-row['lost_tp'],row['tp'])
                self.assertEqual(row['f1'],2*row['tp']/(group['positives']+row['count']))
                if group is document['total']:
                    for field in ('tp','fp','fn','lost_tp','recovered_tp','decoy_links','changed_links'):
                        self.assertEqual(row[field],sum(r['methods'][name][field] for r in document['regimes'].values()))

    def test_paired_resampling(self):
        same = dict(tp=5,fp=2)
        row = dict(full=same,unchanged=same,abstain=dict(tp=0,fp=0))
        result = contrasts({'a':[row,row],'b':[row]},draws=100)
        self.assertEqual(result['full_minus_method_f1']['unchanged'],[0.0,0.0])
        self.assertEqual(result['full_minus_method_f1']['abstain'],[10/17]*2)

    def test_missing_links_are_false_negatives(self):
        report,truth = generate('long_gap',3)
        scores = pooled([score_clip(report,truth,1.0)])['methods']
        self.assertEqual(scores['review_cutoff']['fn'],10)
        self.assertEqual(scores['review_cutoff']['count'],0)
        self.assertEqual(scores['full']['tp']+scores['full']['fn'],10)
