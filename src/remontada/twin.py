"""A portable, offline pitch viewer for existing ground-plane measurements."""
import json
from math import sin, cos, tau
from pathlib import Path


def _valid(value,low,high):
    return type(value) in (float,int) and low<=value<=high


def _compact(report):
    if not isinstance(report,dict) or not isinstance(report.get('frames'),list):
        raise ValueError('Expected a report containing frames')
    fps = report.get('fps')
    if not _valid(fps,1e-6,1e6):
        raise ValueError('Expected a positive finite frame rate')
    frames,keys,tracks = [],{},[]
    previous,last,shots,omitted = -1,None,set(),0
    for frame in report['frames']:
        if not isinstance(frame,dict) or not isinstance(frame.get('people'),list):
            raise ValueError('Expected a people array in each frame')
        number,shot = frame.get('frame'),frame.get('shot')
        if type(number)!=int or not previous<number<2**53 or type(shot)!=int or not 0<=shot<2**53:
            raise ValueError('Expected increasing nonnegative frames with integer shot IDs')
        if shot!=last and shot in shots:
            raise ValueError('A closed shot cannot resume')
        shots.add(shot)
        previous,last = number,shot
        seen,points = set(),[]
        for person in frame['people']:
            if not isinstance(person,dict) or type(person.get('id')) not in (str,int):
                raise ValueError('Expected a track ID')
            key = (shot,str(person['id']))
            if not key[1].strip() or key in seen:
                raise ValueError('Missing or duplicate track ID')
            seen.add(key)
            pos = person.get('metres')
            if pos is None:
                omitted += 1
                continue
            if (not isinstance(pos,(list,tuple)) or len(pos)!=2
                    or not _valid(pos[0],0,105) or not _valid(pos[1],0,68)):
                raise ValueError('Expected metres within the 105 × 68 m pitch')
            team,confidence = person.get('team'),person.get('confidence')
            if team not in (None,'A','B') or confidence is not None and not _valid(confidence,0,1):
                raise ValueError('Expected optional team A or B and confidence in [0, 1]')
            if key not in keys:
                keys[key] = len(tracks)
                tracks.append(key)
            points.append((keys[key],pos[0],pos[1],team,confidence))
        frames.append((number,shot,points))
    if not tracks:
        raise ValueError('No calibrated positions. Supply PITCH anchors to trace.py for 105 × 68 m metres.')
    return dict(fps=fps,frames=frames,tracks=tracks,omitted=omitted,simulated=report.get('simulated') is True)


def twin_html(report):
    """Build a self-contained HTML replay. Pixel coordinates never substitute for metres."""
    payload = json.dumps(_compact(report),ensure_ascii=True,allow_nan=False,separators=(',',':'))
    payload = payload.replace('&',r'\u0026').replace('<',r'\u003c').replace('>',r'\u003e')
    template = Path(__file__).with_name('twin.template.html').read_text(encoding='utf-8')
    return template.replace('@@TRACKS@@',payload)


def demo_twin():
    """An invented drill with 22 geometric markers and a gap in one track."""
    shape = [(6,34),(21,9),(20,26),(21,42),(22,59),(36,17),(33,33),
             (36,53),(49,8),(47,36),(49,59)]
    frames = []
    for frame in range(300):
        t = frame/25
        people = []
        for team in ('A','B'):
            for i,(x,y) in enumerate(shape):
                if team=='A' and i==6 and 133<=frame<154:
                    continue
                side = 1 if team=='A' else -1
                phase = tau*t/12
                travel = (0.17 if i==0 else 1)*(6*sin(phase)+1.4*cos(2*phase+i))
                lane = 3*sin(phase*side+i*1.6)+1.5*sin(2*phase+side*.4*i)
                a = (x if side==1 else 105-x)+travel+side*1.5*cos(phase+i*.4)
                b = (y if side==1 else 68-y)+lane
                people.append(dict(id=team+str(i+1).zfill(2),team=team,metres=[round(a,3),round(b,3)]))
        frames.append(dict(frame=frame,shot=1,people=people))
    return dict(simulated=True,fps=25,frames=frames)
