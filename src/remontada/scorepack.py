"""KNS1 stores the note events for the local Kaoly synthesizer.

Wire order: magic KNS1, then one zlib stream. Its little-endian payload is
note count (u16), dictionary size (u8), entries (u8 voice, u8 UTF-8 length,
name bytes), then records (u32 microsecond delta, u8 pitch, u8 dictionary
index, u16 pan code, f64 velocity). Pan codes 0..800 store the StatsBomb
landing position y in tenths, pan=(y/40-1)*.84. Code 65535 adds an exact
f64 pan after velocity when a position cannot reproduce the original bits.
"""
from io import BytesIO
from struct import Struct
import wave
import zlib

import numpy as np
from .score import Note, render_audio

_MAGIC = b'KNS1'
_HEADER = Struct('<HB')
_RECORD = Struct('<IBBHd')
_EXACT = Struct('<d')
_MAX_NOTES = 1536
_MAX_BYTES = _HEADER.size+255*257+_MAX_NOTES*(_RECORD.size+_EXACT.size)
_MAX_ONSET = 157
_RATE = 48000


def _pan(tenths):
    return (tenths/10/40-1)*.84


def _timing(note, starts):
    if not isinstance(note,Note) or not 0<=note.time<=_MAX_ONSET:
        raise ValueError('Expected notes within 157 seconds')
    tick = round(note.time*1000000)
    if tick/1000000!=note.time or (starts and tick<starts[-1]):
        raise ValueError('Note times must be ordered with microsecond precision')
    # The longest synthesized tone lasts 2.85 s. Bound simultaneous voices.
    if len(starts)>=32 and tick-starts[-32]<2850000:
        raise ValueError('More than 32 overlapping notes')
    starts.append(tick)
    return tick


def encode_notes(notes):
    """Preserve score() values exactly. Bound the total audio and event count."""
    voices = {}
    table,records,starts = bytearray(),bytearray(),[]
    previous = 0
    for note in notes:
        if len(starts)>=_MAX_NOTES:
            raise ValueError('Too many notes')
        tick = _timing(note,starts)
        if type(note.voice)!=int or not 0<=note.voice<=255 or type(note.pitch)!=int:
            raise ValueError('Expected a byte voice and integer pitch')
        if not isinstance(note.recipient,str) or not 1<=len(note.recipient)<=255:
            raise ValueError('Invalid recipient name')
        key = (note.voice,note.recipient)
        if key not in voices:
            name = note.recipient.encode('utf-8')
            if len(voices)>=255 or len(name)>255:
                raise ValueError('Recipient dictionary exceeds byte limits')
            voices[key] = len(voices)
            table.extend((note.voice,len(name)))
            table.extend(name)
        y = round((note.pan/.84+1)*400)
        if not 0<=y<=800 or _EXACT.pack(_pan(y))!=_EXACT.pack(note.pan):
            y = 65535
        records.extend(_RECORD.pack(tick-previous,note.pitch,voices[key],y,note.velocity))
        if y==65535:
            records.extend(_EXACT.pack(note.pan))
        previous = tick
    if not starts:
        raise ValueError('Empty score')
    return _MAGIC+zlib.compress(_HEADER.pack(len(starts),len(voices))+table+records,9)


