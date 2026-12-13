"""Contract tests for the standalone inspector, label format and CLI."""
from contextlib import redirect_stdout, redirect_stderr
from copy import deepcopy
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from remontada import review_html, review_summary
from remontada.cli import main
from remontada.review import REVIEW_CUTOFF

ROOT = Path(__file__).resolve().parents[1]


def payload(page):
    return json.loads(page.split('<script id="data" type="application/json">')[1].split('</script>')[0])


class ReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads((ROOT/'examples/tracks.json').read_text())
        cls.page = review_html(cls.report)
        cls.data = payload(cls.page)
        cls.suggestions = [l for l in cls.data['links'] if l['suggested']]
        cls.doc = dict(schema='remontada-review-v1', reportId=cls.data['reportId'],
                       model=cls.data['model'], decisions=[])

    def label(self,link,decision):
        return dict(shot=link['shot'],source=link['source'],target=link['target'],decision=decision)

    def test_audit_and_public_page_match(self):
        audit = json.loads((ROOT/'benchmark/audit.json').read_text())
        weights = (ROOT/'src/remontada/weights.json').read_bytes()
        self.assertEqual(sha256(weights).hexdigest(),audit['model_sha256'])
        self.assertEqual(audit['threshold'],REVIEW_CUTOFF)
        self.assertEqual(self.data['reviewCutoff'],REVIEW_CUTOFF)
        self.assertEqual(len(self.data['tracks']),37)
        self.assertEqual(len(self.suggestions),10)
        self.assertEqual(sum(l['score']<REVIEW_CUTOFF for l in self.suggestions),6)
        sample = payload((ROOT/'examples/ids.html').read_text())
        self.assertTrue(sample['sample'])
        self.assertEqual(sample['reportId'],self.data['reportId'])
        self.assertEqual(sample['model'],self.data['model'])
        self.assertNotIn('Bundesliga',self.page)
        self.assertNotIn('@@',self.page)
        self.assertIn('id="reviewPanel"',self.page)
        self.assertIn('https://compound.mov/',self.page)

    def test_summary_is_read_only(self):
        before = deepcopy(self.report)
        doc = dict(self.doc,decisions=[self.label(self.suggestions[i],name) for i,name in
                                      [(0,'same'),(-1,'different'),(-2,'unsure')]])
        summary = review_summary(self.report,doc)
        self.assertEqual(summary['total'],dict(same=1,different=1,unsure=1,pending=7))
        self.assertEqual(summary['belowCutoff'],dict(same=0,different=1,unsure=1,pending=4))
        self.assertEqual(self.report,before)

    def test_reject_foreign_reports_and_malformed_labels(self):
        a = self.label(self.suggestions[0],'same')
        nonlink = next(l for l in self.data['links'] if not l['suggested'])
        for bad in [None, dict(self.doc,schema='future'),dict(self.doc,model='wrong'),
                    dict(self.doc,reportId='foreign'),dict(self.doc,extra=1),dict(self.doc,decisions={})]:
            with self.assertRaises(ValueError):
                review_summary(self.report,bad)
        for decisions in [[a,a],[self.label(nonlink,'same')],[dict(a,shot=True)],[dict(a,source=[])],
                          [dict(a,decision='maybe')],[dict(a,extra=None)],[{}],[None]]:
            with self.assertRaises(ValueError):
                review_summary(self.report,dict(self.doc,decisions=decisions))
        changed = deepcopy(self.report)
        changed['frames'][10]['people'][0]['xy'][0] += 1
        with self.assertRaises(ValueError):
            review_summary(changed,self.doc)

    def test_single_id_optional_confidence_and_metadata(self):
        person = dict(id='1.5',xy=[3,4],note='</script><script>unexpected()')
        report = dict(width=16,height=9,fps=20,frames=[dict(frame=0,shot=1,people=[person])])
        page = review_html(report)
        self.assertNotIn('unexpected()',page)
        data = payload(page)
        self.assertEqual(data['frames'],[[['1.5',3,4,1.0]]])
        self.assertEqual(data['links'],[])
        self.assertEqual(data['reportId'],payload(review_html(dict(report,extra='metadata')))['reportId'])

    def test_reject_ambiguous_or_invalid_inputs(self):
        f = dict(frame=0,shot=1,people=[dict(id='1.5',xy=[3,4])])
        report = dict(width=16,height=9,fps=20,frames=[f])
        for bad in [dict(report,height=float('nan')),dict(report,height=True),dict(report,frames=[]),
                    dict(report,frames=[dict(f,frame=1)]),dict(report,frames=[f,dict(f,frame=1,shot=2)]),
                    dict(report,frames=[dict(f,people=[dict(id='</script>',xy=[1,4])])])]:
            with self.assertRaises(ValueError):
                review_html(bad)

    def test_cli_round_trip_and_overwrite_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)/'report.html'
            saved = Path(tmp)/'labels.json'
            args = ['remontada','review',str(ROOT/'examples/tracks.json')]
            with patch('sys.argv',args+['--out',str(out)]),redirect_stdout(StringIO()):
                main()
            self.assertEqual(out.read_text(),self.page)
            out.write_text('keep me')
            with patch('sys.argv',args+['--out',str(out)]),redirect_stderr(StringIO()),self.assertRaises(SystemExit):
                main()
            self.assertEqual(out.read_text(),'keep me')
            saved.write_text(json.dumps(self.doc))
            with patch('sys.argv',args+['--decisions',str(saved)]),redirect_stdout(StringIO()) as stdout:
                main()
            self.assertEqual(json.loads(stdout.getvalue())['total']['pending'],10)
