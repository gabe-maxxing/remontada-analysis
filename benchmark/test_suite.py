"""Test combined reports without downloading footage, loading trackers or refitting models."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import suite


class SuiteTests(unittest.TestCase):
    def test_exact_inclusive_floors(self):
        self.assertTrue(suite.row(dict(tp=19,fp=1,fn=57))['passes'])
        for tp,fp,fn in [(19,1,58),(18,1,0),(0,0,0),(0,0,1)]:
            self.assertFalse(suite.row(dict(tp=tp,fp=fp,fn=fn))['passes'])
        for invalid in [dict(tp=-1,fp=0,fn=1),dict(tp=True,fp=0,fn=1),dict(tp=2,fp=1,fn=3,precision=.9)]:
            with self.assertRaises(ValueError):
                suite.row(invalid)

    def test_counts_before_rates_and_signed_cost(self):
        a,b = dict(tp=3,fp=1,fn=0),dict(tp=1,fp=0,fn=2)
        self.assertEqual(suite.pool([a,b])['precision'],4/5)
        loss = suite.costs(a,b)
        self.assertEqual(loss['break_even_wrong_to_missed'],2)
        self.assertEqual(loss['loss_by_price']['2'],dict(suggested=2,selected=2))
        self.assertIsNone(suite.costs(a,a)['break_even_wrong_to_missed'])
        with self.assertRaises(ValueError):
            suite.costs(a,dict(b,fn=3))

    def test_no_cross_domain_pooling(self):
        report = suite.aggregate()
        self.assertEqual(report,json.loads((suite.HERE/'suite.json').read_text()))
        self.assertEqual(set(report['report_sha256']),set(suite.REPORTS))
        sport = report['sportsmot']
        self.assertTrue(sport['val']['methods']['selected']['passes'])
        self.assertEqual(sum(r['passes'] for r in sport['selected_by_source'].values()),4)
        self.assertEqual(len(sport['leave_one_source_out']),5)
        self.assertTrue(all(r['passes'] for r in sport['leave_one_source_out'].values()))
        self.assertEqual(sport['loss']['break_even_wrong_to_missed'],140/106)
        self.assertFalse(report['challenge']['methods']['full']['passes'])
        self.assertFalse(report['verification']['methods']['selected']['passes'])
        self.assertTrue(report['verification']['methods']['verified']['passes'])

    def test_inconsistent_reports_are_rejected(self):
        docs = {k:json.loads((suite.HERE/(k+'.json')).read_text()) for k in suite.REPORTS}
        docs['tracking']['selection_sha256'] = 'another model'
        with self.assertRaises(ValueError):
            suite.verify(suite.HERE,docs)
        docs['selection_train']['sources'].append(next(iter(docs['selection_val']['sources'])))
        with self.assertRaises(ValueError):
            suite.sportsmot(docs)

    def test_no_fitting_or_in_place_updates(self):
        self.assertTrue(all('fit' not in args for args in suite.STEPS))
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/'test'
            path.write_bytes(b'changed')
            with self.assertRaises(ValueError):
                suite.check_file(path,suite.MODEL)
        with patch.object(suite,'check_file',side_effect=ValueError('bad checksum')),patch('subprocess.run') as run:
            with self.assertRaises(ValueError):
                suite.rerun()
            run.assert_not_called()
