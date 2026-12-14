"""A loopback viewer can poll the latest projected tracker frame atomically."""
import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from threading import Lock
from time import time

TEMPLATE = Path(__file__).with_name('live.template.html')
SCHEMA = 'remontada-live-v1'
_lock = Lock()
_sessions = {}


def _number(n,lo,hi,label):
    if type(n) not in (int,float) or not lo<=n<=hi:
        raise ValueError('Invalid '+label)
    return n


def _index(n,label):
    if type(n)!=int or not 0<=n<2**53:
        raise ValueError('Invalid '+label)
    return n


def _project(report):
    if not isinstance(report,dict) or not isinstance(report.get('frames'),list) or not report['frames']:
        raise ValueError('Expected at least one tracker frame')
    width,height = [_index(report.get(k),k) for k in ('width','height')]
    fps = _number(report.get('fps'),1e-6,1e6,'frame rate')
    if not width or not height:
        raise ValueError('Expected positive dimensions')
    item = report['frames'][-1]
    if not isinstance(item,dict) or not isinstance(item.get('people'),list) or not isinstance(item.get('ball_candidates',[]),list):
        raise ValueError('Expected a tracker frame with people and optional ball candidates')
    frame,shot = [_index(item.get(k),k) for k in ('frame','shot')]
    people,balls,ids = [],[],set()
    for person in item['people']:
        if not isinstance(person,dict):
            raise ValueError('Expected a person')
        key = person.get('id')
        if type(key) not in (str,int) or not re.fullmatch(r'(?:[0-9]{1,16}\.)?[0-9]{1,16}',str(key)) or str(key) in ids:
            raise ValueError('Expected distinct numeric tracker IDs')
        ids.add(str(key))
        xy = person.get('xy')
        if not isinstance(xy,(tuple,list)) or len(xy)!=2:
            raise ValueError('Expected a foot point')
        point = [_number(v,-1e9,1e9,'foot coordinate') for v in xy]
        data = dict(id=str(key),xy=point)
        if 'confidence' in person:
            data['confidence'] = _number(person['confidence'],0,1,'confidence')
        people.append(data)
    for box in item.get('ball_candidates',[]):
        if not isinstance(box,(tuple,list)) or len(box)!=4:
            raise ValueError('Expected a ball candidate box')
        x,y,u,v = [_number(a,-1e9,1e9,'box coordinate') for a in box]
        if x>u or y>v:
            raise ValueError('Expected an ordered ball candidate box')
        balls.append([(x+u)/2,(y+v)/2])
    return dict(schema=SCHEMA,updated_ms=int(time()*1000),width=width,height=height,fps=fps,
                frame=frame,shot=shot,seconds=frame/fps,people=people,ball_centres=balls)


def _stamp(path):
    stat = path.lstat()
    return (stat.st_dev,stat.st_ino,stat.st_mode,stat.st_size,stat.st_mtime_ns,stat.st_ctime_ns)


def _snapshot(root):
    return {p.name:_stamp(p) for p in root.iterdir()}


def write_live(directory,report):
    """Use one new empty directory per run. Only this process may update its own files."""
    data = json.dumps(_project(report),separators=(',',':'),allow_nan=False).encode()
    root = Path(directory)
    with _lock:
        if root.is_symlink():
            raise ValueError('A dedicated live directory is required')
        root.mkdir(exist_ok=True)
        root = root.resolve()
        index,status = root/'index.html',root/'status.json'
        files = _snapshot(root)
        if files and _sessions.get(root)!=files:
            raise ValueError('Use a new empty live directory and keep it dedicated to the tracker')
        stream = NamedTemporaryFile(dir=root,delete=False)
        temp = Path(stream.name)
        try:
            with stream:
                stream.write(data)
            if files:
                if _stamp(status)!=files['status.json']:
                    raise ValueError('Live status file changed outside the tracker')
                temp.replace(status)
            else:
                with index.open('xb') as page:
                    page.write(TEMPLATE.read_bytes())
                # A hard link publishes a fully written first frame without
                # replacing anything concurrently created by another writer.
                os.link(temp,status)
        finally:
            temp.unlink(missing_ok=True)
        _sessions[root] = {p.name:_stamp(p) for p in (index,status)}
    return status
