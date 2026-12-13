"""Check that the feedback audit uses equal review budgets and frozen inputs."""
from hashlib import sha256
import json
from pathlib import Path
import unittest

from feedback_study import METHODS, _pool


HERE = Path(__file__).resolve().parent


class FeedbackStudyTests(unittest.TestCase):
    def test_pooled_budgets(self):
        rows = [dict(suggestions=5,errors=2,budget=1,**dict.fromkeys(METHODS,1)),
                dict(suggestions=21,errors=3,budget=3,**dict.fromkeys(METHODS,1))]
        pooled = _pool(rows)
        self.assertEqual(pooled['budget'],4)
        for row in pooled['methods'].values():
            self.assertEqual(row,dict(found=2,errors_per_review=.5,share_of_errors=.4))

    def test_published_replay(self):
        study = json.loads((HERE/'feedback_study.json').read_text())
        for key,name in [('model_sha256','weights.json'),('selection_sha256','selection.json')]:
            raw = (HERE.parent/'src/remontada'/name).read_bytes()
            self.assertEqual(study[key],sha256(raw).hexdigest())
        total = study['val']['total']
        sources = list(study['val']['sources'].values())
        self.assertEqual(set(total['methods']),set(METHODS))
        for field in ('errors','suggestions','budget'):
            self.assertEqual(total[field],sum(row[field] for row in sources))
        for method in METHODS:
            result = total['methods'][method]
            self.assertEqual(result['found'],sum(row['methods'][method]['found'] for row in sources))
            self.assertLessEqual(result['found'],min(total['budget'],total['errors']))
            self.assertAlmostEqual(result['errors_per_review'],result['found']/total['budget'])
            self.assertAlmostEqual(result['share_of_errors'],result['found']/total['errors'])
