"""A reproducible, invented 10-second possession drill for local video tests.

Positions come from the simulation. The boxes are renderer footprints, not
detector output. The single continuous pan never changes shot or ID space.
"""
from functools import lru_cache
from math import cos, sin, hypot, pi
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from remontada.media import encode

WIDTH, HEIGHT, FPS, FRAMES = 960,540,25,250
S = 2
# Start positions, running velocities and amplitudes of curved runs in metres.
RUNS = {
    2:(23,8,2.4,.15,1,-1.2), 3:(25,37,2.1,-.1,-1,1.8),
    4:(33,13,2.6,.5,-1,1.5), 5:(28,23,2.45,.3,.8,-1),
    6:(36,40,2.1,-.1,1,-1.2), 7:(46,7,3.8,.1,.8,1.2),
    8:(44,17,2.75,.2,1.6,2.3), 9:(54,31,2.9,-.3,-1.2,-2.5),
    10:(34,30,3.35,-.3,1.3,-.4), 11:(52,42,3.1,-.7,.6,1.6),
    12:(54,5,3.5,.5,.5,1.4), 13:(57,13,3.6,.5,-.4,1.9),
    14:(59,23,3.0,.4,.7,-.8), 15:(59,34,3.2,-.25,-.6,.3),
    16:(55,43,3.6,-.4,-1.4,-.9), 17:(47,27,3.3,.15,-1.9,-.3),
    18:(49,14,2.8,.15,-1,-1.2), 19:(42,37,3.4,-.65,-1,-1.5),
    20:(39,22,2.6,.05,1.6,-1.4), 21:(32,32,1.7,-.65,.6,.7),
    22:(35,8,2.2,-.2,1.8,1.8), 23:(26,27,2.5,-.5,.9,1.8)
}
PASSES = ((40,66,10,8),(112,142,8,9),(187,211,9,11))


def _run(i,t):
    x,y,v,w,a,b = RUNS[i]
    return x+v*t+a*sin(t*.71+i),y+w*t+b*sin(t*.61+i*.3)


def _ball(n):
    def foot(i,k):
        x,y = _run(i,k/FPS)
        return x+.255+.045*sin(k*.38),y+.08
    for start,end,a,b in PASSES:
        if n<start:
            return foot(a,n)
        if n<=end:
            # Decelerate slightly on the turf and meet the receiver in stride.
            u = (n-start)/(end-start)
            u += .12*u*(1-u)
            x,y = foot(a,start)
            z,w = foot(b,end)
            return x+(z-x)*u,y+(w-y)*u
    return foot(PASSES[-1][-1],n)


def _depth(y):
    return 1/(1.125-.005*y)


def _project(x,y):
    k = _depth(y)
    return 1040+(x-52.5)*16.4*k,57+y*9.1*k


def _offset(t):
    return round(S*(_project(42+3.38*t+1.6*sin(.62*t),25)[0]-WIDTH/2))/S


def _pixel(point,t):
    x,y = _project(*point)
    return [round(x-_offset(t),2),round(y,2)]


def drill():
    """Return ground truth plus deliberate missing measurements for a pan."""
    frames = []
    for n in range(FRAMES):
        t = n/FPS
        people = []
        for i in RUNS:
            x,y = _run(i,t)
            u,v = _pixel((x,y),t)
            h = round(34*_depth(y))
            w = round(h*.31)
            if not (w<=u<WIDTH-w and h<=v<HEIGHT-2) or (i==17 and 73<=n<82):
                continue
            team = 'A' if i<=11 else 'B' if i<=22 else None
            people.append(dict(id='1.'+str(i),xy=[u,v],metres=[round(x,3),round(y,3)],
                               confidence=.98,team=team,team_confidence=.95 if team else 0,
                               box=[round(u)-w,round(v)-h,round(u)+w,round(v)]))
        people.sort(key=lambda p:p['xy'][1])
        ball = dict(status='missing',xy=None)
        candidates = []
        if not 155<=n<163:
            u,v = _pixel(_ball(n),t)
            v = round(v-3.1,2)
            candidates.append([u-3,v-3,u+3,v+3])
            ball = dict(status='observed',xy=[u,v])
        frames.append(dict(frame=n,seconds=t,shot=1,people=people,ball=ball,ball_candidates=candidates,
                           camera=[_offset(0)-_offset(t),0]))
    return dict(width=WIDTH,height=HEIGHT,fps=FPS,illustrative=True,simulated=True,shots=1,frames=frames)


