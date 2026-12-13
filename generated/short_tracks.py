"""A post-hoc duration filter on emitted IDs. This is not a tracker accuracy test."""
from collections import Counter
import json
from pathlib import Path
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
import os

frames = json.loads(Path('examples/tracks.json').read_text())['frames']
hits = Counter(p['id'] for f in frames for p in f['people'])
kept = {key for key, n in hits.items() if n > 10}
dropped = sum(n for n in hits.values() if n<=10)
assert (len(hits),len(kept),sum(hits.values()),dropped)==(37,28,1339,50)
print(f'IDs remaining {len(kept)}/{len(hits)} • observations remaining {sum(hits.values())-dropped}/{sum(hits.values())}')

credit = json.loads(Path('src/remontada/credit.json').read_text(encoding='utf-8'))
line_credit = credit['role']+' '+credit['name']
path = Path(os.getenv('FONT_DIR','/usr/share/fonts/truetype/open-sans'))
for face,style in [('H','CondBold'),('B','Bold'),('R','Regular')]:
    pdfmetrics.registerFont(TTFont(face,str(path/f'OpenSans-{style}.ttf')))
c = Canvas('Short-tracks.pdf',pagesize=(720,900),pageCompression=1)
c.setTitle('37 IDs in 3 seconds | Remontada Analysis')
c.setAuthor('Gabriel Van Langenhove')
def text(x,y,t,z=22,f='R',col='#F6F5ED'):
    assert pdfmetrics.stringWidth(t,f,z)+x<=698,(t,z)
    c.setFont(f,z)
    c.setFillColor(HexColor(col))
    c.drawString(x,900-y,t)
def rect(x,y,w,h,fill):
    c.setFillColor(HexColor(fill))
    c.rect(x,900-y-h,w,h,fill=1,stroke=0)
navy='#081936'
cyan='#9AF4EF'
gold='#FFCF50'
rect(0,0,720,900,navy)
rect(42,33,12,23,'#204CE3')
rect(54,33,12,23,'#B82253')
text(79,51,'REMONTADA ANALYSIS     /     BUNDESLIGA SAMPLE',15,'B')
text(42,147,'37 IDs in 3 seconds.',78,'H')
text(45,191,'Each row marks the frames where one ID appeared.',23)
for j,(person,total) in enumerate(hits.most_common()):
    y=228+j*8.15
    rect(46,y,627,5,'#182F50')
    for i,frame in enumerate(frames):
        if any(p['id']==person for p in frame['people']):
            rect(46+i*8.37,y,8.4,5,gold if total<=10 else cyan)
for x,t in [(45,'0 s'),(250,'1 s'),(458,'2 s'),(651,'3 s')]:
    text(x,554,t,15,'B','#BBCDE7')
text(44,614,'9 IDs appeared in 10 frames or fewer.',26,'B',gold)
text(44,657,'Removing those IDs would drop 24% of the IDs',23)
text(44,690,'and 3.7% of the observations (50 of 1,339).',23)
text(44,749,'How many valid tracks would we lose?',28,'B',cyan)
text(44,788,'That takes manual labels to answer.',22)
rect(44,819,628,1,'#BBCDE7')
text(44,849,'YOLO11n + ByteTrack   /   Roboflow Sports   /   2e57b9_0.mp4   /   75 frames at 25 fps',14,'B')
text(44,876,'github.com/gabe-maxxing/remontada-analysis',13,'B')
text(378,876,line_credit,14,'B',cyan)
c.linkURL(credit['url'],(371,14,685,43),relative=0,thickness=0)
c.linkURL('https://github.com/gabe-maxxing/remontada-analysis',(40,14,365,43),relative=0,thickness=0)
c.save()
