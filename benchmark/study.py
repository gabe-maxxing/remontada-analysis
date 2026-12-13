"""Fit on SportsMOT train only, lock coefficients, then evaluate held-out clips."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import numpy as np
from metrics import measure, positives, summarize
from sportsmot import _labels
from remontada.identity import TRACK, PAIR, _features, _score, _select


HERE = Path(__file__).resolve().parent
MODEL = HERE.parent/'src/remontada/weights.json'
REPORTS = HERE.parent/'data/replay'
VERSION = 'remontada-0.2.0'


def load(split):
    for name,_,_ in _labels(split):
        data = json.loads((REPORTS/split/(name+'.json')).read_text())
        rows,edges = _features(data['report'])
        yield name,rows,edges,data['truth']


def fit(samples,names):
    """Fractional binomial logistic regression. Newton steps with L2 penalty."""
    x,y,n = map(lambda data: np.asarray(data,dtype=float),zip(*samples))
    mean,sd = x.mean(axis=0),x.std(axis=0)
    sd[sd<1e-8] = 1
    design = np.column_stack((np.ones(len(x)),(x-mean)/sd))
    penalty = np.eye(design.shape[1])*10
    penalty[0,0] = 0
    coeff = np.zeros(design.shape[1])
    for step in range(60):
        prob = 1/(1+np.exp(-np.clip(design@coeff,-40,40)))
        gradient = design.T@(n*prob-y)+penalty@coeff
        hessian = (design.T*(n*prob*(1-prob)))@design+penalty
        delta = np.linalg.solve(hessian,gradient)
        coeff -= delta
        if np.max(np.abs(delta))<1e-9:
            break
    else:
        raise RuntimeError('Model did not converge')
    raw = coeff[1:]/sd
    return dict(features=list(names),coef=raw.round(10).tolist(),bias=round(float(coeff[0]-mean@raw),10))


def _baseline(links):
    for edge in links:
        edge['nearest_score'] = 1/(1+edge['distance'])
        edge['one_way_score'] = 1/(1+edge['forward'])


METHODS = dict(nearest='nearest_score',one_way='one_way_score',suggested='score')


def tune(clips,model):
    # A descending greedy assignment is prefix-invariant. Sweep every
    # distinct selected score, counting tied scores together.
    curves = {k:Counter() for k in METHODS}
    hits = {k:Counter() for k in METHODS}
    total = 0
    for name,tracks,edges,truth in clips:
        out = _score((tracks,edges),model)
        links = out['links']
        valid = positives(out['tracks'],links,truth)
        total += len(valid)
        _baseline(links)
        for field,key in METHODS.items():
            _select(links,key,0,field)
            for e in links:
                if e[field]:
                    curves[field][e[key]] += 1
                    hits[field][e[key]] += int((e['source'],e['target']) in valid)
    thresholds = {}
    for field in METHODS:
        tp,chosen,best = 0,0,-1
        for threshold in sorted(curves[field],reverse=True):
            tp += hits[field][threshold]
            chosen += curves[field][threshold]
            f1 = 2*tp/(total+chosen)
            if f1>best:
                best = f1
                thresholds[field] = threshold
    return thresholds


def train():
    clips = list(load('train'))
    ids,pairs = [],[]
    for name,tracks,edges,truth in clips:
        gold = positives([r for r,x in tracks],[e for e,x in edges],truth)
        for r,x in tracks:
            labels = Counter(truth[r['id']].values())
            # Beta(1,1) smoothing keeps a singleton from implying certainty.
            ids.append((x,1+max(labels.values()),r['count']+2))
        for e,x in edges:
            pairs.append((x,int((e['source'],e['target']) in gold),1))
    model = dict(version=VERSION,track=fit(ids,TRACK),pair=fit(pairs,PAIR),threshold=0)
    cutoffs = tune(clips,model)
    model['threshold'] = cutoffs['suggested']
    model['baselines'] = {k:v for k,v in cutoffs.items() if k!='suggested'}
    return model


def evaluate(split,model):
    scores = {}
    for name,tracks,edges,truth in load(split):
        out = _score((tracks,edges),model)
        _baseline(out['links'])
        for field,cutoff in model['baselines'].items():
            _select(out['links'],METHODS[field],cutoff,field)
        scores[name] = measure(out['tracks'],out['links'],truth)
    return scores


def contrasts(summary):
    links = summary['links']
    cov = summary['coverage80']
    return [100*(cov['weight']['minority_rate']-cov['length']['minority_rate']),
            100*(links['suggested']['f1']-links['nearest']['f1']),
            100*(links['suggested']['f1']-links['one_way']['f1'])]


def sensitivity(scores):
    """Omit one source video at a time. Do not treat frames as independent."""
    sources = sorted({key.rsplit('_c',1)[0] for key in scores})
    return {source:contrasts(summarize(row for name,row in scores.items()
            if name.rsplit('_c',1)[0]!=source)) for source in sources}


def save(path,data):
    path.write_text(json.dumps(data,indent=2,allow_nan=False)+'\n',encoding='utf-8')


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',choices=['fit','validate'])
    args = parser.parse_args()
    train_sources = {name.rsplit('_c',1)[0] for name,_,_ in _labels('train')}
    val_sources = {name.rsplit('_c',1)[0] for name,_,_ in _labels('val')}
    if train_sources & val_sources:
        raise ValueError('Source video leakage')
    if args.stage=='fit':
        save(MODEL,train())
    split = 'train' if args.stage=='fit' else 'val'
    raw = MODEL.read_bytes()
    scores = evaluate(split,json.loads(raw))
    result = dict(model_sha256=hashlib.sha256(raw).hexdigest(),split=split,
                  total=summarize(scores.values()),leave_one_video_out=sensitivity(scores),clips=scores)
    save(HERE/(split+'.json'),result)
    print(json.dumps(result['total'],indent=2))
