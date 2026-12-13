"""Fit the recall model using only train sources. Do not mix draws across folds."""
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from itertools import groupby
import json
from pathlib import Path
from audit import counts
from metrics import positives
from sportsmot import _labels, _verified
from remontada.recall import _inputs, _score, INPUTS, VERSION, WEIGHTS

HERE = Path(__file__).resolve().parent
TRAIN = HERE/'recall_train.json'
DRAWS = ['train']+['train-r'+str(i) for i in range(1,7)]
PARAMS = dict(max_leaf_nodes=16,l2_regularization=1,max_iter=150,early_stopping=False,random_state=5)


def samples(job):
    from replay import replay
    prefix,name,relative,digest = job
    data = replay(_verified(relative,digest),prefix,name)
    tracks,edges = _inputs(data['report'])
    true = positives(tracks,[e for e,x in edges],data['truth'])
    return [(prefix+'/'+name,e,x,int((e['source'],e['target']) in true)) for e,x in edges]


def assigned(rows,scores):
    """Apply the same greedy one-to-one rule independently within each replay."""
    used = set()
    order = sorted(range(len(rows)),key=lambda i:(-scores[i],rows[i][1]['gap'],
                   rows[i][1]['source'],rows[i][1]['target']))
    for i in order:
        clip,e,_,hit = rows[i]
        slots = {(clip,e['shot'],'out',e['source']),(clip,e['shot'],'in',e['target'])}
        if used.isdisjoint(slots):
            used.update(slots)
            yield float(scores[i]),hit,clip.split('/')[1].rsplit('_c',1)[0]


def choose(ranked,eligible):
    """Maximise true links at 98% pooled precision and >=95% for each source."""
    hits,total = 0,0
    by_source = defaultdict(lambda:[0,0])
    best = None
    for threshold,group in groupby(ranked,key=lambda r:r[0]):
        for _,positive,source in group:
            by_source[source][0] += positive
            by_source[source][1] += 1
            hits += positive
            total += 1
        if (100*hits>=98*total and set(by_source)==set(eligible)
                and all(100*h>=95*n for h,n in by_source.values())
                and (best is None or hits>best['total']['tp'])):
            breakdown = {k:counts(h,n-h,eligible[k]) for k,(h,n) in sorted(by_source.items())}
            best = dict(threshold=threshold,total=counts(hits,total-hits,sum(eligible.values())),by_source=breakdown)
    if not best:
        raise ValueError('No threshold meets training precision constraints')
    return best


def portable(fitted):
    # scikit-learn 1.8 training only. Store numeric decisions and leaves, never pickle.
    trees = []
    for tree, in fitted._predictors:
        trees.append([float(n['value']) if n['is_leaf'] else
                     [int(n['feature_idx']),float(n['num_threshold']),int(n['left']),int(n['right'])]
                     for n in tree.nodes])
    return dict(version=VERSION,features=list(INPUTS),bias=fitted._baseline_prediction.item(),trees=trees)


def train(rows):
    import numpy as np
    import sklearn
    from sklearn.ensemble import HistGradientBoostingClassifier
    from threadpoolctl import threadpool_limits
    x = np.asarray([r[2] for r in rows])
    y = np.asarray([r[3] for r in rows])
    groups = np.asarray([r[0].split('/')[1].rsplit('_c',1)[0] for r in rows])
    sources = sorted(set(groups.tolist()))
    scores = np.zeros(len(rows))
    model = HistGradientBoostingClassifier(**PARAMS)
    with threadpool_limits(limits=1):
        for source in sources:
            held = groups==source
            model.fit(x[~held],y[~held])
            scores[held] = model.predict_proba(x[held])[:,1]
        eligible = {s:int(y[groups==s].sum()) for s in sources}
        policy = choose(assigned(rows,scores),eligible)
        model.fit(x,y)
        artifact = dict(portable(model),threshold=policy['threshold'])
        expected = model.predict_proba(x)[:,1]
    actual = np.asarray([_score(r[2],artifact) for r in rows])
    if not np.allclose(expected,actual,atol=1e-12,rtol=0):
        raise ValueError('Serialized trees changed scores')
    payload = (json.dumps(artifact,allow_nan=False,separators=(',',':'))+'\n').encode()
    log = dict(model_sha256=sha256(payload).hexdigest(),version=VERSION,sklearn=sklearn.__version__,
               params=PARAMS,draws=DRAWS,sources=sources,candidates=len(rows),
               pooled_floor=.98,source_floor=.95,**policy)
    WEIGHTS.write_bytes(payload)
    TRAIN.write_text(json.dumps(log,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    return log


if __name__=='__main__':
    jobs = [(prefix,*entry) for prefix in DRAWS for entry in _labels('train')]
    with ProcessPoolExecutor(max_workers=2) as pool:
        rows = [r for clip in pool.map(samples,jobs) for r in clip]
    print(train(rows))