@lru_cache(maxsize=12)
def _font(size,bold=False):
    return ImageFont.truetype('DejaVuSans-Bold.ttf' if bold else 'DejaVuSansMono.ttf',size*S)


def _ground():
    # Project into a stationary panoramic texture once. The camera moves over it.
    w,h = 2200*S,HEIGHT*S
    rng = np.random.default_rng(4307)
    image = Image.new('RGB',(w,h),'#143b35')
    d = ImageDraw.Draw(image)
    def pos(x,y):
        u,v = _project(x,y)
        return round(u*S),round(v*S)
    def stroke(points,width=1.6,color='#e1e9d8'):
        d.line([pos(x,y) for x,y in points],fill=color,width=round(width*S),joint='curve')
    for k in range(-2,17):
        x = k*7.5
        d.polygon([pos(x,-3),pos(x+7.5,-3),pos(x+7.5,50),pos(x,50)],
                  fill='#419257' if k%2 else '#3a8851')
    # Fine, fixed turf variation with alternating mower tracks.
    turf = np.asarray(image).astype('int16')
    noise = rng.normal(0,3.8,(h,w)).astype('int16')
    ridges = rng.normal(0,1.3,(h,1)).astype('int16')
    turf += (noise+ridges)[:,:,None]
    image = Image.fromarray(np.clip(turf,0,255).astype('uint8'))
    d = ImageDraw.Draw(image)
    for k in range(12000):
        x,y = int(rng.integers(30,w)),int(rng.integers(64,h))
        color = rng.choice(['#518f52','#4b9157','#3e804b','#458952'])
        d.line([(x,y),(x+1,y-2)],str(color),1)
    stroke([(0,50),(0,0),(105,0),(105,50)])
    stroke([(52.5,0),(52.5,53)])
    def arc(x,y,r,start=0,end=2*pi):
        stroke([(x+r*cos(a),y+r*sin(a)) for a in np.linspace(start,end,121)])
    arc(52.5,34,9.15)
    for side,sign in [(0,1),(105,-1)]:
        for x,y in [(16.5,20.16),(5.5,9.16)]:
            stroke([(side,34-y),(side+x*sign,34-y),(side+x*sign,34+y),(side,34+y)])
        arc(side,0,1,0 if sign==1 else pi/2,pi/2 if sign==1 else pi)
        a = 0 if sign==1 else pi
        arc(side+11*sign,34,9.15,a-.926,a+.926)
        for i in range(15):
            y = 30.34+7.32*i/14
            x0,y0 = pos(side,y)
            x1,y1 = pos(side-2*sign,y)
            d.line([(x0,y0-42*S),(x1,y1-42*S),(x1,y1)],'#dfebe2',1)
        x0,y0 = pos(side,30.34)
        x1,y1 = pos(side,37.66)
        d.line([(x0,y0),(x0,y0-42*S),(x1,y1-42*S),(x1,y1)],'#ffffff',4*S)
    for x in [11,52.5,94]:
        u,v = pos(x,34)
        d.ellipse((u-4,v-4,u+4,v+4),'#f4f3e5')
    # Training ground perimeter, crowd and independent studio signage.
    d.rectangle((0,0,w,30*S),'#182d3c')
    for row in range(4):
        for i in range(320):
            x = i*7*S+int(rng.integers(0,7))
            y = (row*6+1)*S+int(rng.integers(0,4))
            d.rounded_rectangle((x,y,x+8,y+7),2,fill=str(rng.choice(['#445d69','#344a5a','#213b4f','#2b4956','#b0aaa3'])))
    d.rectangle((0,25*S,w,45*S),'#0c2531')
    d.rectangle((0,45*S,w,47*S),'#d0d5c6')
    for i in range(11):
        x = 225*i*S
        color = '#6fefce' if i%2 else '#ffe3ad'
        d.text((x+12*S,35*S),'K A O L Y   /   .kao' if i%2 else 'R E M O N T A D A',
               font=_font(11,True),anchor='lm',fill=color)
        d.line([(x,27*S),(x,43*S)],'#517682',2)
    return image


