"""Shared per-call inputs for the frozen v0.6 hybrid decision policy."""
from collections import defaultdict

from . import identity, selection, recall, hybrid


def _context(shot,group,fps,signals,tracks,policy):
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
    return group,others,ends,info


def prepared_ids(report,*,team_guard=False):
    """Return the same fields as hybrid_ids using one shared preparation pass."""
    if type(team_guard)!=bool:
        raise ValueError('Expected a boolean team_guard flag')
    result,groups,fps,signals,(rows,edges) = selection._prepare(report,rank=True)
    previous,model = selection._policy(),recall._policy()
    lookup = {(t['shot'],t['id']):t for t in result['tracks']}
    tracks = {(r['shot'],r['id']):(lookup[r['shot'],r['id']],x) for r,x in rows}
    pairs = {hybrid._slots(e):e for e in result['links']}
    buckets = defaultdict(list)
    for edge,x in edges:
        buckets[edge['shot']].append((edge,x))
    motion = {}
    for shot,group in groups.items():
        context = _context(shot,group,fps,signals,tracks,previous)
        batch = []
        for edge,x in buckets[shot]:
            extra,cues = selection._pair(edge,*context)
            vector = x+extra
            row = pairs[hybrid._slots(edge)]
            params = dict(previous['pair'],bias=previous['pair']['bias']+cues['visual_adjustment'])
            row.update(cues,selection_score=identity._predict(vector,params))
            batch.append((edge,vector,cues))
        if batch:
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
    hybrid._decide(links,groups,selection._visual_signals(signals,links),fps)
    return hybrid._team_guard(report,result) if team_guard else result
