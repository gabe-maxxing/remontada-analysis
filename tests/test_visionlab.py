"""Tests of simulation mechanics and packaging, without real player labels."""
from copy import deepcopy
import json
from math import hypot
from unittest import TestCase
from remontada.visionlab import analyse, demo_snapshot, vision_html, _reach


def data(document):
    raw = document.split('<script id="data" type="application/json">')[1].split('</script>')[0]
    return json.loads(raw)


class VisionLabTests(TestCase):
    def test_determinism_and_no_input_leakage(self):
        snapshot = demo_snapshot()
        saved = deepcopy(snapshot)
        result = analyse(snapshot)
        self.assertEqual(snapshot,saved)
        self.assertEqual(result,json.loads(json.dumps(result,allow_nan=False)))
        snapshot['opponents'].reverse()
        snapshot['teammates'].reverse()
        self.assertEqual(result,analyse(snapshot))
        snapshot['chosen'] = 'B'
        other = analyse(snapshot)
        self.assertEqual([a['score'] for a in result['alternatives']],
                         [a['score'] for a in other['alternatives']])
        self.assertNotEqual(analyse(snapshot,seed=11)['alternatives'][0]['completed'],
                            other['alternatives'][0]['completed'])

    def test_timing_and_defender_shift_change_the_favourite(self):
        snapshot = demo_snapshot()
        now = analyse(snapshot)
        self.assertEqual(now['best'],'C')
        self.assertEqual([a['completed'] for a in now['alternatives']],[1836,602,569])
        self.assertEqual(now['alternatives'][1]['interceptor'],'D1')
        self.assertLess(now['alternatives'][1]['reach_margin'],0)
        self.assertGreater(now['tradeoff']['score_gain'],0)
        self.assertLess(now['tradeoff']['threat_change'],0)
        later = analyse(snapshot,delay=.5)
        self.assertEqual(later['best'],'A')
        self.assertEqual(later['teammates'][0]['xy'],[86.5,34])
        self.assertEqual(later['tradeoff']['score_gain'],0)
        shifted = analyse(snapshot,defender_offsets={'D1':[0,2]})
        self.assertEqual(shifted['best'],'A')
        self.assertEqual(shifted['opponents'][0]['xy'],[75,38.4])

    def test_continuous_reach_matches_dense_scan(self):
        for along,across in [(-2.,1.),(3.,.1),(8.,2.),(9.,0.),(18.,2.)]:
            clearance,margin = _reach(along,across,12.,18.,5.5,.30)
            samples = [i*.001 for i in range(12001)]
            distances = [hypot(t-along,across) for t in samples]
            self.assertAlmostEqual(clearance,min(distances))
            exact = min(d-.7-5.5*max(0,t/18-.30) for d,t in zip(distances,samples))
            self.assertAlmostEqual(margin,exact,delta=.001)

    def test_no_opponents_and_immediate_interception(self):
        snapshot = dict(origin=[60,30],teammates=[dict(id='A',xy=[61,30])],opponents=[],chosen='A')
        clear = analyse(snapshot)['alternatives'][0]
        self.assertEqual(clear['probability'],1)
        self.assertIsNone(clear['reach_margin'])
        self.assertIsNone(clear['interceptor'])
        self.assertEqual(clear['interval'][1],1)
        snapshot['opponents'] = [dict(id='D',xy=[60,30])]
        blocked = analyse(snapshot)['alternatives'][0]
        self.assertEqual(blocked['probability'],0)
        self.assertEqual(blocked['interval'][0],0)
        self.assertEqual(blocked['score'],0)

    def test_inputs_and_boundaries(self):
        for kw in [dict(trials=0),dict(trials=True),dict(seed=-1),dict(delay=3),
                   dict(delay=float('nan')),dict(defender_offsets={'D1':[100,0]}),
                   dict(defender_offsets={'A':[0,1]})]:
            with self.assertRaises(ValueError):
                analyse(demo_snapshot(),**kw)
        for override in [dict(teammates=[]),dict(origin=[86,34]),dict(chosen='missing'),
                         dict(origin=[-1,2]),dict(origin=[1,True]),dict(origin=[1,float('inf')]),
                         dict(opponents=[dict(id='A',xy=[34,24])])]:
            with self.assertRaises(ValueError):
                analyse(dict(demo_snapshot(),**override))

    def test_html_scenarios_safe_ids_and_omissions(self):
        snapshot = demo_snapshot()
        key = '</script><img src=x onerror=alert(1)> & "'
        snapshot['chosen'] = snapshot['teammates'][0]['id'] = key
        html = vision_html(snapshot,trials=50,seed=9)
        self.assertNotIn('<img src=x',html)
        self.assertNotIn('.innerHTML',html)
        self.assertEqual(html.count('</script>'),2)
        cases = data(html)
        self.assertEqual(len(cases),5)
        self.assertEqual(cases[0]['result'],analyse(snapshot,trials=50,seed=9))
        self.assertEqual(cases[2]['result']['delay'],.5)
        self.assertEqual(cases[4]['result']['opponents'][0]['xy'],[75,38.4])
        snapshot['opponents'] = [dict(id='Edge',xy=[50,0])]
        cases = data(vision_html(snapshot))
        self.assertEqual(len(cases),4)
        self.assertNotIn('Edge up 2 m',[c['label'] for c in cases])
