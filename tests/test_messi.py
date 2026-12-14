"""Regression checks for the public clip, optional review layer and turf mask."""
from contextlib import redirect_stdout,redirect_stderr
from fractions import Fraction
from io import StringIO
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase,skipUnless
from unittest.mock import patch
from zipfile import ZipFile

import numpy as np
from remontada import MessiClip,make_clip,Packet
from remontada.cli import main
from remontada.pitchcodec import smooth,inspect_clip
from remontada.messi import _output,HEAD,measure
from remontada.compact import _packets

ROOT=Path(__file__).resolve().parents[1]
DEMO=ROOT/'examples/drill.messi'
TOOLS=shutil.which('ffmpeg') and shutil.which('ffprobe')


def call(*args):
    with patch('sys.argv',['remontada',*map(str,args)]),redirect_stdout(StringIO()),redirect_stderr(StringIO()):
        main()


class MatchTests(TestCase):
    def setUp(self):
        folder=TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.work=Path(folder.name)

    def test_public_clip(self):
        clip=MessiClip.open(DEMO)
        self.assertEqual((clip.frames,clip.rate),(250,25))
        self.assertTrue(clip.tracks['illustrative'])
        self.assertEqual(sum(f['owner'] is not None for f in clip.tracks['frames']),165)
        self.assertEqual(sum(f['ball']['status']=='missing' for f in clip.tracks['frames']),8)
        out=self.work/'small.messi'
        call('unmessi',DEMO,'--out',out)
        self.assertEqual(out.read_bytes(),(ROOT/'examples/tactics.messi').read_bytes())
        tiny=MessiClip.open(out)
        self.assertEqual(clip.tracks,tiny.tracks)
        self.assertEqual(tiny.video,b'')
        call('follow',out,'--player','1.10','--out',self.work/'tactics.html')
        call('follow',DEMO,'--player','1.10','--out',self.work/'follow.html')
        with ZipFile(ROOT/'downloads/Messi-10.zip') as archive:
            self.assertEqual(archive.testzip(),None)
            for name in ('tactics.html','follow.html'):
                self.assertEqual((self.work/name).read_bytes(),archive.read('Messi-10/'+name))
            self.assertFalse(any(f.lower().endswith('.pdf') for f in archive.namelist()))
        path=clip.extract(self.work/'unpacked')
        self.assertEqual(clip.video,(path/'match.mp4').read_bytes())
        self.assertEqual(clip.tracks,json.loads((path/'review.json').read_text()))
        call('follow',path/'review.json','--player','1.10','--out',self.work/'again.html')
        self.assertEqual((self.work/'tactics.html').read_bytes(),(self.work/'again.html').read_bytes())
        call('follow',path/'review.json','--player','1.8','--out',self.work/'again.json')
        saved=json.loads((self.work/'again.json').read_text())
        self.assertEqual(saved['frames'],clip.tracks['frames'])
        self.assertEqual(saved['focus']['id'],'1.8')
        with self.assertRaises(FileExistsError):
            clip.extract(path)
        with self.assertRaises(ValueError):
            tiny.review('unavailable')

    def test_envelope_checks(self):
        raw=DEMO.read_bytes()
        dest=self.work/'bad.messi'
        for part in (b'',raw[:60],raw[:-1],raw+b'0',b'BAD'+raw[3:]):
            dest.write_bytes(part)
            with self.assertRaises(ValueError):
                MessiClip.open(dest)
        for pos in (10,HEAD.size+2,61,len(raw)-2):
            bad=bytearray(raw)
            bad[pos]^=1
            dest.write_bytes(bad)
            with self.assertRaises(ValueError):
                MessiClip.open(dest)
        dest.unlink()
        clip=MessiClip.open(DEMO)
        _output(dest,b'',clip.routes,clip.frames-1,clip.rate)
        with self.assertRaises(ValueError):
            MessiClip.open(dest)

    def test_lean_graph(self):
        kit=Packet.open(ROOT/'examples/para-leo-lite.kaog')
        self.assertNotIn('preview.jpg',kit.order)
        self.assertNotIn('preview.jpg',kit.read('index.html').decode())
        self.assertFalse(any(name.lower().endswith('.pdf') for name in kit.order))
        previous=Packet.open(ROOT/'examples/para-leo.kaog')
        self.assertLess(kit.file_bytes,previous.file_bytes)
        for name in ('prompt.txt','cues.csv','score.kns','audio.json','credit.json'):
            self.assertEqual(kit.read(name),previous.read(name))

    def test_pitch_mask_cuts_and_motion(self):
        y=np.full((96,160),101,dtype='u1')
        c=np.full((48,80),95,dtype='u1')
        planes=(y,c,c)
        f=dict(people=[dict(xy=[35,60],box=[30,25,40,60])],shot=1,ball={'xy':[90,40]})
        other=np.copy(y)
        other[75,100]=148
        out,count=smooth(planes,planes,(other,c,c),[f]*3,1,1,1)
        self.assertGreater(count,0)
        self.assertEqual(out[20,120],100)
        self.assertEqual(out[75,100],101)
        self.assertEqual(out[40,90],101)
        self.assertEqual(out[45,36],101)
        self.assertTrue(np.all(y==101))
        for change in (dict(shot=2),dict(camera=[50,0])):
            out,count=smooth(planes,planes,planes,[f,f,dict(f,**change)],1,1,1)
            self.assertEqual(count,0)
            np.testing.assert_array_equal(out,y)

    @skipUnless(TOOLS,'Needs media tools')
    def test_round_trip_with_audio(self):
        src=self.work/'source.mp4'
        subprocess.run(['ffmpeg','-nostdin','-v','error','-f','lavfi','-i','color=green:s=160x96:r=25:d=0.4',
                        '-f','lavfi','-i','sine=frequency=1100:sample_rate=48000:duration=0.4',
                        '-c:v','libx264','-c:a','aac','-pix_fmt','yuv420p',str(src)],check=True)
        frames=[dict(frame=i,shot=1,people=[],ball_candidates=[]) for i in range(10)]
        report=dict(width=160,height=96,fps=25,frames=frames)
        dest=self.work/'copy.messi'
        make_clip(src,dest,report,profile='copy')
        clip=MessiClip.open(dest)
        self.assertEqual(clip.video,src.read_bytes())
        with self.assertRaises(FileExistsError):
            make_clip(src,dest)
        with self.assertRaises(ValueError):
            make_clip(src,self.work/'wrong.messi',dict(report,fps=26))
        with self.assertRaises(ValueError):
            make_clip(src,self.work/'wrong.messi',dict(report,frames=frames[:-1]))
        info=inspect_clip(src,report)
        self.assertEqual(info[3],Fraction(25,1))
        self.assertTrue(measure(src,src,info,report)['quality_ok'])
        with patch('remontada.messi._packets',side_effect=[('a','b'),('a','c')]):
            with self.assertRaises(ValueError):
                measure(src,src,info)
        with patch('remontada.messi._quality',return_value=(.99,.85)):
            self.assertFalse(measure(src,src,info)['quality_ok'])
        encoders=subprocess.check_output(['ffmpeg','-v','error','-encoders'])
        if b'libsvtav1' in encoders:
            test=self.work/'clip.messi'
            metrics=make_clip(src,test,report,crf=34)
            self.assertTrue(metrics['candidate']['quality_ok'])
            restored=MessiClip.open(test).extract(self.work/'video')
            self.assertEqual(_packets(src),_packets(restored/'match.mp4'))

            reverse=self.work/'audio-first.mp4'
            subprocess.run(['ffmpeg','-nostdin','-v','error','-i',str(src),'-map','0:a','-map','0:v',
                            '-c','copy',str(reverse)],check=True)
            for mode in ('pitch','av1'):
                metrics=make_clip(reverse,self.work/(mode+'.messi'),report,profile=mode,crf=34)
                self.assertTrue(metrics['candidate']['quality_ok'])
            from importlib.util import find_spec
            if find_spec('cv2'):
                from remontada.kitview import contrast_video
                overlay=contrast_video(reverse,report,self.work/'overlay.mp4')
                self.assertEqual(_packets(reverse),_packets(overlay))
