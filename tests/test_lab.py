"""Exercise the published download and CLI without any raw match data."""
from contextlib import redirect_stdout, redirect_stderr
from html.parser import HTMLParser
from io import StringIO
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

from remontada import Packet, pack, decode_notes
from remontada.cli import main

ROOT=Path(__file__).resolve().parents[1]


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.destinations=[]
    def handle_starttag(self,tag,attributes):
        for key,value in attributes:
            if key in ('href','src') and value and not value.startswith(('https://','#','data:')):
                self.destinations.append(value.split('#')[0])


def invoke(*args):
    with patch('sys.argv',['remontada',*map(str,args)]),redirect_stdout(StringIO()),redirect_stderr(StringIO()):
        main()


class LabTests(TestCase):
    def test_lab_files_and_links(self):
        files=runpy.run_path(str(ROOT/'tools/lab.py'))['contents']()
        with ZipFile(ROOT/'downloads/Remontada-Lab.zip') as archive:
            self.assertCountEqual(archive.namelist(),['Remontada-Lab/'+s for s in files])
            for name,data in files.items():
                self.assertEqual(archive.read('Remontada-Lab/'+name),data,name)
                if name.endswith('.html'):
                    page=Links()
                    page.feed(data.decode())
                    self.assertLessEqual(set(page.destinations),files.keys())
        self.assertEqual(len(decode_notes(files['score.kns'])),97)
        self.assertEqual(len(decode_notes(files['orchestra.kns'])),1059)
        self.assertEqual(Packet(files['para-leo.kaog']).read('score.kns'),files['score.kns'])

    def test_events_to_score_and_alternatives_in_packets(self):
        player=dict(id=5503,name='Messi')
        target=dict(id=10,name='Receiver')
        passed={'index':1,'period':1,'minute':4,'second':20,'player':player,
                'location':[60,40],'pass':dict(end_location=[90,40],recipient=target)}
        shot=dict(index=2,player=player,location=[60,40],
                  shot=dict(freeze_frame=[dict(player=target,location=[80,40],teammate=True),
                                          dict(player=dict(id=7),location=[70,80],teammate=False)]))
        with TemporaryDirectory() as d:
            src,report,score=[Path(d)/name for name in ('events.kaog','result.kaog','notes.kns')]
            src.write_bytes(pack({'events.json':json.dumps([passed,shot]).encode()}))
            invoke('song',src,'5503',score)
            self.assertEqual(len(decode_notes(score.read_bytes())),1)
            invoke('shot-options',src,'--out',report,'--trials','50')
            stats=json.loads(Packet.open(report).read('shot-options.json'))
            self.assertEqual((stats['simulated_shots'],stats['targets'],stats['trials']),(1,1,50))
            self.assertIsNone(stats['shots'][0]['chosen_pass'])
