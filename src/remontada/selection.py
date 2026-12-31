"""Separate observation value, track consistency and handover selection."""
from collections import defaultdict
from functools import lru_cache
import json
from math import exp, log1p, sqrt
from pathlib import Path
from sys import float_info
from .identity import TRACK, PAIR, _group_features, _groups, _model, _score, _predict, _select

VERSION = 'remontada-select-0.4.0'
WEIGHTS = Path(__file__).with_name('selection.json')
TRACK_INPUTS = TRACK + ('information','effective_support','weakest_end')
LINK_INPUTS = PAIR + ('adjacent','brief_gap','near_start','near_end','inside_gap',
                       'other_at_start','other_at_end','endpoint_error','prediction_error',
                       'max_prediction','min_prediction','heading_agreement',
                       'min_info','max_info','min_length','max_length','speed_change')


def _valid_vector(values,lo,hi):
    return isinstance(values,(list,tuple)) and lo<=len(values)<=hi and all(
        type(x) in (float,int) and -1e10<=x<=1e10 for x in values)


def _normal(values):
    squared = sum(x*x for x in values)
    if squared<float_info.min:
        # Squaring can lose precision or erase every nonzero component.
        # Rescale before taking the norm, even for subnormal inputs.
        scale = max(map(abs,values),default=0.)
        if not scale:
            return None
        values = [x/scale for x in values]
        squared = sum(x*x for x in values)
    norm = sqrt(squared)
    return [x/norm for x in values]


def _camera(frame,translated):
    """Use one coordinate system throughout each shot."""
    shot = frame['shot']
    moving = 'camera' in frame
    if translated.setdefault(shot,moving)!=moving:
        raise ValueError('Provide camera offsets for the whole shot or none')
    if moving and not _valid_vector(frame['camera'],2,2):
        raise ValueError('Invalid camera translation')
    return frame.get('camera')


def _signals(report):
    """Return read-only shot-local coordinates and validated observation cues."""
    frames,extra = [],defaultdict(list)
    sizes,translated = {},{}
    for frame in report['frames']:
        shot = frame['shot']
        camera = _camera(frame,translated)
        moving = camera is not None
        points = [] if moving else None
        for p in frame['people']:
            team,embedding = p.get('team'),p.get('embedding')
            confidence,cover = p.get('team_confidence',0.0),p.get('occlusion',0.0)
            if team not in (None,'A','B') or any(type(x) not in (float,int) or not 0<=x<=1 for x in (confidence,cover)):
                raise ValueError('Expected A, B or unknown and reliability values in [0,1]')
            if embedding is not None:
                # Empty and all-zero placeholders carry no shirt evidence.
                # Validate nonempty padding before ignoring its dimension.
                if isinstance(embedding,(list,tuple)) and not embedding:
                    embedding = None
                elif not _valid_vector(embedding,2,2048):
                    raise ValueError('Expected a finite appearance vector of length 2 to 2048')
                elif not any(embedding):
                    embedding = None
                elif sizes.setdefault(shot,len(embedding))!=len(embedding):
                    raise ValueError('Expected consistent finite appearance vectors per shot')
                else:
                    embedding = _normal(embedding)
            vote = confidence if team=='A' else -confidence if team=='B' else 0
            extra[shot,str(p['id'])].append((embedding,vote,cover))
            if moving:
                points.append(dict(p,xy=[x-d for x,d in zip(p['xy'],camera)]))
        frames.append(dict(frame,people=points) if moving else frame)
    return dict(report,frames=frames),extra


def _information(obs,signals,fps):
    # A repeated position adds little evidence. Both neighbours matter.
    positions = [o[1] for o in obs]
    novelty = [1-exp(-abs(b-a)/.004) for a,b in zip(positions,positions[1:])]
    values = []
    for i,(_,z,c,d) in enumerate(obs):
        sides = novelty[max(0,i-1):i+1]
        change = sum(sides)/len(sides) if sides else 0
        visibility = 1-signals[i][2]
        values.append((.05+.95*change)*c*visibility*(.5+.5*d/(d+.012)))
    total = sum(values)
    return values, (total/len(obs),total/(total+5*fps/25),min(values[0],values[-1]))


