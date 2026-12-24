"""Offline, shot-local evidence for inspecting tracker IDs. Coordinates are image widths."""
from bisect import bisect_right
from collections import defaultdict
from functools import lru_cache
import json
from math import exp, log1p
from pathlib import Path


# Keep feature order explicit in the shipped model.
TRACK = ('support','coverage','continuity','distinctness','worst_jump','worst_residual',
         'close_fraction','worst_gap','log_count','mean_speed','peak_speed','edge_support')
PAIR = ('log_distance','log_forward','log_backward','log_midpoint','log_velocity',
        'gap_seconds','shorter','longer','competition_out','competition_in')
MAX_SECONDS = 0.84


def _groups(report):
    if not isinstance(report,dict) or not isinstance(report.get('frames'),list):
        raise ValueError('Expected a tracking report with a frames list')
    width,fps = report.get('width'),report.get('fps')
    if not (type(width) in (int,float) and 1<=width<=1e7 and type(fps) in (int,float) and 1e-6<=fps<=1e6):
        raise ValueError('Invalid image width or frame rate')
    shots = defaultdict(dict)
    previous,last_shot = -1,None
    for frame in report['frames']:
        if not isinstance(frame,dict) or not isinstance(frame.get('people'),list):
            raise ValueError('Expected people in each frame')
        t,shot = frame.get('frame'),frame.get('shot')
        if type(t)!=int or not previous<t<2**53 or type(shot)!=int or shot<0:
            raise ValueError('Expected increasing nonnegative frames with an integer shot')
        if shot in shots and shot!=last_shot:
            raise ValueError('A closed shot cannot resume')
        previous,last_shot = t,shot
        group = shots[shot]
        seen = set()
        points = []
        for p in frame['people']:
            if not isinstance(p,dict) or type(p.get('id')) not in (str,int):
                raise ValueError('Expected a local ID')
            key = str(p['id'])
            xy,c = p.get('xy'),p.get('confidence',1.0)
            if not key or key in seen:
                raise ValueError('Missing or duplicate ID in a frame')
            if not (isinstance(xy,(list,tuple)) and len(xy)==2 and
                    all(type(v) in (int,float) and -1e10<=v<=1e10 for v in (*xy,c)) and 0<=c<=1):
                raise ValueError('Expected finite coordinates and confidence in [0,1]')
            seen.add(key)
            points.append((key,complex(*xy)/width,c))
        for key,z,c in points:
            nearest = min((abs(z-p) for other,p,_ in points if key!=other),default=1.0)
            group.setdefault(key,[]).append((t,z,c,nearest))
    return shots,fps


def _fit(obs):
    """Least squares over at most six samples next to one boundary."""
    mean = sum(t for t,z,c,d in obs)/len(obs)
    denom = sum((t-mean)**2 for t,z,c,d in obs)
    if denom==0:
        return 0j
    return sum((t-mean)*z for t,z,c,d in obs)/denom


def _describe(key,shot,obs,fps):
    t,z,c,dist = zip(*obs)
    n = len(t)
    rate = fps/25
    dt = [b-a for a,b in zip(t,t[1:])]
    speed = [abs(b-a)*rate/g for a,b,g in zip(z,z[1:],dt)]
    # For every interior point, interpolate with its two actual neighbours.
    errors = [abs(z[i]-(z[i-1]*dt[i]+z[i+1]*dt[i-1])/(dt[i]+dt[i-1]))
              for i in range(1,n-1)]
    continuity = sum(1/(1+(e/.006)**2) for e in errors)/len(errors) if errors else 0.5
    support = n/(n+5*rate)
    distinct = sum(d/(d+.012) for d in dist)/n
    features = (support,n/(1+t[-1]-t[0]),continuity,distinct,
                log1p(max((abs(b-a) for a,b in zip(z,z[1:])),default=0)*100),
                log1p(max(errors,default=0)*100),sum(d<.02 for d in dist)/n,
                log1p((max(dt,default=1)-1)/rate),log1p(n/rate),
                log1p(100*sum(speed)/max(1,n-1)),log1p(100*max(speed,default=0)),
                (dist[0]/(dist[0]+.012)+dist[-1]/(dist[-1]+.012))/2)
    item = dict(id=key,shot=shot,first=t[0],last=t[-1],count=n,mean_confidence=sum(c)/n,
                support=support,continuity=continuity,distinctness=distinct,coverage=features[1])
    return item,features,(z[0],_fit(obs[:6]),z[-1],_fit(obs[-6:]))


