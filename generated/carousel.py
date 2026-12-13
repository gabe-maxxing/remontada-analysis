"""Render the independent Wembley case study as a LinkedIn document."""
import json, os, math
from pathlib import Path
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from collections import Counter

events = json.loads(Path('data/events/18236.json').read_text())
goals = [e for e in events if e.get('shot',{}).get('outcome',{}).get('name')=='Goal']
counts = [1+len(g['shot']['freeze_frame']) for g in goals]
assist = next(e for e in events if e['id']==goals[0]['shot']['key_pass_id'])
carry = next(e for e in events if e['type']['name']=='Carry' and assist['id'] in e.get('related_events',[]) and e['player']['id']==assist['player']['id'])
frames = json.loads(Path('examples/tracks.json').read_text())['frames']
hits = Counter(p['id'] for f in frames for p in f['people'])
assert counts==[6,10,13,13] and len(hits)==37 and len(frames)==75
assert round(carry['duration'],2)==3.79 and sum(i<=10 for i in hits.values())==9

credit = json.loads(Path('src/remontada/credit.json').read_text(encoding='utf-8'))
line_credit = credit['role']+' '+credit['name']
path = Path(os.getenv('FONT_DIR','/usr/share/fonts/truetype/open-sans'))
for face,style in [('H','CondBold'),('B','Bold'),('R','Regular'),('X','ExtraBold')]:
    pdfmetrics.registerFont(TTFont(face,str(path/f'OpenSans-{style}.ttf')))
c = Canvas('Wembley.pdf',pagesize=(720,900),pageCompression=1)
c.setTitle('When did Pedro start his run? | Remontada Analysis')
c.setAuthor('Gabriel Van Langenhove')
navy = '#081936'
paper = '#F6F5ED'
blue = '#204CE3'
cyan = '#9AF4EF'
gold = '#FFCF50'
red = '#B82253'
soft = '#BBCDE7'
repo = 'https://github.com/gabe-maxxing/remontada-analysis'
uefa = 'https://www.uefa.com/uefachampionsleague/match/2003352--barcelona-vs-man-utd/'
sb = 'https://github.com/hudl/open-data'
sample = 'https://github.com/roboflow/sports/blob/main/examples/soccer/setup.sh'

def rect(x,y,w,h,fill,r=0):
    c.setFillColor(HexColor(fill))
    c.roundRect(x,900-y-h,w,h,r,fill=1,stroke=0)

def text(x,y,t,z=22,f='R',col=paper,right=False):
    width=pdfmetrics.stringWidth(t,f,z)
    a=x-width if right else x
    assert a>=0 and a+width<=715, (t,a,width)
    c.setFont(f,z)
    c.setFillColor(HexColor(col))
    c.drawString(a,900-y,t)

def line(x,y,u,v,col,width=1,dash=None):
    c.setStrokeColor(HexColor(col))
    c.setLineWidth(width)
    c.setDash(dash or [])
    c.line(x,900-y,u,900-v)
    c.setDash([])

def dot(x,y,r,col):
    c.setFillColor(HexColor(col))
    c.circle(x,900-y,r,fill=1,stroke=0)

def link(url,x,y,w,h):
    c.linkURL(url,(x,900-y-h,x+w,900-y),relative=0,thickness=0)

def start(n,tag,bg=navy,fg=paper):
    rect(0,0,720,900,bg)
    rect(42,33,12,23,blue)
    rect(54,33,12,23,red)
    text(79,51,'REMONTADA ANALYSIS',14,'X',fg)
    text(677,51,tag+'     /     0'+str(n),14,'B',fg,True)
    line(42,75,678,75,fg,0.65)

def finish(kind='data',bg=navy,fg=paper):
    line(42,820,678,820,fg,0.65)
    if kind=='data':
        rect(42,841,137,32,'#FFFFFF',4)
        c.drawImage('assets/statsbomb.png',51,900-867,119,19,mask='auto')
        link(sb,42,841,137,32)
        text(194,863,'OPEN DATA    /    18236',13,'B',fg)
        text(678,863,'WEMBLEY     28 MAY 2011',14,'B',fg,True)
        link(uefa,425,831,255,48)
    else:
        text(42,861,'GABRIEL VAN LANGENHOVE',13,'B',fg)
        text(678,861,line_credit,17,'B',blue,True)
        link(credit['url'],314,831,364,48)
    c.showPage()

def arrow(a,b,col,width):
    x,y=a
    u,v=b
    theta=math.atan2(v-y,u-x)
    line(x,y,u,v,col,width)
    for angle in [theta-.45,theta+.45]:
        line(u,v,u-15*math.cos(angle),v-15*math.sin(angle),col,width)

start(1,'CHAMPIONS LEAGUE FINAL')
text(42,174,'When did Pedro',95,'H')
text(42,267,'start his run?',101,'H',gold)
text(45,318,'FC Barcelona   3–1   Manchester United',25,'B')
rect(42,354,636,332,'#103F53',10)
def xy(p):
    return (79+(p[0]-68)*10.7,366+(p[1]-21)*8.1)
for x,y,u,v in [(120,21,120,59),(102,21,102,59),(114,30,114,50),(114,30,120,30),(114,50,120,50),(120,36,122,36),(122,36,122,44),(122,44,120,44)]:
    line(*xy([x,y]),*xy([u,v]),'#78A2A8',1.6)
