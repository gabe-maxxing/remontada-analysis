"""Offline ball paths, long-gap track proposals and pitch calibration checks."""
from bisect import bisect_right
from collections import defaultdict, deque
from copy import deepcopy
from math import hypot

import numpy as np

from .identity import MAX_SECONDS, _groups
from .selection import _signals, _valid_vector
from .verification import _at_least, _clear_best, _endpoint, _within

BALL_SPAN = .16
LONG_SPAN = 3.0


def _landmarks(points,field=False):
    if (not isinstance(points,(tuple,list)) or not 1<=len(points)<=256
            or not all(_valid_vector(p,2,2) for p in points)):
        raise ValueError('Expected finite pairs of landmark coordinates')
    array = np.asarray(points,dtype=float)
    if len(set(map(tuple,array)))!=len(array) or np.any(array<0):
        raise ValueError('Expected distinct nonnegative landmarks')
    if field and np.any(array>[105,68]):
        raise ValueError('Expected pitch coordinates in 105 by 68 metres')
    return array


def _normalise(points):
    centre = points.mean(axis=0)
    scale = np.linalg.norm(points-centre,axis=1).mean()
    if scale<1e-8:
        raise ValueError('Landmarks are too close together')
    return (points-centre)/scale,np.array([[1,0,-centre[0]],[0,1,-centre[1]],[0,0,scale]])/scale


def calibrate(pixels,metres,*,check_pixels=None,check_metres=None,tolerance=1.0):
    """Fit one frame from known correspondences. Check other landmarks if supplied."""
    p,m = _landmarks(pixels),_landmarks(metres,True)
    if len(p)<4 or len(p)!=len(m) or type(tolerance) not in (int,float) or not 0<tolerance<=10:
        raise ValueError('Need at least four anchor pairs and tolerance in (0,10] metres')
    src,A = _normalise(p)
    dst,B = _normalise(m)
    rows = []
    for (x,y),(u,v) in zip(src,dst):
        rows.extend(([x,y,1,0,0,0,-x*u,-y*u,-u],[0,0,0,x,y,1,-x*v,-y*v,-v]))
    _,values,basis = np.linalg.svd(rows,full_matrices=len(p)==4)
    if values[7]<values[0]*1e-8:
        raise ValueError('Degenerate pitch calibration')
    H = np.linalg.inv(B) @ basis[-1].reshape(3,3) @ A
    if not np.isfinite(H).all() or np.linalg.cond(H)>1e12:
        raise ValueError('Unstable pitch calibration')
    # The inverse must map the entire pitch continuously into one plane.
    corners = np.array([[0,0,1],[105,0,1],[105,68,1],[0,68,1]])
    depths = corners @ np.linalg.inv(H)[2]
    if min(depths)<=0<=max(depths):
        raise ValueError('Projective horizon intersects the pitch')

    def error(x,y):
        mapped = x @ H[:,:2].T+H[:,2]
        if np.any(np.abs(mapped[:,2])<1e-10):
            raise ValueError('Projection at infinity')
        err = float(np.linalg.norm(mapped[:,:2]/mapped[:,2:]-y,axis=1).max())
        if not err<=tolerance:
            raise ValueError(f'Projection error {err:.3f} m exceeds tolerance')
        return err

    result = dict(matrix=H.tolist(),fit_max_m=error(p,m),check_max_m=None,check_count=0)
    if check_pixels is not None or check_metres is not None:
        q,z = _landmarks(check_pixels),_landmarks(check_metres,True)
        if (len(q)!=len(z) or set(map(tuple,p)) & set(map(tuple,q))
                or set(map(tuple,m)) & set(map(tuple,z))):
            raise ValueError('Supply separate check correspondences')
        result.update(check_count=len(q),check_max_m=error(q,z))
    return result


def _candidates(frame,width):
    boxes = frame.get('ball_candidates',[])
    if not isinstance(boxes,list) or len(boxes)>64:
        raise ValueError('Expected up to 64 ball boxes per frame')
    offset = complex(*frame.get('camera',(0,0)))
    for i,box in enumerate(boxes):
        if not _valid_vector(box,4,4):
            raise ValueError('Expected a finite ball box')
        a,b,x,y = box
        w,h = x-a,y-b
        if w<=0 or h<=0:
            raise ValueError('Expected an ordered xyxy ball box')
        aspect = min(w,h)/max(w,h)
        if aspect>=.4 and max(w,h)<=.10*width:
            centre = complex((x+a)/2,(y+b)/2)-offset
            radius = hypot(w,h)/2
            yield centre,radius,i,aspect