def _candidates(rows,ends,fps):
    ordered = sorted(rows,key=lambda a:(a['first'],a['id']))
    starts = [a['first'] for a in ordered]
    edges = []
    outs,ins = defaultdict(list),defaultdict(list)
    for a in ordered:
        lo = bisect_right(starts,a['last'])
        hi = bisect_right(starts,a['last']+fps*MAX_SECONDS)
        for b in ordered[lo:hi]:
            i,j = a['id'],b['id']
            pos,v = ends[i][2:]
            other,w = ends[j][:2]
            dt = b['first']-a['last']
            delta = other-pos
            d,f,r = abs(delta),abs(delta-v*dt),abs(delta-w*dt)
            mid = abs(delta-(v+w)*dt/2)
            near = (f+r+mid+d)/4
            base = [log1p(e*100) for e in (d,f,r,mid,abs(v-w)*fps/5)]
            base += [dt/fps,*sorted((a['support'],b['support']))]
            item = dict(source=i,target=j,shot=a['shot'],gap=dt-1,distance=d,forward=f,backward=r)
            edges.append((item,base,near))
            outs[i].append(near)
            ins[j].append(near)
    for bucket in (outs,ins):
        for key in bucket:
            bucket[key] = sorted(bucket[key])[:2]
    for item,base,near in edges:
        for rivals in (outs[item['source']],ins[item['target']]):
            other = rivals[0] if rivals[0]!=near else rivals[1] if len(rivals)>1 else .20
            base.append(log1p(other*100)-log1p(near*100))
        yield item,tuple(base)


def _features(report):
    return _group_features(*_groups(report))


def _group_features(groups,fps):
    """Describe already validated observations in one coordinate system."""
    tracks,edges = [],[]
    for shot,group in groups.items():
        rows,ends = [],{}
        for key in sorted(group):
            row,vec,ends[key] = _describe(key,shot,group[key],fps)
            rows.append(row)
            tracks.append((row,vec))
        edges.extend(_candidates(rows,ends,fps))
    return tracks,edges


@lru_cache(maxsize=1)
def _model():
    return json.loads(Path(__file__).with_name('weights.json').read_text(encoding='utf-8'))


def _predict(vec,model):
    value = model['bias']+sum(x*w for x,w in zip(vec,model['coef'],strict=True))
    return 1/(1+exp(-max(-40,min(40,value))))


def _select(edges,metric,threshold,field):
    # At most one predecessor and one successor. Ties are deterministic.
    left,right = set(),set()
    for e in sorted(edges,key=lambda a:(-a[metric],a['gap'],a['source'],a['target'])):
        i,j = (e['shot'],e['source']),(e['shot'],e['target'])
        take = e[metric]>=threshold and i not in left and j not in right
        e[field] = take
        if take:
            left.add(i)
            right.add(j)


def _score(features,model):
    tracks,edges = features
    if tuple(model['track']['features'])!=TRACK or tuple(model['pair']['features'])!=PAIR:
        raise ValueError('Incompatible feature schema')
    rows,links = [],[]
    for row,vec in tracks:
        rows.append(dict(row,weight=_predict(vec,model['track'])))
    for row,vec in edges:
        links.append(dict(row,score=_predict(vec,model['pair'])))
    _select(links,'score',model['threshold'],'suggested')
    rows.sort(key=lambda t:(-t['weight'],-t['count'],t['shot'],t['id']))
    for pos,row in enumerate(rows,1):
        row['rank'] = pos
    links.sort(key=lambda e:(-e['score'],e['shot'],e['source'],e['target']))
    return dict(model=model['version'],threshold=model['threshold'],tracks=rows,links=links)


def rank_ids(report):
    """Return all original IDs and ranked possible continuations. Never merge or delete."""
    return _score(_features(report),_model())
