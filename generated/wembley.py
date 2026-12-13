"""Audit recorded positions and temporary tracker IDs in two independent sources."""
from pathlib import Path
from collections import Counter
import json
from datetime import time

def seconds(action):
    stamp = time.fromisoformat(action['timestamp'])
    return stamp.hour*3600 + stamp.minute*60 + stamp.second + stamp.microsecond/1000000

def wembley(path):
    events = json.loads(path.read_text(encoding="utf-8"))
    goals = [e for e in events if e.get('shot',{}).get('outcome',{}).get('name') == 'Goal']
    assert len(goals) == 4
    first = goals[0]
    assist = next(e for e in events if e['id'] == first['shot']['key_pass_id'])
    carry = next(e for e in events if e['type']['name']=='Carry' and assist['id'] in e.get('related_events',[]) and e['player']['id']==assist['player']['id'])
    assert 'Xavier' in assist['player']['name'] and 'Pedro' in first['player']['name']
    assert carry['period']==assist['period']==first['period']
    snapshots = []
    for goal in goals:
        players = {p['player']['id'] for p in goal['shot']['freeze_frame']}
        players.add(goal['player']['id'])
        snapshots.append(len(players))
    return dict(positions_including_shooter=snapshots, xavi_carry_s=round(seconds(assist)-seconds(carry),3), pass_to_shot_s=round(seconds(first)-seconds(assist),3))

def tracking(path):
    clip = json.loads(path.read_text(encoding="utf-8"))
    frames = clip['frames']
    ids = Counter(p['id'] for f in frames for p in f['people'])
    assert all(len({p['id'] for p in f['people']})==len(f['people']) for f in frames)
    return dict(frames=len(frames), seconds=len(frames)/clip['fps'], segments=len(set(f['shot'] for f in frames)),
                distinct_emitted_ids=len(ids), visible_in_10_or_fewer_frames=sum(n<=10 for n in ids.values()),
                frames_with_ball_candidates=sum(bool(f['ball_candidates']) for f in frames),
                max_simultaneous_ids=max(len(f['people']) for f in frames))

measurements = tracking(Path('examples/tracks.json'))
print('Bundesliga sample • temporary IDs, including possible officials')
print(json.dumps(measurements,indent=2))
assert measurements['distinct_emitted_ids']==37 and measurements['frames']==75
match = Path('data/events/18236.json')
if match.exists():
    result = wembley(match)
    print('2011 Champions League final • StatsBomb Open Data • match 18236')
    print(json.dumps(result,indent=2))
    assert result['positions_including_shooter']==[6,10,13,13]
    assert result['xavi_carry_s']==3.793 and result['pass_to_shot_s']==1.958
else:
    print('For the Wembley analysis, run data.kao or python generated/data.py first.')
