"""A shot snapshot supplies conditional options, never a chosen pass."""
from copy import deepcopy
import json
from pathlib import Path
from unittest import TestCase, skipUnless

from remontada.shots import options
from remontada.visionlab import analyse


def person(key,x,y,side=True):
    return dict(player=dict(id=key),location=[x,y],teammate=side)


def event():
    return dict(index=2,player=dict(id=5503),location=[60,40],
                shot=dict(freeze_frame=[person(10,80,40),person(9,65,56),person(6,70,42,False)]))


class ShotTests(TestCase):
    def test_ground_pass_scores_independent_of_reference_and_input_order(self):
        shot = event()
        original = deepcopy(shot)
        report = options([shot],trials=50)
        self.assertEqual(shot,original)
        self.assertEqual(json.loads(json.dumps(report,allow_nan=False)),report)
        shot['shot']['freeze_frame'].reverse()
        self.assertEqual(options([shot],trials=50),report)
        scene = dict(origin=[52.5,34],teammates=[dict(id='10',xy=[70,34]),dict(id='9',xy=[56.875,47.6])],
                     opponents=[dict(id='6',xy=[61.25,35.7])],chosen='9')
        ref = analyse(scene,trials=50,seed=12)
        result, = report['shots']
        self.assertIsNone(result['chosen_pass'])
        self.assertEqual(result['observed_action'],'shot')
        self.assertNotIn('tradeoff',result)
        self.assertNotIn('origin',result)
        for actual,expected in zip(result['alternatives'],ref['alternatives'],strict=True):
            self.assertNotIn('chosen',actual)
            self.assertNotIn('xy',actual)
            self.assertEqual(actual['receiver_id'],int(expected['id']))
            self.assertEqual(actual['simulated_completions'],expected['completed'])
            self.assertAlmostEqual(actual['pass_score'],expected['score'])

    def test_missing_frames_and_no_options_are_distinct(self):
        shot = event()
        shot['shot']['freeze_frame'] = [person(5503,60,40),person(1,63,40,False)]
        no_frame = dict(shot,index=4,shot={})
        unrelated = dict(shot,index=6,player=dict(id=7))
        report = options([shot,no_frame,unrelated,dict(player=dict(id=5503))])
        self.assertEqual(report['targets'],0)
        first,second = report['shots']
        self.assertEqual(first['status'],'no_visible_receivers')
        self.assertEqual(first['observed_teammates'],0)
        self.assertEqual(first['observed_opponents'],1)
        self.assertEqual(second['status'],'missing_frame')
        self.assertIsNone(second['observed_teammates'])
        self.assertEqual(options([shot],player=4)['shots'],[])

    def test_invalid_frames_and_options(self):
        for config in [dict(seed=True),dict(player=-1),dict(trials=0),dict(trials=100001)]:
            with self.assertRaises(ValueError):
                options([event()],**config)
        for row in [person(10,70,34),person(3,120.1,10),person(3,70,42,1),person(3,60,40)]:
            fresh = event()
            fresh['shot']['freeze_frame'].append(row)
            with self.assertRaises(ValueError):
                options([fresh])
        with self.assertRaises(ValueError):
            options([event(),event()])

    @skipUnless(Path('data/events/18236.json').exists(),'Local Wembley data optional')
    def test_wembley_five_shots(self):
        report = options('data/events/18236.json')
        self.assertEqual((report['simulated_shots'],report['targets']),(5,14))
        expected = [(2170,1,5),(2510,4,9),(2604,3,9),(2887,3,7),(2980,3,7)]
        self.assertEqual([(r['event_index'],r['observed_teammates'],r['observed_opponents'])
                          for r in report['shots']],expected)
        for row in report['shots']:
            self.assertIsNone(row['chosen_pass'])
            self.assertEqual(len(row['alternatives']),row['observed_teammates'])