dot(*xy([108,40]),2.8,'#78A2A8')
a=xy(carry['location'])
b=xy(assist['location'])
d=xy(assist['pass']['end_location'])
e=xy(goals[0]['location'])
end=xy(goals[0]['shot']['end_location'])
line(*a,*b,cyan,4,[8,6])
dot(*a,6,cyan)
arrow(b,d,gold,5)
dot(*b,8,gold)
arrow(e,end,paper,4)
dot(*e,8,paper)
text(b[0]-18,b[1]-21,'Xavi',21,'B',cyan)
text(d[0]-5,d[1]+35,'Pedro',21,'B',gold)
text(65,652,'26:46 – 26:52     /     BALL ACTIONS',14,'B',soft)
text(42,742,'Xavi’s pass is in the data.',28,'B')
text(42,780,'Pedro’s earlier movement is missing.',25,'R',soft)
finish()

start(2,'THE BUILD-UP',paper,navy)
text(42,163,'Watch Xavi’s carry.',73,'H',navy)
text(42,209,'What was Pedro doing during those 3.79 seconds?',23,'R',navy)
for i,(stamp,head,note) in enumerate([
    ('26:46.24','Xavi receives','Iniesta finds him inside United’s half.'),
    ('26:50.04','Xavi passes','The ball travels to the right of the box.'),
    ('26:51.10','Pedro receives','Here we get a position for Pedro.'),
    ('26:51.99','Pedro scores','Less than a second after receiving the ball.')]):
    y=300+i*111
    if i<3:
        line(180,y-7,180,y+104,blue,3)
    dot(180,y-7,10,red if i==3 else blue)
    text(42,y,stamp,21,'B',navy)
    text(212,y,head,30,'B',navy)
    text(212,y+35,note,19,'R',navy)
rect(42,710,636,78,navy,8)
text(64,742,'An analyst needs the seconds before the pass',21,'B')
text(64,769,'to judge when Pedro started moving.',21,'B')
finish(fg=navy)

start(3,'SHOT SNAPSHOTS')
text(42,160,'Six positions out of 22.',68,'H')
text(44,211,'For the opening goal, the shot record gives us',23)
text(44,245,'Pedro and five other players.',23)
for i,(label,n) in enumerate(zip(['Pedro   1–0','Rooney   1–1','Messi   2–1','Villa   3–1'],counts)):
    y=319+96*i
    text(44,y,label,23,'B',gold if not i else paper)
    text(675,y,str(n)+' / 22',22,'B',gold if not i else paper,True)
    for j in range(22):
        rect(45+j*29,y+16,20,22,(gold if i==0 else cyan) if j<n else '#2A4063',3)
text(44,702,'Each row counts the shooter plus the other',22)
text(44,734,'recorded positions at the instant of the shot.',22)
text(44,780,'None of these snapshots gives a full run.',22,'B',gold)
finish()

start(4,'SEPARATE TEST   /   BUNDESLIGA')
text(42,161,'37 IDs in 3 seconds.',74,'H',cyan)
text(44,211,'I tested YOLO11n and ByteTrack on a different clip.',22)
text(44,246,'Each row shows when one temporary ID appeared.',22)
for j,(person,total) in enumerate(hits.most_common()):
    y=292+j*8.15
    line(46,y,674,y,'#142B49',4)
    for i,frame in enumerate(frames):
        if any(p['id']==person for p in frame['people']):
            rect(46+i*8.37,y-2.5,8.4,5,gold if total<=10 else cyan)
for x,t in [(45,'0 s'),(250,'1 s'),(458,'2 s'),(651,'3 s')]:
    text(x,620,t,15,'B',soft)
text(44,675,'9 IDs appeared in 10 frames or fewer.',25,'B',gold)
text(44,714,'A short track could be a player leaving the frame,',21)
text(44,745,'a false detection or a broken track. I need labels',21)
text(44,776,'to tell those cases apart.',21)
line(42,820,678,820,paper,.65)
text(42,860,'ROBOFLOW SPORTS    /    2e57b9_0.mp4',14,'B')
text(678,860,'75 FRAMES    /    25 FPS',14,'B',paper,True)
link(sample,42,827,400,56)
c.showPage()

start(5,'OPEN QUESTION',paper,navy)
text(42,166,'Would you draw',79,'H',navy)
text(42,247,'that run?',86,'H',blue)
text(43,304,'I’d leave it blank until I could check the video.',24,'B',navy)
text(43,387,'01    /    FOR FOOTBALL ANALYSTS',17,'X',red)
text(43,431,'Which cue marks the start of Pedro’s run?',26,'B',navy)
text(43,471,'His first step, a change of pace or a defender’s turn?',21,'R',navy)
line(42,511,678,511,'#BBC3CF')
text(43,562,'02    /    FOR COMPUTER VISION ENGINEERS',17,'X',red)
text(43,605,'When would you reconnect two tracks?',26,'B',navy)
text(43,645,'What evidence would make you leave the gap open?',21,'R',navy)
rect(42,701,636,91,blue,8)
text(63,735,'KAOLY   /   SOURCE CODE AND SAMPLE TRACKS',15,'B')
text(63,771,'github.com/gabe-maxxing/remontada-analysis',23,'B')
link(repo,42,701,636,91)
finish('repo',fg=navy)
c.save()