def _player(d,p,t):
    # Anonymous, stylised figures with opposed arm and leg swing.
    i = int(p['id'].split('.')[-1])
    x,y = p['xy']
    h = p['box'][3]-p['box'][1]
    phase = (t*(2.25+.08*(i%4))+.37*i)*2*pi
    stride = sin(phase)
    bounce = .022*abs(stride)
    shirt,light,shorts = {
        'A':('#087942','#31ad69','#f4f1de'),
        'B':('#bb3541','#ef5361','#172636'),
        None:('#eab94f','#f3d982','#233346')
    }[p['team']]
    skin = ('#d4a47b','#84573c','#ad7c55','#e0bc99')[i%4]
    hair = ('#2f211e','#311b14','#543728')[i%3]
    scale = h*S
    def at(a,b):
        return round(x*S+scale*a),round(y*S-scale*b)
    def poly(points,col):
        d.polygon([at(a,b) for a,b in points],col)
    def line(points,width,col):
        d.line([at(a,b) for a,b in points],col,max(1,round(scale*width)),joint='curve')
    def oval(a,b,w,h,col):
        d.ellipse([at(a-w,b+h),at(a+w,b-h)],col)
    for side in (-1,1):
        reach = side*stride
        lift = max(0,side*cos(phase))*.12
        knee = (.09*side+.078+.068*reach,.26+lift*.56)
        ankle = (.074*side+.15*reach,.055+lift)
        line([(.06*side,.49),knee,ankle],.083,skin)
        line([(.06*side,.49),(.07*side+knee[0]*.5,.345+lift*.24)],.145,shorts)
        line([(knee[0]*.62+ankle[0]*.38,.19+lift*.8),ankle],.082,shirt)
        line([ankle,(ankle[0]+.102,ankle[1]-.02)],.061,'#101d27')
        line([(ankle[0]+.058,ankle[1]-.02),(ankle[0]+.103,ankle[1]-.02)],.031,'#ffecb6')
        elbow = (side*.18-.05*reach,.594+bounce)
        hand = (elbow[0]+.083-.093*reach,.51+bounce-.075*reach)
        line([(.1*side,.774+bounce),elbow,hand],.071,skin)
        line([(.105*side,.775+bounce),elbow],.093,shirt)
    poly([(-.128,.48+bounce),(-.13,.77+bounce),(.03,.833+bounce),(.17,.781+bounce),(.116,.47+bounce)],shirt)
    poly([(-.128,.48+bounce),(-.13,.766+bounce),(-.067,.798+bounce),(-.072,.48+bounce)],light)
    line([(-.115,.76+bounce),(.03,.812+bounce),(.167,.759+bounce)],.027,'#f5edd6')
    line([(-.024,.67+bounce),(.065,.67+bounce)],.022,'#fdf9e8')
    oval(.044,.887+bounce,.088,.106,skin)
    oval(.026,.931+bounce,.091,.073,hair)


def _image(ground,f):
    t = f['seconds']
    x0 = round(_offset(t)*S)
    image = ground.crop((x0,0,x0+WIDTH*S,HEIGHT*S))
    d = ImageDraw.Draw(image,'RGBA')
    for p in f['people']:
        x,y = p['xy']
        h = p['box'][3]-p['box'][1]
        d.ellipse(((x-.3*h)*S,(y-.063*h)*S,(x+.31*h)*S,(y+.047*h)*S),(8,27,24,89))
        d.polygon([(x*S,y*S),((x-.65*h)*S,(y+.3*h)*S),((x-.48*h)*S,(y+.34*h)*S),((x+.08*h)*S,y*S)],(8,27,24,47))
    for p in f['people']:
        _player(d,p,t)
    if f['ball']['xy'] is not None:
        x,y = (round(k*S) for k in f['ball']['xy'])
        d.ellipse((x-10,y+3,x+4,y+11),(7,19,15,93))
        d.ellipse((x-7,y-7,x+7,y+7),'#fffdf4','#102635',2)
        d.ellipse((x-2,y-2,x+2,y+2),'#193341')
    # A permanent simulation label keeps extracted frames self-describing.
    d.rounded_rectangle((32,28,482,96),radius=10,fill='#0a1a29')
    d.rounded_rectangle((44,40,82,84),radius=5,fill='#8ae9c8')
    d.polygon([(54,74),(73,49),(73,74)],fill='#0b2333')
    d.text((99,62),'DRILL',font=_font(13,True),fill='#e5fffa',anchor='lm')
    d.text((220,62),'SIMULATED',font=_font(11),fill='#93e7da',anchor='lm')
    d.text((460,62),f'{t:05.2f}',font=_font(12),fill='#fdf2d5',anchor='rm')
    return image.resize((WIDTH,HEIGHT),Image.Resampling.LANCZOS)


def render(path):
    """Render the same data as drill() to a new silent local H.264 MP4 file."""
    report = drill()
    ground = _ground()
    return encode((_image(ground,f) for f in report['frames']),Path(path),fps=FPS,crf=15)
