"""Detect a fully visible, side-on 105 × 68 m football pitch in one BGR frame."""
import numpy as np
from .trackplus import calibrate

_CORNERS = [[0,0],[105,0],[105,68],[0,68]]


def _quad(cv,contour,w,h):
    hull = cv.convexHull(contour)
    poly = cv.approxPolyDP(hull,cv.arcLength(hull,True)*.018,True)
    if len(poly)!=4 or not cv.isContourConvex(poly):
        return None
    # In a side-on view the far touchline is above the near touchline.
    q = np.asarray(poly,dtype=float).reshape(4,2)
    top,bottom = np.split(q[q[:,1].argsort()],2)
    if top[1,1]+.12*h>bottom[0,1] or top.min()<3 or q[:,0].min()<3:
        return None
    if q[:,0].max()>w-4 or q[:,1].max()>h-4:
        return None
    points = np.vstack([top[top[:,0].argsort()],bottom[bottom[:,0].argsort()[::-1]]])
    if min(points[1,0]-points[0,0],points[2,0]-points[3,0])<.28*w:
        return None
    return points


def _refine(cv,q,points,w):
    # Fit line centres using the original thresholded pixels near each edge.
    lines = []
    for a,b in zip(q,np.roll(q,-1,axis=0)):
        v = b-a
        u = (points-a) @ v / (v @ v)
        dist = (points-a) @ np.array([v[1],-v[0]]) / np.linalg.norm(v)
        keep = (u>.05) & (u<.95) & (np.abs(dist)<.012*w)
        if keep.sum()<24:
            return None
        dx,dy,x,y = cv.fitLine(points[keep].astype(np.float32),cv.DIST_HUBER,0,.01,.01).reshape(4)
        lines.append([dy,-dx,dx*y-dy*x])
    vertices = np.cross(lines,np.roll(lines,1,axis=0))
    if np.any(np.abs(vertices[:,2])<.1):
        return None
    refined = vertices[:,:2]/vertices[:,2:]
    if np.max(np.linalg.norm(refined-q,axis=1))>.03*w or np.min(refined)<0:
        return None
    return refined


def _evidence(cv,mask,grass,q):
    # Rectify to four pixels per metre, then sample expected painted lines.
    transform = cv.getPerspectiveTransform(q.astype(np.float32),np.float32(_CORNERS)*4)
    rect = cv.warpPerspective(mask,transform,(421,273),flags=cv.INTER_NEAREST)
    turf = cv.warpPerspective(grass,transform,(421,273),flags=cv.INTER_NEAREST)
    rect = cv.dilate(rect,cv.getStructuringElement(cv.MORPH_ELLIPSE,(7,7)))
    def support(x,y):
        return float(np.mean(rect[np.rint(y*4).astype(int),np.rint(x*4).astype(int)]>0))
    t = np.linspace(.03,.97,128)
    circle = np.linspace(0,2*np.pi,160,endpoint=False)
    return dict(grass=float((turf>0).mean()),
                touchline=min(support(105*t,np.full_like(t,y)) for y in (0,68)),
                goal_line=min(support(np.full_like(t,x),68*t) for x in (0,105)),
                halfway=support(np.full_like(t,52.5),68*t),
                circle=support(52.5+9.15*np.cos(circle),34+9.15*np.sin(circle)),
                penalty=min(support(np.full_like(t,x),13.84+40.32*t) for x in (16.5,88.5)))


def detect_pitch(image):
    """Return original and trace-sized landmarks, or abstain with ValueError."""
    if (not isinstance(image,np.ndarray) or image.dtype!=np.uint8 or image.ndim!=3
            or image.shape[2]!=3 or image.shape[0]<180 or image.shape[1]<320):
        raise ValueError('Expected an 8-bit BGR image at least 320 by 180')
    try:
        import cv2 as cv
    except ImportError as exc:
        raise ValueError('Install opencv-python to detect a full pitch') from exc
    height,width = image.shape[:2]
    w,h = 960,round(height*960/width/2)*2
    if h<180 or h>960:
        raise ValueError('Expected a landscape side-on pitch view')
    frame = cv.resize(image,(w,h))
    hsv = cv.cvtColor(frame,cv.COLOR_BGR2HSV)
    grass = cv.inRange(hsv,(29,42,37),(93,255,255))
    if np.mean(grass>0)<.17:
        raise ValueError('Insufficient visible green turf')
    mask = cv.inRange(hsv,(0,0,155),(179,70,255))
    if not .003<=np.mean(mask>0)<=.22:
        raise ValueError('Insufficient or excessive white markings')
    near = cv.dilate(grass,np.ones((13,13),np.uint8))
    mask = cv.bitwise_and(mask,near)
    closed = cv.morphologyEx(mask,cv.MORPH_CLOSE,np.ones((11,11),np.uint8))
    contours = cv.findContours(closed,cv.RETR_EXTERNAL,cv.CHAIN_APPROX_SIMPLE)[-2]
    points = np.column_stack(np.nonzero(mask))[:,::-1].astype(float)
    accepted = []
    for contour in sorted(contours,key=cv.contourArea,reverse=True)[:5]:
        if cv.contourArea(contour)<.23*w*h:
            break
        q = _quad(cv,contour,w,h)
        if q is None:
            continue
        refined = _refine(cv,q,points,w)
        if refined is None:
            continue
        check = _evidence(cv,mask,grass,refined)
        if (min(check['goal_line'],check['touchline'])<.82 or check['grass']<.62
                or check['circle']<.70 or check['halfway']<.75 or check['penalty']<.62):
            continue
        pixels = (refined+.5)*[width/w,height/h]-.5
        fit = calibrate(pixels.tolist(),_CORNERS)
        accepted.append(dict(pixels=pixels.tolist(),metres=[p.copy() for p in _CORNERS],
                             trace_pixels=refined.tolist(),trace_size=[w,h],matrix=fit['matrix'],
                             support=check,orientation='left to right in the image'))
    if len(accepted)!=1:
        raise ValueError('Need one full boundary, both penalty areas, halfway line and centre circle')
    return accepted[0]
