"""Small, deterministic football scenarios with explicit ground truth for the rule."""
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
from unittest import TestCase

from remontada import touch


def drill():
    frames = []
    for t in range(30):
        people = []
        for i in range(4):
            x,y = 200+160*i+t,320
            people.append(dict(id=f'1.{i+1}',xy=[x,y],box=[x-10,y-60,x+10,y],
                               metres=[20+15*i+.1*t,32],team='A' if i<2 else 'B',
                               team_confidence=.93,confidence=.97))
        phase = t%10
        x = people[t//10]['xy'][0]+8
        if phase>6:
            x += (phase-6)*40
        frames.append(dict(frame=t,shot=1,people=people,ball=dict(status='observed',xy=[x,317])))
    return dict(width=960,height=540,fps=25,illustrative=True,frames=frames)


class TouchTest(TestCase):
    def test_control(self):
        raw = drill()
        original = deepcopy(raw)
        output = touch.analyse(raw,'1.2')
        self.assertEqual(raw,original)
        self.assertTrue(output['illustrative'])
        self.assertEqual(output['frames'][12]['owner'],'1.2')
        self.assertEqual(len(output['focus']['intervals']),1)
        self.assertTrue(output['focus']['intervals'][0]['uncertain'])
        self.assertAlmostEqual(output['focus']['distance_m'],2.9)
        self.assertEqual(output['focus']['measured_steps'],29)

    def test_real_example(self):
        path = Path(__file__).resolve().parents[1]/'examples'/'tracks.json'
        raw = json.loads(path.read_text())
        output = touch.analyse(raw,'1.24')
        frames = output['frames']
        self.assertEqual(len(frames),75)
        self.assertEqual(sum(len(f['people']) for f in frames),1339)
        self.assertEqual(Counter(f['ball']['status'] for f in frames),
                         dict(missing=62,observed=11,interpolated=2))
        self.assertTrue(all(f['owner'] is None for f in frames))
        self.assertEqual(output['focus']['measured_steps'],7)
        self.assertAlmostEqual(output['focus']['distance_m'],8.68455,places=4)
        self.assertIsNone(frames[3]['people'][0]['team'])
        self.assertFalse(output['illustrative'])

    def test_evidence(self):
        raw = drill()
        frames = raw['frames']
        frames[1]['ball']['status'] = 'interpolated'
        frames[2]['ball']['airborne'] = True
        frames[3]['ball']['uncertainty_px'] = 13
        frames[4]['people'][1]['xy'] = [220,320]
        frames[5]['ball'] = dict(status='missing',xy=None)
        frames[12]['ball']['xy'][1] = 304
        output = touch.analyse(raw)
        self.assertIsNone(output['focus'])
        self.assertEqual([x['reason'] for x in output['frames'][:6]],
                         ['Brief proximity','Interpolated ball','Airborne','Uncertain position','Contested','No ball'])
        self.assertEqual(output['frames'][12]['reason'],'Airborne')
        self.assertEqual(output['frames'][10]['reason'],'Fast ball')
        self.assertTrue(all(f['owner'] is None for f in output['frames'][:6]))

    def test_gaps_and_metres(self):
        raw = drill()
        raw['frames'][2]['people'].pop(0)
        raw['frames'].pop(4)
        raw['frames'][5]['people'][0]['metres'] = None
        focus = touch.analyse(raw,'1.1')['focus']
        self.assertEqual([(s['start'],s['end']) for s in focus['segments']],[(0,1),(3,3),(5,29)])
        self.assertEqual(focus['measured_steps'],23)
        self.assertAlmostEqual(focus['distance_m'],2.3)
        for f in raw['frames']:
            for p in f['people']:
                p.pop('metres')
        self.assertIsNone(touch.analyse(raw,'1.1')['focus']['distance_m'])

    def test_cut(self):
        raw = drill()
        raw['frames'][0]['shot'] = 0
        self.assertIsNone(touch.analyse(raw)['frames'][0]['owner'])
        with self.assertRaisesRegex(ValueError,'ambiguous'):
            touch.analyse(raw,'1.1')
        with self.assertRaisesRegex(ValueError,'absent'):
            touch.analyse(raw,'9.9')

    def test_shirt_and_pixel_scale(self):
        raw = drill()
        for f in raw['frames']:
            p = f['people'][0]
            p.update(id=7,embedding=[1,0],metadata='private')
            if f['frame']<5:
                p['box'][1] = 300
        output = touch.analyse(raw,'7')
        self.assertIsNone(output['frames'][1]['owner'])
        self.assertEqual(output['frames'][5]['owner'],'7')
        p = output['frames'][1]['people'][0]
        self.assertEqual((p['team'],p['team_confidence']),('A',.93))
        self.assertNotIn('embedding',p)
        self.assertNotIn('metadata',p)
        json.dumps(output,allow_nan=False)

    def test_compensated_motion(self):
        raw = drill()
        for i,f in enumerate(raw['frames']):
            f['camera'] = [20*i,0]
            f['ball']['xy'][0] += 20*i
            for p in f['people']:
                p['xy'][0] += 20*i
                p.pop('box')
        self.assertEqual(touch.analyse(raw)['frames'][1]['owner'],'1.1')
        for f in raw['frames']:
            f.pop('camera')
        self.assertEqual(touch.analyse(raw)['frames'][1]['reason'],'Fast ball')

    def test_partial_camera_offsets_are_invalid_even_with_ball_positions(self):
        for missing in (0,2,29):
            for estimated in (False,True):
                data = drill()
                for i,f in enumerate(data['frames']):
                    f['camera'] = [20*i,0]
                    f['ball']['xy'][0] += 20*i
                    for p in f['people']:
                        p['xy'][0] += 20*i
                del data['frames'][missing]['camera']
                if estimated:
                    del data['frames'][5]['ball']
                original = deepcopy(data)
                with self.subTest(missing=missing,estimated=estimated):
                    with self.assertRaisesRegex(ValueError,'whole shot'):
                        touch.analyse(data)
                    self.assertEqual(data,original)

    def test_camera_offsets_can_stop_or_start_at_a_cut(self):
        data = drill()
        for i,f in enumerate(data['frames']):
            f['shot'] = i//10
        expected = touch.analyse(data)
        for f in data['frames'][10:20]:
            f['camera'] = [0,0]
        self.assertEqual(touch.analyse(data),expected)

    def test_invalid_coordinates(self):
        for invalid in [dict(team='C'),dict(box=[1,2,3,2]),dict(metres=[-1,4]),
                        dict(team_confidence=float('inf'))]:
            raw = drill()
            raw['frames'][0]['people'][0].update(invalid)
            with self.assertRaises(ValueError):
                touch.analyse(raw)
        for invalid in [dict(xy=None),dict(airborne=2),dict(status='other'),dict(xy=[0,float('nan')])]:
            raw = drill()
            raw['frames'][0]['ball'].update(invalid)
            with self.assertRaises(ValueError):
                touch.analyse(raw)
