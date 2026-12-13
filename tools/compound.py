"""Prepare the vertical input master for the Compound editing prompt.

Read only the public Para Leo sleeve, cues and master audio. No event download,
match video or external editing service is required to reproduce this step.
"""
import json
import math
import subprocess
from bisect import bisect_right
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree
from zipfile import ZipFile

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from remontada import encode, extract_frame, probe, soundtrack
from remontada.tribute import BOLD, CREDIT_LINE, CREDIT_NOTE, INK, ITALIC, MONO, RED, ROYAL, SLATE, arc

ROOT = Path(__file__).resolve().parents[1]
ALBUM = ROOT / 'examples' / 'para-leo'
OUT = ROOT / 'examples' / 'compound'
FPS = 30
START = 20.36
SECONDS = 20.5
SIZE = (1080,1920)
CENTER = (540,885)
RIM = 422
SCALE = 2
CLOSING = 18.1
CHAPTERS = (
    (0, 'Para Leo', 150, 'Messi’s 97 completed passes, set to music.'),
    (5.16, '11 teammates', 117, 'Each receiver has a sound of his own.'),
    (11.16, 'Left or right?', 126, 'Listen for where each pass lands in stereo.'),
    (CLOSING, 'Gràcies, Leo.', 122, 'A tribute by Gabriel Van Langenhove'),
)


def album():
    # The offline player carries public musical cue times, not match timestamps.
    with ZipFile(ROOT / 'downloads' / 'Para-Leo.zip') as archive:
        player = archive.read('Para-Leo/index.html').decode('utf-8')
    notes,_ = json.JSONDecoder().raw_decode(player.split('const notes=',1)[1])
    sleeve = ElementTree.parse(ALBUM/'para-leo.svg').getroot()
    strokes = [e for e in sleeve if e.tag.endswith('}polyline') and e.get('stroke-width')=='8']
    if len(notes)!=97 or len(strokes)!=97 or len(set(n[1] for n in notes))!=11:
        raise ValueError('Expected the 97-note Para Leo album and its 11 voices')
    cues = []
    for (time,name,voice),line in zip(notes,strokes):
        a,b = [math.hypot(x-540,y-724) for x,y in
               (map(float,p.split(',')) for p in line.get('points').split())]
        cues.append((time-START,name,line.get('stroke'),a,b))
    times = [c[0] for c in cues]
    if times!=sorted(times) or bisect_right(times,0)!=51 or abs(times[-1]-17.504)>1e-6:
        raise ValueError('Unexpected musical cue order or timing')
    return cues


@lru_cache(maxsize=32)
def face(name,size):
    return ImageFont.truetype(name,size)


def text(draw,x,y,value,size,color=INK,font=MONO,anchor='ms'):
    f = face(font,size)
    box = draw.textbbox((x,y),value,font=f,anchor=anchor)
    if box[0]<66 or box[2]>1014:
        raise ValueError('Typography outside horizontal margins: '+value)
    draw.text((x,y),value,fill=color,font=f,anchor=anchor)


def print_page(cues):
    # A stationary paper texture keeps the background quiet during the music.
    rng = np.random.default_rng(10)
    grain = rng.normal(0,1.35,(SIZE[1],SIZE[0],1))
    paper = Image.fromarray(np.clip([252,241,217]+grain,0,255).astype('uint8'))
    d = ImageDraw.Draw(paper)
    d.rectangle((95,164,113,204),ROYAL)
    d.rectangle((114,164,132,204),RED)
    text(d,155,196,'REMONTADA',33,INK,BOLD,'ls')
    text(d,985,194,'WEMBLEY   /   28 MAY 2011',27,SLATE,MONO,'rs')
    d.line((95,227,985,227),INK,2)
    d.line((95,1493,985,1493),INK,2)
    text(d,95,1564,'Kaoly',49,INK,BOLD,'ls')
    text(d,237,1564,'.kao',45,RED,MONO,'ls')
    with Image.open(ROOT / 'assets' / 'statsbomb.png') as source:
        logo = source.convert('RGBA').resize((222,36),Image.Resampling.LANCZOS)
    d.rounded_rectangle((517,1515,771,1579),7,'white')
    paper.paste(logo,(533,1529),logo)
    text(d,985,1557,'OPEN DATA',32,SLATE,MONO,'rs')
    text(d,540,1647,CREDIT_LINE+'.',33,SLATE,'DejaVuSans.ttf')
    # Draw the non-moving record grooves at 2x, then progressively ink the
    # last 46 marks using the artwork's exact radial endpoints and colours.
    center = RIM*SCALE
    disc = Image.new('RGBA',(center*2,center*2))
    pen = ImageDraw.Draw(disc)
    def circle(radius,fill=None,line=None,width=1):
        p = radius*SCALE
        pen.ellipse((center-p,center-p,center+p,center+p),fill,line,width*SCALE)
    circle(398,INK)
    for r in range(160,393,11):
        circle(r,line='#223855')
    circle(387,line='#506683',width=2)
    # Copy the original typographic label. The score is a chart, not footage.
    with Image.open(ALBUM/'para-leo.png') as cover:
        label = cover.crop((392,576,688,872)).convert('RGBA')
    mask = Image.new('L',label.size)
    ImageDraw.Draw(mask).ellipse((0,0,295,295),fill=255)
    label.putalpha(mask)
    label = label.resize((304*SCALE,304*SCALE),Image.Resampling.LANCZOS)
    disc.alpha_composite(label,(center-152*SCALE,center-152*SCALE))
    def mark(index,active):
        _,_,color,inner,outer = cues[index]
        if not active:
            color = '#516381'
        def point(radius):
            return arc(center,center,radius*SCALE*1.025,index)
        pen.line([point(inner),point(outer)],fill=color,width=8*SCALE)
        for x,y in (point(inner),point(outer),point(outer+14)):
            r = 4*SCALE
            pen.ellipse((x-r,y-r,x+r,y+r),fill=color)
    for i in range(len(cues)):
        mark(i,i<51)
    return paper,disc,mark


