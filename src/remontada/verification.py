"""Experimental, conservative cross-check for tracks with visual evidence.

This alternative abstains when a stable local motion fit and a visible kit
cannot both be obtained. It never writes an identity back into the report.
"""
from collections import defaultdict
from math import isclose, sqrt, ulp
from .selection import _apply, _policy, _normal

WINDOW_SECONDS = .8
MIN_VISIBLE = 6
MIN_SPAN_SECONDS = .28
# Endpoint fits subtract weighted coordinates. Bound roundoff in the
# normalised geometry, independently of the size of the camera offset.
_FIT_ROUNDOFF = 64*ulp(1.)


def _within(value,limit):
    return value<=limit or isclose(value,limit,rel_tol=0.,abs_tol=_FIT_ROUNDOFF)


def _at_least(value,limit):
    # Averaging repeated votes and normalising shirts can round an exact
    # boundary down. Use the same absolute allowance as for motion fits.
    return _within(limit,value)


def _clear_best(cost,options,margin):
    """Require the exact minimum and an inclusive lead over the runner-up."""
    if cost!=options[0]:
        return False
    if len(options)==1:
        return True
    lead = options[1]-cost
    # Costs scale the residual by up to 1/0.02 and compare two fits.
    return lead>=margin or isclose(lead,margin,rel_tol=0.,abs_tol=100*_FIT_ROUNDOFF)


def _endpoint(points,rate,reverse):
    # All callers pass time-ordered observations. Stop at the first sample
    # beyond this boundary, even when the track lasts an entire shot.
    frame = points[-1 if reverse else 0][0]
    visible = []
    for t,p,c,(e,vote,cover) in (reversed(points) if reverse else points):
        if abs(t-frame)/rate>WINDOW_SECONDS:
            break
        if cover<=.55 and c>=.4:
            visible.append((t,p,c*(1-cover),e,vote))
    valid = [(w,e) for _,_,w,e,_ in visible if e is not None]
    if len(valid)<MIN_VISIBLE or abs(visible[-1][0]-visible[0][0])/rate<MIN_SPAN_SECONDS:
        return None
    n = sum(w for _,_,w,_,_ in visible)
    t0 = sum(w*(t-frame)/rate for t,_,w,_,_ in visible)/n
    z0 = sum(w*z for _,z,w,_,_ in visible)/n
    var = sum(w*((t-frame)/rate-t0)**2 for t,_,w,_,_ in visible)
    velocity = sum(w*((t-frame)/rate-t0)*(z-z0) for t,z,w,_,_ in visible)/var
    intercept = z0-velocity*t0
    deviation = sqrt(sum(w*abs(z-intercept-velocity*((t-frame)/rate))**2 for t,z,w,_,_ in visible)/n)
    color = _normal([sum(w*x for (w,_),x in zip(valid,col)) for col in zip(*(e for _,e in valid))])
    vote = sum(w*v for _,_,w,_,v in visible)/n
    if color is None or not _within(deviation,.012):
        return None
    return frame,intercept,velocity,color,vote


def _test(left,right,fps):
    if left is None or right is None:
        return None
    t,a,v,c1,k1 = left
    u,b,w,c2,k2 = right
    dt = (u-t)/fps
    similarity = min(1,sum(x*y for x,y in zip(c1,c2)))
    delta = abs(b-a-(v+w)*dt/2)
    error = abs(v-w)
    if (not _at_least(k1*k2,-.025) or not _at_least(similarity,.985)
            or not _within(delta,.02) or not _within(error,.055)):
        return None
    # Prefer smooth connections. A visible rival near the optimum forces review.
    return delta/.02+error/.055+(1-similarity)/.015


def _slots(e):
    return ((e['shot'],e['source'],'out'),(e['shot'],e['target'],'in'))


def _supported(links,groups,signals,fps):
    """Fit each required end once, including those shared by rival links."""
    needed = defaultdict(set)
    for e in links:
        for shot,key,direction in _slots(e):
            needed[shot,key].add(direction)
    ends = {}
    for (shot,key),directions in needed.items():
        cues = signals[shot,key]
        if len(cues)<MIN_VISIBLE or not any(c[0] is not None for c in cues):
            continue
        obs = groups[shot][key]
        seq = [(t,p,c,s) for (t,p,c,_),s in zip(obs,cues,strict=True)]
        for direction in directions:
            end = _endpoint(seq,fps,direction=='out')
            if end is not None:
                ends[shot,key,direction] = end
    return ends


def _verify(links,ends,fps):
    """Mark mutual winners only after collecting every eligible rival."""
    rivals = defaultdict(list)
    for e in links:
        a,b = _slots(e)
        loss = _test(ends.get(a),ends.get(b),fps)
        e.update(verified=False,verification_cost=loss)
        if loss is not None:
            rivals[a].append(loss)
            rivals[b].append(loss)
    for costs in rivals.values():
        costs.sort()
    for e in links:
        loss = e['verification_cost']
        if loss is not None:
            e['verified'] = all(_clear_best(loss,rivals[k],.25) for k in _slots(e))


def verify_ids(report):
    """Add a distinct mutual-best, visual-only-with-motion decision to each pair."""
    result,groups,signals,_ = _apply(report,_policy(),visual=True)
    links,fps = result['links'],report['fps']
    ends = _supported(links,groups,signals,fps) if signals else {}
    _verify(links,ends,fps)
    return result
