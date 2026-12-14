"""Local kit calibration using generated RGB patches and the real trace histogram."""
from copy import deepcopy
import json
from unittest import TestCase

import numpy as np

from remontada.shirtref import calibrate_teams
from remontada.vision import kit_embedding

RED,BLUE,OTHER = (200,45,65),(35,80,195),(225,215,35)
SEEDS = {'1':{'A':['1.1'],'B':['1.2']}}


def shirt(colour,gain=1.):
    bgr = np.clip(np.asarray(colour[::-1])*gain,0,255).astype(np.uint8)
    return kit_embedding(np.broadcast_to(bgr,(40,20,3)),[0,0,20,40])


def game():
    frames = []
    for t in range(12):
        people = []
        gain = (.70,.75,.80,.85,.90,1.)[t%6]
        for j,colour in enumerate([RED,BLUE,RED,BLUE,OTHER],1):
            descriptor = shirt(colour,gain if j in (3,4) else 1.)
            people.append(dict(id=f'1.{j}',xy=[j*30,40],occlusion=0.,team=None,
                               team_confidence=0.,confidence=.8,embedding=descriptor))
        frames.append(dict(frame=t,shot=1,people=people))
    return dict(width=960,height=540,fps=25,frames=frames)


class ShirtReferenceTest(TestCase):
    def test_exposure_and_unknown(self):
        raw = game()
        original = deepcopy(raw)
        out = calibrate_teams(raw,SEEDS)
        self.assertEqual(raw,original)
        for f in out['frames']:
            self.assertEqual([p['team'] for p in f['people']],['A','B','A','B',None])
            self.assertEqual(f['people'][4]['team_confidence'],0)
        self.assertLess(out['frames'][0]['people'][2]['team_confidence'],
                        out['frames'][5]['people'][2]['team_confidence'])
        json.dumps(out,allow_nan=False)

    def test_seed_labels_and_cuts(self):
        raw = game()
        second = deepcopy(raw['frames'])
        for f in second:
            f.update(shot=2,frame=f['frame']+12)
            f['people'][0].update(team='A',team_confidence=.7)
        raw['frames'].extend(second)
        seeds = {'1':{'B':['1.1','1.3'],'A':['1.2','1.4']}}
        out = calibrate_teams(raw,seeds)
        self.assertEqual(out['frames'][0]['people'][2]['team'],'B')
        self.assertEqual(out['frames'][12:],second)
        self.assertIsNot(out['frames'][12],second[0])

    def test_confidence_and_missing_observations(self):
        raw = game()
        people = [f['people'][2] for f in raw['frames']]
        people[0].update(team='A',team_confidence=.29)
        people[3].update(occlusion=.45,team='A',team_confidence=.99)
        people[5].pop('embedding')
        people[8].update(confidence=.05)
        people[10].update(team='A',team_confidence=0.)
        out = calibrate_teams(raw,SEEDS)
        self.assertEqual(out['frames'][0]['people'][2]['team_confidence'],.29)
        for i in [3,5,8,10]:
            self.assertIsNone(out['frames'][i]['people'][2]['team'])

    def test_swap_and_short_track(self):
        raw = game()
        for i,f in enumerate(raw['frames']):
            if i>=9:
                f['people'][2]['embedding'] = shirt(BLUE)
            if i>1:
                f['people'][3].pop('embedding')
        output = calibrate_teams(raw,SEEDS)
        for f in output['frames']:
            self.assertTrue(all(p['team'] is None for p in f['people'][2:]))
        with self.assertRaises(ValueError):
            calibrate_teams(raw,{'1':{'A':['1.3'],'B':['1.2']}})

    def test_isolated_observations_and_extreme_shade(self):
        raw = game()
        for i,f in enumerate(raw['frames']):
            if i%2:
                f['people'][2].pop('embedding')
            f['people'][3]['embedding'] = shirt(BLUE,.33)
        output = calibrate_teams(raw,SEEDS)
        self.assertTrue(all(p['team'] is None for f in output['frames'] for p in f['people'][2:]))

    def test_invalid_or_indistinguishable_references(self):
        raw = game()
        for seeds in [{},{'2':SEEDS['1']},{'1':{'A':[],'B':['1.2']}},
                      {'1':{'A':['1.9'],'B':['1.2']}},{'1':{'A':['1.1'],'B':['1.1']}},
                      {'1':{'A':['1.1'],'B':['1.3']}},{'1':{'A':['1.1','1.2'],'B':['1.4']}}]:
            with self.assertRaises(ValueError):
                calibrate_teams(raw,seeds)
        for f in raw['frames']:
            f['people'][0].pop('embedding')
        with self.assertRaisesRegex(ValueError,'--enrich'):
            calibrate_teams(raw,SEEDS)

    def test_malformed_descriptors(self):
        for v in [[0]*64,[1,0],[float('nan')]*64,[-1]+[0]*63]:
            raw = game()
            raw['frames'][0]['people'][0]['embedding'] = v
            with self.assertRaises(ValueError):
                calibrate_teams(raw,SEEDS)