def decode_notes(data):
    """Read exactly one bounded KNS1 score, verifying its length and checksum."""
    if not isinstance(data,(bytes,bytearray)) or len(data)>_MAX_BYTES+1024 or not data.startswith(_MAGIC):
        raise ValueError('Invalid KNS1 score')
    stream = zlib.decompressobj()
    try:
        raw = stream.decompress(data[len(_MAGIC):],_MAX_BYTES+1)
    except zlib.error as exc:
        raise ValueError('Corrupt KNS1 score') from exc
    if not stream.eof or stream.unused_data or not _HEADER.size<=len(raw)<=_MAX_BYTES:
        raise ValueError('Truncated, oversized or trailing score data')
    count,entries = _HEADER.unpack_from(raw)
    if not 1<=count<=_MAX_NOTES or not 1<=entries<=count:
        raise ValueError('Invalid score counts')
    pos = _HEADER.size
    end = len(raw)-count*_RECORD.size
    voices = []
    for i in range(entries):
        if pos+2>end:
            raise ValueError('Missing voice entry')
        voice,length = raw[pos:pos+2]
        pos += 2
        if not length or pos+length>end:
            raise ValueError('Invalid recipient length')
        voices.append((voice,raw[pos:pos+length].decode('utf-8')))
        pos += length
    if len(set(voices))!=entries:
        raise ValueError('Inconsistent dictionary')
    notes,starts = [],[]
    tick = 0
    for i in range(count):
        if pos+_RECORD.size>len(raw):
            raise ValueError('Missing score record')
        delta,pitch,key,y,velocity = _RECORD.unpack_from(raw,pos)
        pos += _RECORD.size
        if y<=800:
            pan = _pan(y)
        elif y==65535 and pos+_EXACT.size<=len(raw):
            pan = _EXACT.unpack_from(raw,pos)[0]
            pos += _EXACT.size
        else:
            raise ValueError('Invalid pan code')
        tick += delta
        if key>=entries:
            raise ValueError('Unknown voice')
        voice,recipient = voices[key]
        note = Note(tick/1000000,pitch,pan,voice,velocity,recipient)
        _timing(note,starts)
        notes.append(note)
    if pos!=len(raw):
        raise ValueError('Trailing score bytes')
    return notes


def _pcm24(mix):
    # Two disjoint ranges of the same stream give repeatable triangular dither.
    # Work in blocks to avoid allocating a second full-duration float64 mix.
    first,second = np.random.PCG64(42),np.random.PCG64(42)
    second.advance(mix.size)
    # Match the studio export, where the 16-bit listening copy consumes two draws first.
    first.advance(2*mix.size)
    second.advance(2*mix.size)
    a,b = np.random.Generator(first),np.random.Generator(second)
    target = BytesIO()
    scale = 1<<23
    with wave.open(target,'wb') as wav:
        wav.setparams((2,3,_RATE,len(mix),'NONE','not compressed'))
        for start in range(0,len(mix),_RATE):
            values = mix[start:start+_RATE].astype(np.float64)*scale
            values += a.random(values.shape)
            values -= b.random(values.shape)
            pcm = np.rint(values).clip(-scale,scale-1).astype('<i4')
            wav.writeframesraw(pcm.reshape(-1,1).view('u1')[:,:3].tobytes())
    return target.getvalue()


def render_mix(data,*,start_ms=0,duration_ms=None,gain_db=0,fade_in_ms=0,fade_out_ms=0):
    """Render a KNS1 score as stereo 48 kHz, 24-bit PCM WAV. Timings are integer ms."""
    notes = decode_notes(data)
    if type(gain_db) not in (int,float) or not -120<=gain_db<=24:
        raise ValueError('Expected gain from -120 to 24 dB')
    if any(type(t)!=int or not 0<=t<=160000 for t in (start_ms,fade_in_ms,fade_out_ms)):
        raise ValueError('Expected nonnegative integer milliseconds')
    if duration_ms is not None and (type(duration_ms)!=int or not 1<=duration_ms<=160000):
        raise ValueError('Expected positive integer duration')
    samples = round((notes[-1].time+3)*_RATE)
    start,fade_in,fade_out = (t*(_RATE//1000) for t in (start_ms,fade_in_ms,fade_out_ms))
    stop = samples if duration_ms is None else start+duration_ms*(_RATE//1000)
    if not start<stop<=samples or fade_in+fade_out>stop-start:
        raise ValueError('Invalid mix interval or overlapping fades')
    # Render before trimming to retain notes already sounding at the cut.
    mix = render_audio(notes,rate=_RATE,tail=3)[start:stop]
    mix *= 10**(gain_db/20)
    if fade_in:
        mix[:fade_in] *= np.linspace(0,1,fade_in)[:,None]
    if fade_out:
        mix[-fade_out:] *= np.linspace(1,0,fade_out)[:,None]
    if not np.isfinite(mix).all() or np.max(np.abs(mix))>=1:
        raise ValueError('Invalid samples or gain clips the mix')
    return _pcm24(mix)
