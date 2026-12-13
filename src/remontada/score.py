"""Map completed passes to a reproducible score. Time is musical, not elapsed play."""
from dataclasses import dataclass
from math import hypot, isfinite
import wave
import numpy as np


@dataclass(frozen=True)
class Note:
    """One attack in the melody, with its source recipient and musical time."""
    time: float
    pitch: int
    pan: float
    voice: int
    velocity: float
    recipient: str

    def __post_init__(self):
        if not (isinstance(self.pitch,int) and isfinite(self.time) and self.time >= 0 and 24 <= self.pitch <= 96 and -1 <= self.pan <= 1
                and 0 <= self.velocity <= 1 and isinstance(self.voice, int) and self.voice >= 0):
            raise ValueError('Invalid note timing, pitch, pan, velocity or voice')


# D minor pentatonic. More advanced receptions move up the scale.
SCALE = (50,53,55,57,60,62,65,67,69,72,74,77,79,81,84)
NAMES = {20131:'Xavi',5216:'Iniesta',5203:'Busquets',4324:'Alves',12737:'Villa',
         3958:'Pedro',5506:'Mascherano',20177:'Abidal',5213:'Piqué',20169:'Keita',4891:'Afellay'}


def score(events, player_id, *, bpm=100, names=None):
    """Use ordered StatsBomb events. Exclude every pass with an explicit outcome."""
    if not isfinite(bpm) or not 30 <= bpm <= 240:
        raise ValueError('Expected 30–240 BPM')
    lookup = NAMES if names is None else names
    notes = []
    voices = {}
    previous = None
    beat = 0.0
    for event in events:
        if event.get('player', {}).get('id') != player_id or 'pass' not in event:
            continue
        p = event['pass']
        if 'outcome' in p:
            continue
        receiver = p.get('recipient') or {}
        rid = receiver.get('id')
        if rid is None:
            raise ValueError('Missing pass recipient ID')
        x,y = p['end_location'][:2]
        u,v = event['location'][:2]
        if not (0 <= x <= 120 and 0 <= y <= 80 and 0 <= u <= 120 and 0 <= v <= 80):
            raise ValueError('Expected 120 x 80 pitch coordinates')
        period = event.get('period',1)
        if previous is not None and previous != period:
            beat = (int(beat/4)+1)*4 + 2
        voice = voices.setdefault(rid,len(voices))
        pitch = SCALE[round(x/120*(len(SCALE)-1))]
        strength = min(1.0, .54 + hypot(x-u,y-v)/78 + (.10 if beat%2==0 else 0))
        notes.append(Note(round(.4+beat*60/bpm,6),pitch,(y/40-1)*.84,voice,strength,
                          lookup.get(rid,receiver.get('name',str(rid)))))
        previous = period
        # A short rest every eighth pass, with a lightly swung second eighth.
        beat += (0.56,0.44,0.56,0.44,0.56,0.44,0.5,1.5)[(len(notes)-1)%8]
    if not notes:
        raise ValueError('No completed passes for this player')
    return notes


def render_audio(notes, *, rate=44100, tail=3.0):
    """Return stereo float32 PCM. Plucked strings, damped overtones and stereo echoes."""
    notes = tuple(notes)
    if not notes or not isinstance(rate,int) or rate<16000 or not 0.1 <= tail <= 12:
        raise ValueError('Provide notes, a sample rate >= 16000 and a 0.1–12 second tail')
    samples = round((max(n.time for n in notes)+tail)*rate)
    out = np.zeros((samples,2),dtype=np.float32)
    for n in notes:
        start = round(rate*n.time)
        size = min(samples-start,round(2.85*rate))
        t = np.arange(size,dtype=np.float64)/rate
        freq = 440*2**((n.pitch-69)/12)
        phase = 2*np.pi*freq*t
        tone = np.zeros_like(phase)
        # Each receiver has a stable spectral fingerprint. No samples or voice cloning.
        colour = (n.voice*.61803398875)%1
        for k,amp in enumerate([1,.15+.42*colour,.32*(1-colour),.10,.07*colour,.028],1):
            if k*freq > rate*.46:
                break
            tone += amp*np.sin(k*phase*(1+.00007*k*k))*np.exp(-t*(2.5+.88*(k-1)+colour))
        tone += .18*np.sin(phase*1.003)*np.exp(-1.9*t)
        tone *= np.minimum(1,t/.008)*np.minimum(1,(size/rate-t)/.045)*n.velocity
        angle = (n.pan+1)*np.pi/4
        out[start:start+size] += tone[:,None]*np.array([np.cos(angle),np.sin(angle)])
    for delay, gain in [(.071,.07),(.133,.055),(.45,.13),(.90,.045)]:
        offset = round(delay*rate)
        if offset < samples:
            out[offset:] += out[:-offset,::-1]*gain
    fade = min(round(rate*.24),samples)
    out[-fade:] *= np.linspace(1,0,fade)[:,None]
    return np.tanh(out*1.08)*.92


def write_wav(path, audio, rate=44100):
    """Write stereo PCM from an array produced by render_audio."""
    audio = np.asarray(audio)
    if audio.ndim!=2 or audio.shape[1]!=2 or not len(audio) or not np.isfinite(audio).all():
        raise ValueError('Expected a non-empty, finite stereo array')
    with wave.open(str(path),'wb') as target:
        target.setparams((2,2,rate,0,'NONE','not compressed'))
        target.writeframes((np.clip(audio,-1,1)*32767).round().astype('<i2').tobytes())


def _vlq(n):
    if not 0 <= n < 1<<28:
        raise ValueError('MIDI time delta is out of range')
    data=[n & 127]
    while n>127:
        n >>= 7
        data.insert(0,(n & 127)|128)
    return bytes(data)


def write_midi(path, notes, *, bpm=100, comment=None):
    """Single-track standard MIDI file. Each receiver gets a pitched GM channel."""
    from pathlib import Path
    from struct import pack
    notes=tuple(notes)
    voices=sorted({n.voice for n in notes})
    if not notes or len(voices)>15 or not 30<=bpm<=240:
        raise ValueError('Expected 1–15 voices and 30–240 BPM')
    channels=dict(zip(voices,[n for n in range(16) if n!=9]))
    division=480
    tempo=round(60000000/bpm)
    track=bytearray(b'\x00\xff\x51\x03'+tempo.to_bytes(3,'big'))
    if comment:
        message=comment.encode('latin-1')
        track.extend(b'\x00\xff\x01'+_vlq(len(message))+message)
    for i,channel in enumerate(channels.values()):
        program=[12,11,0,10,24,46,8,14,9,4,25,26,47,45,7][i]
        track.extend([0,192+channel,program])
    changes=[]
    for n in notes:
        tick=round(n.time*division*1000000/tempo)
        ch=channels[n.voice]
        volume=max(1,round(n.velocity*118))
        changes.append((tick,1,bytes([176+ch,10,round((n.pan+1)*63.5)])))
        changes.append((tick,2,bytes([144+ch,n.pitch,volume])))
        changes.append((tick+division//3,0,bytes([128+ch,n.pitch,0])))
    previous=0
    for tick,_,message in sorted(changes):
        track.extend(_vlq(tick-previous)+message)
        previous=tick
    track.extend(b'\x00\xff\x2f\x00')
    header=b'MThd'+pack('>IHHH',6,0,1,division)
    Path(path).write_bytes(header+b'MTrk'+pack('>I',len(track))+track)
