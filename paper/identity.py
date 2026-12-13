"""Typeset the preprint and its vector figures from the released measurements."""
import json
import os
from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'paper/identity.pdf'
URL = 'https://github.com/gabe-maxxing/remontada-analysis'
TAG = URL+'/blob/v0.2.0/'
FONT = Path(os.getenv('FONT_DIR','/usr/share/fonts/truetype/open-sans'))
for label,file in [('Text','Regular'),('Bold','Bold'),('Heavy','ExtraBold'),('Em','Italic')]:
    pdfmetrics.registerFont(TTFont(label,str(FONT/f'OpenSans-{file}.ttf')))
pdfmetrics.registerFontFamily('Text',normal='Text',bold='Bold',italic='Em',boldItalic='Bold')


def read(name):
    return json.loads((ROOT/name).read_text(encoding='utf-8'))


validation = read('benchmark/val.json')
training = read('benchmark/train.json')
sample = read('examples/ranking.json')
scores = {r['id']:r for r in sample['tracks']}
points = read('examples/tracks.json')['frames']
credit = read('src/remontada/credit.json')
assert training['model_sha256']==validation['model_sha256']
assert validation['total']['links']['suggested']['tp']==653
W,H = 595,842
navy,blue,teal,muted,rule,pale = '#101F3A','#1849B1','#00726B','#40536C','#BCCADA','#EDF3F9'
gold,mint,white = '#FFCC67','#8CE1CC','#FFFFFF'
c = canvas.Canvas(str(OUT),pagesize=(W,H),invariant=True)
c.setTitle('Beyond track length | Ranking football IDs and linking fragments')
c.setAuthor('Gabriel Van Langenhove')
c.setSubject('Remontada Analysis · Kaoly · SportsMOT controlled replay')


def box(x,y,w,h,fill):
    c.setFillColor(HexColor(fill))
    c.rect(x,H-y-h,w,h,stroke=0,fill=1)


def line(x,y,x2,y2,col=rule,thick=.65):
    c.setLineWidth(thick)
    c.setStrokeColor(HexColor(col))
    c.line(x,H-y,x2,H-y2)


def txt(x,y,s,size=10,font='Text',col=navy,right=False):
    c.setFont(font,size)
    c.setFillColor(HexColor(col))
    (c.drawRightString if right else c.drawString)(x,H-y,str(s))


def link(x,y,label,url,size=9):
    txt(x,y,label,size,'Bold',blue)
    c.linkURL(url,(x,H-y-3,x+pdfmetrics.stringWidth(label,'Bold',size),H-y+size),relative=0,thickness=0)


def para(y,message,x=44,w=507,size=10.4,leading=15.4,bottom=780):
    p=Paragraph(message,ParagraphStyle('copy',fontName='Text',fontSize=size,leading=leading,
                textColor=HexColor(navy),splitLongWords=False))
    _,height=p.wrap(w,H)
    if y+height>bottom:
        raise ValueError(f'Overflow at {y}+{height} > {bottom} near {message[:40]}')
    p.drawOn(c,x,H-y-height)
    return y+height


def page(num,section):
    box(44,31,9,9,blue)
    box(55,31,9,9,'#A71F48')
    txt(74,39,'REMONTADA ANALYSIS    /    KAOLY  .kao',9,'Heavy')
    txt(551,39,section.upper(),9,'Bold',muted,True)
    line(44,52,551,52)
    line(44,792,551,792)
    link(44,811,'github.com/gabe-maxxing/remontada-analysis',URL)
    txt(551,811,f'PREPRINT   /   13 DEC 2026      {num}   /   4',8.4,'Bold',muted,True)


def title(y,s):
    txt(44,y,s,17,'Heavy')


def small(y,s):
    txt(44,y,s,10,'Heavy',teal)


def table(y,heads,rows,cols,best=-1):
    for k,row in enumerate([heads]+rows):
        yy=y+k*23
        if k==0 or k==best:
            box(44,yy,507,23,navy if k==0 else '#DCF5EF')
        for j,(s,x) in enumerate(zip(row,cols,strict=True)):
            txt(x,yy+15.5,s,9.3,'Bold' if k in (0,best) else 'Text',white if k==0 else navy,j!=0)
        if k:
            line(44,yy+23,551,yy+23)


