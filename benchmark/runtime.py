"""Measure the shipped recall model, optionally cross-check ONNX and log locally."""
import argparse
import gc
from hashlib import sha256
import json
from math import isfinite, ceil
from pathlib import Path
import platform
from statistics import median
from time import perf_counter_ns
import tracemalloc

from remontada.identity import _select
from remontada.recall import _inputs, _policy, _score, recall_ids, WEIGHTS

SAMPLE = Path(__file__).resolve().parents[1]/'examples/tracks.json'
TOLERANCE = 1e-12


def export_model(policy):
    """Map branch indices to the separate node and leaf tables of ONNX-ML v5."""
    from onnx import TensorProto, helper, checker
    double = TensorProto.DOUBLE
    roots,features,splits,weights = [],[],[],[]
    yes,no,yes_leaf,no_leaf = [],[],[],[]
    for tree in policy['trees']:
        roots.append(len(features))
        branch,leaf = {},{}
        for i,node in enumerate(tree):
            if isinstance(node,list):
                branch[i] = len(features)
                features.append(node[0])
                splits.append(node[1])
            else:
                leaf[i] = len(weights)
                weights.append(node)
        if 0 not in branch:
            raise ValueError('Expected a branching tree in recall.json')
        for index in branch:
            _,_,a,b = tree[index]
            yes.append(leaf[a] if a in leaf else branch[a])
            no.append(leaf[b] if b in leaf else branch[b])
            yes_leaf.append(int(a in leaf))
            no_leaf.append(int(b in leaf))

    def tensor(name,values,dtype=double):
        return helper.make_tensor(name,dtype,[len(values)],values)

    forest = helper.make_node('TreeEnsemble',['features'],['sum'],domain='ai.onnx.ml',
        n_targets=1,aggregate_function=1,tree_roots=roots,nodes_featureids=features,
        nodes_modes=tensor('modes',[0]*len(features),TensorProto.UINT8),
        nodes_splits=tensor('splits',splits),nodes_truenodeids=yes,nodes_falsenodeids=no,
        nodes_trueleafs=yes_leaf,nodes_falseleafs=no_leaf,leaf_targetids=[0]*len(weights),
        leaf_weights=tensor('weights',weights))
    bias = helper.make_node('Add',['sum','bias'],['logit'])
    sigmoid = helper.make_node('Sigmoid',['logit'],['score'])
    graph = helper.make_graph([forest,bias,sigmoid],'Remontada recall',
        [helper.make_tensor_value_info('features',double,[None,len(policy['features'])])],
        [helper.make_tensor_value_info('score',double,[None,1])],
        [tensor('bias',[policy['bias']])])
    model = helper.make_model(graph,producer_name='remontada-kao',ir_version=10,
              opset_imports=[helper.make_opsetid('',18),helper.make_opsetid('ai.onnx.ml',5)])
    helper.set_model_props(model,{'feature_order':json.dumps(policy['features']),
                                'version':policy['version'],'threshold':str(policy['threshold'])})
    checker.check_model(model)
    return model.SerializeToString()


def cpu_session(blob):
    import onnxruntime as ort
    options = ort.SessionOptions()
    options.intra_op_num_threads = options.inter_op_num_threads = 1
    return ort.InferenceSession(blob,sess_options=options,providers=['CPUExecutionProvider'])


def measure(fn,repeats):
    """Separate the warm timing distribution from the allocation measurement."""
    fn()
    samples = []
    for _ in range(repeats):
        start = perf_counter_ns()
        fn()
        samples.append((perf_counter_ns()-start)/1e6)
    gc.collect()
    tracemalloc.start()
    try:
        fn()
        _,peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    return dict(median_ms=round(median(samples),6),
                p95_ms=round(sorted(samples)[ceil(.95*repeats)-1],6),python_peak_bytes=peak)


def key(row):
    return row['shot'],row['source'],row['target']


def check_scores(edges,scores,reference,threshold):
    """Verify every score and the final one-to-one assignment, including ties."""
    pairs = {key(r):r for r in reference['links']}
    if not edges or len(pairs)!=len(edges) or {key(e) for e,_ in edges}!=set(pairs):
        raise ValueError('Different or empty candidate set')
    rows = []
    error = 0.
    for (e,_),score in zip(edges,scores,strict=True):
        diff = abs(float(score)-pairs[key(e)]['selection_score'])
        if not isfinite(diff) or diff>TOLERANCE:
            raise ValueError('A score differs from recall_ids')
        error = max(error,diff)
        rows.append(dict(e,score=float(score)))
    _select(rows,'score',threshold,'selected')
    if any(r['selected']!=pairs[key(r)]['selected'] for r in rows):
        raise ValueError('One-to-one selection changed')
    return dict(max_absolute_error=error,changed_decisions=0)


