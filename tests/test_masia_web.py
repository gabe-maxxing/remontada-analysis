"""Check the self-hosted site without a browser or a network connection."""
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit
import gzip
import json
import unittest

ROOT=Path(__file__).resolve().parents[1]
WEB=ROOT/'web'

class Resources(HTMLParser):
    def __init__(self):
        super().__init__()
        self.files=set()
        self.routes=set()

    def handle_starttag(self,tag,attrs):
        props=dict(attrs)
        for key in ('src','poster','srcset','href'):
            if not props.get(key):
                continue
            if tag=='a' or props.get('rel')=='canonical':
                self.routes.add(props[key])
            elif not props[key].startswith('data:'):
                for value in props[key].split(','):
                    self.files.add(value.strip().split()[0])

class SiteTests(unittest.TestCase):
    def test_initial_load(self):
        page=(WEB/'index.html').read_bytes()
        doc=Resources()
        doc.feed(page.decode())
        self.assertEqual(doc.files,{'orbit-680.webp','orbit-1200.webp'})
        for name in doc.files:
            limit=60000 if '680' in name else 110000
            self.assertLess(len(gzip.compress(page,compresslevel=9))+(WEB/name).stat().st_size,limit)
        self.assertNotIn(b'requestAnimationFrame',page)
        self.assertIn(b'prefers-reduced-motion',page)
        self.assertIn(b'visibilitychange',page)

    def test_sibling_pages(self):
        for route in ('','para-leo','compound','ids'):
            folder=WEB/route
            doc=Resources()
            doc.feed((folder/'index.html').read_text(encoding='utf-8'))
            for f in doc.files:
                self.assertFalse(urlsplit(f).netloc)
                self.assertTrue((folder/f).is_file(),f)
            for url in doc.routes:
                link=urlsplit(url)
                if link.netloc not in ('','barca.corvus.gent') or not link.path:
                    continue
                target=WEB/link.path.lstrip('/') if link.path.startswith('/') else folder/link.path
                self.assertTrue((target/'index.html' if target.is_dir() else target).is_file(),url)

    def test_projection_inputs(self):
        src=json.loads((ROOT/'tools/masia/scores.json').read_text())
        self.assertEqual(len(src['axes']),11)
        self.assertEqual(len(src['arms']),11)
        self.assertEqual(len(src['draws']),60)
        self.assertEqual(sum(r['weight'] for r in src['axes']),100)
        self.assertEqual(src['axes'][-1]['weight'],11)
        self.assertAlmostEqual(sum(a['win'] for a in src['arms'].values()),1.)
        for k,r in src['arms'].items():
            self.assertEqual({j for j,v in r['progress'].items() if v is None},{'joker','peak_mib','p95_ms'})
            self.assertLessEqual(r['values']['idf1'],r['bounds']['idf1'])
        for draw in src['draws']:
            self.assertEqual(sum(draw.values()),100)
        for mode in ('orbit','layers'):
            for width in (680,1200):
                self.assertEqual((WEB/(mode+'-'+str(width)+'.webp')).read_bytes()[8:12],b'WEBP')
