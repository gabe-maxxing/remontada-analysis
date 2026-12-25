"""TrackPlus fixtures. Run as a module for deterministic synthetic counts."""
from collections import Counter
from copy import deepcopy
import json
from math import hypot, sin, sqrt
from random import Random
from unittest import TestCase

from remontada import hybrid_ids, verify_ids
from remontada.prepared import prepared_ids
from remontada.trackplus import calibrate, enhance


def box(x,y):
    return [x-4,y-4,x+4,y+4]


def track(x,name='a',kit=(1,0)):
    return dict(id=name,xy=[x,240],confidence=.9,embedding=kit)


def report(rows):
    return dict(width=960,height=540,fps=25,frames=[
        dict(frame=i,shot=1,people=[],ball_candidates=b) for i,b in enumerate(rows)])


def occlusion():
    data = report([[] for i in range(49)])
    for i,f in enumerate(data['frames']):
        x = 170+2*i
        if i<12:
            f['people'] = [track(x)]
        elif i>=37:
            f['people'] = [track(x,'b'),track(x,'c',(0,1))]
    return data


def stress():
    counts = Counter()
    for trial in range(64):
        rng = Random(500+trial)
        data = occlusion()
        locations = []
        for i,f in enumerate(data['frames']):
            cam = 30*sin(.13*i)
            f['camera'] = [cam,0]
            x,y = 100+13*i+cam,230+60*sin(.15*i)
            locations.append((x,y))
            clutter = f['ball_candidates']
            if rng.random()<.7:
                clutter.append(box(rng.uniform(30,930),rng.uniform(30,510)))
            if i not in (15,16,17) and rng.random()>.15:
                clutter.append(box(x+rng.uniform(-2,2),y+rng.uniform(-2,2)))
            rng.shuffle(clutter)
            if i>=37:
                # The actual returning track is always b. Never supply the label.
                if trial%4==1:
                    f['people'][0].pop('embedding')
                elif trial%4==2:
                    f['people'][1].update(embedding=(1,0))
                elif trial%4==3:
                    f['people'][1].update(embedding=(1,0))
                    f['people'][1]['xy'][0] += 20
            for p in f['people']:
                p['xy'][0]+=cam+rng.uniform(-1,1)
        result = enhance(data)
        for f,(x,y) in zip(result['frames'],locations):
            ball = f['ball']
            counts[ball['status']]+=1
            if ball['xy'] and hypot(ball['xy'][0]-x,ball['xy'][1]-y)<=8:
                counts['within_8px']+=1
        counts['eligible']+=1
        for edge in result['reid_proposals']:
            counts['right' if edge['target']=='b' else 'wrong']+=1
    return dict(counts)


