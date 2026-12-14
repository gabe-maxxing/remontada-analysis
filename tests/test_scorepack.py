"""Check the score wire format, resource limits and a direct audio round trip."""
from io import BytesIO
from pathlib import Path
from struct import pack
import json
import unittest
from unittest.mock import patch
import wave
import zlib

import numpy as np
from remontada import Note, render_audio, score
from remontada.scorepack import encode_notes, decode_notes, render_mix


def note(t=0,pan=0,name='Piqué'):
    return Note(t,60,pan,2,.75,name)


def score_bytes(payload):
    return b'KNS1'+zlib.compress(payload)


class ScorePacketTests(unittest.TestCase):
    def test_exact_recipients_pan_and_time(self):
        notes = [note(.123456,.84),note(.123456,-.84),note(.123457,-0.0),note(2,1.0,'李'),
                 note(4,.123456789012345),note(117,-1)]
        data = encode_notes(iter(notes))
        self.assertEqual(data[:4],b'KNS1')
        decoded = decode_notes(data)
        self.assertEqual(decoded,notes)
        self.assertEqual(encode_notes(decoded),data)
        self.assertTrue(np.signbit(decoded[2].pan))

    def test_unsupported_notes_and_work_limits(self):
        for notes in ([],[note(1),note(0)],[note(.0000001)],[note(157.000001)],
                      [note()]*33,[note(name='')],[note(name='é'*128)],
                      [note(i/10) for i in range(1537)],
                      [note(i/10,name=str(i)) for i in range(256)],
                      [Note(0,60,0,256,1,'X')]):
            with self.assertRaises(ValueError):
                encode_notes(notes)
        edge = [note()]*32+[note(2.85)]
        self.assertEqual(decode_notes(encode_notes(edge)),edge)

    def test_stream_bounds_and_integrity(self):
        data = encode_notes([note()])
        payload = zlib.decompress(data[4:])
        for malformed in (b'',data[:4],data[:-1],data+b'X',data+data[4:],
                          b'KNS0'+data[4:],data[:-1]+bytes([data[-1]^1]),
                          score_bytes(b'0'*100000),score_bytes(payload+b'X'),
                          score_bytes(payload[:-1]),score_bytes(b'\x00'*3)):
            with self.assertRaises(ValueError):
                decode_notes(malformed)

    def test_range_checks_even_for_valid_compressed_data(self):
        header = pack('<HBBB',1,1,1,1)+b'A'
        record = pack('<IBBHd',0,60,0,400,.75)
        malformed = [header[:-1]+b'\xff'+record,header+record[:5]+b'\x01'+record[6:],
                     pack('<HBBB',33,1,1,1)+b'A'+record*33]
        for values in [(157000001,60,0,400,.75),(0,10,0,400,.75),(0,60,0,850,.75),
                       (0,60,0,65535,.75),(0,60,0,400,float('nan'))]:
            malformed.append(header+pack('<IBBHd',*values))
        with patch('remontada.scorepack.render_audio') as synth:
            for body in malformed:
                with self.assertRaises(ValueError):
                    render_mix(score_bytes(body))
            synth.assert_not_called()

    def test_pcm24_excerpt_and_fades(self):
        data = encode_notes([note()])
        kwargs = dict(start_ms=10,duration_ms=1100,gain_db=-4.5,fade_in_ms=10,fade_out_ms=35)
        wav = render_mix(data,**kwargs)
        self.assertEqual(wav,render_mix(data,**kwargs))
        with wave.open(BytesIO(wav)) as reader:
            self.assertEqual(reader.getparams()[:4],(2,3,48000,52800))
            channels = np.frombuffer(reader.readframes(52800),dtype='u1').reshape(-1,3)
        padded = np.zeros((len(channels),4),dtype='u1')
        padded[:,1:] = channels
        values = (padded.view('<i4').reshape(-1,2)>>8)/(1<<23)
        expected = render_audio([note()],rate=48000)[480:53280]
        expected *= 10**(-4.5/20)
        expected[:480] *= np.linspace(0,1,480)[:,None]
        expected[-1680:] *= np.linspace(1,0,1680)[:,None]
        self.assertLessEqual(np.max(abs(expected-values)),1.5/(1<<23))
        self.assertGreater(np.max(abs(values)),.1)
        with wave.open(BytesIO(render_mix(data))) as all_notes:
            self.assertEqual(all_notes.getnframes(),144000)

    def test_invalid_edit_is_rejected(self):
        data = encode_notes([note()])
        for kwargs in (dict(start_ms=-1),dict(duration_ms=0),dict(duration_ms=1.5),
                       dict(gain_db=float('nan')),dict(gain_db=24),dict(start_ms=3000),
                       dict(start_ms=1000,duration_ms=2001),dict(fade_in_ms=True),
                       dict(duration_ms=100,fade_in_ms=80,fade_out_ms=21)):
            with self.assertRaises(ValueError):
                render_mix(data,**kwargs)

    @unittest.skipUnless(Path('data/events/18236.json').exists(),'Local Wembley data optional')
    def test_wembley_cut(self):
        notes = score(json.loads(Path('data/events/18236.json').read_text(encoding='utf-8')),5503)
        data = encode_notes(notes)
        self.assertEqual(decode_notes(data),notes)
        self.assertLess(len(data),1500)
        mix = render_mix(data,start_ms=20360,duration_ms=20500,gain_db=-4.5,
                         fade_in_ms=250,fade_out_ms=350)
        with wave.open(BytesIO(mix)) as reader:
            self.assertEqual(reader.getparams()[:4],(2,3,48000,984000))
