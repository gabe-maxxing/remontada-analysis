"""Round trips, error bounds and corrupt KRT1 records."""
from copy import deepcopy
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
import zlib

from remontada import routes
from remontada.touch import analyse


def example():
    return json.loads((Path(__file__).resolve().parents[1]/'examples'/'tracks.json').read_text())


def scene():
    frames = []
    for frame in (0,1,3,4):
        xy = [32.124+frame,68.126]
        person = dict(id='10',xy=xy,team='A',team_confidence=.76458,
                      box=[xy[0]-5,20,xy[0]+5,xy[1]],metres=[20.006,9.994+frame])
        frames.append(dict(frame=frame,shot=1,people=[person],ball=dict(status='observed',xy=xy)))
    return dict(width=640,height=360,fps=24.975,frames=frames)


class RouteTests(TestCase):
    def test_existing_projection_and_size(self):
        raw = example()
        projected = dict(width=raw['width'],height=raw['height'],fps=raw['fps'],
                         frames=[dict(frame=f['frame'],shot=f['shot'],people=f['people']) for f in raw['frames']])
        compact = json.dumps(projected,separators=(',',':')).encode()
        before = deepcopy(raw)
        packed = routes.encode_tracks(raw)
        self.assertEqual(raw,before)
        self.assertEqual(routes.decode_tracks(packed),projected)
        self.assertLess(len(packed),len(zlib.compress(compact,9)))
        review = analyse(raw,focus='1.24')
        result = routes.decode_tracks(routes.encode_tracks(review))
        self.assertEqual(review['focus'],result['focus'])
        for a,b in zip(review['frames'],result['frames'],strict=True):
            self.assertEqual(a['people'],b['people'])
            self.assertEqual(a['reason'],b['reason'])
            self.assertEqual(a['ball']['status'],b['ball']['status'])
            for x,y in zip(a['ball']['xy'] or [],b['ball']['xy'] or [],strict=True):
                self.assertLessEqual(abs(x-y),.125)

    def test_local_control_quantization_and_idempotence(self):
        source = analyse(scene(),'10')
        packed = routes.encode_tracks(source)
        decoded = routes.decode_tracks(packed)
        self.assertEqual(packed,routes.encode_tracks(decoded))
        self.assertEqual(decoded['focus']['intervals'],source['focus']['intervals'])
        self.assertEqual(len(decoded['focus']['intervals']),2)
        self.assertEqual(decoded['focus']['distance_m'],source['focus']['distance_m'])
        p = decoded['frames'][0]['people'][0]
        self.assertEqual(p['xy'],[32,68.25])
        self.assertEqual(p['box'],[27,20,37,68.25])
        self.assertEqual(p['metres'],[20.01,9.99])
        self.assertEqual(p['team_confidence'],.765)
        self.assertEqual(decoded['focus']['segments'][0]['xy'][0],p['xy'])
        self.assertEqual(decoded['frames'][0]['owner'],'10')

    def test_touch_preserves_source_and_uncertainty(self):
        raw = scene()
        manual,optical,no_match,automatic = raw['frames']
        manual['ball'].update(source='manual',seed=0,airborne=False,uncertainty_px=None)
        optical['ball'].update(source='optical',seed=0,airborne=True)
        no_match['ball'] = dict(status='missing',source='none',xy=None,reason='disagreement')
        automatic['ball'].update(source='detector',uncertainty_px=10.12)
        review = analyse(raw)
        saved = routes.decode_tracks(routes.encode_tracks(review))
        self.assertEqual([f['ball']['source'] for f in saved['frames']],['manual','optical','none','detector'])
        first,second,third,last = saved['frames']
        self.assertNotIn('seed',first['ball'])
        self.assertIsNone(first['ball']['uncertainty_px'])
        self.assertFalse(first['ball']['airborne'])
        self.assertTrue(second['ball']['airborne'])
        self.assertEqual(second['reason'],'Airborne')
        self.assertNotIn('uncertainty_px',second['ball'])
        self.assertIsNone(third['ball']['xy'])
        self.assertEqual(last['reason'],'Uncertain position')
        self.assertEqual(review['frames'][-1]['ball']['uncertainty_px'],10.12)
        self.assertEqual(last['ball']['uncertainty_px'],10)
        for tag in (None,False,'none','unknown'):
            manual['ball']['source'] = tag
            for transform in (analyse,routes.encode_tracks):
                with self.assertRaises(ValueError):
                    transform(raw)

    def test_untagged_krt1_stays_untagged(self):
        record = bytes.fromhex('010100000000000039400001010100020118200000000000')
        unpacked = routes.decode_tracks(b'KRT1'+zlib.compress(record))
        self.assertEqual(unpacked['frames'][0]['ball'],dict(status='observed',xy=[3,4]))
        self.assertEqual(zlib.decompress(routes.encode_tracks(unpacked)[4:]),record)
        self.assertNotIn('source',analyse(unpacked)['frames'][0]['ball'])

    def test_cut_and_nulls(self):
        raw = scene()
        raw['frames'] = raw['frames'][:2]
        raw['frames'][0]['people'] = [dict(id=10,xy=[-1,10],team=None)]
        raw['frames'][0]['ball'] = dict(status='missing',xy=None,airborne=False,uncertainty_px=None)
        raw['frames'][1].update(shot=2,people=[dict(id=10,xy=[120,90])],owner=None)
        raw['frames'][1]['ball'] = dict(status='interpolated',xy=[210,122],uncertainty_px=2.25)
        self.assertEqual(routes.decode_tracks(routes.encode_tracks(raw)),raw)

    def test_invalid_fields_and_limits(self):
        raw = scene()
        for change in (dict(team='C'),dict(team_confidence=-1),dict(box=[30,5,0,50]),
                       dict(xy=[0,float('nan')]),dict(id=42.5),dict(id='x'*256)):
            invalid = deepcopy(raw)
            invalid['frames'][0]['people'][0].update(change)
            with self.assertRaises(ValueError):
                routes.encode_tracks(invalid)
        for change in (dict(people=[{}]*129),dict(owner='absent'),dict(frame=11),
                       dict(ball=dict(status='observed',xy=None))):
            invalid = deepcopy(raw)
            invalid['frames'][0].update(change)
            with self.assertRaises(ValueError):
                routes.encode_tracks(invalid)
        invalid = analyse(raw,'10')
        invalid['focus']['intervals'][0]['end'] = 999999
        with self.assertRaises(ValueError):
            routes.encode_tracks(invalid)

    def test_reject_broken_streams(self):
        packed = routes.encode_tracks(scene())
        body = zlib.decompress(packed[4:])
        for data in (b'',b'bad!',packed[:-1],packed+b'!',packed+packed,
                     b'KRT1'+zlib.compress(body+b'!'),b'KRT1'+zlib.compress(body[:-1]),
                     b'KRT1'+zlib.compress(bytes([128]*6))):
            with self.assertRaises(ValueError):
                routes.decode_tracks(data)
        with patch.object(routes,'_LIMIT',80):
            with self.assertRaises(ValueError):
                routes.decode_tracks(b'KRT1'+zlib.compress(bytes(10000)))
