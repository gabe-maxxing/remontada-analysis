"""Prefer mutually supported kit and motion matches, retain the motion audit."""
from .identity import _groups
from .recall import recall_ids
from .selection import _signals
from .verification import MIN_SPAN_SECONDS, MIN_VISIBLE, WINDOW_SECONDS, _endpoint, verify_ids

POLICY = 'remontada-hybrid-0.6.0'


def _supported(report):
    """Distinguish insufficient samples from a failed comparison of two good ends."""
    stable,signals = _signals(report)
    groups,fps = _groups(stable)
    slots = set()
    for shot,group in groups.items():
        for key,obs in group.items():
            seq = [(t,p,c,s) for (t,p,c,_),s in zip(obs,signals[shot,key],strict=True)]
            for direction,reverse in (('in',False),('out',True)):
                if _endpoint(seq,fps,reverse) is not None:
                    slots.add((shot,key,direction))
    return slots


def _slots(e):
    return ((e['shot'],e['source'],'out'),(e['shot'],e['target'],'in'))


def _team_guard(report,result):
    """Veto only motion fallbacks. A kit match cannot establish an identity."""
    result['decision_policy'] = POLICY+'-team-guard-v1'
    motion = [e for e in result['links'] if e['decision']=='motion']
    if not motion:
        return result
    # Use the actual track boundaries even if the last visible team vote is old.
    fps = report['fps']
    slots = {s for e in motion for s in _slots(e)}
    windows = {}
    for t in result['tracks']:
        key = t['shot'],t['id']
        for direction,frame in (('in',t['first']),('out',t['last'])):
            if (*key,direction) in slots:
                windows.setdefault(key,[]).append((direction,frame,{}))
    for frame in report['frames']:
        t = frame['frame']
        for p in frame['people']:
            team = p.get('team')
            if (not team or p.get('team_confidence',0)<.4 or
                    p.get('confidence',1)<.4 or p.get('occlusion',0)>.55):
                continue
            key = frame['shot'],str(p['id'])
            for _,boundary,votes in windows.get(key,()):
                if abs(t-boundary)/fps<=WINDOW_SECONDS:
                    # Keep only count and span, independent of the frame rate.
                    count,first,_ = votes.get(team,(0,t,t))
                    votes[team] = count+1,first,t
    teams = {}
    for key,ends in windows.items():
        for direction,_,votes in ends:
            total = sum(v[0] for v in votes.values())
            for team,(count,first,last) in votes.items():
                if count>=MIN_VISIBLE and 3*count>=2*total and (last-first)/fps>=MIN_SPAN_SECONDS:
                    teams[(*key,direction)] = team
    for e in motion:
        a,b = _slots(e)
        if a in teams and b in teams and teams[a]!=teams[b]:
            e.update(decision='team_conflict',selected=False)
    return result


def hybrid_ids(report,*,team_guard=False):
    """Preserve the motion score. Apply an explicit decision rule for each link."""
    if type(team_guard)!=bool:
        raise ValueError('Expected a boolean team_guard flag')
    result = recall_ids(report)
    result['decision_policy'] = POLICY
    links = result['links']
    visual = {}
    supported,occupied = set(),set()
    # recall_ids has validated the descriptors. Skip the visual pass for padding.
    if links and any(p.get('embedding') and any(p['embedding']) for f in report['frames'] for p in f['people']):
        supported = _supported(report)
        if supported:
            for v in verify_ids(report)['links']:
                key = _slots(v)
                visual[key] = v
                if v['verified']:
                    occupied.update(key)
    for e in links:
        ends = _slots(e)
        match = visual.get(ends,{})
        e.update(motion_selected=e['selected'],verified=match.get('verified',False),
                 verification_cost=match.get('verification_cost'))
        if e['verified']:
            decision = 'verified'
        elif not occupied.isdisjoint(ends):
            decision = 'reserved'
        elif all(end in supported for end in ends):
            decision = 'review'
        elif e['motion_selected']:
            decision = 'motion'
        else:
            decision = 'rejected'
        e.update(decision=decision,selected=decision in ('verified','motion'))
    return _team_guard(report,result) if team_guard else result
