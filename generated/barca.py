from pathlib import Path
import json
from PIL import Image, ImageDraw, ImageFont

def extract():
    events = json.loads(Path('data/events/69299.json').read_text())
    attacks = []
    for goal in events:
        if goal.get('shot',{}).get('outcome',{}).get('name') != 'Goal':
            continue
        moves = []
        for e in events:
            if e['possession'] != goal['possession'] or e['index'] > goal['index'] or e['team'] != goal['team']:
                continue
            k = e['type']['name'].lower()
            if k in ('pass','shot','carry'):
                moves.append(dict(id=e['id'],clock='%02d:%02d'%(e['minute'],e['second']),actor=e['player']['name'],kind=k,start=e['location'],end=e[k]['end_location'][:2]))
        attacks.append(moves)
    return attacks

def point(p):
    return (78+9*p[0],262+9*p[1])

def board(moves, index):
    im = Image.new('RGB',(1236,1210),'#091526')
    d = ImageDraw.Draw(im)
    def label(x,y,txt,size,col='white'):
        font = ImageFont.truetype('DejaVuSans-Bold.ttf',size)
        d.text((x,y),txt,font=font,fill=col)
    gold = '#ffcc57'
    label(76,50,'REMONTADA ANALYSIS    ·    EL CLÁSICO    /    29 NOV 2010',25,gold)
    label(72,101,f'Barcelona   {index}–0   Real Madrid',59)
    label(78,198,moves[-1]['clock']+'    /    '+moves[-1]['actor'],28)
    line = '#7baa9e'
    d.rectangle([point((0,0)),point((120,80))],'#0c5046',line,3)
    for x,y,u,v in [(0,18,18,62),(102,18,120,62),(0,30,6,50),(114,30,120,50)]:
        d.rectangle([point((x,y)),point((u,v))],outline=line,width=3)
    d.line([point((60,0)),point((60,80))],line,3)
    d.ellipse([point((50,30)),point((70,50))],outline=line,width=3)
    lastpass = [x for x in moves if x['kind']=='pass'][-1]
    for x in moves:
        col = gold if x==lastpass else 'white' if x['kind']=='shot' else '#50e1ed' if x['kind']=='carry' else '#92aeb7'
        a,b = point(x['start']),point(x['end'])
        d.line([a,b],col,8 if x==lastpass else 5)
        d.circle(a,7,fill=col)
        d.circle(b,6,fill=col)
    label(78,1020,'Laatste pass   /   '+lastpass['actor'],29,gold)
    label(78,1077,'Grijs   pass       Cyaan   met bal       Wit   schot',24)
    label(78,1140,'StatsBomb Open Data    •    69299    /    geregistreerde balacties',19,'#acc4d5')
    logo = Image.open('assets/statsbomb.png').convert('RGBA')
    logo.thumbnail((260,52), Image.Resampling.LANCZOS)
    d.rounded_rectangle((878,1117,1158,1180),radius=6,fill='white')
    im.paste(logo,(888,1128),logo)
    im.save(f'goal-{index}.png')

goals = extract() if Path('data/events/69299.json').exists() else json.loads(Path('goals.json').read_text())
assert len(goals)==5
Path('goals.json').write_text(json.dumps(goals,ensure_ascii=False,indent=2))
for n, moves in enumerate(goals,1):
    board(moves,n)
    print(n,moves[-1]['clock'],sum(x['kind']=='pass' for x in moves))
