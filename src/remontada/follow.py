"""A self-contained shot-local viewer of touch.analyse output."""
from base64 import b64encode
import json
from pathlib import Path


def _valid(x,lo,hi):
    return type(x) in (float,int) and lo<=x<=hi


def _coords(value,n=2):
    if (not isinstance(value,(list,tuple)) or len(value)!=n
            or not all(_valid(x,-1e9,1e9) for x in value)):
        raise ValueError('Expected finite image coordinates')
    return list(value)


def _pack(analysis,player):
    if not isinstance(analysis,dict):
        raise ValueError('Expected a possession report')
    width,height,fps = (analysis.get(k) for k in ('width','height','fps'))
    if not (_valid(width,1,1e6) and _valid(height,1,1e6) and _valid(fps,1e-6,1e6)):
        raise ValueError('Invalid image dimensions or frame rate')
    if not isinstance(analysis.get('frames'),list) or not analysis['frames']:
        raise ValueError('Expected at least one frame')
    frames,shots,ids = [],set(),set()
    last,previous = None,-1
    for row in analysis['frames']:
        if not isinstance(row,dict) or not isinstance(row.get('people'),list):
            raise ValueError('Expected an array of observations per frame')
        number,shot = row.get('frame'),row.get('shot')
        if type(number)!=int or not previous<number<2**53 or type(shot)!=int or not 0<=shot<2**53:
            raise ValueError('Expected increasing frame numbers and integer shots')
        if shot!=last and shot in shots:
            raise ValueError('A closed shot cannot resume')
        shots.add(shot)
        last,previous = shot,number
        seen,people = set(),[]
        for person in row['people']:
            if not isinstance(person,dict) or type(person.get('id')) not in (str,int):
                raise ValueError('Expected a track ID')
            key = str(person['id'])
            if not key.strip() or key in seen:
                raise ValueError('Expected distinct track IDs per frame')
            seen.add(key)
            ids.add(key)
            xy = _coords(person.get('xy'))
            metres = person.get('metres')
            if metres is not None:
                x,y = _coords(metres)
                if not (0<=x<=105 and 0<=y<=68):
                    raise ValueError('Calibrated position outside pitch')
            team,confidence = person.get('team'),person.get('team_confidence')
            if team not in (None,'A','B') or confidence is not None and not _valid(confidence,0,1):
                raise ValueError('Expected A, B or unknown and a valid kit confidence')
            box = person.get('box')
            if box is not None:
                a,b,c,d = _coords(box,4)
                if a>=c or b>=d:
                    raise ValueError('Expected a positive box')
            people.append(dict(id=key,xy=xy,metres=metres,team=team,team_confidence=confidence,box=box))
        ball = row.get('ball')
        if not isinstance(ball,dict) or ball.get('status') not in ('observed','missing','interpolated'):
            raise ValueError('Missing ball status')
        status,pos = ball['status'],ball.get('xy')
        if (pos is None)!=(status=='missing'):
            raise ValueError('Ball position and status disagree')
        owner = row.get('owner')
        if owner is not None:
            if type(owner) not in (str,int) or str(owner) not in seen:
                raise ValueError('Possession estimate must name a visible track')
            owner = str(owner)
        reason = row.get('reason','')
        if not isinstance(reason,str):
            raise ValueError('Expected a short reason')
        observation = dict(status=status,xy=None if pos is None else _coords(pos))
        if status=='observed' and ball.get('source') in ('manual','optical','seed'):
            observation['source'] = ball['source']
        frames.append(dict(frame=number,shot=shot,people=people,owner=owner,reason=reason,
                           ball=observation))
    if player is None and isinstance(analysis.get('focus'),dict):
        player = analysis['focus'].get('id')
    if player is not None and (type(player) not in (int,str) or str(player) not in ids):
        raise ValueError('Requested player is absent from the report')
    return dict(width=width,height=height,fps=fps,frames=frames,
                player=None if player is None else str(player),
                illustrative=analysis.get('illustrative') is True or analysis.get('simulated') is True)


def follow_html(analysis,*,player=None,video=None):
    """Build an offline viewer. Only embed footage when explicitly supplied."""
    source = ''
    if video is not None:
        if type(video)!=bytes or not 12<=len(video)<=24*1024*1024 or video[4:8]!=b'ftyp':
            raise ValueError('Expected MP4 bytes up to 24 MiB')
        source = 'data:video/mp4;base64,'+b64encode(video).decode('ascii')
    raw = json.dumps(_pack(analysis,player),allow_nan=False,ensure_ascii=True,separators=(',',':'))
    payload = raw.replace('&',r'\u0026').replace('<',r'\u003c').replace('>',r'\u003e')
    template = Path(__file__).with_name('follow.template.html').read_text(encoding='utf-8')
    return template.replace('@@VIDEO@@',source).replace('@@TRACKS@@',payload)
