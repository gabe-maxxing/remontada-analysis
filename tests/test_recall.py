"""A separate recall mode must keep the original ID and candidate evidence."""
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from remontada import recall_ids, select_ids
from remontada.recall import _inputs, INPUTS, VERSION
from remontada.cli import main

SAMPLE = Path(__file__).resolve().parents[1]/'examples/tracks.json'


def tiny():
    frames = []
    for shot in (1,2):
        for t in (0,1,2):
            people = [dict(id=str(n),xy=[300+n*20+t,300]) for n in range(3)]
            if t!=1:
                people.append(dict(id='a' if t==0 else 'b',xy=[100+t,200]))
            frames.append(dict(frame=3*shot+t,shot=shot,people=people))
    return dict(width=960,height=540,fps=25,frames=frames)


class RecallTests(TestCase):
    def test_previous_picks_and_scores_preserved(self):
        report = json.loads(SAMPLE.read_text())
        frozen = deepcopy(report)
        base = select_ids(report)
        current = recall_ids(report)
        self.assertEqual(report,frozen)
        self.assertEqual(recall_ids(report),current)
        self.assertEqual(current['tracks'],base['tracks'])
        self.assertEqual(current['selection_model'],VERSION)
        self.assertEqual(current['previous_model'],base['selection_model'])
        self.assertEqual(current['previous_threshold'],base['selection_threshold'])
        for a,b in zip(base['links'],current['links'],strict=True):
            original = {k:b[k] for k in a}
            original.update(selected=b['previous_selected'],selection_score=b['previous_score'])
            self.assertEqual(a,original)
            self.assertTrue(0<=b['selection_score']<=1)
        links = [e for e in current['links'] if e['selected']]
        self.assertTrue(links)
        self.assertTrue(all(e['selection_score']>=current['selection_threshold'] for e in links))
        for end in ('source','target'):
            self.assertEqual(len({(e['shot'],e[end]) for e in links}),len(links))

    def test_singletons_repeated_ids_and_shot_boundaries(self):
        report = tiny()
        _,rows = _inputs(report)
        self.assertEqual([(e['shot'],e['source'],e['target']) for e,x in rows],[(1,'a','b'),(2,'a','b')])
        self.assertEqual(rows[0][1],rows[1][1])
        features = dict(zip(INPUTS,rows[0][1],strict=True))
        self.assertEqual(features['left_samples'],1)
        self.assertEqual(features['right_samples'],1)
        self.assertAlmostEqual(features['common_motion'],2/960)
        self.assertAlmostEqual(features['available_prediction'],0)
        self.assertEqual(features['available_prediction'],features['direct'])
        picks = recall_ids(report)['links']
        self.assertEqual(picks[0]['selected'],picks[1]['selected'])
        self.assertEqual(picks[0]['selection_score'],picks[1]['selection_score'])

    def test_local_ids_and_supplied_translation(self):
        report = tiny()
        before = recall_ids(report)
        for f in report['frames']:
            dx = 5*f['frame']
            f['camera'] = [dx,0]
            for p in f['people']:
                p['id'] = 'renamed-'+p['id']
                p['xy'][0] += dx
        after = recall_ids(report)
        for a,b in zip(before['links'],after['links'],strict=True):
            self.assertEqual(a['selection_score'],b['selection_score'])
        del report['frames'][0]['camera']
        with self.assertRaises(ValueError):
            recall_ids(report)

    def test_no_edges(self):
        report = tiny()
        report['frames'] = report['frames'][:1]
        self.assertEqual(recall_ids(report)['links'],[])

    def test_cli_is_opt_in(self):
        with TemporaryDirectory() as temp,redirect_stdout(StringIO()),redirect_stderr(StringIO()):
            target = Path(temp)/'result.json'
            argv = ['remontada','select',str(SAMPLE),'--out',str(target)]
            with patch('sys.argv',argv+['--verify','--recall']),self.assertRaises(SystemExit):
                main()
            self.assertFalse(target.exists())
            with patch('sys.argv',argv):
                main()
            self.assertNotIn('previous_model',json.loads(target.read_text()))
            target.unlink()
            with patch('sys.argv',argv+['--recall']):
                main()
                with self.assertRaises(SystemExit):
                    main()
            self.assertEqual(json.loads(target.read_text()),recall_ids(json.loads(SAMPLE.read_text())))
