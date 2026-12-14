"""Reproducible totals, pressure boundaries and safe offline embedding."""
from copy import deepcopy
import json
from math import hypot
from pathlib import Path
import unittest

from remontada.tactics import tactics, tactics_html, xt_proxy

WEMBLEY = Path(__file__).resolve().parents[1]/'data/events/18236.json'


def event(kind,player,seconds=0,team=2,period=1,possession=5):
    return dict(type=dict(name=kind),period=period,timestamp=f"00:00:{seconds:06.3f}",
                possession=possession,team=dict(id=team,name='Club '+str(team)),
                player=dict(id=player,name='Player '+str(player)),location=[40,40])


def passing(a,b,outcome=None):
    e = event('Pass',a)
    e['pass'] = dict(recipient=dict(id=b,name='Player '+str(b)),end_location=[90,40])
    if outcome is not None:
        e['pass']['outcome'] = dict(name=outcome)
    return e


class TacticsTests(unittest.TestCase):
    def test_directed_network_and_unattributed_completions(self):
        rows = [passing(1,2),passing(2,1),passing(1,2),passing(2,3,'Out'),passing(1,4)]
        del rows[-1]['pass']['recipient']
        before = deepcopy(rows)
        report = tactics(rows)
        self.assertEqual(rows,before)
        self.assertEqual((report['totals']['completed'],report['totals']['passes']),(4,5))
        team = report['teams'][0]
        self.assertEqual([(r['source'],r['target'],r['count']) for r in team['pass_network']],[(1,2,2),(2,1,1)])
        self.assertAlmostEqual(team['xt_proxy'],200/hypot(120,40))
        self.assertIn('Untrained',report['xt_proxy_method'])

    def test_signed_progress_and_touchline_rounding(self):
        self.assertEqual(xt_proxy([0,0],[120,40]),1)
        self.assertEqual(xt_proxy([120,40],[0,80]),-1)
        self.assertEqual(xt_proxy([53.6,80.4],[53.6,80]),0)
        for value in (float('nan'),125,-3,True):
            with self.assertRaises(ValueError):
                xt_proxy([value,0],[120,40])

    def test_xg_counts_recorded_values_only(self):
        rows = [dict(event('Shot',1),shot=s) for s in ({},{'statsbomb_xg':0},
                {'statsbomb_xg':.34,'outcome':{'name':'Goal'}})]
        total = tactics(rows)['totals']
        self.assertEqual((total['goals'],total['shots'],total['xg_shots'],total['xg']),(1,3,2,.34))
        self.assertIsNone(tactics(rows[:1])['totals']['xg'])
        for bad in (True,'1',1.001,-.1,float('nan')):
            with self.assertRaises(ValueError):
                tactics([dict(rows[0],shot={'statsbomb_xg':bad})])

    def test_pressure_period_team_possession_and_gap(self):
        events = [event('Pressure',2,1),event('Pressure',1,6),event('Pressure',1,11.001),
                  event('Pressure',1,11.2,possession=6),event('Pressure',2,11.4,period=2,possession=6),
                  event('Pressure',3,2,team=5)]
        report = tactics(events[::-1])
        a,b = report['teams']
        self.assertEqual([s['count'] for s in a['pressing_sequences']],[2,1,1,1])
        first = a['pressing_sequences'][0]
        self.assertEqual((first['start'],first['end'],first['players']),(1,6,[2,1]))
        self.assertEqual(b['pressures'],1)

    def test_minute_fallback_and_invalid_input(self):
        e = event('Pressure',2,period=2)
        del e['timestamp']
        e.update(minute=46,second=10)
        self.assertEqual(tactics([e])['teams'][0]['pressing_sequences'][0]['start'],70)
        for invalid in ([],{},[None],[dict(e,timestamp='00:90:00')],[dict(e,team={'id':True})],
                        [dict(e,player={'id':2**54})],[dict(e,period=9)]):
            with self.assertRaises(ValueError):
                tactics(invalid)

    def test_private_html_uses_projection_and_escapes_text(self):
        e = passing(1,2)
        e['player']['name'] = '</script><img src=x onerror=alert(1)>'
        e['extra'] = 'OMIT-THIS-RAW-FIELD'
        page = tactics_html([e])
        self.assertNotIn(e['player']['name'],page)
        self.assertNotIn(e['extra'],page)
        self.assertNotIn('innerHTML',page)
        self.assertIn('Content-Security-Policy',page)
        self.assertIn('data:image/png;base64,',page)
        self.assertNotIn('@@TACTICS@@',page)
        model = json.loads(page.split('type="application/json">')[1].split('</script>')[0])
        self.assertEqual(model['players']['2']['1'],e['player']['name'])

    @unittest.skipUnless(WEMBLEY.is_file(),'Local StatsBomb Open Data optional')
    def test_wembley(self):
        report = tactics(json.loads(WEMBLEY.read_text(encoding='utf-8')))
        self.assertEqual(report['totals']['shots'],26)
        barca = next(t for t in report['teams'] if t['team_id']==217)
        self.assertEqual((barca['completed'],barca['passes'],barca['pressures']),(731,827,143))
        self.assertEqual(len(barca['pressing_sequences']),101)
        self.assertAlmostEqual(barca['xg'],1.931535626)
        self.assertEqual(next(p['completed'] for p in barca['players'] if p['player_id']==5503),97)
