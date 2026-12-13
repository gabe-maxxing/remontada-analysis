"""Check the validation contract with small handovers, without fitting any policy."""
from collections import Counter
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch
from recall_eval import paired, pool, compare, check, frozen, LIB
from hashlib import sha256


def fixture():
    # The reference wrongly links a to d. This occupies both a's outbound
    # slot and d's inbound slot, blocking two distinct true handovers.
    labels = {'a':{'0':1},'b':{'2':1},'c':{'0':2,'1':2},'d':{'3':2,'4':2},
              'e':{'1':3},'f':{'4':3}}
    tracks = [dict(id=k,count=len(v),first=min(map(int,v)),last=max(map(int,v))) for k,v in labels.items()]
    links = [dict(shot=1,source=a,target=b,gap=gap,selected=old,selection_score=score,suggested=True)
             for a,b,gap,old,score in [('a','b',1,False,.55),('c','d',1,False,.65),
                                       ('a','d',2,True,.9),('e','f',2,False,.72)]]
    baseline = dict(tracks=tracks,links=links,selection_threshold=.8)
    result = dict(selection_threshold=.5,links=[dict(e,previous_selected=e['selected'],previous_score=e['selection_score'],
                              selected=e['source']!='a' or e['target']=='b') for e in links])
    return baseline,result,labels


class RecallEvaluationTests(TestCase):
    def test_blockers_singletons_and_counts(self):
        row,misses,remaining = compare(*fixture())
        self.assertFalse(remaining)
        self.assertEqual(row['eligible'],3)
        self.assertEqual(row['previous']['fp'],1)
        self.assertEqual(row['selected']['recall'],1)
        self.assertEqual(row['gained_tp'],3)
        self.assertEqual(row['removed_fp'],1)
        self.assertEqual(row['singleton']['eligible'],2)
        self.assertEqual(row['other']['eligible'],1)
        self.assertEqual(misses,Counter(source=1,target=1,free=1,below_cutoff=3,gap_1=2,gap_2=1,
                                       free_without_higher_rival=1,in_original_suggestions=3))
        self.assertEqual(pool([row['singleton'],row['other']]),{k:v for k,v in row.items()
                                                               if k not in ('singleton','other')})

    def test_denominator_and_assignment_controls(self):
        baseline,result,truth = fixture()
        for change in (dict(previous_score=.1),dict(previous_selected=True),dict(target='d')):
            altered = deepcopy(result)
            altered['links'][0].update(change)
            with self.assertRaises(ValueError):
                compare(baseline,altered,truth)
        result['links'][2]['selected'] = True
        with self.assertRaises(ValueError):
            compare(baseline,result,truth)
        result['links'].pop()
        with self.assertRaises(ValueError):
            compare(baseline,result,truth)

    def test_paired_changes_pool_counts_before_rates(self):
        a = paired({1,2,3},{1,2,5},{2,3,6})
        self.assertEqual([a[k] for k in ('gained_tp','lost_tp','added_fp','removed_fp')],[1,1,1,1])
        b = paired({1},set(),{1})
        r = pool([a,b])
        self.assertEqual(r['selected']['precision'],.75)
        self.assertEqual(r['selected']['recall'],.75)
        self.assertEqual(r['previous']['recall'],.5)
        self.assertEqual(r['gained_tp'],2)
        with self.assertRaises(ValueError):
            check(r,a['previous'])

    def test_policy_digest_and_source_overlap(self):
        digest = sha256(b'model').hexdigest()
        train = dict(model_sha256=digest,sources=['train'])
        with patch.object(type(LIB),'read_bytes',return_value=b'model'),patch('recall_eval.read',return_value=train):
            with patch('recall_eval._labels',side_effect=lambda split:[(split+'_c01',None,None)]):
                self.assertEqual(frozen()['model_sha256'],digest)
                train['model_sha256'] = 'mismatch'
                with self.assertRaises(ValueError):
                    frozen()
            train['model_sha256'] = digest
            with patch('recall_eval._labels',return_value=[('train_c01',None,None)]):
                with self.assertRaises(ValueError):
                    frozen()
