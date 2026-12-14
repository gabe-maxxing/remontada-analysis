"""CPU ball tracing from user clicks on wide shots. No detector weights needed."""
from collections import deque
from copy import deepcopy
from math import dist, isclose
from pathlib import Path

from .identity import _groups


def _check(report,seeds):
    _,fps = _groups(report)
    w,h = report['width'],report.get('height')
    if any(type(n)!=int or not 16<=n<=4096 for n in (w,h)) or w*h>4_194_304 or h<2*round(w/240)+1:
        raise ValueError('Unsupported tracking image dimensions')
    frames = report['frames']
    if any(f['frame']!=i for i,f in enumerate(frames)):
        raise ValueError('Use consecutive report frames starting from zero')
    if not isinstance(seeds,dict) or not seeds or not seeds.keys()<={str(i) for i in range(len(frames))}:
        raise ValueError('Use a nonempty object mapping report frame numbers to ball centres')
    for xy in seeds.values():
        if not (isinstance(xy,(list,tuple)) and len(xy)==2 and
                all(type(v) in (int,float) and 0<=v<n for v,n in zip(xy,(w,h)))):
            raise ValueError('Expected a ball centre inside the tracking image')
    return w,h,fps


def _offset(a,b,c):
    # Subpixel peak of a parabola through three neighbouring correlation scores.
    curve = 2*b-a-c
    return float((c-a)/(2*curve)) if curve>1e-5 else 0.


def _match(gray,template,previous):
    import cv2
    r = template.shape[0]//2
    cx,cy = [round(v-.5) for v in previous]
    x0,y0 = max(0,cx-4*r),max(0,cy-4*r)
    local = gray[y0:cy+4*r+1,x0:cx+4*r+1]
    scores = cv2.matchTemplate(local,template,cv2.TM_CCOEFF_NORMED)
    _,best,_,(x,y) = cv2.minMaxLoc(scores)
    if best<.65 or x==0 or y==0 or x+1==scores.shape[1] or y+1==scores.shape[0]:
        return None
    patch = local[y:y+2*r+1,x:x+2*r+1]
    if patch.std()<.45*template.std():
        return None
    dx = _offset(*scores[y,x-1:x+2])
    dy = _offset(*scores[y-1:y+2,x])
    # Other distinct peaks with similar scores make this step ambiguous.
    scores[max(0,y-r):y+r+1,max(0,x-r):x+r+1] = -1
    if scores.max()>best-.07:
        return None
    return [x0+x+r+.5+dx,y0+y+r+.5+dy]


def _step(frame,gray,state):
    if state is None:
        return None
    origin,template,previous = state
    xy = _match(gray,template,previous)
    if xy is None:
        return None
    ball = frame['ball']
    if ball['xy'] is not None and dist(ball['xy'],xy)>template.shape[0]/4:
        frame['ball'] = dict(status='missing',source='none',xy=None,reason='disagreement')
    elif ball['xy'] is None or abs(frame['frame']-origin)<abs(frame['frame']-ball['seed']):
        frame['ball'] = dict(status='observed',source='optical',xy=xy,seed=origin)
    return origin,template,xy


def trace_ball(source,report,seeds):
    """Replace ball estimates on a deep copy. The source must start at report frame zero."""
    w,h,fps = _check(report,seeds)
    if not Path(source).is_file():
        raise ValueError('Expected a local clip')
    try:
        import cv2
    except ImportError as error:
        raise ValueError('Ball tracing requires OpenCV from requirements.txt') from error

    result = deepcopy(report)
    frames = result['frames']
    radius = max(4,round(w/240))
    horizon = max(1,min(16,round(.6*fps)))
    history = deque(maxlen=horizon)
    forward = None
    video = cv2.VideoCapture(str(source))
    try:
        if not video.isOpened() or not isclose(fps,video.get(cv2.CAP_PROP_FPS),rel_tol=.001):
            raise ValueError('Cannot open clip at the reported frame rate')
        for i,frame in enumerate(frames):
            ok,image = video.read()
            if not ok or abs(image.shape[0]*w/image.shape[1]-h)>1.01:
                raise ValueError(f'Clip and report disagree at frame {i}')
            gray = cv2.cvtColor(cv2.resize(image,(w,h)),cv2.COLOR_BGR2GRAY)
            if i==0 or frame['shot']!=frames[i-1]['shot']:
                history.clear()
                forward = None
            if str(i) in seeds:
                xy = list(seeds[str(i)])
                frame['ball'] = dict(status='observed',source='manual',xy=xy,seed=i)
                side = 2*radius+1
                template = cv2.getRectSubPix(gray,(side,side),(xy[0]-.5,xy[1]-.5))
                forward = (i,template,xy) if template.std()>=12 else None
                backward = forward
                for earlier,pixels in reversed(history):
                    backward = _step(earlier,pixels,backward)
                    if backward is None:
                        break
                history.clear()
            else:
                frame['ball'] = dict(status='missing',source='none',xy=None)
                if forward and i-forward[0]>horizon:
                    forward = None
                forward = _step(frame,gray,forward)
                history.append((frame,gray))
    finally:
        video.release()
    # Preserve explicit airborne flags for downstream proximity checks. Any
    # earlier localization error estimate belongs to a different measurement.
    for original,updated in zip(report['frames'],frames,strict=True):
        prior = original.get('ball')
        if isinstance(prior,dict) and 'airborne' in prior:
            updated['ball']['airborne'] = prior['airborne']
    return result
