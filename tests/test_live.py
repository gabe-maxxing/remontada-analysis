"""A live viewer sees one projected frame and no source clip or credentials."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from remontada.live import write_live


def sample(frame=50):
    person = dict(id='2.9',xy=[120,80],confidence=.83,embedding=[.1,.2],name='secret')
    current = dict(frame=frame,shot=2,people=[person],ball_candidates=[[9,10,13,16]],path='secret')
    return dict(width=960,height=540,fps=25,secret='secret',frames=[dict(frame=1),current])


class LiveTests(TestCase):
    def test_initial_projection_and_latest_only(self):
        with TemporaryDirectory() as d:
            root = Path(d)/'tracking'
            report = sample()
            before = deepcopy(report)
            path = write_live(root,report)
            self.assertEqual(report,before)
            self.assertEqual(path,root/'status.json')
            status = json.loads(path.read_text())
            self.assertEqual(status['seconds'],2)
            self.assertEqual(status['ball_centres'],[[11,13]])
            self.assertEqual(status['people'],[dict(id='2.9',xy=[120,80],confidence=.83)])
            self.assertNotIn('secret',path.read_text())
            self.assertNotIn('embedding',path.read_text())
            page = (root/'index.html').read_text(encoding='utf-8')
            self.assertIn("fetch('status.json'",page)
            self.assertIn('Content-Security-Policy',page)
            self.assertNotIn('innerHTML',page)
            report = sample(78)
            report['frames'][-1].update(people=[],ball_candidates=[])
            write_live(root,report)
            latest = json.loads(path.read_text())
            self.assertEqual((latest['frame'],latest['people'],latest['ball_centres']),(78,[],[]))
            self.assertEqual(sorted(p.name for p in root.iterdir()),['index.html','status.json'])

    def test_existing_directory_and_external_edits_are_protected(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            root.joinpath('unrelated').write_text('kept')
            with self.assertRaises(ValueError):
                write_live(root,sample())
            self.assertEqual(root.joinpath('unrelated').read_text(),'kept')
            self.assertFalse(root.joinpath('index.html').exists())
            folder = root/'session'
            output = write_live(folder,sample())
            output.write_text('leave me alone')
            with self.assertRaises(ValueError):
                write_live(folder,sample(51))
            self.assertEqual(output.read_text(),'leave me alone')

    def test_symlinks_are_refused(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            folder = root/'session'
            folder.mkdir()
            try:
                (root/'alias').symlink_to(folder,target_is_directory=True)
            except OSError:
                self.skipTest('Directory symlinks are unavailable')
            with self.assertRaises(ValueError):
                write_live(root/'alias',sample())
            status = write_live(folder,sample())
            other = root/'other'
            other.write_text('safe')
            status.unlink()
            status.symlink_to(other)
            with self.assertRaises(ValueError):
                write_live(folder,sample(52))
            self.assertEqual(other.read_text(),'safe')

    def test_malformed_data_never_replaces_current_frame(self):
        with TemporaryDirectory() as d:
            target = write_live(d,sample())
            previous = target.read_bytes()
            for fields in [dict(frame=-1),dict(people=[dict(id='secret',xy=[.1,.2])]),
                           dict(ball_candidates=[[0,0,float('nan'),1]]),
                           dict(people=[dict(id=2,xy=[0,0])]*2)]:
                report = sample(51)
                report['frames'][-1].update(fields)
                with self.assertRaises(ValueError):
                    write_live(d,report)
            self.assertEqual(target.read_bytes(),previous)

    def test_failed_atomic_replace_keeps_previous(self):
        with TemporaryDirectory() as d:
            target = write_live(d,sample())
            before = target.read_bytes()
            with patch.object(Path,'replace',side_effect=OSError('disk error')),self.assertRaises(OSError):
                write_live(d,sample(51))
            self.assertEqual(target.read_bytes(),before)
            self.assertEqual(len(list(Path(d).iterdir())),2)
            write_live(d,sample(52))
            self.assertEqual(json.loads(target.read_text())['frame'],52)

    def test_parallel_readers_never_see_partial_json(self):
        with TemporaryDirectory() as d:
            target = write_live(d,sample())
            def read_many():
                for _ in range(80):
                    row = json.loads(target.read_text())
                    self.assertEqual(row['seconds'],row['frame']/25)
            with ThreadPoolExecutor(max_workers=2) as pool:
                reader = pool.submit(read_many)
                for frame in range(51,72):
                    write_live(d,sample(frame))
                reader.result()
            self.assertEqual(json.loads(target.read_text())['frame'],71)
