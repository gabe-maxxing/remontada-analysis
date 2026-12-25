"""Motion-based recall model for shot-local handovers. No fitting at runtime."""
from collections import defaultdict
from functools import lru_cache
import json
from math import exp
from pathlib import Path
from statistics import median

from .identity import _select
from .selection import _apply, _design_inputs, _policy as _selection_policy, LINK_INPUTS

VERSION = 'remontada-recall-0.5.0'
WEIGHTS = Path(__file__).with_name('recall.json')
INPUTS = LINK_INPUTS + (
    'left_samples','right_samples','common_motion','direct','available_prediction',
    'before','after','between','before_ratio','after_ratio','between_ratio',
    'bridge_x','bridge_y','direct_y','direct_x','out_ratio','in_ratio',
    'raw_mid_x','raw_mid_y','raw_velocity_x','raw_velocity_y')


def _common_motion(group):
    """Estimate translation from continuing neighbours, restarting each shot."""
    steps = defaultdict(list)
    for obs in group.values():
        for (t,p,*_),(u,q,*_) in zip(obs,obs[1:]):
            if u==t+1:
                steps[u].append(q-p)
    offsets = {}
    total = 0j
    for t in sorted({o[0] for obs in group.values() for o in obs}):
        pts = steps.get(t,[])
        if len(pts)>=3:
            total += complex(median(v.real for v in pts),median(v.imag for v in pts))
        offsets[t] = total
    return offsets


def _endpoint(obs):
    """Light shrinkage limits extrapolation when only a few points are visible."""
    t = obs[0][0]
    window = [(u-t,q) for u,q in obs[:8] if abs(u-t)<=12]
    n = len(window)
    centre = sum(x for x,z in window)/n
    mean = sum(z for x,z in window)/n
    v = sum((x-centre)*z for x,z in window)/(sum((x-centre)**2 for x,z in window)+1.5)
    return mean-v*centre,v,n


def _axis_fit(obs):
    t = sum(f for f,z,*_ in obs)/len(obs)
    c = sum(z for f,z,*_ in obs)/len(obs)
    v = sum((f-t)*(z-c) for f,z,*_ in obs)/max(1,sum((f-t)**2 for f,z,*_ in obs))
    return c+(obs[0][0]-t)*v,v


def _nearest(points,p,skip=None):
    return min((abs(z-p) for key,z in points if key!=skip),default=.3)


def _extend(group,edges):
    offsets = _common_motion(group)
    peers,costs = defaultdict(list),defaultdict(list)
    bounds,axes = {},{}
    for key,obs in group.items():
        fixed = [(t,z-offsets[t]) for t,z,_,_ in obs]
        for t,z in fixed:
            peers[t].append((key,z))
        bounds[key] = (_endpoint(fixed),_endpoint(fixed[-8:][::-1]))
        axes[key] = (_axis_fit(obs[:6]),_axis_fit(obs[-6:][::-1]))
    pending = []
    for e,x,_ in edges:
        a,b = e['source'],e['target']
        t,p,_,_ = group[a][-1]
        u,q,_,_ = group[b][0]
        delta = u-t
        left,right = p-offsets[t],q-offsets[u]
        z,v,i = bounds[a][1]
        w,r,j = bounds[b][0]
        bridge = w-z
        direct = abs(left-right)
        # One observation means velocity is unknown on that side. When
        # neither end has a slope, compare the two corrected positions.
        predictions = []
        if i>1:
            predictions.append(abs(bridge-v*delta))
        if j>1:
            predictions.append(abs(bridge-r*delta))
        projected = sum(predictions)/len(predictions) if predictions else direct
        mid = abs(bridge-(v+r)*delta/2)
        before = _nearest(peers[t],right,a)
        after = _nearest(peers[u],left,b)
        between = min((_nearest(peers[k],left+(right-left)*((k-t)/delta))
                       for k in range(t+1,u)),default=.3) if delta<=60 else .3
        cost = (direct+2*projected+mid)/4+.002*delta
        features = (i,j,abs(offsets[u]-offsets[t]),direct,projected,before,after,between,
                    before/(direct+.003),after/(direct+.003),between/(direct+.003),
                    abs(bridge.real),abs(bridge.imag),abs(left.imag-right.imag),abs(left.real-right.real))
        ac,av = axes[a][1]
        bc,bv = axes[b][0]
        m = bc-ac-(av+bv)*delta/2
        axis = (abs(m.real),abs(m.imag),abs(av.real-bv.real),abs(av.imag-bv.imag))
        costs[a,0].append(cost)
        costs[b,1].append(cost)
        pending.append((e,x,features,axis,cost))
    for k in costs:
        costs[k].sort()
    for e,x,features,axis,cost in pending:
        for k in [(e['source'],0),(e['target'],1)]:
            v = costs[k]
            rival = v[0] if v[0]!=cost else v[1] if len(v)>1 else .3
            features += (rival/(cost+.003),)
        yield e,x+features+axis


def _motion_inputs(groups,edges):
    buckets = defaultdict(list)
    for item in edges:
        buckets[item[0]['shot']].append(item)
    for shot,group in groups.items():
        if shot in buckets:
            yield from _extend(group,buckets[shot])


def _inputs(report):
    _,groups,_,rows,edges = _design_inputs(report,rank=False)
    return [t for t,_,_ in rows],list(_motion_inputs(groups,edges))


@lru_cache(maxsize=1)
def _policy():
    policy = json.loads(WEIGHTS.read_text(encoding='utf-8'))
    if policy['version']!=VERSION or tuple(policy['features'])!=INPUTS:
        raise ValueError('Incompatible recall model')
    return policy


def _score(x,policy):
    score = policy['bias']
    for tree in policy['trees']:
        node = tree[0]
        while isinstance(node,list):
            feature,split,left,right = node
            node = tree[left if x[feature]<=split else right]
        score += node
    return 1/(1+exp(-score))


def _recall(report,*,visual=False):
    """Keep the validated shot-local evidence available for visual checks."""
    result,groups,signals,edges = _apply(report,_selection_policy(),visual=visual)
    policy = _policy()
    pairs = {(e['shot'],e['source'],e['target']):e for e in result['links']}
    for edge,x in _motion_inputs(groups,edges):
        row = pairs[edge['shot'],edge['source'],edge['target']]
        row.update(previous_selected=row['selected'],previous_score=row['selection_score'],
                   selection_score=_score(x,policy))
    _select(result['links'],'selection_score',policy['threshold'],'selected')
    result.update(previous_model=result['selection_model'],previous_threshold=result['selection_threshold'],
                  selection_model=VERSION,selection_threshold=policy['threshold'])
    return result,groups,signals


def recall_ids(report):
    """Re-score the same candidates. Keep the v0.4 decision for each comparison."""
    return _recall(report)[0]
