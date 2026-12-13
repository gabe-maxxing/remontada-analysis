"""Regression cases for conflicting, missing and ambiguous shirt evidence."""
from contextlib import redirect_stdout, redirect_stderr
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from remontada import hybrid_ids, recall_ids
from remontada.cli import main
from test_selection import two_tracks


class HybridTests(TestCase):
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
