"""Query local StatsBomb events and perform a match as an original score."""
import csv
from dataclasses import dataclass, replace
import json
from pathlib import Path
import unicodedata
from .score import Note, SCALE, score, write_midi
from .scene import Scene
from .tactics import _point, xt_proxy


def _events(source):
    if isinstance(source,(str,Path)):
        source = json.loads(Path(source).read_text(encoding='utf-8'))
    if not isinstance(source,(list,tuple)) or not all(isinstance(e,dict) for e in source):
        raise ValueError('Expected an ordered list of match events')
    return tuple(source)


def _actor(event):
    actor = event.get('player',{})
    if not isinstance(actor,dict) or not isinstance(actor.get('name',''),str):
        raise ValueError('Invalid player record')
    return actor


def _complete(event):
    return isinstance(event.get('pass'),dict) and 'outcome' not in event['pass']


def _norm(name):
    return ''.join(c for c in unicodedata.normalize('NFKD',name.casefold()) if not unicodedata.combining(c))


def _lines(event):
    # A pass vector or shot freeze-frame alone cannot establish bypassed lines.
    n = event.get('pass',{}).get('line_breaks',event.get('line_breaks'))
    if n is not None and (type(n)!=int or n<0):
        raise ValueError('Invalid line_breaks annotation')
    return n


def _safe(value):
    # An editor may open the CSV in spreadsheet software.
    if isinstance(value,str) and value.lstrip().startswith(('=','+','-','@')):
        return "'"+value
    return value


def load(source):
    """Read a local event file or a list of events. No online lookup."""
    return Match(_events(source))


@dataclass(frozen=True)
class Match:
    events: tuple

    def player(self,player):
        if type(player)==int:
            ids = {player} if any(_actor(e).get('id')==player for e in self.events) else set()
        elif isinstance(player,str) and player.strip():
            key = _norm(player.strip())
            ids = {p['id'] for p in map(_actor,self.events) if p.get('id') is not None
                   and key in _norm(p.get('name',''))}
        else:
            raise ValueError('Expected a player name or numeric ID')
        if len(ids)!=1:
            raise ValueError('Expected one matching player. Try the numeric ID.')
        return Match(tuple(e for e in self.events if _actor(e).get('id') in ids))

    def passes(self):
        return Passes(tuple(e for e in self.events if _complete(e)))

    def orchestra(self):
        return orchestra(self.events)


