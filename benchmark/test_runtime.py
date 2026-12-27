"""Check the real 37-track fixture without requiring ONNX, MLflow or a GPU."""
from hashlib import sha256
from importlib.util import find_spec
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase,skipUnless
from runtime import SAMPLE,TOLERANCE,WEIGHTS,run,check_scores,log_local
from shirt_runtime import scenes
from remontada.vision import observations


class RuntimeTests(TestCase):
    def test_shirt_runtime_covers_both_clear_and_crowded_frames(self):
        cases = {}
        for name,image,boxes in scenes():
            people = observations(image,boxes)
            self.assertEqual(len(people),22)
            self.assertTrue(all(len(p['embedding'])==64 for p in people))
            cases[name] = sum(p['occlusion']>0 for p in people)
        self.assertEqual(cases,dict(small=0,normal=0,crowded=20,large=0))

    def test_python_fixture_and_published_contract(self):
        stored = json.loads(Path(__file__).with_name('runtime.json').read_text())
        result,blob = run(1)
        self.assertIsNone(blob)
        self.assertNotIn('onnx_model',result)
        self.assertEqual(stored['sample_sha256'],sha256(SAMPLE.read_bytes()).hexdigest())
        self.assertEqual(stored['model_sha256'],sha256(WEIGHTS.read_bytes()).hexdigest())
        for field in ('model','candidates','selected','trees','frames','tracks','features','threshold'):
            self.assertEqual(result[field],stored[field])
        for method in ('python_model','recall_pipeline'):
            self.assertGreater(result[method]['median_ms'],0)
            self.assertGreaterEqual(result[method]['p95_ms'],result[method]['median_ms'])
            self.assertGreater(result[method]['python_peak_bytes'],0)
        self.assertEqual(stored['onnx_model']['changed_decisions'],0)
        self.assertLessEqual(stored['onnx_model']['max_absolute_error'],TOLERANCE)

    def test_score_parity_does_not_imply_decision_parity(self):
        edge = dict(shot=1,source='a',target='b',gap=1)
        ref = dict(links=[dict(edge,selected=True,selection_score=.5)])
        for score in (.5-TOLERANCE/2,.7,float('nan')):
            with self.assertRaises(ValueError):
                check_scores([(edge,())],[score],ref,.5)

    @skipUnless(find_spec('onnx') and find_spec('onnxruntime'),'Optional ONNX CPU dependencies')
    def test_onnx_inference_matches_every_score_and_pick(self):
        result,blob = run(1,True)
        scores = result['onnx_model']
        self.assertEqual(scores['sha256'],sha256(blob).hexdigest())
        self.assertEqual(scores['changed_decisions'],0)
        self.assertLessEqual(scores['max_absolute_error'],TOLERANCE)
        self.assertEqual(scores['provider'],'CPUExecutionProvider')

    @skipUnless(find_spec('mlflow'),'Optional local MLflow tracking')
    def test_local_tracking_round_trip(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)/'mlruns'
            run_id = log_local(folder,dict(model='fixture',python_model=dict(median_ms=1.5)))
            from mlflow import MlflowClient
            saved = MlflowClient(tracking_uri=folder.resolve().as_uri()).get_run(run_id)
            self.assertEqual(saved.info.status,'FINISHED')
            self.assertEqual(saved.data.params['model'],'fixture')
            self.assertEqual(saved.data.metrics['python_model.median_ms'],1.5)
