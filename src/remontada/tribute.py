"""Two independent graphic scores. No footage, likenesses or recorded samples."""
from functools import lru_cache
import base64
import json
import math
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from bisect import bisect_right
from PIL import Image,ImageDraw,ImageFont
from .score import score,render_audio,write_wav,write_midi
from .media import soundtrack,encode,contact_sheet
from .scene import Scene

CREDIT=json.loads(Path(__file__).with_name('credit.json').read_text(encoding='utf-8'))
CREDIT_LINE=CREDIT['role']+' '+CREDIT['name']
CREDIT_NOTE=CREDIT_LINE+' · '+CREDIT['url']

PAPER='#FCF1D9'
INK='#101F3A'
RED='#A71F48'
ROYAL='#214ABC'
GOLD='#FFCC67'
SEA='#8CE1CC'
SLATE='#475776'
BOLD='DejaVuSansCondensed-Bold.ttf'
MONO='DejaVuSansMono.ttf'
ITALIC='DejaVuSerif-Italic.ttf'
SANS='DejaVuSans.ttf'
COLORS = (SEA,'#FE805F',GOLD,'#95B5FF','#F18EB8','#A8DF6E','#D5C1FC','#E9AE85','#FFEEAB','#54CCD8','#FFF1D8')


def label(scene,x,y,text,size,color=INK,font=BOLD,anchor='start'):
    return scene.text(x,y,text,size,color,ImageFont.truetype(font,size).path,anchor)


def arc(cx,cy,r,index,steps=97):
    a=math.tau*index/steps-math.pi/2
    return (cx+r*math.cos(a),cy+r*math.sin(a))


def ring(scene,cx,cy,r,color,width=1):
    scene.polyline([arc(cx,cy,r,i,256) for i in range(257)],color,width)


def credit(s,logo):
    s.line(58,1261,1022,1261,INK,2)
    s.rect(58,1280,200,46,'white',5).bitmap(68,1288,180,29,logo)
    label(s,282,1311,'OPEN DATA',19,SLATE,MONO)
    label(s,1022,1292,'GABRIEL VAN LANGENHOVE    /    KAOLY',18,SLATE,MONO,'end')
    label(s,1022,1326,CREDIT_LINE,26,INK,BOLD,'end')


def header(s,side,place):
    s.rect(58,48,18,40,ROYAL).rect(76,48,18,40,RED)
    label(s,115,78,'REMONTADA    /    '+side,26)
    label(s,1022,78,place,23,INK,MONO,'end')
    s.line(58,107,1022,107,INK,2)


def cover(notes,logo):
    s=Scene(1080,1350,PAPER)
    header(s,'A','WEMBLEY     28.05.2011')
    label(s,52,244,'Para Leo',144,INK,ITALIC)
    label(s,1022,181,'97 PASES',45,RED,BOLD,'end')
    label(s,1022,230,'97 NOTAS',45,ROYAL,BOLD,'end')
    label(s,60,307,'FC BARCELONA   3 – 1   MANCHESTER UNITED',24,INK,MONO)
    label(s,1022,307,'FINAL  /  CHAMPIONS LEAGUE',21,SLATE,MONO,'end')
    cx,cy=540,724
    s.circle(cx,cy,387,INK)
    for r in range(144,379,11):
        ring(s,cx,cy,r,'#203452',1.25)
    for i,n in enumerate(notes):
        inner=185+24*(n.pan+1)
        outer=263+(n.pitch-50)*3.05
        s.line(*arc(cx,cy,inner,i),*arc(cx,cy,outer,i),COLORS[n.voice%11],8)
        s.circle(*arc(cx,cy,outer+14,i),2+2*n.velocity,COLORS[n.voice%11])
    ring(s,cx,cy,375,'#657394',1.4)
    s.circle(cx,cy,146,RED)
    s.circle(cx,cy,134,ROYAL)
    ring(s,cx,cy,125,GOLD,2.4)
    label(s,cx,cy+43,'10',134,PAPER,BOLD,'middle')
    label(s,cx,cy+82,'L E O',22,GOLD,BOLD,'middle')
    for x,dx in [(60,1),(1020,-1)]:
        for i in range(3):
            s.line(x,cy-11+11*i,x+dx*(42-10*i),cy-11+11*i,RED if i==1 else ROYAL,4)
    label(s,540,1172,'Leo, vos jugás. Yo lo escucho así.',47,INK,ITALIC,'middle')
    label(s,540,1225,'11 COMPAÑEROS   /   11 TIMBRES   /   1 MELODÍA',24,SLATE,MONO,'middle')
    credit(s,logo)
    return s


