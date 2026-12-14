"""Local synthetic clips and report validation for click-guided ball tracing."""
from copy import deepcopy
from importlib.util import find_spec
import json
from math import dist
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase,skipUnless

import numpy as np

from remontada.seedball import trace_ball
from remontada.touch import analyse


def _report(n):
    return dict(width=160,height=96,fps=25,frames=[
        dict(frame=i,shot=1,people=[],ball_candidates=[]) for i in range(n)])


class ValidationTests(TestCase):
    def test_bad_seeds_and_timing_rejected_before_decoding(self):
        for seeds in (None,{},[],{'-1':[10,10]},{0:[10,10]},{'00':[10,10]},{'1':[10,10]},
                      {'0':[True,11]},{'0':[9,float('nan')]},{'0':[160,0]},{'0':[0,-1]},{'0':[5]}):
            with self.subTest(seeds=seeds),self.assertRaisesRegex(ValueError,'ball centre'):
                trace_ball('absent.mp4',_report(1),seeds)
        report = _report(2)
        report['frames'][1]['frame'] = 2
        with self.assertRaisesRegex(ValueError,'consecutive'):
            trace_ball('absent.mp4',report,{'0':[1,1]})


@skipUnless(find_spec('cv2'),'Ball tracing needs OpenCV')
class SeedTests(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.clip = Path(folder.name)/'synthetic.avi'

    def write(self,points):
        import cv2
        writer = cv2.VideoWriter(str(self.clip),cv2.VideoWriter_fourcc(*'MJPG'),25,(320,192))
        self.assertTrue(writer.isOpened())
        try:
            for xs in points:
                image = np.full((192,320,3),(50,110,40),np.uint8)
                for x in xs:
                    cv2.circle(image,(x*2,96),5,(242,242,242),-1)
                writer.write(image)
        finally:
            writer.release()

    def test_scaled_bidirectional_trace_with_cut(self):
        self.write([[24+3*i] for i in range(10)])
        report = _report(10)
        report['frames'][-1]['shot'] = 2
        report['frames'][2]['ball'] = dict(status='missing',xy=None,airborne=True)
        before = deepcopy(report)
        seeds = {'4':[36,48]}
        enriched = trace_ball(self.clip,report,seeds)
        self.assertEqual(before,report)
        json.dumps(enriched,allow_nan=False)
        balls = [f['ball'] for f in enriched['frames']]
        self.assertEqual(balls[4]['source'],'manual')
        self.assertEqual(balls[4]['xy'],seeds['4'])
        self.assertIsNot(balls[4]['xy'],seeds['4'])
        for i,ball in enumerate(balls[:-1]):
            self.assertLess(dist(ball['xy'],[24+i*3,48]),1.)
            self.assertEqual(ball['seed'],4)
            self.assertEqual(ball['source'],'manual' if i==4 else 'optical')
        self.assertEqual(balls[-1]['status'],'missing')
        self.assertIsNone(balls[-1]['xy'])
        self.assertEqual(analyse(enriched)['frames'][2]['reason'],'Airborne')

    def test_weak_or_ambiguous_evidence_stops_propagation(self):
        for occlusion in ([],[42,54]):
            self.write([[48],occlusion,[48],[49]])
            result = trace_ball(self.clip,_report(4),{'0':[48,48]})
            self.assertEqual([f['ball']['status'] for f in result['frames']],
                            ['observed','missing','missing','missing'])
        self.write([[],[]])
        result = trace_ball(self.clip,_report(2),{'0':[80,48]})
        self.assertEqual(result['frames'][1]['ball']['status'],'missing')

    def test_disagreement_between_seeds_abstains(self):
        self.write([[24,124]]*5)
        frames = trace_ball(self.clip,_report(5),{'0':[24,48],'4':[124,48]})['frames']
        for frame in frames[1:-1]:
            self.assertEqual(frame['ball'].get('reason'),'disagreement')
            self.assertEqual(frame['ball']['status'],'missing')
            self.assertIsNone(frame['ball']['xy'])

    def test_horizon_and_reseed(self):
        self.write([[30+i] for i in range(38)])
        frames = trace_ball(self.clip,_report(38),{'0':[30,48],'37':[67,48]})['frames']
        self.assertEqual([i for i,f in enumerate(frames) if f['ball']['xy'] is None],list(range(16,22)))
        self.assertEqual(frames[22]['ball']['seed'],37)

    def test_source_mismatch_raises(self):
        self.write([[35]])
        for report in (_report(2),dict(_report(1),fps=50),dict(_report(1),height=128)):
            with self.assertRaises(ValueError):
                trace_ball(self.clip,report,{'0':[35,48]})
