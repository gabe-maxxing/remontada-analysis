"""Paired crossing tests and a motion-only SportsMOT regression. No fitting."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
from audit import counts
from challenge import REGIMES, REPEATS, _chosen, _encoded, generate, pooled
from metrics import positives
from recall_eval import frozen, read
from selection_study import examples
from verification import check_generator, evaluate
from remontada import hybrid_ids, recall_ids

START = 20000
FRESH = 'd4e105105d10e2d1f566f8ee00bcefdc4b76c85248328292ea3f131699908356'


def predictions(report):
    """Compare actual v0.5 picks and every candidate on each single-shot input."""
    ref = recall_ids(report)
    links = hybrid_ids(report)['links']
    keys = [(e['shot'],e['source'],e['target']) for e in ref['links']]
    if sorted(keys)!=sorted((e['shot'],e['source'],e['target']) for e in links):
        raise ValueError('Different candidates in the two runs')
    old = _chosen(ref['links'],'selected')
    if old!=_chosen(links,'motion_selected'):
        raise ValueError('Original motion decisions were not preserved')
    return ref,dict(recall=old,verified=_chosen(links,'verified'),hybrid=_chosen(links,'selected'))


def crossing(report,truth):
    _,methods = predictions(report)
    return {name:dict(tp=tp,fp=fp,decoy_links=decoy)
            for name,(tp,fp,decoy) in evaluate(methods,truth).items()}


def mask_tracks(report,regime,index):
    # Mask entire tracks independently of truth, keeping team and camera signals.
    ids = {p['id'] for f in report['frames'] for p in f['people']}
    masked = {key for key in ids if sha256(f'{regime}/{index}/{key}'.encode()).digest()[0]<128}
    for frame in report['frames']:
        for p in frame['people']:
            if p['id'] in masked:
                p.pop('embedding',None)
    return len(masked),len(ids)


def trial(job):
    regime,index,report,truth = job
    full = crossing(report,truth)
    if index<START:
        return full,None,0,0
    masked,total = mask_tracks(report,regime,index)
    return full,crossing(report,truth),masked,total


def synthetic(workers,start):
    checksum = sha256()
    full,partial = [],[]
    masked,total = 0,0
    for regime in REGIMES:
        jobs = []
        for index in range(start,start+REPEATS):
            report,truth = generate(regime,index)
            checksum.update(_encoded(regime,index,report,truth))
            jobs.append((regime,index,report,truth))
        for row,other,n,m in workers.map(trial,jobs):
            full.append(row)
            if other is not None:
                partial.append(other)
                masked += n
                total += m
    result = dict(pooled(full),corpus_sha256=checksum.hexdigest(),
                  first_index=start,last_index=start+REPEATS-1)
    if partial:
        if result['corpus_sha256']!=FRESH or (masked,total)!=(1326,2640):
            raise ValueError('Fresh crossing corpus or track mask changed')
        return result,dict(pooled(partial),masked_tracks=masked,tracks=total)
    base = read('recall_crossing')
    if result['corpus_sha256']!=base['corpus_sha256']:
        raise ValueError('Original crossing corpus changed')
    if any(v!=base['total']['methods']['recall'][k] for k,v in result['methods']['recall'].items()):
        raise ValueError('Original crossing baseline changed')
    return result,None


def replay(clip):
    name,report,truth = clip
    if any('embedding' in p for f in report['frames'] for p in f['people']):
        raise ValueError('Expected a replay without appearance evidence')
    ref,pairs = predictions(report)
    if pairs['recall']!=pairs['hybrid']:
        raise ValueError('Motion-only picks changed in '+name)
    gold = positives(ref['tracks'],ref['links'],truth)
    old = pairs['recall']
    return name,counts(len(old & gold),len(old-gold),len(gold))


def sportsmot(workers):
    base = read('recall_val')
    rows = dict(workers.map(replay,examples('val')))
    if rows!={k:v['selected'] for k,v in base['clips'].items()}:
        raise ValueError('Mismatch with published per-clip validation counts')
    n = sum(v['tp']+v['fn'] for v in rows.values())
    if len(rows)!=15 or n!=740:
        raise ValueError('Expected 740 handovers on the original 15 validation replays')
    scores = counts(sum(v['tp'] for v in rows.values()),sum(v['fp'] for v in rows.values()),n)
    return dict(clips=len(rows),positives=n,changed_links=0,methods=dict(recall=scores,hybrid=scores))


def run():
    check_generator()
    hashes = frozen()
    if any(read(name)['model_sha256']!=hashes['model_sha256'] for name in ('recall_crossing','recall_val')):
        raise ValueError('Unexpected recall model')
    with ProcessPoolExecutor(max_workers=2) as workers:
        original,_ = synthetic(workers,0)
        validation = sportsmot(workers)
        fresh,partial = synthetic(workers,START)
    return dict(**hashes,original=original,fresh_full=fresh,fresh_partial=partial,sportsmot=validation)


if __name__=='__main__':
    results = run()
    Path(__file__).with_suffix('.json').write_text(json.dumps(results,indent=2,allow_nan=False)+'\n')
    for key in ('original','fresh_full','fresh_partial','sportsmot'):
        print(key,results[key]['methods'])
