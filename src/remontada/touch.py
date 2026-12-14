"""Shot-local proximity hypotheses for reviewing who might control a ball."""
from math import dist

from .identity import _groups
from .selection import _valid_vector
from .trackplus import enhance


def _person(p):
    key,team,confidence = str(p['id']),p.get('team'),p.get('team_confidence')
    box,metres = p.get('box'),p.get('metres')
    if not key.strip() or len(key)>128 or team not in (None,'A','B'):
        raise ValueError('Expected a local ID and team A, B or unknown')
    if confidence is not None and (type(confidence) not in (int,float) or not 0<=confidence<=1):
        raise ValueError('Invalid team confidence')
    if metres is not None and (not _valid_vector(metres,2,2) or not 0<=metres[0]<=105 or not 0<=metres[1]<=68):
        raise ValueError('Expected coordinates on a 105 by 68 metre pitch')
    if box is not None and (not _valid_vector(box,4,4) or box[2]<=box[0] or box[3]<=box[1]):
        raise ValueError('Expected an ordered player box')
    return dict(id=key,xy=list(p['xy']),metres=list(metres) if metres is not None else None,
                team=team,team_confidence=confidence,box=list(box) if box is not None else None)


def _ball(value):
    if not isinstance(value,dict):
        raise ValueError('Expected a ball observation')
    status,xy = value.get('status'),value.get('xy')
    airborne,error = value.get('airborne',False),value.get('uncertainty_px')
    if (status not in ('missing','interpolated','observed') or type(airborne)!=bool
            or (error is not None and (type(error) not in (int,float) or not 0<=error<=1e10))):
        raise ValueError('Invalid ball status or uncertainty')
    if (xy is None)!=(status=='missing') or xy is not None and not _valid_vector(xy,2,2):
        raise ValueError('Ball coordinates disagree with status')
    if 'source' in value:
        allowed = {'observed':('manual','optical','detector'),'missing':('none',),'interpolated':()}
        if value['source'] not in allowed[status]:
            raise ValueError('Ball source disagrees with status')
    ball = dict(status=status,xy=list(xy) if xy is not None else None)
    for field in ('source','airborne','uncertainty_px'):
        if field in value:
            ball[field] = value[field]
    return ball


def _near(people,ball,height):
    if ball['status']=='missing':
        return None,'No ball',None
    if ball['status']=='interpolated':
        return None,'Interpolated ball',None
    if ball.get('airborne'):
        return None,'Airborne',None
    xy = ball['xy']
    nearby = []
    for p in people:
        box = p['box']
        scale = box[3]-box[1] if box else .1*height
        offset = (p['xy'][1]-xy[1])/scale
        nearby.append((dist(xy,p['xy'])/scale,p['id'],scale,offset))
    if not nearby:
        return None,'Out of reach',None
    nearby.sort()
    distance,key,scale,offset = nearby[0]
    if distance>.35 or offset<-.18:
        return None,'Out of reach',None
    if offset>.24:
        return None,'Airborne',None
    radius = (ball.get('uncertainty_px') or 0)/scale
    if radius>.16:
        return None,'Uncertain position',None
    if len(nearby)>1 and nearby[1][0]-distance<.13+radius:
        return None,'Contested',None
    return key,'Possible control',scale


def _adjacent(a,b):
    return a['shot']==b['shot'] and b['frame']==a['frame']+1


def _control(frames,source,height,fps):
    positions,choices = [],[]
    for f,raw in zip(frames,source,strict=True):
        camera = raw.get('camera',[0,0])
        if not _valid_vector(camera,2,2):
            raise ValueError('Expected a finite camera offset')
        ball = f['ball']
        xy = ball['xy']
        positions.append(complex(*xy)-complex(*camera) if xy is not None else None)
        choices.append(_near(f['people'],ball,height))
    # Score the incoming step before checking for sustained proximity.
    for i,(owner,reason,scale) in enumerate(choices):
        if (owner is not None and i and _adjacent(frames[i-1],frames[i])
                and positions[i-1] is not None and abs(positions[i]-positions[i-1])*fps>5*scale):
            choices[i] = None,'Fast ball',None
    for i,(owner,reason,scale) in enumerate(choices):
        if owner is not None:
            before = i>0 and _adjacent(frames[i-1],frames[i]) and choices[i-1][0]==owner
            after = i+1<len(frames) and _adjacent(frames[i],frames[i+1]) and choices[i+1][0]==owner
            if not (before or after):
                owner,reason = None,'Brief proximity'
        frames[i].update(owner=owner,reason=reason)


def _follow(frames,key):
    segments,intervals = [],[]
    distance,steps = 0.,0
    last = None
    for f in frames:
        p = next((p for p in f['people'] if p['id']==key),None)
        if p is None:
            continue
        shot,t = f['shot'],f['frame']
        if segments and segments[-1]['shot']!=shot:
            raise ValueError('Focus ID is ambiguous across shots')
        if not segments or segments[-1]['end']+1!=t:
            segments.append(dict(shot=shot,start=t,end=t,xy=[]))
            last = None
        segments[-1]['xy'].append(p['xy'])
        segments[-1]['end'] = t
        if p['metres'] is not None and last is not None:
            distance += dist(last,p['metres'])
            steps += 1
        last = p['metres']
        if f['owner']==key:
            if not intervals or intervals[-1]['end']+1!=t:
                intervals.append(dict(shot=shot,start=t,end=t,uncertain=True))
            intervals[-1]['end'] = t
    if not segments:
        raise ValueError('Focus ID absent from the report')
    return dict(id=key,segments=segments,intervals=intervals,measured_steps=steps,
                distance_m=distance if steps else None)


def analyse(report,focus=None):
    """Project all tracks for display. An owner is a hypothesis, never an identity."""
    _,fps = _groups(report)
    height = report.get('height')
    if type(height) not in (int,float) or not 1<=height<=1e7:
        raise ValueError('Expected a positive image height')
    if focus is not None and type(focus) not in (int,str):
        raise ValueError('Expected a local ID as a string or integer')
    source = report['frames']
    if any('ball' not in f for f in source):
        estimates = enhance(report)['frames']
        source = [f if 'ball' in f else estimated for f,estimated in zip(source,estimates,strict=True)]
    frames = []
    for f in source:
        if f['shot']>=2**53:
            raise ValueError('Shot number exceeds the viewer integer range')
        frames.append(dict(frame=f['frame'],shot=f['shot'],people=[_person(p) for p in f['people']],
                           ball=_ball(f['ball'])))
    _control(frames,source,height,fps)
    return dict(width=report['width'],height=height,fps=fps,frames=frames,
                illustrative=report.get('illustrative') is True or report.get('simulated') is True,
                focus=_follow(frames,str(focus)) if focus is not None else None)