page(1,'01    /    Research question')
txt(44,104,'Beyond track length',35,'Heavy')
txt(44,137,'Ranking football IDs and linking fragments',20,'Bold',blue)
txt(44,165,'Gabriel Van Langenhove   ·   Independent research   ·   Remontada Analysis v0.2.0',10,'Bold')
txt(44,183,'Working paper  /  Not peer reviewed',9,'Text',muted)
small(216,'ABSTRACT')
para(227,"""A football tracker can lose a player and assign a new ID when the player returns.
A length threshold treats two nine-frame tracks alike, even if one is isolated and the other
passes through a cluster. We learn two separate scores from local motion and nearby tracks.
The first ranks IDs by estimated identity consistency. The second proposes connections across
gaps. On 15 held-out SportsMOT football clips with simulated detection errors, the share of
minority observations fell from <b>6.82% to 4.25%</b> at 80% coverage. Proposed links reached
<b>86.20% F1</b>, compared with 81.42% for forward extrapolation. These results concern
offline ranking and endpoint matching under a specified noise process.""",bottom=373)
box(44,380,507,176,navy)
txt(60,405,'SAME COUNT, DIFFERENT EVIDENCE',10,'Heavy',white)
txt(535,405,'BUNDESLIGA    /    25 FPS',9,'Bold',mint,True)
for key,y,col in [('1.24',444,gold),('1.47',483,mint)]:
    txt(60,y+3,'ID '+key,11,'Bold',col)
    row=scores[key]
    txt(534,y+3,format(row['weight'],'.3f'),12,'Bold',col,True)
    for t in range(7,41):
        active=any(p['id']==key for p in points[t]['people'])
        box(128+(t-7)*10,y-6,7,12,col if active else '#344966')
for t in (7,11,15,18,23,26,33,40):
    txt(128+(t-7)*10-2,507,t,8,'Text',white)
e=next(item for item in sample['links'] if (item['source'],item['target'])==('1.24','1.47'))
txt(60,535,'Endpoint link     1.24 to 1.47',10,'Bold',white)
txt(535,535,f"{e['gap']} missing frames     /     score  {e['score']:.3f}",10,'Bold',white,True)
para(568,"""<b>Figure 1.</b> Each coloured block is one observation. The right column gives the track weight.
Within its span, ID 1.24 appears in 9 of 12 frames. ID 1.47 appears in 9 of 18 and has closer
neighbours. Its first point still fits the end of 1.24. The proposed link requires visual review.""",size=9.4,leading=13.7,bottom=626)
title(660,'What the three-second clip can tell us')
para(675,"""On the separate Roboflow Sports sample [4], the pipeline emits 1,339 observations
under 37 IDs. A cutoff of more than ten observations removes nine IDs and 50 observations.
Keeping the 28 highest weights instead retains 1,284 observations, five fewer than the cutoff.
Without verified identities we cannot score either selection here. We use this clip to illustrate
the decision and reserve the labelled replay for evaluation.""",bottom=775)
c.showPage()


page(2,'02    /    Method')
title(90,'Two scores for different decisions')
para(104,"""<b>Data.</b> We use the football subset of the official SportsMOT train and validation splits [1].
Four source-video prefixes supply training clips and five other prefixes supply validation
clips. The split separates source uploads. It cannot guarantee independent players or matches.""",bottom=165)
table(175,['Split','Clips','Frames','Boxes','Outputs','IDs'],
      [['Train','15','11,113','145,228','123,134','1,936'],
       ['Validation','15','9,058','117,115','98,957','1,673']],[52,218,292,381,473,541])