class TrackPlusTests(TestCase):
    def test_inclusive_shirt_and_team_limits_with_and_without_a_rival(self):
        # Use the same stationary players on either side of the short-gap limit.
        # At the cosine cutoff b costs 1. A rival c costs 17/19.2 or 32/38.4,
        # too close for either player to win. Dropping b would release c.
        for gap,limit,offset in ((2,.985,17),(25,.99,32)):
            for cue,n in (('vote',8),('shirt',9 if gap==2 else 11)):
                for rival in (False,True):
                    for step in (-1e-6,0,1e-6):
                        data = report([[] for _ in range(2*n+gap-1)])
                        q = limit+step
                        kit = (q,sqrt(1-q*q)) if cue=='shirt' else (1,0)
                        vote = 2*(.025-step) if cue=='vote' else 0
                        for frame in data['frames'][:n]:
                            frame['people'] = [dict(track(100),confidence=.8,team='A',team_confidence=.5)]
                        for frame in data['frames'][-n:]:
                            frame['people'] = [dict(track(100,'b',kit),confidence=.8,team='B',team_confidence=vote)]
                            if rival:
                                frame['people'].append(dict(track(100+offset,'c'),confidence=.8))
                        if step<0:
                            expected = ['c'] if rival else []
                        else:
                            expected = [] if rival and cue=='shirt' else ['b']
                        with self.subTest(gap=gap,cue=cue,rival=rival,step=step):
                            if gap==25:
                                picks = [e['target'] for e in enhance(data)['reid_proposals']]
                            else:
                                result = hybrid_ids(data)
                                self.assertEqual(result,prepared_ids(data))
                                confirmed = [e['target'] for e in verify_ids(data)['links'] if e['verified']]
                                self.assertEqual(confirmed,expected)
                                picks = [e['target'] for e in result['links'] if e['selected']]
                            self.assertEqual(picks,expected)

    def test_long_gap_speed_and_displacement_limits(self):
        for origin in (100,350,1000,2000):
            for step in (-1e-6,0,1e-6):
                for mode in ('speed','displacement'):
                    data = report([[] for _ in range(48)])
                    data['width'] = 5000
                    # 16 px/frame is 0.08 widths/s. In the other case both
                    # tracks move at 56 px/frame, or 0.28 widths/s.
                    speed = 0 if mode=='speed' else 56+step
                    for i,frame in enumerate(data['frames'][:12]):
                        frame['people'] = [track(origin+i*speed)]
                    for i,frame in enumerate(data['frames'][36:]):
                        x = origin+((i+12.5)*(16+step) if mode=='speed' else (36+i)*speed)
                        frame['people'] = [track(x,'b')]
                    with self.subTest(origin=origin,step=step,mode=mode):
                        self.assertEqual(len(enhance(data)['reid_proposals']),int(step<=0))

    def test_long_gap_cutoffs_are_independent_of_image_position(self):
        # At one second, a residual of 40 px is admissible at width 1000.
        # A rival at 12 px from an exact match has a cost of 0.30.
        for origin in (20,30,100,800):
            # The rival at 40 px is inside the gate and blocks a 32 px match.
            for offset,rival,accept in ((32,40,False),(32,40.000001,True),
                                        (39,None,True),(40,None,True),(40.000001,None,False),
                                        (0,0,False),(0,11.999999,False),(0,12,True),(0,13,True)):
                data = report([[] for _ in range(48)])
                data['width'] = 1000
                for frame in data['frames'][:12]:
                    frame['people'] = [track(origin)]
                for frame in data['frames'][36:]:
                    frame['people'] = [track(origin+offset,'b')]
                    if rival is not None:
                        frame['people'].append(track(origin+rival,'c'))
                with self.subTest(origin=origin,offset=offset,rival=rival):
                    pairs = enhance(data)['reid_proposals']
                    self.assertEqual([e['target'] for e in pairs],['b'] if accept else [])

    def test_interpolate_in_stabilised_space_no_mutation(self):
        data = report([[box(100,50)],[],[box(130,50)],[],[],[],[],[box(130,50)]])
        for frame,x in zip(data['frames'],[0,25,10,10,10,10,10,10]):
            frame['camera'] = [x,0]
        frozen = deepcopy(data)
        out = enhance(data)
        self.assertEqual(data,frozen)
        self.assertEqual(out['frames'][0]['ball']['candidate'],0)
        middle = out['frames'][1]['ball']
        self.assertEqual(middle['xy'],[135,50])
        self.assertEqual(middle['status'],'interpolated')
        self.assertIsNone(middle['candidate'])
        self.assertGreater(middle['uncertainty_px'],10)
        self.assertTrue(all(f['ball']['status']=='missing' for f in out['frames'][3:]))
        self.assertEqual(enhance(out),out)
        json.dumps(out,allow_nan=False)

    def test_never_bridge_cuts_or_large_distances(self):
        data = report([[box(125,110)],[box(125,110)],[box(600,150)]])
        for f in data['frames'][1:]:
            f['shot'] = 2
        self.assertTrue(all(f['ball']['xy'] is None for f in enhance(data)['frames']))
        data = occlusion()
        for f in data['frames'][37:]:
            f['shot'] = 2
        self.assertEqual(enhance(data)['reid_proposals'],[])

    def test_padded_missing_kit_cannot_block_or_confirm_a_return(self):
        data = occlusion()
        for frame in data['frames'][37:]:
            frame['people'][1].pop('embedding')
        expected = enhance(data)['reid_proposals']
        self.assertEqual([e['target'] for e in expected],['b'])
        for frame in data['frames'][37:]:
            frame['people'][1]['embedding'] = (0.0,)*64
        self.assertEqual(enhance(data)['reid_proposals'],expected)
        for frame in data['frames'][37:]:
            frame['people'][0]['embedding'] = [0]*64
        self.assertEqual(enhance(data)['reid_proposals'],[])

    def test_long_appearance_motion_and_competition(self):
        data = occlusion()
        edge, = enhance(data)['reid_proposals']
        self.assertEqual((edge['source'],edge['target'],edge['shot']),('a','b',1))
        self.assertAlmostEqual(edge['gap_seconds'],1.04)
        self.assertAlmostEqual(edge['cosine'],1)
        for f in data['frames'][37:]:
            f['people'][1]['embedding'] = (1,0)
        self.assertEqual(enhance(data)['reid_proposals'],[])
        for f in data['frames'][37:]:
            f['people'][1]['xy'][0] += 390
        self.assertEqual(enhance(data)['reid_proposals'],[edge])
        for f in data['frames'][37:]:
            f['people'][0].pop('embedding')
        self.assertEqual(enhance(data)['reid_proposals'],[])

    def test_bounds(self):
        for delta in (-5,50):
            data = occlusion()
            for f in data['frames'][37:]:
                f['frame']+=delta
            data['frames'][12:37] = []
            self.assertEqual(enhance(data)['reid_proposals'],[])
        for invalid in ([[1,2]],[[1,2,0,3]],[[1,2,3,float('nan')]],[[1,2,3,4]]*65):
            with self.assertRaises(ValueError):
                enhance(report([invalid]))

    def test_calibration_and_held_out_error(self):
        a,b = [[0,0],[210,0],[210,136],[0,136]],[[0,0],[105,0],[105,68],[0,68]]
        self.assertIsNone(calibrate(a,b)['check_max_m'])
        checked = calibrate(a,b,check_pixels=[[105,68]],check_metres=[[52.5,34]])
        self.assertLess(checked['check_max_m'],1e-8)
        with self.assertRaises(ValueError):
            calibrate(a,b,check_pixels=[[105,68]],check_metres=[[57,34]])
        with self.assertRaises(ValueError):
            calibrate(a,b,check_pixels=a,check_metres=b)
        with self.assertRaises(ValueError):
            calibrate([[0,0],[1,1],[2,2],[3,3]],b)
        with self.assertRaises(ValueError):
            calibrate(a,[b[0],b[2],b[1],b[3]])

    def test_synthetic_guard(self):
        results = stress()
        self.assertEqual(results['eligible'],64)
        self.assertEqual(sum(results[k] for k in ('observed','missing','interpolated')),64*49)
        self.assertGreater(results['within_8px'],2600)
        self.assertGreaterEqual(results['right'],16)
        self.assertLessEqual(results.get('wrong',0),4)


if __name__=='__main__':
    print(stress())
