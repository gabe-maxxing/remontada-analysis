"""Paired team-conflict audit. Write only aggregate metrics to stdout."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json

from audit import counts
from challenge import REGIMES, REPEATS, _chosen, ablate, generate, pooled
from hybrid_eval import START, mask_tracks
from metrics import positives
from recall_eval import frozen, read
from sportsmot import _labels, _verified
from verification import check_generator, evaluate
from remontada.prepared import prepared_ids

EXTRA = 40000


def compare(report,truth):
    base = prepared_ids(report)['links']
    guard = prepared_ids(report,team_guard=True)['links']
    for old,new in zip(base,guard,strict=True):
        if old==new:
            continue
        if (old['decision']!='motion' or not old['selected'] or
                new!=dict(old,selected=False,decision='team_conflict')):
            raise ValueError('Unexpected edit outside a motion fallback')
    pairs = dict(hybrid=_chosen(base,'selected'),guard=_chosen(guard,'selected'))
    return {k:dict(tp=tp,fp=fp,decoy_links=d) for k,(tp,fp,d) in evaluate(pairs,truth).items()}


def trial(job):
    regime,index = job
    report,truth = generate(regime,index)
    results = dict(full=compare(report,truth))
    if index>=START:
        results['no_vectors'] = compare(ablate(report,'without_embedding'),truth)
        mask_tracks(report,regime,index)
        results['partial'] = compare(report,truth)
        # Negative control on identical coordinates and the same missing vectors.
        control = compare(ablate(report,'without_team'),truth)
        if control['hybrid']!=control['guard']:
            raise ValueError('Team guard fired without team labels')
        results['no_team'] = control
    return results


def run():
    check_generator()
    frozen()
    saved = read('hybrid_eval')
    if EXTRA<=saved['fresh_full']['last_index']:
        raise ValueError('Additional crossings overlap the published sample')
    out = {}
    with ProcessPoolExecutor(max_workers=2) as pool:
        for start in (0,START,EXTRA):
            jobs = [(regime,i) for regime in REGIMES for i in range(start,start+REPEATS)]
            rows = list(pool.map(trial,jobs))
            for mode in rows[0]:
                subset = [row[mode] for row in rows]
                total = pooled(subset)
                key = 'original' if start==0 else 'fresh_'+mode
                if start<=START and mode in ('full','partial') and total['methods']['hybrid']!=saved[key]['methods']['hybrid']:
                    raise ValueError('Unexpected hybrid baseline')
                total['regimes'] = {r:pooled([s for s,(regime,_) in zip(subset,jobs) if regime==r])
                                    for r in REGIMES}
                out[str(start)+'_'+mode] = total
    return out


def sportsmot():
    """Check the no-team fallback on the seven published draws without fitting."""
    from replay import replay
    frozen()
    out = {}
    for prefix,reference in read('recall_noise')['draws'].items():
        tp,fp,eligible = 0,0,0
        for name,path,digest in _labels('val'):
            clip = replay(_verified(path,digest),prefix,name)
            result = prepared_ids(clip['report'],team_guard=True)
            links = result['links']
            selected = _chosen(links,'selected')
            if selected!=_chosen(links,'motion_selected'):
                raise ValueError('Changed a motion-only selection in '+name)
            gold = positives(result['tracks'],links,clip['truth'])
            tp += len(selected & gold)
            fp += len(selected - gold)
            eligible += len(gold)
        out[prefix] = counts(tp,fp,eligible)
        if out[prefix]!=reference['selected'] or 100*tp<95*(tp+fp):
            raise ValueError('Unexpected SportsMOT result for '+prefix)
    return out


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sportsmot',action='store_true',help='Replay verified local labels instead of synthetic clips')
    print(json.dumps(sportsmot() if parser.parse_args().sportsmot else run(),indent=2,allow_nan=False))
