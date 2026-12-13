"""Render a pitch snapshot from local tracks without any source footage."""
from pathlib import Path
import json
import os
from PIL import Image, ImageDraw, ImageFont

source = Path(os.getenv("TRACKS", "examples/tracks.json"))
report = json.loads(source.read_text())
frames = report['frames']
index = int(os.getenv('FRAME',str(len(frames)-1)))
frame = frames[index]
points = [p for p in frame['people'] if p['metres'] is not None]
if not points:
    raise ValueError('Geen veldcoördinaten op dit frame. Controleer PITCH en FRAME.')

image = Image.new("RGB",(1170,908),"#091526")
pen = ImageDraw.Draw(image)

def label(x,y,text,size,color):
    font = ImageFont.truetype('DejaVuSans-Bold.ttf',size)
    pen.text((x,y),text,font=font,fill=color)

def xy(pair):
    return (60+10*pair[0],130+10*pair[1])

label(60,30,"REMONTADA ANALYSIS    /    TRACKING",24,"#ffcc57")
label(60,68,f"Frame {index}    •    {frame['seconds']:.2f} s    •    {len(points)} zichtbare personen",30,"white")
line = '#669484'
pen.rectangle([xy([0,0]),xy([105,68])],fill='#0c5046',outline=line,width=3)
pen.line([xy([52.5,0]),xy([52.5,68])],line,3)
pen.circle(xy([52.5,34]),91.5,outline=line,width=3)
for depth,half_width in [(16.5,20.16),(5.5,9.16)]:
    for left in [0,105-depth]:
        pen.rectangle([xy([left,34-half_width]),xy([left+depth,34+half_width])],outline=line,width=3)
for person in points:
    trail = []
    for past in reversed(frames[max(0,index-15):index+1]):
        match = next((p for p in past['people'] if p['id']==person['id']),None)
        if match is None or match['metres'] is None:
            break
        trail.append(xy(match['metres']))
    if len(trail) > 1:
        pen.line(trail,fill='#ffcc57',width=5)
    pen.circle(trail[0],7,fill='#79efff',outline='white',width=2)
label(60,842,"105 × 68 m    /    Geschatte voetpunten en de laatste 16 frames per ID",22,'#acc4d5')
image.save("pitch.png")
