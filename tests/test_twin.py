"""A replay must never infer pitch coordinates from a pixel-only report."""
import json
from copy import deepcopy
from unittest import TestCase

from remontada.twin import demo_twin, twin_html


def payload(html):
    return json.loads(html.split('<script type="application/json" id="data">',1)[1].split('</script>',1)[0])


def sample():
    return dict(fps=25,frames=[dict(frame=100,shot=1,people=[dict(id='7',metres=[42.8,64],confidence=.91)])])


class PitchTwinTests(TestCase):
    def test_simulated_drill_is_explicit_and_portable(self):
        html = twin_html(demo_twin())
        data = payload(html)
        self.assertTrue(data['simulated'])
        self.assertEqual(len(data['frames']),300)
        self.assertEqual(len(data['tracks']),22)
        self.assertEqual(len(data['frames'][133][2]),21)
        self.assertNotIn('@@TRACKS@@',html)
        self.assertNotIn('src="http',html)
        self.assertIn("default-src 'none'",html)

    def test_missing_positions_and_shot_scoped_ids(self):
        report = sample()
        report['frames'].append(dict(frame=103,shot=2,people=[dict(id='7',metres=[0,68]),dict(id=4,xy=[2,2])]))
        old = deepcopy(report)
        data = payload(twin_html(report))
        self.assertEqual(report,old)
        self.assertFalse(data['simulated'])
        self.assertEqual(data['tracks'],[[1,'7'],[2,'7']])
        self.assertEqual(data['omitted'],1)
        self.assertEqual(data['frames'],[[100,1,[[0,42.8,64,None,.91]]],[103,2,[[1,0,68,None,None]]]])

    def test_no_pixel_fallback(self):
        report = sample()
        report['frames'][0]['people'] = [dict(id=1,xy=[22,17],metres=None)]
        with self.assertRaisesRegex(ValueError,'PITCH'):
            twin_html(report)

    def test_unsafe_text_and_unused_values(self):
        report = sample()
        name = '</script><img src=x onerror=alert(1)> & 🟠'
        report['frames'][0]['people'][0].update(id=name,embedding=['private pixels'])
        page = twin_html(report)
        self.assertEqual(payload(page)['tracks'][0][1],name)
        self.assertNotIn(name,page)
        self.assertNotIn('private pixels',page)
        self.assertEqual(page.count('</script>'),2)

    def test_invalid_coordinates_and_duplicates(self):
        for pos in [[1,69],[106,1],[-1,0],[1,2,3],[True,1],[0,float('nan')],['x',1]]:
            report = sample()
            report['frames'][0]['people'][0]['metres'] = pos
            with self.assertRaises(ValueError):
                twin_html(report)
        report = sample()
        report['frames'][0]['people'] *= 2
        with self.assertRaises(ValueError):
            twin_html(report)

    def test_reject_bad_time_and_cut_order(self):
        for frames in [[(3,1),(2,1)],[(1,1),(1,1)],[(0,1),(1,2),(2,1)]]:
            report = sample()
            report['frames'] = [dict(report['frames'][0],frame=n,shot=s) for n,s in frames]
            with self.assertRaises(ValueError):
                twin_html(report)
