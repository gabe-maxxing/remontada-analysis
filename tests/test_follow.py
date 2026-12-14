"""Keep viewer data shot-local, self-contained, and safe for offline use."""
from base64 import b64encode
from copy import deepcopy
import json
from unittest import TestCase
from remontada.follow import follow_html


def analysis():
    def_row = dict(id='7',xy=[100,90],metres=[17,40],box=[90,60,110,90],
                   team='A',team_confidence=.75,embedding=['not-for-export'])
    frames = [dict(frame=0,shot=1,people=[def_row],owner='7',reason='Possible control',
                   ball=dict(status='observed',xy=[102,89])),
              dict(frame=1,shot=1,people=[],owner=None,reason='Interpolated ball',
                   ball=dict(status='interpolated',xy=[104,89])),
              dict(frame=4,shot=2,people=[dict(def_row,metres=None,team=None,box=None)],
                   owner=None,reason='No ball',ball=dict(status='missing',xy=None))]
    return dict(width=320,height=180,fps=25,frames=frames,illustrative=True)


def payload(html):
    return json.loads(html.split('<script id="data" type="application/json">')[1].split('</script>')[0])


class FollowTests(TestCase):
    def test_cut_gap_reuse_and_no_fabricated_positions(self):
        value = analysis()
        saved = deepcopy(value)
        html = follow_html(value,player=7)
        self.assertEqual(value,saved)
        doc = payload(html)
        self.assertEqual(doc['player'],'7')
        self.assertTrue(doc['illustrative'])
        self.assertEqual([(r['frame'],r['shot']) for r in doc['frames']],[(0,1),(1,1),(4,2)])
        self.assertEqual([r['ball']['status'] for r in doc['frames']],['observed','interpolated','missing'])
        self.assertIsNone(doc['frames'][2]['people'][0]['metres'])
        self.assertIsNone(doc['frames'][2]['people'][0]['team'])
        self.assertNotIn('not-for-export',html)
        self.assertNotIn('data:video/mp4;base64,',html)
        self.assertNotIn('https://',html)

    def test_untrusted_labels_and_focus(self):
        value = analysis()
        key = '</script><img src=x onerror=alert(1)> & " @@VIDEO@@'
        row = value['frames'][0]
        row['people'][0]['id'] = row['reason'] = row['owner'] = key
        value['focus'] = dict(id=key)
        html = follow_html(value)
        self.assertEqual(payload(html)['player'],key)
        self.assertEqual(payload(html)['frames'][0]['reason'],key)
        self.assertNotIn('<img src=x',html)
        self.assertNotIn('.innerHTML',html)
        self.assertEqual(html.count('</script>'),2)
        self.assertEqual(payload(follow_html(value,player='7'))['player'],'7')
        with self.assertRaises(ValueError):
            follow_html(value,player='missing')

    def test_embedded_bytes_are_opt_in_and_bounded(self):
        video = b'\x00\x00\x00\x18ftypisom</script>'
        html = follow_html(analysis(),video=video)
        self.assertEqual(html.count(b64encode(video).decode()),1)
        self.assertEqual(html.count('</script>'),2)
        for bad in (b'',b'not-an-mp4-file','local.mp4',video+bytes(24*1024*1024)):
            with self.assertRaises(ValueError):
                follow_html(analysis(),video=bad)

    def test_duplicate_and_invalid_observations(self):
        for patch in [dict(team='unknown'),dict(team_confidence=True),dict(box=[30,40,20,50]),
                      dict(xy=[3,float('nan')]),dict(metres=[106,12]),dict(id='')]:
            value = analysis()
            value['frames'][0]['people'][0].update(patch)
            with self.assertRaises(ValueError):
                follow_html(value)
        value = analysis()
        people = value['frames'][0]['people']
        people.append(dict(people[0]))
        with self.assertRaises(ValueError):
            follow_html(value)

    def test_malformed_timeline_ball_and_owner(self):
        for patch in [dict(fps=0),dict(width=float('inf')),dict(height=None),dict(frames=[])]:
            with self.assertRaises(ValueError):
                follow_html(dict(analysis(),**patch))
        for patch in [dict(frame=0),dict(owner='absent'),dict(shot=-1),
                      dict(ball=dict(status='missing',xy=[10,20])),dict(ball=dict(status='observed'))]:
            value = analysis()
            value['frames'][1].update(patch)
            with self.assertRaises(ValueError):
                follow_html(value)

    def test_manual_and_optical_are_not_ordinary_detector_hits(self):
        for source in ('manual','optical','seed'):
            value = analysis()
            value['frames'][0]['ball']['source'] = source
            html = follow_html(value)
            self.assertEqual(payload(html)['frames'][0]['ball']['source'],source)
            self.assertIn('Mark ball',html)
            self.assertIn('seeds.json',html)
        value['frames'][0]['ball']['source'] = 'detector'
        self.assertEqual(payload(follow_html(value))['frames'][0]['ball']['status'],'observed')
