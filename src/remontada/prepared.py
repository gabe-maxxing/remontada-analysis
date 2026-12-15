"""Shared per-call inputs for the frozen v0.6 hybrid decision policy."""
from collections import defaultdict

from . import identity, selection, recall, verification, hybrid


def _features(groups,fps):
    """Apply the original feature functions to already validated observations."""
    tracks,edges = [],[]
    for shot,group in groups.items():
        rows,ends = [],{}
        for key in sorted(group):
            row,vec,ends[key] = identity._describe(key,shot,group[key],fps)
            rows.append(row)
            tracks.append((row,vec))
        edges.extend(identity._candidates(rows,ends,fps))
    return tracks,edges


def _context(shot,group,fps,signals,tracks,policy,visual):
    others,ends,info = defaultdict(list),{},{}
    for key,obs in group.items():
        for t,z,_,_ in obs:
            others[t].append((key,z))
        cues = signals[shot,key]
        values,features = selection._information(obs,cues,fps)
        info[key] = features[0]
        ends[key] = (selection._end(obs[:8],cues[:8]),selection._end(obs[-8:][::-1],cues[-8:][::-1]))
        track,base = tracks[shot,key]
        track.update(identity_weight=identity._predict(base+features,policy['track']),
                     information_value=features[0],effective_observations=sum(values),
                     observation_weights=values)
        if any(c[0] is not None for c in cues):
            seq = [(t,p,c,s) for (t,p,c,_),s in zip(obs,cues,strict=True)]
            for direction,reverse in (('in',False),('out',True)):
                end = verification._endpoint(seq,fps,reverse)
                if end is not None:
                    visual[shot,key,direction] = end
    return group,others,ends,info


def _verify(links,visual,fps):
    """Share each endpoint fit between the support check and the visual test."""
    costs,rivals,occupied = {},defaultdict(list),set()
    for e in links:
        ends = hybrid._slots(e)
        if all(slot in visual for slot in ends):
            a,b = ends
            cost = verification._test(visual[a],visual[b],fps)
            if cost is not None:
                costs[ends] = cost
                for slot in ends:
                    rivals[slot].append(cost)
    for values in rivals.values():
        values.sort()
    verified = set()
    for ends,cost in costs.items():
        if all(cost==v[0] and (len(v)==1 or v[1]-cost>=.25) for v in (rivals[k] for k in ends)):
            verified.add(ends)
            occupied.update(ends)
    for e in links:
        ends = hybrid._slots(e)
        if ends in verified:
            reason = 'verified'
        elif not occupied.isdisjoint(ends):
            reason = 'reserved'
        elif all(slot in visual for slot in ends):
            reason = 'review'
        elif e['selected']:
            reason = 'motion'
        else:
            reason = 'rejected'
        e.update(motion_selected=e['selected'],verified=ends in verified,
                 verification_cost=costs.get(ends),decision=reason,selected=reason in ('verified','motion'))


def prepared_ids(report,*,team_guard=False):
    """Return the same fields as hybrid_ids using one shared preparation pass."""
    if type(team_guard)!=bool:
        raise ValueError('Expected a boolean team_guard flag')
    raw,fps = identity._groups(report)
    stable,signals = selection._signals(report)
    # The original ranking uses image coordinates even for stabilised inputs.
    initial = _features(raw,fps)
    result = identity._score(initial,identity._model())
    if any('camera' in frame for frame in report['frames']):
        groups,_ = identity._groups(stable)
        rows,edges = _features(groups,fps)
    else:
        groups,(rows,edges) = raw,initial
    previous,model = selection._policy(),recall._policy()
    lookup = {(t['shot'],t['id']):t for t in result['tracks']}
    tracks = {(r['shot'],r['id']):(lookup[r['shot'],r['id']],x) for r,x in rows}
    pairs = {hybrid._slots(e):e for e in result['links']}
    buckets,visual = defaultdict(list),{}
    for edge,x in edges:
        buckets[edge['shot']].append((edge,x))
    motion = {}
    for shot,group in groups.items():
        context = _context(shot,group,fps,signals,tracks,previous,visual)
        batch = []
        for edge,x in buckets[shot]:
            extra,cues = selection._pair(edge,*context)
            vector = x+extra
            row = pairs[hybrid._slots(edge)]
            params = dict(previous['pair'],bias=previous['pair']['bias']+cues['visual_adjustment'])
            row.update(cues,selection_score=identity._predict(vector,params))
            batch.append((edge,vector,cues))
        for edge,x in recall._extend(group,batch):
            motion[hybrid._slots(edge)] = recall._score(x,model)
    ordered = sorted(result['tracks'],key=lambda t:(-t['identity_weight'],t['shot'],t['id']))
    for pos,t in enumerate(ordered,1):
        t['identity_rank'] = pos
    links = result['links']
    identity._select(links,'selection_score',previous['threshold'],'selected')
    for ends,e in pairs.items():
        e.update(previous_selected=e['selected'],previous_score=e['selection_score'],
                 selection_score=motion[ends])
    identity._select(links,'selection_score',model['threshold'],'selected')
    result.update(selection_model=model['version'],selection_threshold=model['threshold'],
                  previous_model=previous['version'],previous_threshold=previous['threshold'],
                  decision_policy=hybrid.POLICY)
    _verify(links,visual,fps)
    return hybrid._team_guard(report,result) if team_guard else result
