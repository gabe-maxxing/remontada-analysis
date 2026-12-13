from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from remontada.tribute import CREDIT, CREDIT_LINE, CREDIT_NOTE, make_player


class CreditTests(unittest.TestCase):
    def test_player(self):
        with TemporaryDirectory() as folder:
            out=Path(folder)
            for name in ['para-leo.mp3','para-leo.png','antes-del-gol.png']:
                (out/name).write_bytes(b'test')
            make_player(out,[])
            page=(out/'index.html').read_text(encoding='utf-8')
        self.assertNotIn('@@',page)
        self.assertEqual(page.count('href="'+CREDIT['url']+'"'),1)
        self.assertIn(CREDIT['role']+' <a',page)
        self.assertIn('>'+CREDIT['name']+'</a>',page)

    def test_project_credits(self):
        root=Path(__file__).resolve().parents[1]
        link=CREDIT['role']+' ['+CREDIT['name']+']('+CREDIT['url']+')'
        self.assertEqual(CREDIT_NOTE,CREDIT_LINE+' · '+CREDIT['url'])
        for name in ['README.md','ARCHITECTUUR.md','SKILL.md','LIBRARY.md','WEMBLEY.md',
                     'examples/para-leo/README.md','downloads/README.md']:
            with self.subTest(document=name):
                self.assertEqual((root/name).read_text(encoding='utf-8').count(link),1)