para(258,"""<b>Controlled replay.</b> Each clip starts a fresh ByteTrack instance [2,3] at 25 fps.
We drop each annotated box independently with probability 0.12, shuffle rows within a frame,
and translate each remaining box by independent Gaussian offsets in x and y with standard
deviation 0.06 times its height. Confidence is fixed at 0.9. Only boxes and scores enter the
tracker. A separate row index recovers the source ID for evaluation. We retain all tracker
outputs. We add no spurious detections and use no visual embeddings.""",bottom=367)
small(391,'A    /    WEIGHT OF A SINGLE TRACK')
para(403,"""For ID <i>i</i> let <i>n</i> count observations and <i>m</i> count those belonging to its most frequent
source identity. We fit a logistic regression with <b>m + 1 successes in n + 2 trials</b>.
Smoothing reduces the influence of a perfect observed share on short tracks. Twelve features
describe support, gaps, speed, separation from other IDs and deviation from the path between
the previous and next points. Positions use image width as the unit in both directions. Each
interior residual uses the actual frame intervals. The output is a ranking score.""",bottom=519)
small(540,'B    /    COMPATIBILITY OF TWO ENDPOINTS')
para(552,"""We consider non-overlapping tracks in the same shot with endpoints at most 0.84 seconds
apart. The label is positive if the two endpoints have the same source identity and no
observation of that identity occurs strictly between them. We estimate velocities using up to
six observations on each side of the gap. A second logistic regression combines endpoint
distance, forward, backward and midpoint errors, velocity difference, elapsed time, support
and the strength of the closest alternatives in each direction.""",bottom=663)
para(675,"""<b>Fitting and selection.</b> Newton updates minimise summed binomial loss with penalty
5 times the squared norm of standardised slopes. Intercepts are unpenalised. For each link
method we maximise pooled training F1 over score thresholds. We then freeze the models.
Greedy selection in descending score order permits at most one incoming and one outgoing
link per ID. The system leaves every original observation intact.""",bottom=778)
c.showPage()


page(3,'03    /    Held-out evaluation')
title(90,'Which tracks should we keep?')
para(104,"""For each retained ID, <b>n − m</b> observations belong to identities other than the most frequent
one. We sum these counts and divide by retained observations. To compare rankings at equal
coverage we take 80% of each clip’s observations in track order. We prorate the last track’s
minority count by the fraction retained. The risk is constant within that boundary track.""",bottom=185)
box(44,194,507,184,pale)
txt(57,214,'MINORITY SHARE AT 80% COVERAGE',9.4,'Heavy')
txt(57,231,'Length',9,'Bold',muted)
txt(57,267,'Weight',9,'Bold',teal)
for k in (0,5,10,15):
    y=340-k*6.6
    line(127,y,531,y,rule,.5)
    txt(119,y+3,f'{k}%',8,'Text',muted,True)
items=sorted(validation['clips'].values(),key=lambda d:d['coverage80']['length']['minority_rate'])
for i,item in enumerate(items):
    x=136+i*27.5
    a,b=[340-660*item['coverage80'][method]['minority_rate'] for method in ('length','weight')]
    line(x,a,x,b,'#7A90A8',1.6)
    box(x-3,a-3,6,6,muted)
    c.setFillColor(HexColor(teal))
    c.circle(x,H-b,3.2,fill=1,stroke=0)
    txt(x-4,356,f'{i+1:02}',7.4,'Text',muted)
box(94,225,6,6,muted)
c.setFillColor(HexColor(teal))
c.circle(97,H-264,3,fill=1,stroke=0)
para(388,"""<b>Figure 2.</b> Fifteen validation clips ordered by length-based minority share. The weighted
ranking has lower risk in 13 clips. The pooled difference is −2.57 percentage points.""",size=9.4,leading=13.7,bottom=426)
table(436,['Selection rule','IDs','Coverage','Minority share'],
      [['More than 10 observations','881','97.84%','6.46%'],['Weight, same ID count','881','85.23%','4.44%'],
       ['Length, fixed coverage','—','80.00%','6.82%'],['Weight, fixed coverage','—','80.00%','4.25%']],[52,312,417,541],4)
