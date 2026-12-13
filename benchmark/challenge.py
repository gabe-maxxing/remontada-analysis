"""Fixed synthetic crossing challenge. No footage, downloaded labels or model fitting."""
from hashlib import sha256
import json
from math import hypot, sin, sqrt
from pathlib import Path
from random import Random

# gap range (missing frames), camera displacement in pixels, similar kits, pixel noise
REGIMES = {
    'crossing': (1, 5, 0, False, 2),
    'moving_camera': (1, 5, 92, False, 2),
    'long_gap': (9, 17, 0, False, 3),
    'similar_kits': (1, 5, 0, True, 2),
    'combined': (4, 17, 92, True, 4),
}
REPEATS = 24
FRAMES = 60


def _appearance(rng, kit, similar, occlusion):
    """Simulate uncertain kit colours and a correlated two-cluster assignment."""
    # Add a common dark trim, grass and an occasional mix with the other kit.
    dominant,shadow = [(49,32),(7,6)][kit]
    blend = rng.uniform(0,0.19) + occlusion*rng.uniform(0,0.65)
    if rng.random()<0.035:
        blend = 1-blend
    pigment = [0.0]*64
    pigment[0] = rng.uniform(0.06,0.24)
    pigment[9] = rng.uniform(0.05,0.21)
    pigment[42] = rng.uniform(0,0.06)
    pigment[dominant] += (1-blend)*rng.uniform(0.35,0.74)
    pigment[shadow] += (1-blend)*rng.uniform(0.05,0.25)
    pigment[[7,49][kit]] += blend*rng.uniform(0.46,0.86)
    if similar:
        pigment[21] += 1.8
        pigment[22] += rng.uniform(0.45,0.70)
    total = sum(pigment)
    embedding = [round(sqrt(x/total),6) for x in pigment]
    margin = (pigment[49]+pigment[32]-pigment[7]-pigment[6])/total
    margin += rng.uniform(-0.15,0.15)
    out = {}
    if rng.random()>0.03+0.28*occlusion:
        out['embedding'] = embedding
    if abs(margin)>0.12 and rng.random()>0.08+0.45*occlusion:
        out.update(team='A' if margin>0 else 'B', team_confidence=round(min(1,abs(margin)*1.6),4))
    return out