def frames(cues):
    paper,disc,mark = print_page(cues)
    starts = [c[0] for c in cues]
    current = 50
    record = None
    for frame in range(round(SECONDS*FPS)):
        t = frame/FPS
        index = bisect_right(starts,t)-1
        if index!=current or record is None:
            for i in range(current+1,index+1):
                mark(i,True)
            record = disc.resize((RIM*2,RIM*2),Image.Resampling.LANCZOS)
            current = index
        image = paper.copy()
        d = ImageDraw.Draw(image)
        chapter = max(i for i,row in enumerate(CHAPTERS) if t>=row[0])
        _,heading,size,subtitle = CHAPTERS[chapter]
        text(d,540,350 if chapter==2 else 365,heading,size,INK,ITALIC)
        text(d,540,434,subtitle,40,SLATE,'DejaVuSans.ttf')
        image.paste(record,(CENTER[0]-RIM,CENTER[1]-RIM),record)
        start,receiver,color,_,_ = cues[index]
        if index>=51 and t<CLOSING:
            # One marker per actual attack. Never anticipate the next note.
            pulse = math.exp(-8*(t-start))
            x,y = arc(*CENTER,405,index)
            d.line([arc(*CENTER,370,index),(x,y)],fill=RED,width=5)
            r = 10+9*pulse
            d.ellipse((x-r,y-r,x+r,y+r),fill=color,outline=INK,width=4)
        if t>=CLOSING:
            text(d,540,1404,'Para Leo',82,RED,ITALIC)
            text(d,540,1461,'97 PASSES     /     97 NOTES',31,SLATE)
        else:
            title = 'Messi  →  '+receiver if index>=51 else 'Messi at Wembley'
            if d.textlength(title,font=face(BOLD,61))>700:
                raise ValueError('Receiver name overlaps the pass counter')
            text(d,95,1406,title,61,INK,BOLD,'ls')
            count = f'{index+1:02d} / 97' if index>=51 else '52–97'
            text(d,985,1400,count,39,RED,MONO,'rs')
            for i in range(97):
                x = 95+round(i*883/96)
                d.rectangle((x,1437 if i!=index else 1427,x+5,1460),ROYAL if i<=index else '#C1BEB4')
        yield image


def build():
    cues = album()
    OUT.mkdir(parents=True,exist_ok=True)
    target = OUT / 'para-leo-vertical.mp4'
    with TemporaryDirectory(dir=OUT) as work:
        silent = Path(work)/'picture.mp4'
        audio = Path(work)/'audio.wav'
        mixed = Path(work)/target.name
        subprocess.run(['ffmpeg','-nostdin','-v','error','-i',str(ALBUM/'para-leo.mp3'),
            '-af',f'atrim=start={START}:duration={SECONDS},asetpts=PTS-STARTPTS,afade=t=in:st=0:d=0.25,afade=t=out:st=20.15:d=0.35,volume=-4.5dB',
            '-ar','48000','-ac','2','-c:a','pcm_s24le',str(audio)],check=True)
        encode(frames(cues),silent,fps=FPS,crf=15)
        soundtrack(silent,audio,mixed,comment=CREDIT_NOTE)
        info = probe(mixed)
        if (info['width'],info['height'])!=SIZE or info['fps']!=FPS or info['frames']!=SECONDS*FPS:
            raise ValueError('Unexpected picture format')
        streams = json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','a:0',
            '-show_entries','stream=codec_name,channels,sample_rate,duration','-of','json',str(mixed)]))['streams']
        sound = streams[0]
        if (sound['codec_name'],sound['channels'],sound['sample_rate'])!=('aac',2,'48000') or abs(float(sound['duration'])-SECONDS)>1/FPS:
            raise ValueError('Unexpected soundtrack format or length')
        extract_frame(mixed,3.55).resize((540,960),Image.Resampling.LANCZOS).save(OUT/'preview.jpg',quality=92)
        mixed.replace(target)
    return target


if __name__=='__main__':
    print(build())