def _end(obs,signals):
    """Weighted local velocity, extrapolated position and visible kit evidence."""
    weights = [(1-cov)*c for (t,z,c,d),(_,vote,cov) in zip(obs,signals)]
    n = sum(weights)
    motion_only = n==0
    if motion_only:
        # Uniform weights keep the geometric fit defined, even if every
        # detection is fully covered or carries zero confidence.
        weights = [1.0]*len(obs)
        n = len(obs)
    if weights.count(0)==len(obs)-1:
        # One timestamp cannot determine a slope. Roundoff in its weighted
        # mean can otherwise create a tiny variance and a large velocity.
        origin = obs[weights.index(n)][1]
        v,noise = 0j,0.0
    else:
        t0 = obs[0][0]
        t = sum(w*(o[0]-t0) for w,o in zip(weights,obs))/n
        z = sum(w*o[1] for w,o in zip(weights,obs))/n
        var = sum(w*(o[0]-t0-t)**2 for w,o in zip(weights,obs))
        v = sum(w*(o[0]-t0-t)*(o[1]-z) for w,o in zip(weights,obs))/var if var else 0j
        origin = z-v*t
        noise = sum(w*abs(o[1]-origin-v*(o[0]-t0)) for w,o in zip(weights,obs))/n
    if motion_only:
        return origin,v,noise,None,0.0,signals[0][2]
    vecs = [(w,e) for w,(e,_,cov) in zip(weights,signals) if e and cov<1 and w]
    color = _normal([sum(w*x for (w,_),x in zip(vecs,col)) for col in zip(*(e for _,e in vecs))]) if vecs else None
    vote = sum(w*s[1] for w,s in zip(weights,signals) if s[2]<1)/n
    return origin,v,noise,color,vote,signals[0][2]


def _proximity(peers,z,exclude):
    return min((abs(pos-z) for key,pos in peers if key!=exclude),default=.15)


def _pair(e,observations,other,ends,info):
    a,b = e['source'],e['target']
    left,right = observations[a],observations[b]
    t,x,_,d1 = left[-1]
    u,y,_,d2 = right[0]
    dt = u-t
    start,v,noise,c1,k1,o1 = ends[a][1]
    end,w,jitter,c2,k2,o2 = ends[b][0]
    delta = end-start
    forward = abs(delta-v*dt)
    backward = abs(delta-w*dt)
    midway = abs(delta-(v+w)*dt/2)
    near = min((_proximity(other.get(t+i,()),x+(y-x)*(i/dt),None)
                for i in range(1,dt)),default=.15) if dt<=90 else .15
    before = _proximity(other.get(t,()),end-w*dt,a)
    after = _proximity(other.get(u,()),start+v*dt,b)
    heading = (v.conjugate()*w).real/(abs(v)*abs(w)+1e-6)
    err = .002+noise+jitter
    features = (int(dt==1),int(2<=dt<=4),log1p(min(.15,d1)*100),log1p(min(.15,d2)*100),
                log1p(near*100),log1p(before*100),log1p(after*100),log1p(abs(delta)/err),
                log1p(midway/err),log1p(max(forward,backward)*100),log1p(min(forward,backward)*100),heading,
                *sorted((info[a],info[b])),*sorted((log1p(len(left)),log1p(len(right)))),
                log1p(abs(abs(v)-abs(w))*100))
    similarity = sum(i*j for i,j in zip(c1,c2)) if c1 and c2 else None
    team = k1*k2
    overlap = max(o1,o2)
    # SportsMOT replays contain no pixels. These bounded terms are explicit priors.
    appearance = 0 if similarity is None else max(-2,min(.6,3*(similarity-.75)))
    adjustment = (appearance+min(2.5*team,.45))*(1-overlap)-.8*overlap
    details = dict(appearance=similarity,team_agreement=team,occlusion=overlap,
                   predicted_error=midway,visual_adjustment=adjustment)
    return features,details


