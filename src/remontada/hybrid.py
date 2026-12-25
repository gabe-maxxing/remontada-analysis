"""Prefer mutually supported kit and motion matches, retain the motion audit."""
from .recall import _recall
from .verification import MIN_SPAN_SECONDS, MIN_VISIBLE, WINDOW_SECONDS, _slots, _supported, _verify

POLICY = 'remontada-hybrid-0.6.0'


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


def _decide(links,groups,signals,fps):
    """Distinguish missing evidence from a failed comparison of two good ends."""
    for e in links:
        e.update(motion_selected=e['selected'],verified=False,verification_cost=None)
    supported,occupied = {},set()
    if links and signals:
        supported = _supported(links,groups,signals,fps)
        if supported:
            _verify(links,supported,fps)
            for e in links:
                if e['verified']:
                    occupied.update(_slots(e))
    for e in links:
        ends = _slots(e)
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


def hybrid_ids(report,*,team_guard=False):
    """Preserve the motion score. Apply an explicit decision rule for each link."""
    if type(team_guard)!=bool:
        raise ValueError('Expected a boolean team_guard flag')
    result,groups,signals = _recall(report,visual=True)
    result['decision_policy'] = POLICY
    _decide(result['links'],groups,signals,report['fps'])
    return _team_guard(report,result) if team_guard else result
