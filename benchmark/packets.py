"""Build the public delivery example and measure complete wire sizes, not ratios of projections."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import tempfile
from zipfile import ZipFile
from io import BytesIO
import wave
import zlib

from remontada import Packet, pack, score, render_mix, encode_notes, decode_notes, compact_video, crow_message
from remontada.delivery import _restore
from remontada.hybrid import hybrid_ids

ROOT=Path(__file__).resolve().parents[1]
EX=ROOT/'examples'
CUT=EX/'compound'
MIX=dict(start_ms=20360,duration_ms=20500,gain_db=-4.5,fade_in_ms=250,fade_out_ms=350)
NOTE='The 97 notes are ready. The 46 cues are in sync.'
NEEDS={
    'score.kns':['credit.json'],
    'audio.json':['score.kns'],
    'cues.csv':['score.kns'],
    'para-leo-vertical.mp4':['cues.csv','audio.json'],
    'preview.jpg':['para-leo-vertical.mp4'],
    'index.html':['preview.jpg','prompt.txt','para-leo-vertical.mp4'],
    'Compound-brief.pdf':['cues.csv','prompt.txt'],
    'HANDOFF.md':['index.html','Compound-brief.pdf','audio.json'],
}


def measure(raw,output):
    return dict(before=raw,after=output,saved_pct=round(100*(1-output/raw),2))


def studio():
    events=ROOT/'data/events/18236.json'
    if not events.exists():
        return (EX/'score.kns').read_bytes()
    raw=events.read_bytes()
    if sha256(raw).hexdigest()!='46cb026b71cf211098e05f731593f0da9af85cdd012d44990c50e4412763379a':
        raise ValueError('Unexpected Wembley input')
    notes=score(json.loads(raw),5503)
    encoded=encode_notes(notes)
    if decode_notes(encoded)!=notes or len(notes)!=97:
        raise ValueError('Score changed')
    return encoded


def run(out,work):
    out.mkdir(parents=True,exist_ok=True)
    stats={}
    for name,p in [('vertical',CUT/'para-leo-vertical.mp4'),('album',ROOT/'downloads/para-leo.mp4')]:
        stats[name]=compact_video(p,work/(name+'.mp4'))
    keep=['prompt.txt','cues.csv','index.html','preview.jpg','HANDOFF.md','Compound-brief.pdf']
    files={k:(CUT/k).read_bytes() for k in keep}
    files['score.kns']=studio()
    files['audio.json']=json.dumps(MIX,sort_keys=True).encode()
    files['credit.json']=(ROOT/'src/remontada/credit.json').read_bytes()
    files['para-leo-vertical.mp4']=(work/'vertical.mp4').read_bytes()
    note=crow_message(NOTE)
    delivery=pack(files,needs=NEEDS,note=note)
    packet=Packet(delivery)
    if any(packet.read(name)!=value for name,value in files.items()):
        raise ValueError('Round trip failed')
    pcm=_restore(packet)
    if pcm!=render_mix(files['score.kns'],**MIX):
        raise ValueError('Mix changed')
    with wave.open(BytesIO(pcm),'rb') as wav:
        if (wav.getnframes(),wav.getframerate(),wav.getnchannels(),wav.getsampwidth())!=(984000,48000,2,3):
            raise ValueError('Unexpected stereo format')
    source=ROOT/'downloads/Para-Leo-Compound.zip'
    with ZipFile(source) as original:
        for name in keep:
            if original.read('Para-Leo-Compound/'+name)!=files[name]:
                raise ValueError('Rebuild using the same kit contents')
    stats['studio_pcm_sha256']=sha256(pcm[44:]).hexdigest()
    stats['kit']=measure(source.stat().st_size,len(delivery))
    stats['kit']['sha256']=sha256(delivery).hexdigest()
    stats['score_and_settings_vs_studio_wav']=measure(len(pcm),len(files['score.kns'])+len(files['audio.json']))
    stats['status_utf8']=measure(len(NOTE.encode()),len(note.encode()))
    audio=packet.send(['audio.json'])
    if _restore(Packet(audio))!=pcm:
        raise ValueError('Audio route changed')
    stats['audio_route_bytes']=len(audio)
    # The receiver already owns the video and the first brief. Only wording changes.
    revised=dict(files)
    revised['prompt.txt']+=b'Check the last 72 frames before delivery.\n'
    delta=pack(revised,needs=NEEDS,note=note,base=packet)
    restored=Packet(delta,base=packet)
    if any(restored.read(n)!=b for n,b in revised.items()):
        raise ValueError('Delta lost changes')
    stats['one_prompt_change']=measure(len(pack(revised,needs=NEEDS,note=note)),len(delta))
    tracks=(EX/'tracks.json').read_bytes()
    stages={'tracks.json':tracks,'hybrid.json':json.dumps(hybrid_ids(json.loads(tracks)),indent=2).encode(),
            'model.json':(ROOT/'src/remontada/recall.json').read_bytes(),
            'benchmark.json':(ROOT/'benchmark/recall_val.json').read_bytes()}
    for key,value in stages.items():
        check=pack({key:value})
        if Packet(check).read(key)!=value:
            raise ValueError('Lossless data changed')
        stats[key]=dict(measure(len(value),len(check)),zlib_bytes=len(zlib.compress(value,9)))
    (out/'score.kns').write_bytes(files['score.kns'])
    (out/'para-leo.kaog').write_bytes(delivery)
    (out/'audio.kaog').write_bytes(audio)
    (out/'graph.html').write_text(packet.graph_html(),encoding='utf-8')
    (out/'compression.json').write_text(json.dumps(stats,indent=2)+'\n')
    return stats


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    dest=parser.parse_args().out
    if dest.exists():
        parser.error('Choose a new output directory')
    with tempfile.TemporaryDirectory() as work:
        print(json.dumps(run(dest,Path(work)),indent=2))