def assists(events,logo):
    """Compare two assisted goals. Straight segments only join the recorded endpoints."""
    passes = [e for e in events if e.get('player',{}).get('id')==5503 and e.get('pass',{}).get('goal_assist')]
    if len(passes)!=2 or not all(p['pass']['recipient']['id']==12737 for p in passes):
        raise ValueError('Expected two Messi assists to Villa in match 69299')
    s=Scene(1080,1350,PAPER)
    header(s,'B','CAMP NOU     29.11.2010')
    label(s,54,229,'Antes del gol',117,INK,ITALIC)
    label(s,60,304,'FC BARCELONA   5 – 0   REAL MADRID',25,INK,MONO)
    label(s,1020,304,'MESSI   ×   VILLA',25,RED,BOLD,'end')
    s.rect(58,351,964,644,INK,18)
    field='#58718C'
    def pt(p):
        return (90+(p[0]-60)*14.9,371+p[1]*7.55)
    for box in [[60,0,120,80],[102,18,120,62],[114,30,120,50],[120,36,121.3,44]]:
        x,y,u,v=box
        s.polyline([pt(p) for p in [(x,y),(u,y),(u,v),(x,v),(x,y)]],field,2)
    for x,t in [(60,0),(108,math.pi)]:
        a=math.pi/2 if x==60 else math.acos(.6)
        s.polyline([pt((x+10*math.cos(t-a+2*a*i/80),40+10*math.sin(t-a+2*a*i/80))) for i in range(81)],field,2)
        s.circle(*pt((x,40)),4,field)
    for i,p in enumerate(passes):
        color=[GOLD,SEA][i]
        x,y=pt(p['location'])
        u,v=pt(p['pass']['end_location'])
        angle=math.atan2(v-y,u-x)
        s.line(x,y,u,v,color,8)
        for d in (-.48,.48):
            s.line(u,v,u-22*math.cos(angle+d),v-22*math.sin(angle+d),color,6)
        s.circle(x,y,15,color).circle(x,y,7,INK)
        label(s,x-2,y+50,'10',27,color,MONO,'middle')
        label(s,u-4,v-30,'7',26,color,BOLD,'middle')
        yy=451+74*i
        s.circle(163,yy-9,7,color)
        label(s,186,yy,('54:22   /   3–0','57:02   /   4–0')[i],27,color,MONO)
    label(s,140,935,'DOS ASISTENCIAS CON LA IZQUIERDA',23,PAPER,BOLD)
    label(s,60,1081,'Leo, de ese 5–0 me quedo',53,INK,ITALIC)
    label(s,60,1151,'con tus dos pases.',59,RED,ITALIC)
    label(s,60,1220,'DEL 10 AL 7    /    ORIGEN Y DESTINO DE CADA PASE',23,SLATE,MONO)
    credit(s,logo)
    return s


def frames_for(notes,still,seconds,fps):
    """A record sleeve with a musical playhead. No inference of player movement."""
    starts=[n.time for n in notes]
    for i in range(math.ceil(seconds*fps)):
        t=i/fps
        j=bisect_right(starts,t)-1
        if j<0 or t>starts[-1]+1.0:
            yield still
            continue
        im=still.copy()
        draw=ImageDraw.Draw(im)
        n=notes[j]
        color=COLORS[n.voice%11]
        x,y=arc(540,724,387,j)
        draw.line([arc(540,724,361,j),(x,y)],fill=PAPER,width=7)
        draw.ellipse((x-11,y-11,x+11,y+11),fill=RED,outline=PAPER,width=3)
        r=10+round(12*math.exp(-9*(t-n.time)))
        draw.ellipse((540-r,724-r,540+r,724+r),fill=color,outline=INK,width=2)
        draw.rectangle((50,1185,1030,1241),fill=PAPER)
        draw.text((540,1225),f'{j+1:02d} / 97     •     {n.recipient.upper()}',font=_mono(),fill=INK,anchor='ms')
        yield im



@lru_cache(maxsize=1)
def _mono():
    return ImageFont.truetype(MONO,27)


def tribute(data, logo, out, *, video=True):
    """Build the Wembley record and the Clásico print from verified local inputs."""
    data,out=Path(data),Path(out)
    out.mkdir(parents=True,exist_ok=True)
    with Image.open(logo) as source:
        logo=source.convert('RGBA')
    notes=score(json.loads((data/'18236.json').read_text(encoding='utf-8')),5503)
    if len(notes)!=97 or len(set(n.voice for n in notes))!=11:
        raise ValueError('Expected 97 completed passes to 11 teammates in match 18236')
    a=cover(notes,logo)
    b=assists(json.loads((data/'69299.json').read_text(encoding='utf-8')),logo)
    for scene,stem in ((a,'para-leo'),(b,'antes-del-gol')):
        scene.save(out/(stem+'.svg'))
        scene.image(2).resize((1080,1350),Image.Resampling.LANCZOS).save(out/(stem+'.png'))
    audio=render_audio(notes)
    write_midi(out/"para-leo.mid",notes,comment=CREDIT_NOTE)
    with TemporaryDirectory() as work:
        wav=Path(work)/'music.wav'
        write_wav(wav,audio)
        mp3=out/'para-leo.mp3'
        subprocess.run(['ffmpeg','-nostdin','-v','error','-y','-i',str(wav),'-c:a','libmp3lame','-b:a','192k',
                        '-metadata','title=Para Leo','-metadata','artist=Gabriel Van Langenhove',
                        '-metadata','comment='+CREDIT_NOTE,str(mp3)],check=True)
        if video:
            silent=Path(work)/'silent.mp4'
            fps=30
            with Image.open(out/'para-leo.png') as still:
                encode(frames_for(notes,still.convert('RGB'),len(audio)/44100,fps),silent,fps=fps)
            soundtrack(silent,wav,out/'para-leo.mp4',overwrite=True,comment=CREDIT_NOTE)
            contact_sheet(out/'para-leo.mp4').save(out/'review.jpg',quality=92)
    make_player(out,notes)
    return out


def make_player(out,notes):
    def uri(file,mime):
        return 'data:'+mime+';base64,'+base64.b64encode((out/file).read_bytes()).decode('ascii')
    template=Path(__file__).with_name('player.html').read_text(encoding='utf-8')
    for key,value in CREDIT.items():
        template=template.replace('@@CREDIT_'+key.upper()+'@@',value)
    data=json.dumps([[n.time,n.recipient,n.voice] for n in notes]).replace('<',r'\u003c')
    template=template.replace('@@NOTES@@',data).replace('@@AUDIO@@',uri('para-leo.mp3','audio/mpeg'))
    template=template.replace('@@FRONT@@',uri('para-leo.png','image/png')).replace('@@BACK@@',uri('antes-del-gol.png','image/png'))
    (out/'index.html').write_text(template,encoding='utf-8')
