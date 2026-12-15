"""Check static routes, source assets and transfer size for La Masia XI.

Run locally by default. With --live compare the public files on the canonical
domain with this checkout. Only public, tracked web content is requested.
"""
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit, urljoin
from urllib.request import Request, urlopen
from urllib.error import HTTPError
import gzip
import json

WEB = Path(__file__).resolve().parents[1] / 'web'
ORIGIN = 'https://barca.corvus.gent'
PAGES = ('/', '/para-leo/', '/compound/', '/ids/')

class Resources(HTMLParser):
    def __init__(self):
        super().__init__()
        self.files=set()
        self.routes=set()
        self.ids=set()
        self.duplicates=set()
        self.canonical=[]
        self.media=[]
        self.preview=[]

    def handle_starttag(self,tag,attrs):
        props=dict(attrs)
        ident=props.get('id')
        if ident:
            if ident in self.ids:
                self.duplicates.add(ident)
            self.ids.add(ident)
        if tag in ('video','audio'):
            self.media.append((props.get('src'),props.get('preload')))
        if tag=='link' and props.get('rel')=='canonical':
            self.canonical.append(props.get('href'))
        if tag=='meta' and props.get('property')=='og:image':
            self.preview.append(props.get('content'))
        for key in ('src','data-src','poster','srcset','href'):
            value=props.get(key)
            if not value or value.startswith('data:'):
                continue
            if tag=='a' or props.get('rel')=='canonical':
                self.routes.add(value)
            else:
                for part in value.split(','):
                    self.files.add(part.strip().split()[0])

def route_for(file):
    return '/'+file.removesuffix('index.html')

def inventory(root=WEB):
    return {route_for(f.relative_to(root).as_posix()):f
            for f in sorted(root.rglob('*')) if f.is_file() and f.name!='_headers'
            and not any(p.startswith('.') for p in f.relative_to(root).parts)}

def audit(root=WEB):
    paths=inventory(root)
    pages={}
    errors=[]
    for route in PAGES:
        if route not in paths:
            errors.append('Missing '+route)
            continue
        page=Resources()
        page.feed(paths[route].read_text(encoding='utf-8'))
        pages[route]=page
        if page.canonical!=[ORIGIN+route]:
            errors.append('Canonical URL mismatch '+route)
        if page.duplicates:
            errors.append('Duplicate IDs '+route)
        for src,preload in page.media:
            if preload!='none':
                errors.append('Eager media '+str(src))
        for url in page.files:
            if urlsplit(url).netloc or urlsplit(url).scheme:
                errors.append('External resource '+url)
    for route,page in pages.items():
        for url in sorted(page.files|page.routes|set(page.preview)):
            link=urlsplit(urljoin(ORIGIN+route,url))
            if link.netloc!=urlsplit(ORIGIN).netloc:
                continue
            if link.path not in paths:
                errors.append('Missing file '+link.path+' from '+route)
            elif link.fragment and link.path in pages and link.fragment not in pages[link.path].ids:
                errors.append('Missing anchor '+url)
    return errors

def footprint(root=WEB):
    def size(f):
        src=(root/f).read_bytes()
        return len(gzip.compress(src,compresslevel=9,mtime=0)) if f.endswith('.html') else len(src)
    return {name:size(page)+size(asset) for name,page,asset in (
        ('home_680','index.html','orbit-680.avif'),
        ('home_1200','index.html','orbit-1200.avif'),
        ('fallback_680','index.html','orbit-680.webp'),
        ('fallback_1200','index.html','orbit-1200.webp'),
        ('cover_540','para-leo/index.html','para-leo/cover-small.webp'),
        ('cover_1080','para-leo/index.html','para-leo/cover.webp'),
        ('compound','compound/index.html','compound/poster.webp'))}

def live(root=WEB):
    def probe(item):
        route,f=item
        expected=f.read_bytes()
        try:
            req=Request(ORIGIN+route,headers={'Accept-Encoding':'identity','User-Agent':'MasiaSiteCheck/1'})
            with urlopen(req,timeout=12) as res:
                match=res.status==200 and res.geturl()==req.full_url and res.read(len(expected)+1)==expected
                return dict(route=route,status=res.status,match=match)
        except HTTPError as exc:
            return dict(route=route,status=exc.code,match=False)
        except OSError as exc:
            return dict(route=route,error=str(exc),match=False)
    files=inventory(root)
    with ThreadPoolExecutor(max_workers=4) as pool:
        return list(pool.map(probe,[(k,v) for k,v in files.items() if k!='/404.html']))

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live',action='store_true',help='Compare the public deployment to the local web directory')
    args=parser.parse_args()
    errors=audit()
    result=dict(errors=errors,bytes=footprint() if not errors else {})
    if args.live:
        result['live']=live()
    print(json.dumps(result,indent=2))
    raise SystemExit(1 if errors or any(not r['match'] for r in result.get('live',[])) else 0)
