"""Experimental, conservative cross-check for tracks with visual evidence.

This alternative abstains when a stable local motion fit and a visible kit
cannot both be obtained. It never writes an identity back into the report.
"""
from collections import defaultdict
from math import isclose, sqrt, ulp
from .selection import select_ids, _signals, _normal

WINDOW_SECONDS = .8
MIN_VISIBLE = 6
MIN_SPAN_SECONDS = .28
# Endpoint fits subtract weighted coordinates. Bound roundoff in the
# normalised geometry, independently of the size of the camera offset.
_FIT_ROUNDOFF = 64*ulp(1.)


def _within(value,limit):
    return value<=limit or isclose(value,limit,rel_tol=0.,abs_tol=_FIT_ROUNDOFF)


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
    if k1*k2<-.025 or similarity<.985 or not _within(delta,.02) or not _within(error,.055):
        return None
    # Prefer smooth connections. A visible rival near the optimum forces review.
    return delta/.02+error/.055+(1-similarity)/.015


def verify_ids(report):
    """Add a distinct mutual-best, visual-only-with-motion decision to each pair."""
    result = select_ids(report)
    stable,signals = _signals(report)
    by_id = defaultdict(list)
    fps,width = stable['fps'],stable['width']
    for frame in stable['frames']:
        for p in frame['people']:
            key = frame['shot'],str(p['id'])
            row = by_id[key]
            row.append((frame['frame'],complex(*p['xy'])/width,p.get('confidence',1),signals[key][len(row)]))
    ends = {key:(_endpoint(seq,fps,False),_endpoint(seq,fps,True)) for key,seq in by_id.items()}
    rivals = defaultdict(list)
    for e in result['links']:
        shot,a,b = e['shot'],e['source'],e['target']
        loss = _test(ends[shot,a][1],ends[shot,b][0],fps)
        e.update(verified=False,verification_cost=loss)
        if loss is not None:
            rivals[shot,a,'out'].append(loss)
            rivals[shot,b,'in'].append(loss)
    for costs in rivals.values():
        costs.sort()
    for e in result['links']:
        loss = e['verification_cost']
        if loss is None:
            continue
        a = rivals[e['shot'],e['source'],'out']
        b = rivals[e['shot'],e['target'],'in']
        e['verified'] = all(_clear_best(loss,c,.25) for c in (a,b))
    return result
