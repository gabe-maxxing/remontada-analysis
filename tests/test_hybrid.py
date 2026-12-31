"""Regression cases for conflicting, missing and ambiguous shirt evidence."""
from contextlib import redirect_stdout, redirect_stderr
from copy import deepcopy
from io import StringIO
import json
from math import hypot, ulp
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from remontada import hybrid_ids, recall_ids, selection, verification, verify_ids
from remontada.prepared import prepared_ids
from remontada.vision import assign_teams
from remontada.cli import main
from test_selection import two_tracks


class HybridTests(TestCase):
    def test_nonzero_shirt_keeps_its_direction_when_squares_underflow(self):
        for scale in (1e-160,1e-200,ulp(0.)):
            with self.subTest(scale=scale):
                vector = selection._normal([scale,scale])
                self.assertIsNotNone(vector)
                self.assertAlmostEqual(hypot(*vector),1.)
                self.assertEqual(vector[0],vector[1])
        self.assertIsNone(selection._normal([0.,0.]))

    def test_tiny_shirts_are_not_missing_at_a_crossing(self):
        for scale in (1.,1e-200,ulp(0.)):
            for kit,expected in (([0.,scale],'verified'),([scale,0.],'review')):
                report = two_tracks()
                for f in report['frames'][13:]:
                    f['people'][0]['embedding'] = kit
                with self.subTest(kit=kit):
                    result = hybrid_ids(report)
                    self.assertEqual(result,prepared_ids(report))
                    link, = result['links']
                    self.assertEqual(link['decision'],expected)
                    self.assertEqual(link['selected'],expected=='verified')
                    self.assertEqual(verify_ids(report)['links'][0]['verified'],expected=='verified')

    def test_motion_only_scoring_releases_visual_inputs(self):
        report = two_tracks()
        policy = selection._policy()
        self.assertFalse(selection._apply(report,policy)[2])
        self.assertTrue(selection._apply(report,policy,visual=True)[2])
        for frame in report['frames']:
            for p in frame['people']:
                p['embedding'] = [0,0]
        self.assertFalse(selection._apply(report,policy,visual=True)[2])
        self.assertFalse(verify_ids(report)['links'][0]['verified'])

    def test_fit_each_candidate_end_once_even_with_competing_links(self):
        report = two_tracks()
        for frame in report['frames']:
            if frame['frame']>=13:
                frame['people'].append(dict(frame['people'][0],id='rival'))
            frame['people'].append(dict(id='continuous',xy=[500,50],embedding=[1,0]))
        original = deepcopy(report)
        for predict in (hybrid_ids,verify_ids):
            with self.subTest(method=predict.__name__), \
                    patch.object(selection,'_pair',wraps=selection._pair) as pairs, \
                    patch.object(verification,'_endpoint',wraps=verification._endpoint) as fits:
                result = predict(report)
                self.assertEqual(len(result['links']),2)
                self.assertFalse(any(e['verified'] for e in result['links']))
                self.assertEqual(pairs.call_count,2)
                self.assertEqual(fits.call_count,3)
                self.assertEqual(report,original)

    def test_motion_fit_limits_remain_inclusive_after_translation(self):
        for origin in (100,350,2500,4000):
            for mode in ('speed','deviation'):
                for step in (-1e-6,0,1e-6):
                    report = two_tracks()
                    report['width'] = 5000
                    for frame in report['frames']:
                        t = frame['frame']
                        # At 25 fps, 11 px/frame is 0.055 widths/s.
                        x = origin+(11+step)*max(0,t-12)
                        if mode=='deviation':
                            # Symmetric about a horizontal fit, RMS 60/5000.
                            x = origin+(60+step)*(1 if t%4 in (0,3) else -1)
                        for p in frame['people']:
                            p['xy'] = [x,220]
                    with self.subTest(origin=origin,mode=mode,step=step):
                        result = hybrid_ids(report)
                        self.assertEqual(result,prepared_ids(report))
                        self.assertEqual(result['links'][0]['verified'],step<=0)

    def test_translating_both_tracks_preserves_visual_cutoffs(self):
        # At width 1000 the residual limit is 20 px. An otherwise identical
        # rival 5 px away has exactly the required 0.25 cost disadvantage.
        for origin in (30,40,50,800):
            # Losing a rival at 20 px would wrongly release a 16 px match.
            for offset,rival,accept in ((16,20,False),(16,20.000001,True),
                                        (19,None,True),(20,None,True),(20.000001,None,False),
                                        (0,0,False),(0,4.999999,False),(0,5,True),(0,6,True)):
                report = two_tracks()
                report['width'] = 1000
                for frame in report['frames']:
                    after = frame['frame']>=13
                    for p in frame['people']:
                        p['xy'] = [origin+offset*after,220]
                    if after and rival is not None:
                        frame['people'].append(dict(p,id='1.3',xy=[origin+rival,220]))
                with self.subTest(origin=origin,offset=offset,rival=rival):
                    result = hybrid_ids(report)
                    self.assertEqual(prepared_ids(report),result)
                    expected = ['1.2'] if accept else []
                    self.assertEqual([e['target'] for e in result['links'] if e['selected']],expected)
                    self.assertEqual([e['target'] for e in result['links'] if e['verified']],expected)

    def test_empty_shirts_match_omission_without_supplying_visual_support(self):
        for missing,decision in ((5,'verified'),(7,'motion'),(12,'motion')):
            report = two_tracks()
            for frame in report['frames'][:missing]:
                del frame['people'][0]['embedding']
            expected = hybrid_ids(report,team_guard=True)
            self.assertEqual(expected['links'][0]['decision'],decision)
            for blank in ([],()):
                with self.subTest(missing=missing,blank=blank):
                    sample = deepcopy(report)
                    for frame in sample['frames'][:missing]:
                        frame['people'][0]['embedding'] = blank
                    original = deepcopy(sample)
                    self.assertEqual(hybrid_ids(sample,team_guard=True),expected)
                    self.assertEqual(prepared_ids(sample,team_guard=True),expected)
                    self.assertEqual(sample,original)

    def test_zero_padding_does_not_set_the_shirt_dimension(self):
        for first in (True,False):
            for missing,decision in ((6,'verified'),(7,'team_conflict')):
                report = two_tracks()
                rows = report['frames'][:12] if first else report['frames'][13:]
                for frame in rows[:missing]:
                    frame['people'][0].pop('embedding')
                if missing==7:
                    for frame in rows:
                        frame['people'][0]['team'] = 'B'
                expected = hybrid_ids(report,team_guard=True)
                self.assertEqual(expected['links'][0]['decision'],decision)
                for frame in rows[:missing]:
                    frame['people'][0]['embedding'] = [0.0]*64
                original = deepcopy(report)
                for predict in (hybrid_ids,prepared_ids):
                    with self.subTest(first=first,missing=missing,method=predict.__name__):
                        self.assertEqual(predict(report,team_guard=True),expected)
                        self.assertEqual(report,original)

    def test_zero_padding_cannot_hide_malformed_or_mixed_vectors(self):
        for bad in ([0],[False,0],[0.0]*2049,[0,0,1],[0,0,1e-250],[0,float('nan')]):
            report = two_tracks()
            report['frames'][0]['people'][0]['embedding'] = (0,0,0)
            report['frames'][-1]['people'][0]['embedding'] = bad
            for predict in (hybrid_ids,prepared_ids):
                with self.subTest(size=len(bad),method=predict.__name__),self.assertRaises(ValueError):
                    predict(report)

    def test_empty_shirts_skip_visual_matching_but_keep_team_guard(self):
        for blank in ([],[0.0]*64):
            report = two_tracks()
            for frame in report['frames']:
                for p in frame['people']:
                    p.update(embedding=blank,team='A' if frame['frame']<12 else 'B')
            with patch('remontada.hybrid._supported',side_effect=AssertionError('No shirt vectors')):
                for predict in (hybrid_ids,prepared_ids):
                    with self.subTest(size=len(blank),method=predict.__name__):
                        link, = predict(report,team_guard=True)['links']
                        self.assertTrue(link['motion_selected'])
                        self.assertEqual(link['decision'],'team_conflict')

    def test_empty_shirt_does_not_weaken_vector_checks(self):
        for bad in (False,0,'',{},[0],[1,2,3],[0,float('nan')]):
            report = two_tracks()
            report['frames'][0]['people'][0]['embedding'] = []
            report['frames'][-1]['people'][0]['embedding'] = bad
            for predict in (hybrid_ids,prepared_ids):
                with self.subTest(bad=bad,method=predict.__name__),self.assertRaises(ValueError):
                    predict(report)

    def test_team_guard_with_mixed_id_types_and_sparse_shirts(self):
        for conflict in (False,True):
            with self.subTest(conflict=conflict):
                report = two_tracks()
                for frame in report['frames']:
                    t = frame['frame']
                    if conflict and t>=13:
                        frame['people'][0]['embedding'] = [1,0]
                    # Six continuous tracks supply four clear shirts each.
                    for i in range(6):
                        p = dict(id=str(i) if t%2 else i,xy=[100+100*i,400],occlusion=0)
                        if t<4:
                            p['embedding'] = [1,0] if i<3 else [0,1]
                        frame['people'].append(p)
                assign_teams(report['frames'])
                # Retain only the team hints for the motion fallback.
                for frame in report['frames']:
                    for p in frame['people']:
                        p.pop('embedding',None)
                result = hybrid_ids(report,team_guard=True)
                self.assertEqual(result,prepared_ids(report,team_guard=True))
                link, = result['links']
                self.assertTrue(link['motion_selected'])
                self.assertEqual(link['decision'],'team_conflict' if conflict else 'motion')
                self.assertEqual(link['selected'],not conflict)

    def test_rescaled_shirts_preserve_team_veto_when_only_votes_survive(self):
        for conflict in (False,True):
            report = two_tracks()
            for frame in report['frames']:
                people = frame['people']
                if people:
                    opponent = conflict and frame['frame']>=13
                    people[0]['embedding'] = [.25,0] if opponent else [0,.25]
                for i in range(6):
                    people.append(dict(id=i,xy=[100+100*i,400],
                                       embedding=[.25,0] if i<3 else [0,.25]))
            assign_teams(report['frames'])
            for frame in report['frames']:
                for p in frame['people']:
                    del p['embedding']
            for predict in (hybrid_ids,prepared_ids):
                with self.subTest(conflict=conflict,method=predict.__name__):
                    link, = predict(report,team_guard=True)['links']
                    self.assertTrue(link['motion_selected'])
                    self.assertEqual(link['decision'],'team_conflict' if conflict else 'motion')
                    self.assertEqual(link['selected'],not conflict)

    def test_sparse_kit_window_is_inclusive_in_both_directions(self):
        # Six visible samples, including one exactly 0.8 seconds away.
        # Beyond the window the opposite kit must have no influence.
        for reverse in (False,True):
            for gap in (20,21):
                report = two_tracks()
                for frame in report['frames']:
                    t = frame['frame']
                    if (t<12)==reverse and frame['people']:
                        delta = abs(t-(11 if reverse else 13))
                        if delta>=5:
                            frame['frame'] += (gap-5)*(-1 if reverse else 1)
                        if delta>5:
                            frame['people'][0]['embedding'] = [1,0]
                for frame in report['frames']:
                    frame['frame'] += 30
                    for person in frame['people']:
                        person['xy'][0] = 100+3*frame['frame']
                with self.subTest(reverse=reverse,gap=gap):
                    result = hybrid_ids(report)
                    self.assertEqual(result,prepared_ids(report))
                    row, = result['links']
                    self.assertEqual(row['decision'],'verified' if gap==20 else 'motion')

    def test_kit_span_includes_seven_ticks_at_25_fps(self):
        # At 25 Hz, 8 observations span exactly 0.28 s. Use one shorter
        # side at a time to exercise both the incoming and outgoing fit.
        for left,right in ((7,9),(9,7),(8,8),(8,9),(9,8),(9,9)):
            enough = min(left,right)>=8
            for conflict in (False,True):
                report = two_tracks()
                if conflict:
                    for frame in report['frames'][13:]:
                        frame['people'][0].update(team='B',embedding=[1,0])
                report['frames'] = report['frames'][12-left:13+right]
                with self.subTest(left=left,right=right,conflict=conflict):
                    expected = ('review' if conflict else 'verified') if enough else 'motion'
                    check, = verify_ids(report)['links']
                    self.assertEqual(check['verified'],enough and not conflict)
                    result = hybrid_ids(report)
                    self.assertEqual(result,prepared_ids(report))
                    link, = result['links']
                    self.assertTrue(link['motion_selected'])
                    self.assertEqual(link['decision'],expected)
                    self.assertEqual(link['selected'],expected!='review')

    def test_team_guard_only_withholds_conflicting_motion_links(self):
        report = two_tracks()
        for f in report['frames'][13:]:
            f['people'][0].update(team='B',embedding=None)
        original = deepcopy(report)
        baseline, = hybrid_ids(report)['links']
        self.assertTrue(baseline['selected'])
        self.assertGreater(baseline['selection_score'],.99)
        guarded = hybrid_ids(report,team_guard=True)
        self.assertEqual(guarded,prepared_ids(report,team_guard=True))
        row, = guarded['links']
        self.assertEqual(row,dict(baseline,decision='team_conflict',selected=False))
        self.assertTrue(row['motion_selected'])
        self.assertEqual(report,original)

    def test_team_guard_requires_two_reliable_histories(self):
        for change in (dict(team=None),dict(team_confidence=0),dict(occlusion=1),
                       dict(confidence=.1),dict(team='A')):
            report = two_tracks()
            for f in report['frames'][13:]:
                f['people'][0].update(team='B',embedding=None)
            for f in report['frames'][18:]:
                f['people'][0].update(change)
            with self.subTest(change=change):
                expected = hybrid_ids(report)['links']
                self.assertEqual(expected[0]['decision'],'motion')
                self.assertEqual(hybrid_ids(report,team_guard=True)['links'],expected)

    def test_team_guard_is_local_to_each_end_and_shot(self):
        report = two_tracks()
        for f in report['frames']:
            for p in f['people']:
                p.pop('embedding')
        second = deepcopy(report['frames'])
        for f in second:
            f.update(shot=2,frame=f['frame']+60)
            for p in f['people']:
                p.update(team='B' if p['id']=='1.2' else 'A')
        report['frames'].extend(second)
        guarded = hybrid_ids(report,team_guard=True)
        self.assertEqual(guarded,prepared_ids(report,team_guard=True))
        self.assertEqual({r['shot']:r['decision'] for r in guarded['links']},
                         {1:'motion',2:'team_conflict'})
        self.assertEqual(hybrid_ids(two_tracks(),team_guard=True)['links'],
                         hybrid_ids(two_tracks())['links'])

    def test_team_guard_includes_exact_vote_and_time_boundaries(self):
        report = two_tracks()
        for i,f in enumerate(report['frames'][13:]):
            team = 'B' if i in (0,1,2,3,4,7) else 'A' if i<9 else None
            f['people'][0].update(embedding=None,team=team)
        # Six of nine reliable votes, spanning exactly 7/25 seconds.
        row, = hybrid_ids(report,team_guard=True)['links']
        self.assertEqual(row['decision'],'team_conflict')
        report['frames'][-1]['people'][0].update(team='A')
        row, = hybrid_ids(report,team_guard=True)['links']
        self.assertEqual(row['decision'],'motion')

    def test_team_guard_ignores_short_stale_and_split_votes(self):
        for mode in ('short','stale','split'):
            report = two_tracks()
            for f in report['frames'][13:]:
                t = f['frame']
                p = f['people'][0]
                p.update(embedding=None,team='B')
                if (mode=='short' and t>=19) or (mode=='stale' and t==13):
                    p['team_confidence'] = 0
                if mode=='stale' and t>13:
                    f['frame'] += 20
                if mode=='split' and t%2:
                    p['team'] = 'A'
            with self.subTest(mode=mode):
                row, = hybrid_ids(report,team_guard=True)['links']
                self.assertEqual(row['decision'],'motion')
        for select in (hybrid_ids,prepared_ids):
            with self.assertRaises(ValueError):
                select(two_tracks(),team_guard='false')

    def test_team_guard_requires_hybrid_cli_and_matches_fast_path(self):
        with TemporaryDirectory() as temp,redirect_stdout(StringIO()),redirect_stderr(StringIO()):
            report = two_tracks()
            for f in report['frames'][13:]:
                f['people'][0].update(team='B',embedding=None)
            source = Path(temp)/'tracks.json'
            source.write_text(json.dumps(report))
            argv = ['remontada','select',str(source),'--team-guard','--out']
            target = Path(temp)/'result.json'
            with patch('sys.argv',argv+[str(target)]),self.assertRaises(SystemExit):
                main()
            self.assertFalse(target.exists())
            for name,flags in [('normal',[]),('fast',['--fast'])]:
                path = Path(temp)/(name+'.json')
                with patch('sys.argv',argv+[str(path),'--hybrid',*flags]):
                    main()
                self.assertEqual(json.loads(path.read_text()),hybrid_ids(report,team_guard=True))

    def test_different_kit_can_veto_high_motion_score(self):
        report = two_tracks()
        for frame in report['frames'][13:]:
            frame['people'][0].update(team='B',embedding=[1,0])
        frozen = deepcopy(report)
        row, = hybrid_ids(report)['links']
        self.assertEqual(report,frozen)
        self.assertTrue(row['motion_selected'])
        self.assertGreater(row['selection_score'],.99)
        self.assertEqual((row['decision'],row['selected']),('review',False))

    def test_ambiguous_successors_do_not_inherit_the_first_id(self):
        report = two_tracks()
        for frame in report['frames'][13:]:
            frame['people'].append(dict(frame['people'][0],id='1.3'))
        rows = hybrid_ids(report)['links']
        self.assertEqual(sum(r['motion_selected'] for r in rows),1)
        self.assertTrue(all(not r['selected'] and r['decision']=='review' for r in rows))

    def test_verified_slot_beats_motion_fallback(self):
        report = two_tracks()
        for frame in report['frames'][13:]:
            frame['people'].append(dict(frame['people'][0],id='1.0',embedding=None))
        links = {e['target']:e for e in hybrid_ids(report)['links']}
        self.assertTrue(links['1.0']['motion_selected'])
        self.assertEqual(links['1.0']['decision'],'reserved')
        self.assertFalse(links['1.0']['selected'])
        self.assertTrue(links['1.2']['selected'])
        self.assertEqual(links['1.2']['decision'],'verified')

    def test_handover_chain_and_same_ids_across_shots(self):
        report = two_tracks()
        # Keep the first and third fragments outside the direct candidate window.
        for t in range(25,36):
            p = dict(report['frames'][-1]['people'][0],xy=[100+3*t,220])
            report['frames'].append(dict(frame=t,shot=1,people=[p]))
        for t in range(37,49):
            p = dict(report['frames'][-1]['people'][0],id='1.3',xy=[100+3*t,220])
            report['frames'].append(dict(frame=t,shot=1,people=[p]))
        other = two_tracks()
        for f in other['frames']:
            for p in f['people']:
                p.pop('embedding')
            report['frames'].append(dict(f,shot=2,frame=f['frame']+50))
        selected = [(r['shot'],r['source'],r['target'],r['decision'])
                    for r in hybrid_ids(report)['links'] if r['selected']]
        self.assertCountEqual(selected,[(1,'1.1','1.2','verified'),(1,'1.2','1.3','verified'),
                                        (2,'1.1','1.2','motion')])

    def test_five_observations_are_insufficient_for_verification(self):
        report = two_tracks()
        for frame in report['frames'][18:]:
            frame['people'][0].pop('embedding')
        row, = hybrid_ids(report)['links']
        self.assertFalse(row['verified'])
        self.assertEqual(row['decision'],'motion')
        self.assertTrue(row['selected'])

    def test_motion_only_matches_all_original_picks(self):
        report = json.loads((Path(__file__).resolve().parents[1]/'examples/tracks.json').read_text())
        ref = recall_ids(report)
        new = hybrid_ids(report)
        self.assertEqual(ref['tracks'],new['tracks'])
        self.assertGreater(sum(r['selected'] for r in new['links']),0)
        for a,b in zip(ref['links'],new['links'],strict=True):
            self.assertEqual(a,{k:b[k] for k in a})
            self.assertFalse(b['verified'])
            self.assertEqual(b['selected'],b['motion_selected'])

    def test_cli_mode_exclusive_and_explicit(self):
        with TemporaryDirectory() as temp,redirect_stdout(StringIO()),redirect_stderr(StringIO()):
            target = Path(temp)/'result.json'
            source = Path(temp)/'tracks.json'
            source.write_text(json.dumps(two_tracks()))
            argv = ['remontada','select',str(source),'--out',str(target),'--hybrid']
            for flag in ('--verify','--recall'):
                with patch('sys.argv',argv+[flag]),self.assertRaises(SystemExit):
                    main()
            self.assertFalse(target.exists())
            with patch('sys.argv',argv):
                main()
            self.assertEqual(json.loads(target.read_text()),hybrid_ids(two_tracks()))