def _ball(frames,width,fps):
    # Dynamic programming over a directed graph of short candidate hops.
    # A start penalty excludes isolated boxes. A restart can skip arbitrary gaps.
    window = deque(maxlen=32)
    best = None
    for j,f in enumerate(frames):
        f['ball'] = dict(status='missing',xy=None,candidate=None,uncertainty_px=None)
        t = f['frame']
        while window and t-window[0][0]>max(1,BALL_SPAN*fps):
            window.popleft()
        states = []
        for point,radius,i,aspect in _candidates(f,width):
            score = (best[0] if best else 0)-1.6
            parent,bridge = best,False
            for u,prior in window:
                gate = width*(.008+1.5*(t-u)/fps)
                for state in prior:
                    distance = abs(point-state[2])
                    ratio = min(radius,state[3])/max(radius,state[3])
                    if distance>gate or ratio<.4:
                        continue
                    value = state[0]-.55*distance/gate-.4*(1-ratio)-.19*(t-u-1)
                    if value>score:
                        score,parent,bridge = value,state,True
            states.append((score+.7+.3*aspect,j,point,radius,i,parent,bridge))
        if states:
            window.append((t,states))
            winner = max(states,key=lambda row:row[0])
            if winner[0]>(best[0] if best else 0):
                best = winner

    def save(index,point,radius,candidate=None):
        frame = frames[index]
        z = point+complex(*frame.get('camera',(0,0)))
        kind = 'observed' if candidate is not None else 'interpolated'
        frame['ball'] = dict(status=kind,xy=[z.real,z.imag],candidate=candidate,uncertainty_px=radius)

    while best:
        _,j,p,r,i,parent,bridge = best
        save(j,p,r,i)
        if bridge:
            _,k,q,s = parent[:4]
            t,u = frames[k]['frame'],frames[j]['frame']
            for a in range(k+1,j):
                dt = frames[a]['frame']-t
                frac = dt/(u-t)
                extra = 1.5*width*min(dt,u-t-dt)/fps
                save(a,q+(p-q)*frac,(1-frac)*s+frac*r+extra)
        best = parent


def _reid(shot,group,signals,fps):
    # Include short links as competitors, even though only longer ones are output.
    heads,tails = [],[]
    for key,obs in group.items():
        seq = [(t,p,c,s) for (t,p,c,_),s in zip(obs,signals[shot,key],strict=True)]
        for reverse,bucket in ((False,heads),(True,tails)):
            end = _endpoint(seq,fps,reverse)
            if end is not None:
                bucket.append((end[0],key,end))
    heads.sort()
    starts = [item[0] for item in heads]
    rivals = defaultdict(list)
    candidates = []
    for t,a,(_,p,v,left,first) in tails:
        lo = bisect_right(starts,t)
        hi = bisect_right(starts,t+fps*LONG_SPAN)
        for u,b,(_,q,w,right,last) in heads[lo:hi]:
            dt = (u-t)/fps
            if not _at_least(first*last,-.025) or not _within(abs(q-p),.28*dt) or not _within(abs(v-w),.08):
                continue
            similarity = min(1,sum(x*y for x,y in zip(left,right,strict=True)))
            delta = abs(q-p-(v+w)*dt/2)
            limit = .025+.015*dt
            if not _at_least(similarity,.99) or not _within(delta,limit):
                continue
            cost = delta/limit+abs(v-w)/.08+(1-similarity)/.01
            rivals[a,'out'].append(cost)
            rivals[b,'in'].append(cost)
            if dt>MAX_SECONDS:
                candidates.append(dict(shot=shot,source=a,target=b,gap_seconds=dt,
                                       cosine=similarity,residual_widths=delta,cost=cost))
    for options in rivals.values():
        options.sort()
    for edge in candidates:
        cost = edge['cost']
        ends = rivals[edge['source'],'out'],rivals[edge['target'],'in']
        if all(_clear_best(cost,options,.3) for options in ends):
            yield edge


def enhance(report):
    """Preserve detections and IDs. Add per-frame ball estimates and review proposals."""
    _groups(report)
    stable,signals = _signals(report)
    groups,fps = _groups(stable)
    result = deepcopy(report)
    shots = defaultdict(list)
    for f in result['frames']:
        shots[f['shot']].append(f)
    proposals = []
    for shot,frames in shots.items():
        _ball(frames,result['width'],fps)
        proposals.extend(_reid(shot,groups[shot],signals,fps))
    result['reid_proposals'] = proposals
    return result