@dataclass(frozen=True)
class Passes:
    events: tuple
    order: str = 'match'

    def under_pressure(self):
        return replace(self,events=tuple(e for e in self.events if e.get('under_pressure') is True))

    def breaking_lines(self,minimum=1):
        if type(minimum)!=int or minimum<1:
            raise ValueError('Expected a positive number of defensive lines')
        if any(_lines(e) is None for e in self.events):
            raise ValueError('Missing line_breaks annotations. This query requires a count for every selected pass.')
        return replace(self,events=tuple(e for e in self.events if _lines(e)>=minimum))

    def rank_by(self,key):
        """The expected_threat alias explicitly selects the geometric proxy."""
        if key not in ('match','expected_threat','xt_proxy'):
            raise ValueError('Expected match, expected_threat or xt_proxy')
        return replace(self,order='match' if key=='match' else 'xt_proxy')

    def results(self):
        rows = []
        for e in self.events:
            start = _point(e.get('location'))
            end = _point(e['pass'].get('end_location'))
            rows.append(dict(index=e.get('index'),period=e.get('period'),minute=e.get('minute'),
                             second=e.get('second'),player=_actor(e).get('name',''),
                             receiver=e['pass'].get('recipient',{}).get('name',''),
                             under_pressure=e.get('under_pressure') is True,line_breaks=_lines(e),
                             start_x=start[0],start_y=start[1],end_x=end[0],end_y=end[1],
                             xt_proxy=xt_proxy(start,end)))
        if self.order=='xt_proxy':
            rows.sort(key=lambda r:r['xt_proxy'],reverse=True)
        return rows

    def export_compound(self,path):
        """Write a review CSV, keeping match clock fields separate from audio timing."""
        rows = self.results()
        if not rows:
            raise ValueError('No matching passes')
        with Path(path).open('x',encoding='utf-8',newline='') as target:
            writer = csv.writer(target,lineterminator='\n')
            writer.writerow(rows[0].keys())
            for row in rows:
                writer.writerow([_safe(v) for v in row.values()])
        return Path(path)

    def compose(self,*,bpm=100):
        """Compose one player's completed passes in match order regardless of ranking."""
        ids = {_actor(e).get('id') for e in self.events}
        if len(ids)!=1 or None in ids:
            raise ValueError('Select completed passes from one player')
        clean = [dict(e,location=_point(e.get('location')),
                      **{'pass':dict(e['pass'],end_location=_point(e['pass'].get('end_location')))})
                 for e in self.events]
        return score(clean,next(iter(ids)),bpm=bpm)

    def visualize(self):
        """Return a self-contained SVG. Filled circles show the receiving end."""
        rows = self.results()
        paper,navy,gold,mint = '#FCF1D9','#101F3A','#FFCC67','#8CE1CC'
        scene = Scene(1080,860,navy)
        scene.text(60,60,f'{len(rows)} completed passes',30,paper)
        scene.text(1020,57,'ATTACK  →',18,gold,anchor='end')
        line = '#405671'
        scene.polyline([(60,100),(1020,100),(1020,740),(60,740),(60,100)],line,2)
        scene.line(540,100,540,740,line,2)
        scene.circle(540,420,74,line).circle(540,420,72,navy)
        for x,z in [(60,204),(1020,876)]:
            scene.polyline([(x,244),(z,244),(z,596),(x,596)],line,2)
        for row in reversed(rows):
            col = gold if row['under_pressure'] else mint
            x,y = 60+row['start_x']*8,100+row['start_y']*8
            u,v = 60+row['end_x']*8,100+row['end_y']*8
            scene.line(x,y,u,v,col,2).circle(u,v,5,col)
        scene.circle(65,790,5,gold).text(80,796,'Under pressure',18,gold)
        scene.circle(280,790,5,mint).text(295,796,'Other completed passes',18,mint)
        scene.text(1020,796,'Dots mark receptions',18,paper,anchor='end')
        scene.text(60,834,'Kaoly .kao   /   StatsBomb Open Data',15,paper)
        return scene.svg()


def orchestra(events):
    """Both teams, one timbre per passer or shooter. Timing is musical."""
    notes,voices = [],{}
    time,period = 400,None
    for event in _events(events):
        shot = event.get('shot')
        if not isinstance(shot,dict) and not _complete(event):
            continue
        actor = _actor(event)
        if type(actor.get('id'))!=int:
            raise ValueError('Expected numeric player ID')
        part = event.get('period',1)
        if period is not None and part!=period:
            time += 900
        period = part
        is_shot = isinstance(shot,dict)
        details = shot if is_shot else event['pass']
        # A shot can end outside the pitch, so use its launch point.
        xy = event.get('location') if is_shot else details.get('end_location')
        x,y = _point(xy)
        pressure = event.get('under_pressure') is True
        goal = is_shot and shot.get('outcome',{}).get('name')=='Goal'
        voice = voices.setdefault(actor['id'],len(voices))
        pitch = SCALE[round(x/120*(len(SCALE)-1))]
        strength = 1 if goal else .56 if is_shot else .31 if pressure else .22
        notes.append(Note(time/1000,pitch+(12 if goal else 0),(y/40-1)*.84,voice,strength,
                          actor.get('name') or str(actor['id'])))
        time += 850 if goal else 250 if is_shot else 96 if pressure else 120
        if len(notes)%8==0:
            time += 40
    if not notes:
        raise ValueError('Expected completed passes or shots')
    return notes


def orchestra_midi(notes,path):
    """Fold voices into 15 pitched General MIDI channels for a portable sketch."""
    if Path(path).exists():
        raise FileExistsError(path)
    write_midi(path,[replace(n,voice=n.voice%15) for n in notes],
               comment='Kaoly .kao | StatsBomb Open Data | Editing workflow inspired by Compound')
    return Path(path)
