"""Require every hybrid result field, including the original raw-image ranking."""
from copy import deepcopy
from importlib.util import module_from_spec,spec_from_file_location
import json
from math import nextafter
from pathlib import Path
from unittest import TestCase

from remontada.hybrid import hybrid_ids
from remontada.prepared import prepared_ids
from test_selection import two_tracks

ROOT = Path(__file__).resolve().parents[1]


class PreparedTests(TestCase):
    def parity(self,report):
        original = deepcopy(report)
        expected = hybrid_ids(report)
        actual = prepared_ids(report)
        self.assertEqual(report,original)
        self.assertEqual(actual,expected)
        self.assertTrue(json.dumps(actual,allow_nan=False)==json.dumps(expected,allow_nan=False))

    def test_mixed_zero_confidence_and_full_occlusion_do_not_revive_shirts(self):
        report = two_tracks()
        for i,frame in enumerate(report['frames'][13:]):
            p = frame['people'][0]
            p.update(team='B',embedding=[1,0])
            if i%2:
                p['occlusion'] = 1
            else:
                p['confidence'] = 0
        omitted = deepcopy(report)
        for frame in omitted['frames'][13:]:
            frame['people'][0].update(team=None,embedding=None)
        expected = hybrid_ids(omitted,team_guard=True)
        for predict in (hybrid_ids,prepared_ids):
            with self.subTest(path=predict.__name__):
                self.assertEqual(predict(report,team_guard=True),expected)

    def test_one_visible_point_keeps_hybrid_decision_stable(self):
        report = two_tracks()
        # Adjacent tracks with a 38 px offset from the original trajectory.
        del report['frames'][12]
        for frame in report['frames'][12:]:
            frame['frame'] -= 1
            frame['people'][0]['xy'][0] = 100+3*frame['frame']+38
        for frame in report['frames'][4:12]:
            frame['people'][0]['occlusion'] = int(frame['frame']!=8)
        links = []
        for confidence in (nextafter(.8,0),.8):
            report['frames'][8]['people'][0]['confidence'] = confidence
            self.parity(report)
            link, = prepared_ids(report)['links']
            links.append(link)
        first,second = links
        self.assertEqual(first['selected'],second['selected'])
        self.assertEqual(first['selection_score'],second['selection_score'])
        for link in links:
            self.assertAlmostEqual(link['predicted_error']*report['width'],48.5)

    def test_example_and_empty_inputs(self):
        report = json.loads((ROOT/'examples/tracks.json').read_text())
        self.parity(report)
        self.parity(dict(report,frames=[]))
        self.parity(dict(report,frames=report['frames'][:3]))

    def test_crossing_with_camera_and_incomplete_shirts(self):
        spec = spec_from_file_location('fixture',ROOT/'benchmark/challenge.py')
        fixture = module_from_spec(spec)
        spec.loader.exec_module(fixture)
        report,_ = fixture.generate('combined',30001)
        self.parity(report)
        self.parity(fixture.ablate(report,'without_embedding'))
        for f in report['frames']:
            for p in f['people']:
                if int(p['id'].split('.')[1])%2:
                    p.pop('embedding',None)
        self.parity(report)

    def test_shot_local_slots_and_tied_successors(self):
        report = two_tracks()
        second = deepcopy(report['frames'])
        for frame in report['frames'][13:]:
            frame['people'].append(dict(frame['people'][0],id='1.3'))
        for frame in second:
            frame.update(frame=frame['frame']+30,shot=2)
            for person in frame['people']:
                person.update(embedding=[0,0])
        report['frames'].extend(second)
        self.parity(report)
        first = prepared_ids(report)
        first['links'][0]['decision'] = 'edited'
        first['tracks'][0]['observation_weights'][0] = 9999
        self.parity(report)

    def test_raw_and_optional_validation(self):
        for change in (dict(embedding=[1]),dict(xy=[float('nan'),0]),dict(occlusion=2)):
            report = two_tracks()
            report['frames'][1]['people'][0].update(change)
            for run in (hybrid_ids,prepared_ids):
                with self.assertRaises(ValueError):
                    run(report)
