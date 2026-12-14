"""Match-level StatsBomb analysis, independent of temporary video tracking IDs."""
from collections import defaultdict
import json
from math import hypot, fsum
from pathlib import Path
import re

PRESS_GAP = 5.0
GOAL_DISTANCE = hypot(120,40)
TEMPLATE = Path(__file__).with_name('tactics.template.html')


def _number(value,lo,hi,label):
    if type(value) not in (int,float) or not lo<=value<=hi:
        raise ValueError('Invalid '+label)
    return value


def _integer(value,label):
    if type(value)!=int or not 0<=value<2**53:
        raise ValueError('Invalid '+label)
    return value


def _point(value):
    if not isinstance(value,(list,tuple)) or len(value)<2:
        raise ValueError('Expected a StatsBomb location')
    # Match 69299 contains recorded positions at y=80.4. Project minor
    # touchline overshoots onto the pitch for display and the distance proxy.
    return [max(0,min(limit,_number(x,-1,limit+1,'pitch coordinate')))
            for x,limit in zip(value[:2],(120,80))]


def xt_proxy(start,end):
    """Signed progress towards (120,40), normalized by the farthest corner distance."""
    a,b = _point(start),_point(end)
    return (hypot(120-a[0],40-a[1])-hypot(120-b[0],40-b[1]))/GOAL_DISTANCE


def _register(index,entity):
    if not isinstance(entity,dict):
        raise ValueError('Expected a StatsBomb team or player')
    key = _integer(entity.get('id'),'entity ID')
    name = entity.get('name',str(key))
    if not isinstance(name,str) or not name.strip():
        raise ValueError('Expected a non-empty name')
    if key not in index or index[key]==str(key):
        index[key] = name
    return key


def _clock(event):
    period = _integer(event.get('period',1),'period')
    if period not in (1,2,3,4,5):
        raise ValueError('Expected period 1–5')
    offset = (0,45,90,105,120)[period-1]
    if 'timestamp' in event:
        stamp = event['timestamp']
        if not isinstance(stamp,str) or not re.fullmatch(r'[0-9]{2}:[0-5][0-9]:[0-5][0-9](?:\.[0-9]{1,6})?',stamp):
            raise ValueError('Expected a period-relative HH:MM:SS timestamp')
        h,m,s = stamp.split(':')
        seconds = int(h)*3600+int(m)*60+float(s)
    else:
        minute = _integer(event.get('minute'),'match minute')
        second = _number(event.get('second',0),0,59.999999,'second')
        seconds = (minute-offset)*60+second
    _number(seconds,0,6*3600,'period clock')
    return period,seconds,offset+int(seconds//60)


def _project(events):
    if not isinstance(events,list):
        raise ValueError('Expected the StatsBomb events array for one match')
    teams,players,rows = {},defaultdict(dict),[]
    for event in events:
        if not isinstance(event,dict) or not isinstance(event.get('type'),dict):
            raise ValueError('Expected StatsBomb events with a type')
        kind = event['type'].get('name')
        if kind not in ('Pass','Shot','Pressure'):
            continue
        period,seconds,minute = _clock(event)
        team = _register(teams,event.get('team'))
        player = _register(players[team],event.get('player'))
        row = dict(kind=kind,team=team,player=player,period=period,seconds=seconds,minute=minute)
        row['at'] = _point(event.get('location'))
        if kind=='Pass':
            p = event.get('pass')
            if not isinstance(p,dict):
                raise ValueError('Expected a pass object')
            row['complete'] = 'outcome' not in p
            if row['complete']:
                row['target'] = _register(players[team],p.get('recipient')) if p.get('recipient') is not None else None
                row['end'] = _point(p.get('end_location'))
                row['xt'] = xt_proxy(row['at'],row['end'])
        elif kind=='Shot':
            shot = event.get('shot')
            if not isinstance(shot,dict) or not isinstance(shot.get('outcome',{}),dict):
                raise ValueError('Expected a shot object and optional outcome')
            xg = shot.get('statsbomb_xg')
            row['xg'] = None if xg is None else _number(xg,0,1,'recorded xG')
            row['goal'] = shot.get('outcome',{}).get('name')=='Goal'
        else:
            possession = event.get('possession')
            row['possession'] = _integer(possession,'possession') if possession is not None else None
        rows.append(row)
    if not rows:
        raise ValueError('Expected a pass, shot or pressure event')
    rows.sort(key=lambda e:(e['period'],e['seconds']))
    return dict(teams=teams,players=dict(players),rows=rows,pressure_gap=PRESS_GAP)


def _totals(rows):
    passes = [r for r in rows if r['kind']=='Pass']
    completed = [r for r in passes if r['complete']]
    shots = [r for r in rows if r['kind']=='Shot']
    xg = [r['xg'] for r in shots if r['xg'] is not None]
    return dict(passes=len(passes),completed=len(completed),shots=len(shots),
                goals=sum(r['goal'] for r in shots),xg_shots=len(xg),xg=fsum(xg) if xg else None,
                xt_proxy=fsum(r['xt'] for r in completed),
                pressures=sum(r['kind']=='Pressure' for r in rows))


def _sequences(rows):
    # Work in the period clock. A possession change or a long gap starts a new episode.
    result = []
    for r in rows:
        if r['kind']!='Pressure':
            continue
        if (not result or r['period']!=result[-1]['period']
                or r['possession']!=result[-1]['possession']
                or round(r['seconds']-result[-1]['end'],6)>PRESS_GAP):
            result.append(dict(period=r['period'],possession=r['possession'],start=r['seconds'],
                               end=r['seconds'],count=0,players=[]))
        seq = result[-1]
        seq['end'] = r['seconds']
        seq['count'] += 1
        if r['player'] not in seq['players']:
            seq['players'].append(r['player'])
    return result


def tactics(events):
    """Return aggregate metrics, directed pass networks and team pressure episodes."""
    data = _project(events)
    teams = []
    for tid,team in sorted(data['teams'].items()):
        rows = [r for r in data['rows'] if r['team']==tid]
        links,by_player = defaultdict(list),defaultdict(list)
        for r in rows:
            by_player[r['player']].append(r)
            if r.get('complete') and r['target'] is not None:
                links[r['player'],r['target']].append(r['xt'])
        players = [dict(player_id=k,player=name,**_totals(by_player[k]))
                   for k,name in sorted(data['players'][tid].items())]
        edges = [dict(source=a,target=b,count=len(values),xt_proxy=fsum(values))
                 for (a,b),values in sorted(links.items(),key=lambda item:(-len(item[1]),item[0]))]
        teams.append(dict(team_id=tid,team=team,players=players,pass_network=edges,
                          pressing_sequences=_sequences(rows),**_totals(rows)))
    return dict(teams=teams,totals=_totals(data['rows']),source='StatsBomb Open Data',
                pressure_gap_seconds=PRESS_GAP,
                xt_proxy_method='Untrained signed progress towards (120,40) divided by hypot(120,40).')


def tactics_html(events):
    """Embed the minimal projection for local filtering. Keep the HTML private."""
    data = json.dumps(_project(events),ensure_ascii=True,separators=(',',':'),allow_nan=False)
    return TEMPLATE.read_text(encoding='utf-8').replace('@@TACTICS@@',data.replace('<','\\u003c'))
