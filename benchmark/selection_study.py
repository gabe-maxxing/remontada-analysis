"""Train and lock the selector first. Score known validation clips separately."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
from itertools import groupby
import json
from pathlib import Path
from audit import counts
from metrics import positives, _coverage
from sportsmot import _labels
from study import fit, save, REPORTS
from remontada.identity import _select, _predict
from remontada.selection import _design, select_ids, TRACK_INPUTS, LINK_INPUTS, WEIGHTS, VERSION

HERE = Path(__file__).resolve().parent
TRAIN = HERE/'selection_train.json'
VALID = HERE/'selection_val.json'


def examples(split):
    for name,_,_ in _labels(split):
        data = json.loads((REPORTS/split/(name+'.json')).read_text())
        yield name,data['report'],data['truth']


def fit_model(clips):
    points,links = [],[]
    for name,rows,edges,gold,truth in clips:
        for t,x,_ in rows:
            common = max(Counter(truth[t['id']].values()).values())
            points.append((x,1+common,t['count']+2))
        for e,x,_ in edges:
            links.append((x,int((e['source'],e['target']) in gold),1))
    return dict(version=VERSION,track=fit(points,TRACK_INPUTS),pair=fit(links,LINK_INPUTS))


def choose(scores,eligible):
    # v0.3 lost 2.57 percentage points from train to val. Budget three points
    # of headroom on training, reducing the margin only if recall forbids it.
    kept,hits = 0,0
    feasible = []
    for score,rows in groupby(sorted(scores,reverse=True),key=lambda r:r[0]):
        for _,positive in rows:
            kept += 1
            hits += int(positive)
        if 4*hits>=eligible and 100*hits>=95*kept:
            feasible.append((score,counts(hits,kept-hits,eligible)))
    for margin in range(3,-1,-1):
        for cutoff,totals in reversed(feasible):
            if 100*totals['tp']>=(95+margin)*totals['count']:
                return cutoff,margin,totals
    raise ValueError('No training cutoff reached 95% precision and 25% recall')


def train():
    clips = []
    for name,report,truth in examples('train'):
        rows,edges = _design(report)
        gold = positives([t for t,_,_ in rows],[e for e,_,_ in edges],truth)
        clips.append((name,rows,edges,gold,truth))
    model = fit_model(clips)
    scores = []
    for name,rows,edges,gold,truth in clips:
        candidates = [dict(e,score=_predict(x,model['pair'])) for e,x,_ in edges]
        _select(candidates,'score',0,'kept')
        scores.extend((e['score'],(e['source'],e['target']) in gold) for e in candidates if e['kept'])
    threshold,margin,total = choose(scores,sum(len(c[3]) for c in clips))
    model['threshold'] = threshold
    save(WEIGHTS,model)
    log = dict(model_sha256=sha256(WEIGHTS.read_bytes()).hexdigest(),threshold=threshold,
               training_margin_points=margin,total=total,sources=sorted({n.rsplit('_c',1)[0] for n,*_ in clips}))
    save(TRAIN,log)
    return log


def evaluate(report,truth):
    out = select_ids(report)
    gold = positives(out['tracks'],out['links'],truth)
    chosen = [e for e in out['links'] if e['selected']]
    hits = sum((e['source'],e['target']) in gold for e in chosen)
    minority = {key:len(labels)-max(Counter(labels.values()).values()) for key,labels in truth.items()}
    ranked = sorted(out['tracks'],key=lambda t:(-t['identity_weight'],t['id']))
    cov = _coverage(ranked,minority,sum(t['count'] for t in ranked))
    return dict(counts(hits,len(chosen)-hits,len(gold)),coverage80=cov)


def pool(results):
    results = list(results)
    tp,fp,fn = (sum(r[key] for r in results) for key in ('tp','fp','fn'))
    obs,minority = (sum(r['coverage80'][key] for r in results) for key in ('obs','minority'))
    return dict(counts(tp,fp,tp+fn),coverage80=dict(obs=obs,minority=minority,minority_rate=minority/obs))


def validate():
    frozen = json.loads(TRAIN.read_text())
    if frozen['model_sha256']!=sha256(WEIGHTS.read_bytes()).hexdigest():
        raise ValueError('Mismatched policy')
    clips,sources = {},defaultdict(list)
    for name,report,truth in examples('val'):
        source = name.rsplit('_c',1)[0]
        if source in frozen['sources']:
            raise ValueError('Source leakage')
        clips[name] = evaluate(report,truth)
        sources[source].append(clips[name])
    total = pool(clips.values())
    result = dict(model_sha256=frozen['model_sha256'],threshold=frozen['threshold'],total=total,
                  sources={name:pool(rows) for name,rows in sources.items()},clips=clips)
    save(VALID,result)
    return total


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',choices=['fit','validate'])
    print(train() if parser.parse_args().stage=='fit' else validate())
