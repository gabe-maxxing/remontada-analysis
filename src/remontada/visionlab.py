"""Compare ground passes on a supplied pitch snapshot. This is a toy simulator."""
from math import exp, hypot, sqrt
import numpy as np

MODEL = 'visionlab-ground-pass-v1'
CAVEAT = 'Illustrative simulation. Completion shares depend on model assumptions. Intervals describe sampling uncertainty only.'


def demo_snapshot():
    """Fictional players in metres, attacking towards (105,34)."""
    return dict(illustrative=True,origin=[63,34],chosen='A',
                teammates=[dict(id='A',xy=[86,34],velocity=[1,0]),
                           dict(id='B',xy=[81,20],velocity=[.8,-1]),
                           dict(id='C',xy=[74,47],velocity=[1,.5])],
                opponents=[dict(id='D1',xy=[75,36.4],velocity=[0,2.3]),
                           dict(id='D2',xy=[76,18],velocity=[1,1]),
                           dict(id='D3',xy=[80,48],velocity=[-1.5,0])])


def _pair(x,name):
    if (not isinstance(x,(list,tuple)) or len(x)!=2 or
            not all(type(v) in (float,int) and -1e6<=v<=1e6 for v in x)):
        raise ValueError('Expected two finite numbers for '+name)
    return list(x)


def _pitch(xy):
    if not (0<=xy[0]<=105 and 0<=xy[1]<=68):
        raise ValueError('Position outside the 105 by 68 metre pitch')
    return xy


def _scene(snapshot,delay,offsets):
    if not isinstance(snapshot,dict) or not isinstance(offsets,dict):
        raise ValueError('Expected a snapshot and a mapping of defender offsets')
    if type(delay) not in (int,float) or not -2<=delay<=2:
        raise ValueError('Pass timing must be between -2 and +2 seconds')
    origin = _pitch(_pair(snapshot.get('origin'),'origin'))
    ids = set()
    def players(group,limit):
        rows = snapshot.get(group)
        if not isinstance(rows,list) or len(rows)>limit:
            raise ValueError('Invalid player list for '+group)
        result = []
        for row in rows:
            key = row.get('id') if isinstance(row,dict) else None
            if not isinstance(key,str) or not key.strip() or key in ids:
                raise ValueError('Use distinct, nonempty string IDs')
            ids.add(key)
            xy = _pitch(_pair(row.get('xy'),'xy'))
            velocity = _pair(row.get('velocity',[0,0]),'velocity')
            offset = _pair(offsets.get(key,[0,0]),'offset')
            moved = _pitch([p+delay*v+d for p,v,d in zip(xy,velocity,offset)])
            if group=='teammates' and hypot(moved[0]-origin[0],moved[1]-origin[1])<1e-6:
                raise ValueError('Receiver coincides with the ball')
            result.append(dict(id=key,xy=moved,velocity=velocity))
        return sorted(result,key=lambda p:p['id'])
    mates = players('teammates',10)
    if snapshot.get('chosen') not in [p['id'] for p in mates]:
        raise ValueError('Chosen pass must name a teammate')
    opponents = players('opponents',11)
    if set(offsets)-{p['id'] for p in opponents}:
        raise ValueError('Offset must name an opponent')
    return origin,mates,opponents


def _reach(along,across,length,speed,run,reaction):
    """Minimum distance to a moving ball minus the defender's expanding radius."""
    # The static and linear radii form an upper envelope. Minimise each branch
    # over the segment, including both endpoints, then take the lower margin.
    nearest = np.clip(along,0,length)
    clearance = np.hypot(nearest-along,across)
    projected = np.clip(along+across*run/np.sqrt(speed**2-run**2),0,length)
    moving = np.hypot(projected-along,across)-run*(projected/speed-reaction)
    return clearance,np.minimum(clearance,moving)-.7


def _interval(p,n):
    # Wilson interval for the simulator's success fraction, even at 0 and 1.
    z = 1.959963984540054
    scale = 1+z*z/n
    centre = (p+z*z/(2*n))/scale
    half = z*sqrt((p*(1-p)+z*z/(4*n))/n)/scale
    return [0.0 if p==0 else centre-half,1.0 if p==1 else centre+half]


