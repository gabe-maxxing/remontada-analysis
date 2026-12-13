import json
from pathlib import Path
import tempfile
import shutil
import unittest
import wave
import numpy as np
from PIL import Image
from remontada import Note, score, render_audio, write_midi, write_wav, encode, soundtrack


def event(x,y,receiver=8):
    return {'player':{'id':10},'location':[50,40],
            'pass':{'end_location':[x,y],'recipient':{'id':receiver,'name':'A'}}}


class ScoreTests(unittest.TestCase):
    def test_pitch_pan_and_exclusions(self):
        bad=event(80,40)
        bad['pass']['outcome']={'name':'Unknown'}
        wrong=event(90,60)
        wrong['player']['id']=4
        a,b,c=score([event(15,0),bad,wrong,event(110,80,11),event(70,40)],10)
        self.assertTrue(a.pitch<c.pitch<b.pitch)
        self.assertTrue(a.pan<0==c.pan<b.pan)
        self.assertEqual(a.voice,c.voice)
        self.assertNotEqual(b.voice,c.voice)
        self.assertLess(a.time,b.time)
        for events in [[],[event(121,1)],[bad]]:
            with self.assertRaises(ValueError):
                score(events,10)

    def test_output(self):
        notes=score([event(50,0),event(65,40,9)],10)
        audio=render_audio(notes,rate=16000)
        self.assertTrue(np.all(np.isfinite(audio)))
        self.assertLess(np.abs(audio).max(),1)
        self.assertGreater(np.abs(audio[:11000,0]).max(),np.abs(audio[:11000,1]).max())
        with tempfile.TemporaryDirectory() as d:
            mid=Path(d)/'song.mid'
            write_midi(mid,notes)
            data=mid.read_bytes()
            self.assertTrue(data.startswith(b'MThd') and data.endswith(b'\xff\x2f\x00'))
            self.assertEqual(int.from_bytes(data[18:22],'big'),len(data)-22)
            wav=Path(d)/'song.wav'
            write_wav(wav,audio,16000)
            with wave.open(str(wav)) as f:
                self.assertEqual((f.getnchannels(),f.getnframes()),(2,len(audio)))

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg required')
    def test_soundtrack(self):
        with tempfile.TemporaryDirectory() as d:
            d=Path(d)
            write_wav(d/'a.wav',np.zeros((1024,2)))
            encode([Image.new('RGB',(90,60),'blue')]*4,d/'a.mp4',fps=4)
            self.assertEqual(soundtrack(d/'a.mp4',d/'a.wav',d/'mix.mp4')['frames'],4)
            with self.assertRaises(FileExistsError):
                soundtrack(d/'a.mp4',d/'a.wav',d/'mix.mp4')

    @unittest.skipUnless(Path('data/events/18236.json').exists(),'Local Wembley data optional')
    def test_wembley(self):
        melody=score(json.loads(Path('data/events/18236.json').read_text(encoding='utf-8')),5503)
        self.assertEqual(len(melody),97)
        self.assertEqual(len({n.recipient for n in melody}),11)
        self.assertEqual(sum(n.recipient=='Xavi' for n in melody),33)
        self.assertEqual(melody[-1].recipient,'Afellay')
        self.assertGreater(melody[51].time-melody[50].time,1)
