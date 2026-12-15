"""Check the self-hosted site without a browser or a network connection."""
import sys
import shutil
import subprocess
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET
from pathlib import Path
import gzip
import json
import unittest

ROOT=Path(__file__).resolve().parents[1]
WEB=ROOT/'web'

sys.path.insert(0,str(ROOT/'tools'))
try:
    from masia_web import Resources, audit, footprint, PAGES, ORIGIN
finally:
    sys.path.pop(0)

class SiteTests(unittest.TestCase):
    def test_initial_load(self):
        page=(WEB/'index.html').read_bytes()
        doc=Resources()
        doc.feed(page.decode())
        self.assertEqual(doc.files,{'orbit-680.webp','orbit-1200.webp','orbit-680.avif','orbit-1200.avif'})
        for name in doc.files:
            limit=60000 if '680' in name else 110000
            if name.endswith('.avif'):
                limit=40000 if '680' in name else 68000
            self.assertLess(len(gzip.compress(page,compresslevel=9))+(WEB/name).stat().st_size,limit)
        self.assertNotIn(b'requestAnimationFrame',page)
        self.assertIn(b'prefers-reduced-motion',page)
        self.assertIn(b'visibilitychange',page)

    def test_sibling_pages(self):
        self.assertEqual(audit(),[])
        budgets=footprint()
        self.assertLess(budgets['cover_540'],90000)
        self.assertLess(budgets['cover_1080'],190000)
        self.assertLess(budgets['compound'],75000)
        for route in PAGES:
            html=(WEB/route.strip('/')/'index.html').read_text(encoding='utf-8')
            self.assertIn('href="/"',html)
        self.assertIn('data-src="antes-del-gol.png"',(WEB/'para-leo/index.html').read_text())

    def test_audit_catches_broken_links_and_early_media(self):
        with TemporaryDirectory() as work:
            folder=Path(work)/'web'
            shutil.copytree(WEB,folder)
            file=folder/'para-leo/index.html'
            text=file.read_text().replace('preload="none"','preload="metadata"')
            file.write_text(text.replace('href="/"','href="/#absent"'))
            (folder/'para-leo/antes-del-gol.png').unlink()
            issues=audit(folder)
            self.assertIn('Eager media para-leo.mp3',issues)
            self.assertIn('Missing anchor /#absent',issues)
            self.assertIn('Missing file /para-leo/antes-del-gol.png from /para-leo/',issues)

    def test_indexing(self):
        doc=Resources()
        doc.feed((WEB/'index.html').read_text())
        self.assertEqual(doc.preview,[ORIGIN+'/share.jpg'])
        self.assertEqual((WEB/'share.jpg').read_bytes()[:2],b'\xff\xd8')
        self.assertIn('noindex',(WEB/'404.html').read_text())
        self.assertIn('Sitemap: '+ORIGIN+'/sitemap.xml',(WEB/'robots.txt').read_text())
        links=ET.parse(WEB/'sitemap.xml').findall('.//{*}loc')
        self.assertEqual(sorted(link.text for link in links),sorted(ORIGIN+p for p in PAGES))

    @unittest.skipUnless(shutil.which('node'),'JavaScript syntax check needs Node')
    def test_inline_scripts(self):
        class Scripts(Resources):
            def handle_starttag(self,tag,attrs):
                self.in_script=tag=='script' and dict(attrs).get('type')!='application/json'
            def handle_data(self,data):
                if getattr(self,'in_script',False):
                    subprocess.run(['node','--check','-'],input=data,text=True,check=True)
            def handle_endtag(self,tag):
                if tag=='script':
                    self.in_script=False
        for route in PAGES:
            with self.subTest(route=route):
                Scripts().feed((WEB/route.strip('/')/'index.html').read_text())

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
                self.assertEqual((WEB/(mode+'-'+str(width)+'.avif')).read_bytes()[4:12],b'ftypavif')
                self.assertEqual((WEB/(mode+'-'+str(width)+'.webp')).read_bytes()[8:12],b'WEBP')
