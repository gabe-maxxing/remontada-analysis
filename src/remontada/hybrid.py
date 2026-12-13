"""Prefer mutually supported kit and motion matches, retain the motion audit."""
from .identity import _groups
from .recall import recall_ids
from .selection import _signals
from .verification import _endpoint, verify_ids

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


def hybrid_ids(report):
    """Preserve the motion score. Apply an explicit decision rule for each link."""
    result = recall_ids(report)
    result['decision_policy'] = POLICY
    links = result['links']
    visual = {}
    supported,occupied = set(),set()
    if links and any(p.get('embedding') is not None for f in report['frames'] for p in f['people']):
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
    return result
