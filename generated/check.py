"""Check the two local Barça reports and the reproducible tracking example."""
from pathlib import Path
import json
from PIL import Image

goals = json.loads(Path('goals.json').read_text(encoding='utf-8'))
assert len(goals) == 5
assert [sum(a['kind']=='pass' for a in g) for g in goals] == [31,27,14,4,11]
assert [g[-1]['clock'] for g in goals] == ['09:26','17:41','54:24','57:05','90:32']
for number, group in enumerate(goals,1):
    assert group[-1]['kind']=='shot'
    with Image.open(f'goal-{number}.png') as card:
        assert card.size == (1236,1210)
        card.verify()
    for action in group:
        for x,y in [action['start'],action['end']]:
            assert 0<=x<=120 and 0<=y<=80

page = Path('Barca.html').read_text(encoding='utf-8')
assert 'LOGOB64' not in page and 'DATASET' not in page
games, consumed = json.JSONDecoder().raw_decode(page.split('const data=',1)[1])
assert [len(g) for g in games] == [5,4]
for game in games:
    for goal in game:
        assert goal['s'][-1][0] == 'shot'
        assert goal['f'][-1][1] == goal['s'][-1][3]

report = json.loads(Path('examples/tracks.json').read_text())
assert len(report['frames'])==75 and report['fps']==25
assert sum(len(f['people']) for f in report['frames'])==1339
for index, frame in enumerate(report['frames']):
    assert frame['frame']==index
    assert frame['seconds']==index/report['fps']
    if index < 2:
        assert not frame['people']
    assert len({p['id'] for p in frame['people']})==len(frame['people'])
    for p in frame['people']:
        x,y = p['metres']
        assert 0<=x<=105 and 0<=y<=68
        assert p['id'].startswith(str(frame['shot'])+'.')
with Image.open('pitch.png') as pitch:
    assert pitch.size == (1170,908)
    pitch.verify()
print('OK • 5 kaarten, 9 goals, 75 voorbeeldframes en 1 veldprojectie')
