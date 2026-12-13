"""Portable, offline review of provisional shot-local links."""
from hashlib import sha256
from html import escape
import json
from pathlib import Path
import re
from .selection import select_ids

HERE = Path(__file__).resolve().parent
SCHEMA = 'remontada-review-v1'
# Frozen on training replays by benchmark/audit.kao. Do not reassign any links.
REVIEW_CUTOFF = 0.8528577412714227
LABELS = ('same', 'different', 'unsure')


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def _prepare(report):
    scores = select_ids(report)
    height = report.get('height')
    if type(height) not in (int,float) or not 1<=height<=1e7:
        raise ValueError('Expected a positive image height')
    if not scores['tracks']:
        raise ValueError('Review requires at least one observation')
    for track in scores['tracks']:
        if not re.fullmatch(r'[0-9]+[.][0-9]+',track['id']) or track['id'].split('.')[0]!=str(track['shot']):
            raise ValueError('Review needs numeric shot.track IDs with the correct shot prefix')
    frames,shots = [],[]
    for i,frame in enumerate(report['frames']):
        if frame['frame']!=i or frame['shot']>=2**53:
            raise ValueError('Expected zero-based consecutive frames and safe integer shot numbers')
        frames.append([[p['id'],*p['xy'],p.get('confidence',1.0)] for p in frame['people']])
        shots.append(frame['shot'])
    data = {k:report[k] for k in ('width','height','fps')}
    data.update(frames=frames,shots=shots)
    fingerprint = sha256(_json(data).encode('utf-8')).hexdigest()
    data.update(scores,reportId=fingerprint,reviewCutoff=REVIEW_CUTOFF)
    return data


def _render(data, sample=False):
    html = (HERE / 'inspect_ids.template.html').read_text(encoding='utf-8')
    panel = (HERE / 'review_panel.html').read_text(encoding='utf-8')
    credit = json.loads((HERE / 'credit.json').read_text(encoding='utf-8'))
    for key,value in credit.items():
        html = html.replace('@@CREDIT_'+key.upper()+'@@',escape(value))
    label = 'Bundesliga sample' if sample else 'Local report'
    source = ('Roboflow Sports · Bundesliga clip 2e57b9_0.mp4. The points are estimated foot positions from YOLO11n and ByteTrack. ' if sample else '')
    html = html.replace('@@LABEL@@',label).replace('@@SOURCE@@',source)
    payload = _json(dict(data,sample=sample)).replace('<','\\u003c')
    return html.replace('@@REVIEW_PANEL@@',panel).replace('@@DATA@@',payload)


def review_html(report):
    """Build a standalone HTML inspector for the observations in a tracking report."""
    return _render(_prepare(report))


def review_summary(report, document):
    """Validate labels against the report and count decisions without changing tracks."""
    data = _prepare(report)
    if (not isinstance(document,dict) or set(document)!={'schema','reportId','model','decisions'}
            or document['schema']!=SCHEMA or document['reportId']!=data['reportId']
            or document['model']!=data['model'] or not isinstance(document['decisions'],list)):
        raise ValueError('Invalid review document or a different report or model')
    links = {(l['shot'],l['source'],l['target']):l for l in data['links'] if l['suggested']}
    counts = dict.fromkeys(LABELS,0)
    flagged = sum(l['score']<REVIEW_CUTOFF for l in links.values())
    below = dict.fromkeys(LABELS,0)
    for row in document['decisions']:
        if (not isinstance(row,dict) or set(row)!={'shot','source','target','decision'}
                or type(row['shot'])!=int or not isinstance(row['source'],str)
                or not isinstance(row['target'],str) or row['decision'] not in LABELS):
            raise ValueError('Invalid review decision')
        link = links.pop((row['shot'],row['source'],row['target']),None)
        if link is None:
            raise ValueError('Unknown or duplicate suggestion')
        counts[row['decision']] += 1
        if link['score']<REVIEW_CUTOFF:
            below[row['decision']] += 1
    return dict(model=data['model'],reportId=data['reportId'],reviewCutoff=REVIEW_CUTOFF,
                total=dict(counts,pending=len(links)),belowCutoff=dict(below,pending=flagged-sum(below.values())))
