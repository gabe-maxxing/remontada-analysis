"""Build the standalone board from local StatsBomb event and lineup files."""
from pathlib import Path
import base64
import html
import json

def load_match(match_id):
    events = json.loads(Path(f'data/events/{match_id}.json').read_text())
    lineups = json.loads(Path(f'data/lineups/{match_id}.json').read_text())
    players = {}
    for team in lineups:
        for person in team['lineup']:
            name = person['player_nickname'] or person['player_name']
            players[person['player_id']] = [html.escape(name), int(person['jersey_number'])]

    def who(event):
        return players[event['player']['id']]

    goals = []
    for goal in events:
        if goal.get('shot',{}).get('outcome',{}).get('name') != 'Goal':
            continue
        steps = []
        for action in events:
            if action['index'] > goal['index']:
                break
            if action['possession'] != goal['possession'] or action['team'] != goal['team']:
                continue
            kind = action['type']['name'].lower()
            if kind not in ['pass','carry','shot']:
                continue
            details = action[kind]
            target = players[details['recipient']['id']][0] if 'recipient' in details else ''
            if 'outcome' in details and kind == 'pass':
                target = 'balverlies'
            clock = '%02d:%02d' % (action['minute'],action['second'])
            steps.append([kind,action['location'],details['end_location'][:2],who(action)[0],target,clock])
        snapshot = [[p['location'],*who(p),p['teammate']] for p in goal['shot'].get('freeze_frame',[])]
        snapshot.append([goal['location'],*who(goal),True])
        goals.append(dict(s=steps,f=snapshot,m=goal['minute']+1))
    return goals

matches = [load_match(69299),load_match(18236)]
assert [len(game) for game in matches] == [5,4]
logo = base64.b64encode(Path('assets/statsbomb.png').read_bytes()).decode('ascii')
template = Path('assets/board.template.html').read_text(encoding='utf-8')
credit = json.loads(Path('src/remontada/credit.json').read_text(encoding='utf-8'))
for key,value in credit.items():
    template = template.replace('@@CREDIT_'+key.upper()+'@@',html.escape(value))
payload = json.dumps(matches).replace('<',r'\u003c')
Path('Barca.html').write_text(template.replace('LOGOB64',logo).replace('DATASET',payload),encoding='utf-8')
print('Barca.html • 2 wedstrijden, 9 goals')