def _players(rng, gap_min, gap_max):
    # 5 crossing pairs plus one departure and an unrelated entrant in the same lane.
    ids = list(range(101,123))
    rng.shuffle(ids)
    players = []
    for pair in range(6):
        x = (310,640,970)[pair%3] + rng.uniform(-30,30)
        y = (213,505)[pair//3] + rng.uniform(-30,30)
        side = rng.randrange(2)
        for k in range(2):
            sign = 1 if k==0 or pair==5 else -1
            gap = rng.randint(gap_min,gap_max)
            end = 29 - gap//2 + rng.randint(-2,2)
            before = None if pair==5 and k==1 else f'1.{ids.pop()}'
            after = None if pair==5 and k==0 else f'1.{ids.pop()}'
            kit = side if pair%3==0 else (side+k)%2
            players.append(dict(x=x+rng.uniform(-12,12), y=y+rng.uniform(-16,16),
                                vx=sign*rng.uniform(1.7,4.0), vy=rng.uniform(-1.5,1.5),
                                turn=rng.uniform(-1.5,1.5), kit=kit, last=end, start=end+gap+1,
                                before=before,after=after))
    return players


def generate(regime, index):
    """Return a report and a separate evaluator-only truth table."""
    gmin,gmax,pan,similar,noise = REGIMES[regime]
    rng = Random(f'remontada-crossing-v1/{regime}/{index}')
    players = _players(rng,gmin,gmax)
    pan *= rng.choice((-1,1))
    frames,truth,prev = [],{},{}
    for t in range(FRAMES):
        dx = pan*(sin((t-30)/9)+sin(30/9))
        dy = pan*.18*sin(t/8)
        error = 0 if t==0 else 1.3
        camera = [round(v+rng.uniform(-error,error),3) for v in (dx,dy)]
        people = []
        points = []
        for p in players:
            dt = t-30
            x = p['x'] + p['vx']*dt + dx
            y = p['y'] + p['vy']*dt + p['turn']*max(0,dt) + dy
            points.append((x,y))
        for i,p in enumerate(players):
            key = p['before'] if t<=p['last'] else p['after'] if t>=p['start'] else None
            if key is None:
                continue
            x,y = points[i]
            partner = i^1
            # The entrant and departure are not occluding one another.
            distance = hypot(x-points[partner][0],y-points[partner][1]) if i<10 else 1e3
            hidden = max(0,1-distance/46)
            sigma = noise*(1+2*hidden)
            xy = [round(v+rng.uniform(-sigma,sigma),3) for v in (x,y)]
            if key in prev and rng.random()<0.09:
                xy = prev[key]
            prev[key] = xy
            item = dict(id=key,xy=xy,confidence=round(rng.uniform(.77,.98)-.36*hidden,4),
                        occlusion=round(min(1,max(0,hidden+rng.uniform(-.14,.14))),4))
            item.update(_appearance(rng,p['kit'],similar,hidden))
            people.append(item)
            truth.setdefault(key,{})[str(t)] = i
        rng.shuffle(people)
        frames.append(dict(frame=t,shot=1,camera=camera,people=people))
    return dict(width=1280,height=720,fps=25,frames=frames),truth


def corpus():
    for regime in REGIMES:
        for index in range(REPEATS):
            report,truth = generate(regime,index)
            yield regime,index,report,truth


def _encoded(regime,index,report,truth):
    return json.dumps([regime,index,report,truth],separators=(',',':'),sort_keys=True).encode()+b'\n'


CORPUS_SHA256 = '33ba6b79a3d4cd4db866705d72875e0e07063df7bd68f30f9893dc88c37c0c95'
MODES = {
    'no_optional_cues': ('camera','embedding','team','team_confidence','occlusion'),
    'without_camera': ('camera',),
    'without_embedding': ('embedding',),
    'without_team': ('team','team_confidence'),
    'without_occlusion': ('occlusion',),
    'full': (),
}


def ablate(report,mode):
    """Only remove evidence. Keep observations, order, confidence and coordinates."""
    drop = MODES[mode]
    frames = []
    for frame in report['frames']:
        people = [{k:v for k,v in p.items() if k not in drop} for p in frame['people']]
        f = dict(frame,people=people)
        if 'camera' in drop:
            del f['camera']
        frames.append(f)
    return dict(report,frames=frames)


def _expected(truth):
    # Derive the denominator from simulation, independent of candidates and scores.
    by_person = {}
    for key,labels in truth.items():
        person, = set(labels.values())
        by_person.setdefault(person,[]).append((min(map(int,labels)),key))
    gold = set()
    for parts in by_person.values():
        keys = [key for frame,key in sorted(parts)]
        gold.update(zip(keys,keys[1:]))
    if len(gold)!=10:
        raise ValueError('Each clip must contain exactly ten handovers')
    return gold


def _chosen(rows,field,minimum=0.0):
    pairs = [(r['source'],r['target']) for r in rows if r[field] and r['score']>=minimum]
    if any(len({p[k] for p in pairs})!=len(pairs) for k in (0,1)):
        raise ValueError('A method reused a predecessor or successor')
    return set(pairs)


def score_clip(report,truth,cutoff):
    from metrics import positives
    from remontada import rank_ids
    from remontada.identity import _model, _select
    from study import _baseline, METHODS
    from remontada.selection import select_ids
    baseline = rank_ids(ablate(report,'no_optional_cues'))
    gold = _expected(truth)
    if positives(baseline['tracks'],baseline['links'],truth)!=gold:
        raise ValueError('Baseline candidate coverage changed')
    methods = {
        'suggested': _chosen(baseline['links'],'suggested'),
        'review_cutoff': _chosen(baseline['links'],'suggested',cutoff),
    }
    _baseline(baseline['links'])
    for name,threshold in _model()['baselines'].items():
        _select(baseline['links'],METHODS[name],threshold,name)
        methods[name] = _chosen(baseline['links'],name)
    for mode in MODES:
        result = select_ids(ablate(report,mode))
        methods[mode] = _chosen(result['links'],'selected')
    # The twelfth simulated player enters after the eleventh leaves. Neither
    # returns. Keeping the two fragments apart tests whether a method abstains.
    decoy = tuple(next(key for key,l in truth.items() if person in l.values()) for person in (10,11))
    summary = {}
    for name,pairs in methods.items():
        summary[name] = dict(tp=len(pairs & gold),fp=len(pairs-gold),
                            decoy_links=int(decoy in pairs),
                            recovered_tp=len((pairs & gold)-methods['suggested']),
                            lost_tp=len((methods['suggested'] & gold)-pairs),
                            changed_links=len(pairs ^ methods['full']))
    return summary


def pooled(rows):
    from audit import counts
    n = 10*len(rows)
    methods = {}
    for method,sample in rows[0].items():
        fields = {k:sum(r[method][k] for r in rows) for k in sample}
        methods[method] = dict(counts(fields.pop('tp'),fields.pop('fp'),n),**fields)
    return dict(clips=len(rows),positives=n,methods=methods)


def contrasts(groups,draws=2000):
    # Pair all methods on exactly the same sampled clips, fixed regime sizes.
    names = list(next(iter(groups.values()))[0])
    rng = Random('remontada-crossing-resample-v1')
    deltas = {k:[] for k in names if k!='full'}
    for _ in range(draws):
        sample = [rng.choice(rows) for rows in groups.values() for _ in rows]
        f1 = {}
        for name in names:
            tp = sum(r[name]['tp'] for r in sample)
            fp = sum(r[name]['fp'] for r in sample)
            f1[name] = 2*tp/(10*len(sample)+tp+fp)
        for k,d in deltas.items():
            d.append(f1['full']-f1[k])
    low = (draws-1)//40
    intervals = {}
    for k,d in deltas.items():
        d.sort()
        intervals[k] = [d[low],d[-1-low]]
    return dict(draws=draws,full_minus_method_f1=intervals)


def run():
    from remontada.selection import WEIGHTS
    here = Path(__file__).resolve().parent
    policy = WEIGHTS.read_bytes()
    model = json.loads(policy)
    cutoff = json.loads((here/'audit.json').read_text(encoding='utf-8'))['threshold']
    digest = sha256()
    groups = {name:[] for name in REGIMES}
    for regime,index,report,truth in corpus():
        digest.update(_encoded(regime,index,report,truth))
        groups[regime].append(score_clip(report,truth,cutoff))
    if digest.hexdigest()!=CORPUS_SHA256:
        raise ValueError('Generated observations or evaluator truth differ from the frozen corpus')
    return dict(corpus_sha256=CORPUS_SHA256,review_cutoff=cutoff,
                selection_model=model['version'],selection_threshold=model['threshold'],
                selection_sha256=sha256(policy).hexdigest(),
                total=pooled([r for group in groups.values() for r in group]),
                paired_resampling=contrasts(groups),
                regimes={k:pooled(v) for k,v in groups.items()})


if __name__ == '__main__':
    data = run()
    output = Path(__file__).with_name('challenge.json')
    output.write_text(json.dumps(data,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    print(json.dumps(data['total'],indent=2))