def run(repeats=30,onnx=False):
    if repeats<1:
        raise ValueError('Expected positive repeats')
    sample = SAMPLE.read_bytes()
    report = json.loads(sample)
    policy = _policy()
    _,edges = _inputs(report)
    reference = recall_ids(report)
    python_scores = lambda:[_score(row,policy) for _,row in edges]
    result = dict(sample_sha256=sha256(sample).hexdigest(),
                  model_sha256=sha256(WEIGHTS.read_bytes()).hexdigest(),
                  model=policy['version'],python=platform.python_version(),
                  machine=platform.machine(),system=platform.system(),repeats=repeats,
                  frames=len(report['frames']),tracks=len(reference['tracks']),
                  candidates=len(edges),selected=sum(e['selected'] for e in reference['links']),
                  features=len(policy['features']),trees=len(policy['trees']),
                  threshold=policy['threshold'],absolute_tolerance=TOLERANCE)
    check_scores(edges,python_scores(),reference,policy['threshold'])
    result['recall_pipeline'] = measure(lambda:recall_ids(report),repeats)
    result['python_model'] = measure(python_scores,repeats)
    blob = None
    if onnx:
        import numpy as np
        from importlib.metadata import version
        blob = export_model(policy)
        session = cpu_session(blob)
        # Input preparation, export and session creation are outside the timed batch.
        feed = {'features':np.asarray([x for _,x in edges],dtype=np.float64)}
        predict = lambda:session.run(['score'],feed)[0].ravel().tolist()
        parity = check_scores(edges,predict(),reference,policy['threshold'])
        result['onnx_model'] = dict(**measure(predict,repeats),**parity,
             onnx=version('onnx'),onnxruntime=version('onnxruntime'),numpy=np.__version__,
             provider=session.get_providers()[0],threads=1,model_bytes=len(blob),
             sha256=sha256(blob).hexdigest())
    if platform.system()=='Linux':
        import resource
        result['linux_process_peak_rss_bytes'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
    return result,blob


def log_local(folder,report):
    """Always use an explicit local store. Never log files or input features."""
    import os
    os.environ['MLFLOW_ENABLE_TELEMETRY'] = 'false'
    os.environ['MLFLOW_ALLOW_FILE_STORE'] = 'true'
    from mlflow import MlflowClient
    from mlflow.entities import Metric,Param
    from time import time
    client = MlflowClient(tracking_uri=folder.resolve().as_uri())
    name = 'remontada-recall'
    existing = client.get_experiment_by_name(name)
    experiment = existing.experiment_id if existing else client.create_experiment(name)
    run_id = client.create_run(experiment).info.run_id
    timestamp = int(time()*1000)
    metrics,params = [],[]
    for name,value in report.items():
        if isinstance(value,dict):
            for field,entry in value.items():
                label = name+'.'+field
                if isinstance(entry,(int,float)):
                    metrics.append(Metric(label,float(entry),timestamp,0))
                else:
                    params.append(Param(label,str(entry)))
        else:
            params.append(Param(name,str(value)))
    try:
        client.log_batch(run_id,metrics=metrics,params=params,synchronous=True)
        client.set_terminated(run_id)
    except Exception:
        client.set_terminated(run_id,'FAILED')
        raise
    return run_id


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repeats',type=int,default=30)
    parser.add_argument('--onnx',type=Path,help='Validate and save an ONNX file')
    parser.add_argument('--mlflow',type=Path,help='Directory for local MLflow tracking')
    parser.add_argument('--out',type=Path,help='New JSON results file')
    args = parser.parse_args()
    for path in (args.out,args.onnx):
        if path and path.exists():
            parser.error('Choose a new file for '+str(path))
    if args.out and args.onnx and args.out.resolve()==args.onnx.resolve():
        parser.error('Use different files for the model and report')
    result,blob = run(args.repeats,args.onnx is not None)
    if args.onnx:
        with args.onnx.open('xb') as f:
            f.write(blob)
    if args.mlflow:
        import sys
        print('Local MLflow run',log_local(args.mlflow,result),file=sys.stderr)
    content = json.dumps(result,indent=2,allow_nan=False)
    if args.out:
        with args.out.open('x',encoding='utf-8') as f:
            f.write(content+'\n')
    print(content)
