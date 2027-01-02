"""Synthetic torso crops and shot boundaries, no video downloads."""
from copy import deepcopy
import json
import unittest
from itertools import product

import numpy as np

from remontada import hybrid_ids
from remontada.prepared import prepared_ids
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

    def test_small_shirt_moves_with_the_image(self):
        # At a height of ten, both crop edges land exactly between pixels.
        # Only rows 3 through 5 contain shirt colour.
        image = np.zeros((10,8,3),dtype=np.uint8)
        image[3:6,:,2] = 255
        expected = [0.0]*64
        expected[48] = 1.0
        for top in range(4):
            shifted = np.pad(image,((top,0),(0,0),(0,0)))
            box = [0,top,8,top+10]
            with self.subTest(top=top):
                self.assertEqual(observations(shifted,[box])[0].get('embedding'),expected)
                self.assertIsNone(kit_embedding(shifted,[0,top,8,top+8]))

    def test_half_pixel_edges_keep_small_visible_shirts(self):
        blue,red = (255,0,0),(0,0,255)
        expected = kit_embedding(np.full((20,8,3),blue,dtype=np.uint8),[0,0,8,20])
        self.assertIsNotNone(expected)
        # A five-pixel box can also have a tied left edge at x = 1.5.
        self.assertEqual(kit_embedding(np.full((20,8,3),blue,dtype=np.uint8),
                                      [.3,0,5.3,20]),expected)
        for y in (0,1):
            image = np.full((20,8,3),blue,dtype=np.uint8)
            # The top at y + 2.5 admits two equally near crop boundaries.
            self.assertEqual(kit_embedding(image,[0,y+.25,8,y+9.25]),expected)
            image[y+5:] = red
            player = [0,y,8,y+10]
            blocker = [0,y+5,8,y+10]
            self.assertEqual(observations(image,[player,blocker])[0].get('embedding'),expected)
            blocker[1] -= 1
            self.assertNotIn('embedding',observations(image,[player,blocker])[0])

    def test_overlap_risk_and_abstention(self):
        img = np.zeros((80,80,3),dtype=np.uint8)
        rows = observations(img,[[0,0,40,40],[5,5,25,25],[50,0,70,20]])
        self.assertEqual([p['occlusion'] for p in rows],[.25,1.0,0.0])
        self.assertNotIn('embedding',rows[1])
        self.assertIn('embedding',rows[0])
        self.assertEqual(observations(img,[]),[])
        with self.assertRaises(ValueError):
            observations(img,[[1,1,1,2]])

    def test_partial_overlap_keeps_only_the_players_own_shirt(self):
        img = np.zeros((100,40,3),dtype=np.uint8)
        img[:,:,0] = 255
        player = [0,0,40,100]
        clean = kit_embedding(img,player)
        img[20:65,10:27] = [0,0,255]
        blocker = [10,20,26.2,65]
        original = img.copy()
        for boxes,index in (([player,blocker],0),([blocker,player],1)):
            row = observations(img,boxes)[index]
            self.assertAlmostEqual(row['occlusion'],16.2*45/4000,delta=.000051)
            self.assertEqual(row['embedding'],clean)
        np.testing.assert_array_equal(img,original)

    def test_two_pixel_blocker_error_keeps_only_the_visible_kit(self):
        player = [0,0,40,100]
        clean = np.full((100,40,3),[255,0,0],dtype=np.uint8)
        expected = kit_embedding(clean,player)
        self.assertIsNotNone(expected)
        # Only the reported blocker moves. Keep the actual pixels fixed.
        for rect,offset in (((10,20,29,65),(2,0)),((11,20,30,65),(-2,0)),
                            ((5,25,35,54),(0,2)),((5,26,35,55),(0,-2))):
            x,y,x2,y2 = rect
            image = clean.copy()
            image[y:y2,x:x2] = [0,0,255]
            for direction in (-1,1):
                dx,dy = (direction*d for d in offset)
                blockers = iter([[x+dx,y+dy,x2+dx,y2+dy]])
                with self.subTest(rect=rect,shift=(dx,dy)):
                    self.assertEqual(kit_embedding(image,player,blockers=blockers),expected)

    def test_recovery_avoids_unrelated_rows_and_columns(self):
        player = [0,0,40,100]
        blue,red,green = (255,0,0),(0,0,255),(0,255,0)
        clean = np.full((100,40,3),blue,dtype=np.uint8)
        expected = kit_embedding(clean,player)
        self.assertIsNotNone(expected)
        # Keep just one row or column in the original crop. The other
        # axis has a different colour immediately outside the crop.
        for rect in ((10,20,29,65),(11,20,30,65),(5,25,35,54),(5,26,35,55)):
            image = clean.copy()
            x,y,x2,y2 = rect
            if y==20:
                image[:25] = image[55:] = green
            else:
                image[:,:10] = image[:,30:] = green
            image[y:y2,x:x2] = red
            with self.subTest(rect=rect):
                self.assertEqual(kit_embedding(image,player,blockers=iter([rect])),expected)

    def test_three_pixel_error_never_samples_the_reported_neighbour(self):
        player = [0,0,40,100]
        image = np.full((100,40,3),[255,0,0],dtype=np.uint8)
        expected = kit_embedding(image,player)
        image[20:65,10:29] = [0,0,255]
        for dx in (-3,3):
            with self.subTest(dx=dx):
                box = [10+dx,20,29+dx,65]
                self.assertEqual(kit_embedding(image,player,blockers=[box]),expected)

    def test_short_strip_needs_more_shirt_before_adding_background(self):
        # The nearest strip is seven or eight pixels long. Extending both
        # axes by one reaches nine pixels only by including the green edge.
        for width,height,rect in ((40,24,(10,0,27,24)),(14,100,(0,25,14,52))):
            player = [0,0,width,height]
            image = np.full((height,width,3),[255,0,0],dtype=np.uint8)
            expected = kit_embedding(image,player)
            self.assertIsNotNone(expected)
            if height==24:
                image[:6] = image[13:] = (0,255,0)
            else:
                image[:,:3] = image[:,11:] = (0,255,0)
            x,y,x2,y2 = rect
            image[y:y2,x:x2] = (0,0,255)
            with self.subTest(player=player):
                self.assertEqual(kit_embedding(image,player,blockers=[rect]),expected)

    def test_tiny_player_can_still_use_one_pixel_clearance(self):
        # With a six-pixel player there may be no room for a second
        # pixel of clearance. Use the original margin on both sides.
        player = [0,0,6,10]
        clean = np.full((10,6,3),[255,0,0],dtype=np.uint8)
        expected = kit_embedding(clean,player)
        self.assertIsNotNone(expected)
        for actual,reported in ((1,2),(4,3)):
            image = clean.copy()
            image[:,actual] = [0,0,255]
            blocker = [reported,0,reported+1,10]
            self.assertEqual(kit_embedding(image,player,blockers=[blocker]),expected)

    def test_blocker_stream_survives_mask_retries(self):
        img = np.full((100,40,3),[255,0,0],dtype=np.uint8)
        player = [0,0,40,100]
        clean = kit_embedding(img,player)
        img[20:65,10:29] = [0,0,255]
        for right,expected in ((29,clean),(30,None)):
            boxes = [[10,20,20,65],[20,20,right,65]]
            for blockers in (boxes,iter(boxes),(iter(row) for row in boxes)):
                self.assertEqual(kit_embedding(img,player,blockers=blockers),expected)

    def test_integer_blockers_do_not_wrap_at_frame_edges(self):
        img = np.full((100,40,3),[255,0,0],dtype=np.uint8)
        player = [0,0,40,100]
        clean = kit_embedding(img,player)
        img[20:65,10:29] = [0,0,255]
        with np.errstate(over='raise'):
            for dtype in (np.uint8,np.uint16,np.int16):
                bound = np.iinfo(dtype).max
                for right,expected in ((29,clean),(bound,None)):
                    blockers = np.array([[0,0,right,bound]],dtype=dtype)
                    self.assertEqual(kit_embedding(img,player,blockers=blockers),expected)

    def test_shirt_bins_match_trilinear_reference(self):
        # Exercise every byte value and each bin edge, including saturated white.
        ramp = np.arange(256,dtype=np.uint8).reshape(16,16)
        crop = np.stack((ramp,ramp.T,255-ramp),axis=-1)
        crop[0,0] = 255
        image = np.zeros((54,30,3),dtype=np.uint8)
        image[14:30,7:23] = crop
        colours = crop[:,:,::-1].reshape(-1,3).astype(float)*(3/255)
        expected = []
        for centre in product(range(4),repeat=3):
            weights = np.maximum(0,1-np.abs(colours-centre)).prod(axis=1)
            expected.append(round(float(np.sqrt(weights.mean())),6))
        self.assertEqual(kit_embedding(image,[0,0,30,54]),expected)

    def test_torso_can_disappear_even_at_low_box_overlap(self):
        img = np.zeros((100,40,3),dtype=np.uint8)
        img[20:65,10:30,2] = 255
        player = [0,0,40,100]
        row = observations(img,[player,[10,20,30,65]])[0]
        self.assertEqual(row,dict(occlusion=.225,team=None,team_confidence=0.0))
        # A union can leave no support or just eight pixels.
        for blockers in ([[10,20,20,65],[20,20,30,65]],
                         [[10,20,27,65],[27,20,30,52],[29,54,30,55]]):
            with self.subTest(blockers=blockers):
                self.assertNotIn('embedding',observations(img,[player,*blockers])[0])

    def test_narrow_visible_strip_needs_at_least_nine_pixels(self):
        player = [0,0,40,100]
        img = np.full((100,40,3),[255,0,0],dtype=np.uint8)
        clean = kit_embedding(img,player)
        img[25:55,10:29] = [0,0,255]
        img[25:46,29] = [0,0,255]
        boxes = [player,[10,25,29,55],[29,25,30,46]]
        self.assertEqual(observations(img,boxes)[0]['embedding'],clean)
        boxes[-1][-1] += 1
        self.assertNotIn('embedding',observations(img,boxes)[0])

    def test_crossing_shirt_cannot_verify_the_wrong_player(self):
        red,blue = [0,0,255],[255,0,0]
        player = [0,0,40,100]
        for span,expected in ((0,'review'),(19,'review'),(20,'motion')):
            img = np.full((100,40,3),blue,dtype=np.uint8)
            img[20:65,10:10+span] = red
            boxes = [player]+([[10,20,10+span,65]] if span else [])
            after = observations(img,boxes)[0]
            before = observations(np.full_like(img,red),[player])[0]
            frames = []
            for t in range(25):
                frame = mock_frame(1,[red]*3+[blue]*3)
                frame['frame'] = t
                for i,p in enumerate(frame['people']):
                    p['xy'] = [200+i*80,100]
                if t!=12:
                    frame['people'].append(dict(before if t<12 else after,
                                                id='a' if t<12 else 'b',xy=[100,100]))
                frames.append(frame)
            assign_teams(frames)
            report = dict(width=960,height=140,fps=25,frames=frames)
            for predict in (hybrid_ids,prepared_ids):
                with self.subTest(span=span,method=predict.__name__):
                    link, = predict(report,team_guard=True)['links']
                    self.assertFalse(link['verified'])
                    self.assertEqual(link['decision'],expected)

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

    def test_team_centres_weight_directions_equally_without_editing_shirts(self):
        frames = [dict(shot=0,people=[dict(id=i,embedding=[1,0] if i<3 else [0,1])
                                      for i in range(6)]) for _ in range(5)]
        # One noisy sample of the third red shirt must not erase the red group.
        frames[0]['people'][2]['embedding'] = [0,1]
        expected = deepcopy(frames)
        assign_teams(expected)
        self.assertEqual({p['team'] for p in expected[-1]['people']},{'A','B'})
        frames[0]['people'][2]['embedding'] = [0,40]
        assign_teams(frames)
        expected[0]['people'][2]['embedding'] = [0,40]
        self.assertEqual(frames,expected)

    def test_team_margin_uses_direction_even_for_a_single_sample(self):
        frames = [dict(shot=0,people=[dict(id=i,embedding=[1,0] if i<3 else [0,1])
                                      for i in range(6)]) for _ in range(3)]
        extras = [dict(id=6+i,embedding=v) for i,v in enumerate(
            ([.6,.8],[3,4],[.06,.08],[3e-200,4e-200],[3e200,4e200],[6,6],[0,0]))]
        frames[-1]['people'].extend(extras)
        assign_teams(frames)
        team = frames[0]['people'][3]['team']
        self.assertIsNotNone(team)
        self.assertEqual([(p['team'],p['team_confidence']) for p in extras],
                         [(team,.5714)]*5+[(None,0.0)]*2)

    def test_unequal_shirt_widths_cannot_shift_values_between_players(self):
        frames = [dict(shot=0,people=[dict(id=i,embedding=[1,0,0] if i<3 else [0,1,0])
                                      for i in range(6)]) for _ in range(3)]
        # Four and two values still give six in total. Flattening must not
        # move a value from one shirt into its neighbour's histogram.
        frames[-1]['people'].extend([dict(id=6,embedding=[1,0,0,0]),
                                     dict(id=7,embedding=[0,1])])
        with self.assertRaises(ValueError):
            assign_teams(frames)

    def test_shirt_boundary_survives_rescaling_at_last_simultaneous_frame(self):
        # The only second vote for the first kit has cosine 19/25 = .76.
        # Its absence must suppress provisional labels throughout the shot.
        for scale in (1,17):
            for delta in (-1e-8,0,1e-8):
                frames = [dict(shot=1,people=[dict(id=3*k+i,embedding=[1-k,k,0,0,0])
                                              for i in range(3)]) for k in (0,1,0,1,0,1)]
                vector = [scale*x for x in (19+delta,0,16,2,2)]
                probe = dict(id=99,embedding=vector)
                players = deepcopy(frames[0]['people'][:1]+frames[1]['people'][:2])
                frames.append(dict(shot=1,people=players+[probe]))
                with self.subTest(scale=scale,delta=delta):
                    assign_teams(frames)
                    votes = sum(p['team'] is not None for f in frames for p in f['people'])
                    self.assertEqual(votes,22 if delta>=0 else 0)
                    self.assertEqual(probe['team_confidence'],.525 if delta>=0 else 0.)

    def test_fragmented_tracks_without_concurrent_teams_abstain(self):
        frames = [mock_frame(1,[[0,0,250]]*3) for _ in range(4)]
        for _ in range(4):
            group = mock_frame(1,[[250,0,0]]*3)
            for i,p in enumerate(group['people']):
                p['id'] = f'1.{i+3}'
            frames.append(group)
        assign_teams(frames)
        self.assertTrue(all(p['team'] is None for f in frames for p in f['people']))

    def test_alternating_frames_cannot_supply_simultaneous_kit_support(self):
        # Six tracks have three samples each. Every frame has only one kit.
        frames = [dict(shot=1,people=[dict(id=3*k+i,embedding=[1-k,k]) for i in range(3)])
                  for k in (0,1,0,1,0,1)]
        assign_teams(frames)
        self.assertTrue(all(p['team'] is None and p['team_confidence']==0
                            for f in frames for p in f['people']))
        # The final partial batch alone may establish simultaneous support.
        frames.append(dict(shot=1,people=deepcopy(frames[0]['people']+frames[1]['people'])))
        assign_teams(frames)
        self.assertEqual({p['team'] for f in frames for p in f['people']},{'A','B'})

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
