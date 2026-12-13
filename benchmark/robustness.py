"""Re-run the frozen selector on every draw from the original sensitivity study."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from selection_study import HERE, VALID, WEIGHTS, evaluate, pool
from study import save
from replay import replay
from sportsmot import _labels, _verified


def rerun(args):
    prefix,name,path,digest = args
    clip = replay(_verified(path,digest),prefix,name)
    return evaluate(clip['report'],clip['truth'])


def run():
    base = json.loads(VALID.read_text())
    digest = sha256(WEIGHTS.read_bytes()).hexdigest()
    if base['model_sha256']!=digest:
        raise ValueError('Different selector')
    labels = list(_labels('val'))
    sensitivity = json.loads((HERE/'sensitivity.json').read_text())
    results = {}
    with ProcessPoolExecutor(max_workers=2) as workers:
        for draw in sensitivity['draws']:
            name = draw['prefix']
            result = pool(workers.map(rerun,[(name,*row) for row in labels]))
            if name=='val' and result!=base['total']:
                raise ValueError('Cannot reproduce primary validation')
            if result['tp']+result['fn']!=draw['total']['links']['positives']:
                raise ValueError('Handovers differ from reference replay')
            results[name] = result
            print(name,result['precision'],result['recall'],flush=True)
    save(HERE/'robustness.json',dict(selection_sha256=digest,draws=results))


if __name__=='__main__':
    run()