para(561,"""At the same ID count, weighting retains 84,341 observations versus 96,822 for the cutoff.
This loss of 12,481 observations makes the matched-coverage comparison essential.""",size=9.5,leading=13.8,bottom=599)
title(628,'Which fragments fit together?')
table(647,['Method','TP','FP','FN','Precision','Recall','F1'],
      [['Nearest endpoint','558','200','182','73.61%','75.41%','74.50%'],
       ['Forward motion','631','179','109','77.90%','85.27%','81.42%'],
       ['Learned pair score','653','122','87','84.26%','88.24%','86.20%']],[52,227,269,310,399,474,541],3)
para(748,"""<b>Table.</b> Pooled counts over 15,750 eligible pairs. Among 740 true handovers we recovered 653.
Recall excludes longer gaps and other pairs outside the candidate rule.""",size=9.1,leading=13,bottom=782)
c.showPage()


page(4,'04    /    Interpretation')
title(90,'How stable is the result?')
para(104,"""<b>Source dependence.</b> Several clips come from each upload. We omit each of the five
validation sources in turn and recompute pooled metrics without refitting. The reduction in
minority share spans 2.40–2.69 percentage points. The F1 advantage over forward motion
spans 3.46–5.42 points. These sensitivity ranges cannot establish statistical significance.""",bottom=192)
draws = read('benchmark/sensitivity.json')['draws']
assert len(draws)==5 and draws[0]['total']==validation['total']
vals = []
for draw in draws:
    v=draw['total']
    vals.append(['Primary' if not draw['r'] else 'Repeat '+str(draw['r'])]+
                [format(v['coverage80'][method]['minority_rate'],'.2%') for method in ('length','weight')]+
                [format(v['links'][method]['f1'],'.2%') for method in ('one_way','suggested')])
table(198,['Noise draw','Length risk','Weight risk','Forward F1','Learned F1'],vals,[52,230,328,433,540],1)
para(347,"""<b>Noise dependence.</b> Four additional draws reuse the same validation videos and frozen
coefficients. In this exploratory check, the within-draw change ranges from −2.86 to −2.48
points for minority share and from +4.77 to +7.33 points for link F1 versus forward motion.
Repeated perturbations add no new matches to the sample.""",size=9.6,leading=14,bottom=423)
title(449,'When to withhold a link')
para(463,"""A pure fragment can still be incomplete. An endpoint can be correct even when the rest of
a track contains multiple people. The model produced <b>122 false links</b> in the primary replay.
At crossings, similar motion can support the wrong player. Use the scores to inspect the two
paths and the frames between them before merging. The scores have no independent
probability calibration. Future frames are required, so the procedure runs offline.""",bottom=560)
para(569,"""The replay omits false-positive boxes, detector confidence variation and realistic correlated
occlusion. It leaves out the example pipeline’s field and trail filters. Evaluating a production
system would require real detector outputs, a fresh set of annotated matches and evaluation
of complete trajectories with metrics such as HOTA [5].""",bottom=649)
small(671,'SOURCES AND REPRODUCTION    /    CLICK TO OPEN')
for i,(label,url) in enumerate([
    ('[1]  Cui et al.  SportsMOT. ICCV 2023. Labels used under CC BY-NC 4.0.','https://arxiv.org/abs/2304.05170'),
    ('[2]  Zhang et al.  ByteTrack. ECCV 2022.','https://arxiv.org/abs/2110.06864'),
    ('[3]  Roboflow.  Supervision 0.26.1, ByteTrack implementation.','https://github.com/roboflow/supervision/tree/0.26.1'),
    ('[4]  Roboflow Sports.  Bundesliga sample, 2e57b9_0.mp4.','https://github.com/roboflow/sports/blob/main/examples/soccer/setup.sh'),
    ('[5]  Luiten et al.  HOTA. International Journal of Computer Vision, 2021.','https://doi.org/10.1007/s11263-020-01375-2'),
    ('Protocol, full feature definitions, fitted coefficients and per-clip scores in Kaoly (.kao)',TAG+'benchmark/README.md')
]):
    link(44,690+14*i,label,url,8.5)
link(44,777,credit['role']+' '+credit['name'],credit['url'],8.4)
txt(551,777,'Independent, non-commercial study',8.4,'Text',muted,True)
c.showPage()
c.save()
print(OUT)
