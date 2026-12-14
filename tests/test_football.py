"""Match queries use recorded fields and keep the performance in event order."""
from copy import deepcopy
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from xml.etree import ElementTree

from remontada import football, score
from remontada.scorepack import encode_notes, decode_notes


def passed(index,x=75,player=10,name='Lionel Andrés Messi'):
    return {'index':index,'period':1,'minute':4,'second':20,'player':dict(id=player,name=name),
            'location':[60,40],'pass':dict(end_location=[x,40],recipient=dict(id=7,name='Villa'))}


class FootballTests(TestCase):
    def test_partial_name_pressure_progress_and_order(self):
        events = [passed(1,20),passed(2,116),passed(3),passed(4,70,42,'Marta')]
        events[0]['under_pressure'] = True
        events[1]['under_pressure'] = True
        events[2]['pass']['outcome'] = dict(name='Incomplete')
        original = deepcopy(events)
        match = football.load(events)
        rows = match.player('andres messi').passes()
        ranked = rows.under_pressure().rank_by('expected_threat')
        self.assertEqual([r['index'] for r in ranked.results()],[2,1])
        self.assertLess(ranked.results()[1]['xt_proxy'],0)
        self.assertEqual(ranked.order,'xt_proxy')
        self.assertEqual(ranked.compose(),score(events,10))
        self.assertEqual([r['index'] for r in rows.results()],[1,2])
        self.assertEqual(match.player(10).passes().results(),rows.results())
        self.assertEqual(events,original)
        with self.assertRaises(ValueError):
            match.passes().compose()
        with self.assertRaises(ValueError):
            rows.rank_by('unknown')

    def test_missing_lines_never_treated_as_zero(self):
        a,b = passed(1),passed(2)
        a['line_breaks'] = 1
        with self.assertRaisesRegex(ValueError,'line_breaks'):
            football.load([a,b]).passes().breaking_lines(2)
        b['pass']['line_breaks'] = 2
        q = football.load([a,b]).passes().breaking_lines(2)
        self.assertEqual([r['index'] for r in q.results()],[2])
        with self.assertRaises(ValueError):
            q.breaking_lines(False)

    def test_svg_file_and_csv_safety(self):
        event = passed(1,80,name='=SUM(A1)')
        event['pass']['recipient']['name'] = ' @formula'
        with TemporaryDirectory() as folder:
            data = Path(folder)/'game.json'
            data.write_text(json.dumps([event]))
            query = football.load(data).player(10).passes()
            path = query.export_compound(Path(folder)/'check.csv')
            rows = list(csv.DictReader(path.read_text().splitlines()))
            self.assertEqual(rows[0]['player'],"'=SUM(A1)")
            self.assertEqual(rows[0]['receiver'],"' @formula")
            with self.assertRaises(FileExistsError):
                query.export_compound(path)
            svg = ElementTree.fromstring(query.visualize())
            self.assertEqual(svg.get('viewBox'),'0 0 1080 860')
            self.assertNotIn('=SUM',query.visualize())

    def test_ambiguous_names_and_corrupt_data(self):
        match = football.load([passed(1),passed(2,70,42,'Messi Jr')])
        for bad in ['Messi','',99]:
            with self.assertRaises(ValueError):
                match.player(bad)
        with self.assertRaises(ValueError):
            football.load([passed(1,999)]).passes().results()
        with self.assertRaises(ValueError):
            football.load([1,2])
        with self.assertRaises(ValueError):
            football.orchestra([])

    def test_orchestra_goal_pressure_pan_and_midi(self):
        a,b,c = passed(1),passed(2),passed(3,60,8,'Other')
        b.update(under_pressure=True)
        a['pass']['end_location'][1] = 4
        c['pass']['end_location'][1] = 76
        goal = dict(period=2,player=c['player'],location=[106,40],shot=dict(outcome=dict(name='Goal')))
        notes = football.orchestra([a,b,c,goal])
        self.assertEqual(notes,football.load([a,b,c,goal]).orchestra())
        self.assertEqual([n.voice for n in notes],[0,0,1,1])
        self.assertLess(notes[0].pan,0)
        self.assertGreater(notes[2].pan,0)
        self.assertLess(notes[2].time-notes[1].time,notes[1].time-notes[0].time)
        self.assertEqual(notes[-1].velocity,1)
        self.assertGreater(notes[-1].time-notes[-2].time,.9)
        self.assertEqual(decode_notes(encode_notes(notes)),notes)
        with TemporaryDirectory() as folder:
            large = football.orchestra([passed(i,60,i,str(i)) for i in range(27)])
            midi = football.orchestra_midi(large,Path(folder)/'match.mid')
            self.assertTrue(midi.read_bytes().startswith(b'MThd'))
            with self.assertRaises(FileExistsError):
                football.orchestra_midi(large,midi)

    @skipUnless(Path('data/events/18236.json').exists(),'Local Wembley data optional')
    def test_wembley(self):
        match = football.load('data/events/18236.json')
        query = match.player('Messi').passes()
        self.assertEqual(len(query.compose()),97)
        self.assertEqual(len(query.under_pressure().results()),16)
        with self.assertRaisesRegex(ValueError,'line_breaks'):
            query.breaking_lines(2)
        self.assertEqual(len(match.passes().results()),1033)
        notes = match.orchestra()
        self.assertEqual(len(notes),1059)
        self.assertEqual(len({n.voice for n in notes}),27)
        self.assertEqual(sum(n.velocity==1 for n in notes),4)
        self.assertEqual(decode_notes(encode_notes(notes)),notes)
