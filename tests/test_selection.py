"""Contract for scoring, optional kit evidence and label-independent verification."""
import copy
import json
from math import nextafter
from pathlib import Path
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
from unittest.mock import patch
from remontada import select_ids, rank_ids, verify_ids
from remontada.selection import _signals
from remontada.cli import main
from remontada.review import _prepare, SCHEMA

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT/'examples/tracks.json'


def two_tracks():
    frames = []
    for i in range(25):
        after = i>=13
        p = dict(id='1.2' if after else '1.1',xy=[100+3*i,220],team='A',
                 team_confidence=.8,confidence=.93,embedding=[0,1],occlusion=0)
        frames.append(dict(frame=i,shot=1,people=[p] if i!=12 else []))
    return dict(width=960,height=540,fps=25,frames=frames)


class SelectionTests(unittest.TestCase):
    def test_only_camera_shots_need_new_coordinate_records(self):
        report = two_tracks()
        second = copy.deepcopy(report['frames'])
        for frame in second:
            frame.update(shot=2,frame=frame['frame']+25,camera=[4,1])
        report['frames'].extend(second)
        original = copy.deepcopy(report)
        stable,signals = _signals(report)
        self.assertIs(stable['frames'][0],report['frames'][0])
        self.assertEqual(stable['frames'][25]['people'][0]['xy'],[96,219])
        self.assertEqual(signals[1,'1.1'],signals[2,'1.1'])
        select_ids(report)
        self.assertEqual(report,original)

    def test_example_weights_output_and_no_mutation(self):
        report = json.loads(SAMPLE.read_text())
        frozen = copy.deepcopy(report)
        result = select_ids(report)
        baseline = rank_ids(report)
        self.assertEqual(report,frozen)
        for group in ('tracks','links'):
            for old,new in zip(baseline[group],result[group],strict=True):
                self.assertEqual(old,{k:new[k] for k in old})
        tracks = {t['id']:t for t in result['tracks']}
        self.assertEqual(len(tracks),37)
        self.assertEqual(sorted(t['identity_rank'] for t in tracks.values()),list(range(1,38)))
        for key,info,weight in [('1.24',.230,.765),('1.47',.135,.077)]:
            row = tracks[key]
            self.assertEqual(len(row['observation_weights']),9)
            self.assertAlmostEqual(row['information_value'],info,places=3)
            self.assertAlmostEqual(row['identity_weight'],weight,places=3)
            self.assertAlmostEqual(row['effective_observations'],row['information_value']*9)
        picks = [l for l in result['links'] if l['selected']]
        self.assertEqual(len(picks),2)
        for field in ('source','target'):
            self.assertEqual(len({l[field] for l in picks}),len(picks))
        self.assertTrue(all(l['selection_score']>=result['selection_threshold'] for l in picks))
        self.assertFalse(any(l['verified'] for l in verify_ids(report)['links']))

    def test_observation_value_and_motion_compensation(self):
        original = two_tracks()
        moved = copy.deepcopy(original)
        for i,f in enumerate(moved['frames']):
            f['camera'] = [i*4,i]
            for p in f['people']:
                p['xy'][0] += i*4
                p['xy'][1] += i
        a,b = map(select_ids,(original,moved))
        self.assertEqual(a['links'][0]['selection_score'],b['links'][0]['selection_score'])
        self.assertTrue(verify_ids(original)['links'][0]['verified'])
        for frame in original['frames'][:12]:
            frame['people'][0]['xy'] = [100,220]
        original['frames'][1]['people'][0]['occlusion'] = 1
        static = next(t for t in select_ids(original)['tracks'] if t['id']=='1.1')
        self.assertEqual(static['observation_weights'][1],0)
        self.assertLess(static['information_value'],.05)
        self.assertGreater(a['tracks'][0]['information_value'],.25)

    def test_zero_weight_endpoint_keeps_geometry_without_shirt_votes(self):
        # With no usable detections, stale shirts could both promote a
        # distant successor and veto a plausible one at the frozen cutoff.
        for left in (False,True):
            for offset in range(101):
                report = two_tracks()
                for frame in report['frames'][13:]:
                    frame['people'][0]['xy'][0] += offset
                side = report['frames'][:12] if left else report['frames'][13:]
                for frame in side:
                    frame['people'][0].update(confidence=0,team=None,embedding=None)
                neutral = select_ids(report)
                if offset in (20,50):
                    self.assertEqual(neutral['links'][0]['selected'],offset==20)
                for team,vector in (('A',[0,1]),('B',[1,0])):
                    with self.subTest(left=left,offset=offset,team=team):
                        for frame in side:
                            frame['people'][0].update(team=team,embedding=vector)
                        self.assertEqual(select_ids(report),neutral)

    def test_one_supported_observation_cannot_predict_velocity(self):
        # Both tracks move 3 px/frame. The only usable point on the sparse
        # side is three frames inside its boundary. The other side projects
        # one frame to the midpoint, leaving 4 * 3 + 32 pixels between them.
        for left in (True,False):
            for confidence in (nextafter(.8,0),.8,.97):
                with self.subTest(left=left,confidence=confidence):
                    report = two_tracks()
                    for frame in report['frames'][13:]:
                        frame['people'][0]['xy'][0] += 32
                    side = report['frames'][4:12][::-1] if left else report['frames'][13:21]
                    for i,frame in enumerate(side):
                        p = frame['people'][0]
                        if i==3:
                            p.update(confidence=confidence)
                        else:
                            p.update(occlusion=1)
                    link, = select_ids(report)['links']
                    self.assertAlmostEqual(link['predicted_error']*report['width'],44)
                    self.assertTrue(link['selected'])
                    self.assertAlmostEqual(link['team_agreement'],.64)
                    self.assertEqual(link['appearance'],1)

    def test_one_supported_observation_still_contributes_shirt_evidence(self):
        report = two_tracks()
        for frame in report['frames'][13:]:
            frame['people'][0].update(confidence=0)
        report['frames'][13]['people'][0].update(confidence=.93,team='B',embedding=[1,0])
        link, = select_ids(report)['links']
        self.assertEqual(link['appearance'],0.)
        self.assertLess(link['team_agreement'],0)

    def test_kit_disagreement_and_shot_boundary(self):
        source = two_tracks()
        agree = verify_ids(source)['links'][0]
        for frame in source['frames'][13:]:
            frame['people'][0].update(team='B',embedding=[1,0])
        disagree = verify_ids(source)['links'][0]
        self.assertFalse(disagree['verified'])
        self.assertLess(disagree['selection_score'],agree['selection_score'])
        for frame in source['frames'][13:]:
            frame.update(shot=2)
            frame['people'][0].update(id='1.1')
        self.assertEqual(verify_ids(source)['links'],[])

    def test_same_kit_alternatives_force_abstention(self):
        report = two_tracks()
        # Two equally plausible successors should both fail the mutual margin.
        for f in report['frames'][13:]:
            f['people'].append(dict(f['people'][0],id='1.3'))
        rows = verify_ids(report)['links']
        self.assertEqual(len(rows),2)
        self.assertEqual(rows[0]['verification_cost'],rows[1]['verification_cost'])
        self.assertFalse(any(e['verified'] for e in rows))
        # The broader one-to-one selector can never use the same end twice.
        self.assertLessEqual(sum(e['selected'] for e in rows),1)

    def test_duplicates_are_discounted_without_erasing_the_track(self):
        base = two_tracks()
        sparse = copy.deepcopy(base)
        for f in sparse['frames']:
            for p in f['people']:
                p['xy'] = [100,220]
        for t in select_ids(sparse)['tracks']:
            self.assertEqual(t['count'],12)
            self.assertGreater(t['effective_observations'],0)
            self.assertLess(t['effective_observations'],1)
        self.assertEqual(select_ids(dict(base,frames=[]))['links'],[])

    def test_reject_incomplete_camera_and_bad_evidence(self):
        for entry in [dict(team='home'),dict(occlusion=1.1),dict(team_confidence=True),
                      dict(embedding=[1,2,3]),dict(embedding=[0,float('nan')])]:
            report = two_tracks()
            report['frames'][3]['people'][0].update(entry)
            with self.assertRaises(ValueError):
                select_ids(report)
        report = two_tracks()
        report['frames'][0]['camera'] = [0,0]
        with self.assertRaises(ValueError):
            select_ids(report)

    def test_cli_feedback_and_queue(self):
        data = _prepare(json.loads(SAMPLE.read_text()))
        links = [e for e in data['links'] if e['suggested']]
        decisions = [dict(shot=1,source=e['source'],target=e['target'],decision=label)
                     for e,label in zip(links,['same','different','unsure'])]
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            labels = path/'labels.json'
            labels.write_text(json.dumps(dict(schema=SCHEMA,model=data['model'],
                                              reportId=data['reportId'],decisions=decisions)))
            def invoke(name,*args):
                out = path/name
                argv = ['remontada',*args,'--out',out]
                with patch('sys.argv',list(map(str,argv))),redirect_stdout(StringIO()):
                    main()
                return json.loads(out.read_text())
            self.assertEqual(len(invoke('selection','select',SAMPLE,'--verify')['tracks']),37)
            fit = invoke('adapter','feedback','--sample',SAMPLE,labels)
            self.assertEqual(fit['counts']['unsure'],1)
            rows = invoke('pending','queue',SAMPLE,'--adapter',path/'adapter','--order','uncertainty')
            self.assertEqual(len(rows),7)
            with redirect_stderr(StringIO()),self.assertRaises(SystemExit):
                invoke('pending','select',SAMPLE)
            self.assertEqual(rows,json.loads((path/'pending').read_text()))