def _option(origin,mate,opponents,chosen,draws):
    speed,errors,defenders = draws
    x,y = mate['xy']
    dx,dy = x-origin[0],y-origin[1]
    length = hypot(dx,dy)
    ex,ey = errors*(.15+.018*length)
    sx,sy = dx+ex,dy+ey
    flight = np.hypot(sx,sy)
    ux,uy = sx/np.maximum(flight,1e-12),sy/np.maximum(flight,1e-12)
    controlled = ((np.hypot(ex,ey)<=1.75) & (x+ex>=0) & (x+ex<=105)
                  & (y+ey>=0) & (y+ey<=68))
    blocked = np.zeros(len(speed),dtype=bool)
    risks = []
    for defender,(run,reaction) in zip(opponents,defenders,strict=True):
        a,b = defender['xy'][0]-origin[0],defender['xy'][1]-origin[1]
        close,margin = _reach((a*dx+b*dy)/length,abs(a*dy-b*dx)/length,length,18.,5.5,.30)
        risks.append((float(margin),defender['id'],float(close)))
        _,sample = _reach(a*ux+b*uy,np.abs(a*uy-b*ux),flight,speed,run,reaction)
        blocked |= sample<=0
    margin,nearest,_ = min(risks,default=(None,None,None))
    clearance = min((d for _,_,d in risks),default=None)
    completed = int(np.count_nonzero(controlled & ~blocked))
    p = completed/len(speed)
    threat = exp(-hypot(105-x,34-y)/23)*(1-.4*abs(34-y)/34)
    score = p*(.35+.45*threat+.20*min(1,max(0,dx)/35))
    return dict(id=mate['id'],xy=mate['xy'],chosen=mate['id']==chosen,
                distance=length,progress=dx,flight_time=length/18,lane_clearance=clearance,
                reach_margin=margin,interceptor=nearest,threat=threat,score=score,
                completed=completed,probability=p,interval=_interval(p,len(speed)))


def analyse(snapshot,*,trials=2000,seed=10,delay=0,defender_offsets=None):
    """Compare every receiver using the same random conditions in each trial."""
    if type(trials)!=int or not 1<=trials<=100000:
        raise ValueError('Expected 1 to 100000 trials per receiver')
    if type(seed)!=int or not 0<=seed<=2**53-1:
        raise ValueError('Expected a nonnegative seed up to 2**53-1')
    offsets = {} if defender_offsets is None else defender_offsets
    origin,mates,opponents = _scene(snapshot,delay,offsets)
    chosen = snapshot['chosen']
    rng = np.random.Generator(np.random.PCG64(seed))
    speed = rng.uniform(14,22,trials)
    errors = rng.standard_normal((2,trials))
    defenders = [(rng.uniform(4,7,trials),rng.uniform(.15,.45,trials)) for d in opponents]
    rows = [_option(origin,t,opponents,chosen,(speed,errors,defenders)) for t in mates]
    rows.sort(key=lambda t:(-t['score'],t['id']))
    for rank,row in enumerate(rows,1):
        row['rank'] = rank
    best,actual = rows[0],next(r for r in rows if r['chosen'])
    tradeoff = dict(score_gain=best['score']-actual['score'],
                    probability_change=best['probability']-actual['probability'],
                    threat_change=best['threat']-actual['threat'])
    return dict(model=MODEL,illustrative=snapshot.get('illustrative',True) is not False,
                trials=trials,seed=seed,delay=delay,origin=origin,teammates=mates,opponents=opponents,
                chosen=chosen,best=best['id'],alternatives=rows,tradeoff=tradeoff,caveat=CAVEAT)


def vision_html(snapshot,*,trials=2000,seed=10):
    """Package valid what-if scenarios in a standalone, offline pitch inspector."""
    import json
    from pathlib import Path
    base = analyse(snapshot,trials=trials,seed=seed)
    scenarios = [dict(label='Play now',result=base)]
    plans = [('0.5 s earlier',dict(delay=-.5)),('0.5 s later',dict(delay=.5))]
    if base['opponents']:
        key = base['opponents'][0]['id']
        for direction,dy in [('up',-2),('down',2)]:
            plans.append((f'{key} {direction} 2 m',dict(defender_offsets={key:[0,dy]})))
    for label,kwargs in plans:
        try:
            result = analyse(snapshot,trials=trials,seed=seed,**kwargs)
        except ValueError:
            # Exclude hypothetical releases outside the pitch or onto the ball.
            continue
        if result['teammates']!=base['teammates'] or result['opponents']!=base['opponents']:
            scenarios.append(dict(label=label,result=result))
    data = json.dumps(scenarios,allow_nan=False,ensure_ascii=True,separators=(',',':'))
    safe = data.replace('&','\\u0026').replace('<','\\u003c').replace('>','\\u003e')
    template = Path(__file__).with_name('visionlab.template.html').read_text(encoding='utf-8')
    return template.replace('@@SCENARIOS@@',safe)
