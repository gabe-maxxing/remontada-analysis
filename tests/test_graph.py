"""Offline and adversarial checks of KAOG packets and partial sends."""
from contextlib import redirect_stdout, redirect_stderr
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import zlib
from remontada import pack, Packet
from remontada.graph import HEADER, CHUNK, MAGIC
from remontada.cli import main
from remontada.delivery import _restore

ROOT=Path(__file__).resolve().parents[1]
DEMO=ROOT/'examples'


def invoke(*args):
    with patch('sys.argv',['remontada',*map(str,args)]),redirect_stdout(StringIO()),redirect_stderr(StringIO()):
        main()


class GraphTests(TestCase):
    def test_diamond_and_deduplication(self):
        blob=b'abc'*123000
        files={'a':blob,'b':blob,'stop':b'','c':b'hello','d':b'world'}
        deps={'b':['a'],'c':['a'],'d':['c','b']}
        data=pack(files,needs=deps)
        self.assertEqual(data,pack(dict(reversed(list(files.items()))),needs=deps))
        p=Packet(data)
        self.assertEqual(len(p.blocks),4)
        self.assertEqual(p.route(['d']),['a','b','c','d'])
        self.assertEqual(Packet(p.send(['b'])).order,['a','b'])
        self.assertEqual([p.read(k) for k in files],list(files.values()))

    def test_incremental_relay(self):
        first=bytes(range(256))*(CHUNK//256)
        ref=Packet(pack({'a':first+b'old'}))
        new=first+b'new'
        delta=pack({'b':new},base=ref)
        self.assertLess(len(delta),len(pack({'b':new})))
        for base in (None,Packet(pack({'other':b'wrong'}))):
            with self.assertRaises(ValueError):
                Packet(delta,base=base)
        restored=Packet(delta,base=ref)
        self.assertEqual(restored.read('b'),new)
        self.assertEqual(Packet(restored.send()).read('b'),new)

    def test_malformed_data_and_expansion(self):
        data=pack({'file':b'abc'*1250})
        for altered in (b'',data[:-1],data+b'!',b'KOG2'+data[4:],data[:50]+bytes([data[50]^2])+data[51:],
                        data[:-1]+bytes([data[-1]^3])):
            with self.assertRaises(ValueError):
                Packet(altered)
        # A validly hashed manifest still cannot exceed a declared chunk length.
        body=zlib.compress(b'A'*(CHUNK*4))
        key='a'*64
        meta=zlib.compress(json.dumps([[dict(name='x',needs=[],size=100,blocks=[key])],
                                       [[key,'z',len(body)]],'']).encode())
        with self.assertRaises(ValueError):
            Packet(HEADER.pack(MAGIC,len(meta),sha256(meta).digest())+meta+body)

    def test_names_paths_and_cycles(self):
        for name in ('','..','/root','../name','folder/file','folder\\file','AUX.txt','NUL','end.','quote"','.env','X:cmd'):
            with self.assertRaises(ValueError):
                pack({name:b'x'})
        with self.assertRaises(ValueError):
            pack({'A':b'a','a':b'b'})
        for needs in ({'a':['a']},{'a':['b'],'b':['a']},{'a':['x']},{'a':['b','b']}):
            with self.assertRaises(ValueError):
                pack({'a':b'a','b':b'b'},needs=needs)
        with TemporaryDirectory() as d:
            base=Path(d)/'new'
            x=Packet(pack({'z':b'a'}))
            x.extract(base)
            with self.assertRaises(FileExistsError):
                x.extract(base)
            self.assertEqual((base/'z').read_bytes(),b'a')

    def test_note_is_text(self):
        note='</script><img src=x onerror=alert(1)>'
        p=Packet(pack({'a':b'important'},note=note))
        self.assertNotIn(note,p.graph_html())
        self.assertEqual(p.note,note)

    def test_published_routes(self):
        p=Packet.open(DEMO/'para-leo.kaog')
        audio=Packet.open(DEMO/'audio.kaog')
        self.assertEqual(p.route(['audio.json']),audio.order)
        self.assertEqual(audio.order,['credit.json','score.kns','audio.json'])
        self.assertEqual(audio.read('score.kns'),(DEMO/'score.kns').read_bytes())
        self.assertEqual(p.read('prompt.txt'),(DEMO/'compound/prompt.txt').read_bytes())
        self.assertEqual(p.graph_html(),(DEMO/'graph.html').read_text())
        stats=json.loads((DEMO/'compression.json').read_text())
        self.assertEqual(sha256((DEMO/'para-leo.kaog').read_bytes()).hexdigest(),stats['kit']['sha256'])
        self.assertEqual(p.file_bytes,stats['kit']['after'])
        self.assertEqual(audio.file_bytes,stats['audio_route_bytes'])

    def test_cli_and_nested_reports(self):
        with TemporaryDirectory() as d:
            path=Path(d)
            full,delta,decoded,output=[path/p for p in ('in.kaog','delta.kaog','out','r.kaog')]
            invoke('pack',DEMO/'tracks.json','--out',full)
            invoke('route',full,'--base',full,'--out',delta)
            self.assertLess(delta.stat().st_size,full.stat().st_size)
            invoke('unpack',delta,'--out',decoded,'--base',full)
            self.assertEqual((decoded/'tracks.json').read_bytes(),(DEMO/'tracks.json').read_bytes())
            invoke('select',full,'--hybrid','--fast','--out',output)
            self.assertEqual(len(json.loads(Packet.open(output).read('report.json'))['tracks']),37)
            invoke('graph',full,'--out',path/'graph.html')
            self.assertIn('tracks.json',(path/'graph.html').read_text())
            with self.assertRaises(SystemExit):
                invoke('unpack',full,'--out',decoded)

    def test_recipe_is_data(self):
        p=Packet(pack({'audio.json':b'{"output":"/tmp/test"}','score.kns':b''}))
        with self.assertRaises(ValueError):
            _restore(p)
