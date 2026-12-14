"""Build the two independent public review downloads from an explicit allowlist."""
import argparse
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
from remontada import MessiClip, Packet, pack

ROOT=Path(__file__).resolve().parents[1]
GUIDE="""MESSI 10  /  KAOLY .kao
Extract this folder. Open follow.html locally in an AV1-capable browser.
The fictional 10-second drill uses anonymous IDs. Click a marker, change
the palette, choose Carrier or zoom to 2.6x. Click Mark ball to add anchors.
The pointer is a proximity estimate. An empty pointer means no reliable claim.
Use tactics.html for a smaller view of just the measured positions.
Use the contrast.mp4 example for H.264 playback without an AV1 decoder.

The public .messi clip and instructions are at
https://github.com/gabe-maxxing/remontada-analysis/blob/v0.8.0/docs/MESSI.md
Independent tribute by Gabriel Van Langenhove.
Editing workflow inspired by Compound (https://compound.mov/).
"""


def demo(target,contrast):
    clip=MessiClip.open(ROOT/'examples/drill.messi')
    tactical=MessiClip.open(ROOT/'examples/tactics.messi')
    if not clip.tracks.get('illustrative') or clip.routes!=tactical.routes or tactical.video:
        raise ValueError('Check the public drill and review layer')
    files={'follow.html':clip.review('1.10').encode(),'tactics.html':tactical.review('1.10').encode(),
           'START.txt':GUIDE.encode(),'contrast.mp4':contrast.read_bytes()}
    with ZipFile(target,'x') as out:
        for name,value in files.items():
            entry=ZipInfo('Messi-10/'+name)
            entry.create_system=3
            entry.external_attr=0o100644<<16
            out.writestr(entry,value,compress_type=ZIP_DEFLATED,compresslevel=9)


def lean(target,video):
    base=Packet.open(ROOT/'examples/para-leo.kaog')
    keep=['score.kns','audio.json','credit.json','cues.csv','prompt.txt']
    files={k:base.read(k) for k in keep}
    page=base.read('index.html').replace(b' poster="preview.jpg"',b'')
    if video.read_bytes()[4:8]!=b'ftyp' or b'preview.jpg' in page:
        raise ValueError('Expected the verified AV1 viewing copy and source page')
    files['index.html']=page
    files['para-leo-vertical.mp4']=video.read_bytes()
    needs={k:base.nodes[k]['needs'] for k in keep}
    needs['para-leo-vertical.mp4']=['cues.csv','audio.json']
    needs['index.html']=['para-leo-vertical.mp4','prompt.txt']
    data=pack(files,needs=needs,note='AV1 preview. Use the original H.264 input in Compound.')
    with target.open('xb') as f:
        f.write(data)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    choice=parser.add_mutually_exclusive_group(required=True)
    choice.add_argument('--contrast',type=Path,help='Public simulation contrast export only')
    choice.add_argument('--preview',type=Path,help='Verified AV1 vertical cut for the lean graph')
    args=parser.parse_args()
    if args.contrast:
        demo(args.out,args.contrast)
    else:
        lean(args.out,args.preview)
