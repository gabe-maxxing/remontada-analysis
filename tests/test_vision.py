"""Synthetic torso crops and shot boundaries, no video downloads."""
from copy import deepcopy
import json
import unittest

import numpy as np

from remontada.vision import camera_offset, kit_embedding, observations, assign_teams


def mock_frame(shot,colours):
    img = np.zeros((40,len(colours)*20,3),dtype=np.uint8)
    boxes = []
    for i,colour in enumerate(colours):
        img[10:22,i*20:i*20+20] = colour
        boxes.append([i*20,0,i*20+20,40])
    people = observations(img,boxes)
    for i,p in enumerate(people):
        p['id'] = f'{shot}.{i}'
    return dict(shot=shot,people=people)


class VisionTests(unittest.TestCase):
    def test_camera_pan_and_cut(self):
        matrix = np.array([[1,0,6],[0,1,-2],[0,0,1]])
        first = camera_offset([50,27],None,960,540)
        self.assertEqual(first,[0.0,0.0])
        a = camera_offset(first,matrix,960,540)
        b = camera_offset(a,matrix,960,540)
        self.assertEqual(b,[12,-4])
        self.assertEqual(np.subtract([112,46],b).tolist(),[100,50])
        self.assertEqual(camera_offset(b,None,960,540),first)
        with self.assertRaises(ValueError):
            camera_offset(a,np.zeros((3,3)),960,540)

    def test_torso_only_normalized_and_robust_to_small_changes(self):
        raw = np.zeros((30,20,3),dtype=np.uint8)
        raw[:,:,2] = 170
        box = [0,0,20,30]
        original = kit_embedding(raw,box)
        self.assertEqual(len(original),64)
        self.assertAlmostEqual(np.linalg.norm(original),1.0,places=5)
        raw[:6] = 200
        raw[18:] = 10
        self.assertEqual(kit_embedding(raw,box),original)
        raw[8:16,:,2] = 171
        self.assertGreater(np.dot(original,kit_embedding(raw,box)),.99)
        self.assertIsNone(kit_embedding(raw,[-3,0,0,10]))
        self.assertIsNone(kit_embedding(raw,[1,1,3,3]))

    def test_overlap_risk_and_abstention(self):
        img = np.zeros((80,80,3),dtype=np.uint8)
        rows = observations(img,[[0,0,40,40],[5,5,25,25],[50,0,70,20]])
        self.assertEqual([p['occlusion'] for p in rows],[.25,1.0,0.0])
        self.assertNotIn('embedding',rows[1])
        self.assertIn('embedding',rows[0])
        self.assertEqual(observations(img,[]),[])
        with self.assertRaises(ValueError):
            observations(img,[[1,1,1,2]])

    def test_kit_groups_reset_and_outlier_abstention(self):
        red,blue,yellow = [0,0,240],[240,0,0],[0,240,240]
        colours = [red,red,red,blue,blue,blue,yellow]
        frames = [mock_frame(1,colours) for _ in range(4)]
        frames += [mock_frame(2,[red]*7) for _ in range(3)]
        frames[-1]['people'][0].update(team='A',team_confidence=1.0)
        frames[3]['people'][1].update(occlusion=.5)
        assign_teams(frames)
        teams = [p['team'] for p in frames[0]['people']]
        self.assertEqual(set(teams[:6]),{'A','B'})
        self.assertEqual(len(set(teams[:3])),1)
        self.assertEqual(len(set(teams[3:6])),1)
        self.assertIsNone(teams[6])
        self.assertIsNone(frames[3]['people'][1]['team'])
        self.assertTrue(all(0<p['team_confidence']<=1 for p in frames[0]['people'][:6]))
        self.assertTrue(all(p['team'] is None and p['team_confidence']==0
                            for f in frames[4:] for p in f['people']))
        json.dumps(frames,allow_nan=False)

    def test_fragmented_tracks_without_concurrent_teams_abstain(self):
        frames = [mock_frame(1,[[0,0,250]]*3) for _ in range(4)]
        for _ in range(4):
            group = mock_frame(1,[[250,0,0]]*3)
            for i,p in enumerate(group['people']):
                p['id'] = f'1.{i+3}'
            frames.append(group)
        assign_teams(frames)
        self.assertTrue(all(p['team'] is None for f in frames for p in f['people']))

    def test_mixed_id_types_neither_split_nor_duplicate_kit_votes(self):
        # Four samples split 2+2 must still count. Six split 3+3 must
        # never let two players per kit stand in for three.
        for n,length in ((3,4),(2,6)):
            with self.subTest(players_per_kit=n):
                colours = [[0,0,240]]*n+[[240,0,0]]*n
                expected = [mock_frame(1,colours) for _ in range(length)]
                frames = deepcopy(expected)
                assign_teams(expected)
                teams = {p['team'] for frame in expected for p in frame['people']}
                self.assertEqual(teams,{'A','B'} if n==3 else {None})
                for group in (frames,expected):
                    for t,frame in enumerate(group):
                        for i,p in enumerate(frame['people']):
                            p['id'] = str(i) if t%2 else i
                assign_teams(frames)
                self.assertEqual(frames,expected)

    def test_missing_shirts_match_an_omitted_descriptor(self):
        colours = [[0,0,240]]*3+[[240,0,0]]*3+[[0,240,240]]
        frames = [mock_frame(1,colours) for _ in range(4)]
        # One whole track plus two observations, one eligible only for assignment.
        for i,frame in enumerate(frames):
            missing = [frame['people'][-1]]
            if i<2:
                missing.append(frame['people'][i])
                missing[-1]['occlusion'] = .30*i
            for p in missing:
                del p['embedding']
                p.update(team='A',team_confidence=1.)
        reference = deepcopy(frames)
        assign_teams(reference)
        self.assertEqual(sum(p['team'] is not None for f in reference for p in f['people']),22)
        for blank in (None,[],[0.0]*64):
            with self.subTest(blank=blank), np.errstate(invalid='raise',divide='raise'):
                sample = deepcopy(frames)
                expected = deepcopy(reference)
                for group in (sample,expected):
                    for frame in group:
                        for p in frame['people']:
                            p.setdefault('embedding',blank)
                assign_teams(sample)
                self.assertEqual(sample,expected)

    def test_missing_overlap_defaults_to_clear_without_reviving_missing_shirts(self):
        frames = [mock_frame(1,[[0,0,240]]*3+[[240,0,0]]*3) for _ in range(4)]
        del frames[0]['people'][0]['embedding']
        frames[1]['people'][1]['embedding'] = None
        expected = deepcopy(frames)
        assign_teams(expected)
        for group in (frames,expected):
            for frame in group:
                for p in frame['people']:
                    del p['occlusion']
        assign_teams(frames)
        self.assertEqual(frames,expected)

    def test_unusable_shirt_does_not_erase_other_samples_of_the_same_track(self):
        colours = [[0,0,240]]*3+[[240,0,0]]*3
        for length in (3,4):
            for fault in ('confidence',float('nan'),float('inf'),-float('inf')):
                with self.subTest(length=length,fault=fault), np.errstate(invalid='raise'):
                    frames = [mock_frame(1,colours) for _ in range(length)]
                    p = frames[0]['people'][0]
                    p.update(team='A',team_confidence=1.)
                    if fault=='confidence':
                        p['confidence'] = 0
                    else:
                        p['embedding'][0] = fault
                    assign_teams(frames)
                    self.assertIsNone(p['team'])
                    self.assertEqual(p['team_confidence'],0.)
                    labels = [q['team'] for f in frames for q in f['people'] if q is not p]
                    self.assertEqual(labels.count(None),len(labels) if length==3 else 0)

    def test_nonfinite_shirt_does_not_poison_neighbouring_tracks(self):
        frames = [mock_frame(1,[[0,0,240]]*3+[[240,0,0]]*4) for _ in range(3)]
        for frame in frames:
            frame['people'][-1]['embedding'][0] = float('nan')
        assign_teams(frames)
        for frame in frames:
            people = frame['people']
            self.assertEqual({p['team'] for p in people[:-1]},{'A','B'})
            self.assertIsNone(people[-1]['team'])
            self.assertEqual(people[-1]['team_confidence'],0.)

    def test_zero_vector_cannot_supply_third_track_sample(self):
        frames = [mock_frame(1,[[0,0,240]]*3+[[240,0,0]]*3) for _ in range(3)]
        frames[0]['people'][0]['embedding'] = [0.0]*64
        assign_teams(frames)
        self.assertTrue(all(p['team'] is None and p['team_confidence']==0
                            for f in frames for p in f['people']))