def _prepare(report,*,rank):
    # Validate raw observations before handling optional appearance metadata.
    groups,fps = _groups(report)
    stable,signals = _signals(report)
    # Preserve the raw image ranking. Training only needs stabilised inputs.
    result = None
    if any('camera' in frame for frame in report['frames']):
        if rank:
            result = _score(_group_features(groups,fps),_model())
        groups,_ = _groups(stable)
    features = _group_features(groups,fps)
    if rank and result is None:
        result = _score(features,_model())
    return result,groups,fps,signals,features


def _design(report):
    _,_,_,rows,links = _design_inputs(report,rank=False)
    return rows,links


def _visual_signals(signals,edges):
    """Keep the aligned shot-local cues only if a shirt could support a link."""
    if edges and any(c[0] is not None for seq in signals.values() for c in seq):
        return signals
    return {}


def _design_inputs(report,*,rank,visual=False):
    result,groups,fps,signals,(tracks,edges) = _prepare(report,rank=rank)
    index,context = {},{}
    for shot,group in groups.items():
        others,ends,info = defaultdict(list),{},{}
        for key,obs in group.items():
            for t,z,_,_ in obs:
                others[t].append((key,z))
            cues = signals[shot,key]
            values,features = _information(obs,cues,fps)
            info[key] = features[0]
            ends[key] = (_end(obs[:8],cues[:8]),_end(obs[-8:][::-1],cues[-8:][::-1]))
            index[shot,key] = (features,values)
        context[shot] = (group,others,ends,info)
    # Motion scoring only needs the fitted ends. Avoid retaining per-frame
    # cues alongside the feature matrix when no visual check can use them.
    signals = _visual_signals(signals,edges) if visual else {}
    rows,links = [],[]
    for track,x in tracks:
        ext,values = index[track['shot'],track['id']]
        rows.append((track,x+ext,values))
    for e,x in edges:
        ext,cues = _pair(e,*context[e['shot']])
        links.append((e,x+ext,cues))
    return result,groups,signals,rows,links


@lru_cache(maxsize=1)
def _policy():
    policy = json.loads(WEIGHTS.read_text(encoding='utf-8'))
    if (policy['version']!=VERSION or tuple(policy['track']['features'])!=TRACK_INPUTS
            or tuple(policy['pair']['features'])!=LINK_INPUTS):
        raise ValueError('Incompatible selection model')
    return policy


def _apply(report,policy,*,visual=False):
    """Return the selection and its per-call inputs for optional motion scoring."""
    out,groups,signals,tracks,edges = _design_inputs(report,rank=True,visual=visual)
    lookup = {(t['shot'],t['id']):t for t in out['tracks']}
    for t,x,values in tracks:
        row = lookup[t['shot'],t['id']]
        row.update(identity_weight=_predict(x,policy['track']),information_value=x[-3],
                   effective_observations=sum(values),observation_weights=values)
    del lookup,tracks
    for i,t in enumerate(sorted(out['tracks'],key=lambda t:(-t['identity_weight'],t['shot'],t['id'])),1):
        t['identity_rank'] = i
    pairs = {(e['shot'],e['source'],e['target']):e for e in out['links']}
    for e,x,cues in edges:
        row = pairs[e['shot'],e['source'],e['target']]
        model = dict(policy['pair'],bias=policy['pair']['bias']+cues['visual_adjustment'])
        row.update(cues,selection_score=_predict(x,model))
    _select(out['links'],'selection_score',policy['threshold'],'selected')
    out.update(selection_model=policy['version'],selection_threshold=policy['threshold'])
    return out,groups,signals,edges


def select_ids(report):
    """Return original scores and a separate high-precision selection. Never join IDs."""
    return _apply(report,_policy())[0]
