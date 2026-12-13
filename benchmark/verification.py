"""Fresh draws from the same crossing simulator for a post-challenge verifier."""
from hashlib import sha256
import json
from pathlib import Path
from random import Random

from audit import counts
from challenge import REGIMES, REPEATS, _chosen, _encoded, _expected, ablate, generate

HERE = Path(__file__).resolve().parent
START = 10000
STOP = 10048
CORPUS = '9ed27f7eeb83029cf86a07afd39d60f8606c40cd142d42a536dbfc65c97459bf'
GENERATOR = 'd8f12818161b14ee759595e29fd7257d29679280bdf5ed33722a899f22dce61c'
COMPILED = '2fa1b7f1f46fa919a95c2647701d438d4c360baf99bbc7b247ae4b37a78b0fef'
METHODS = ('one_way','selected','verified')


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def check_generator():
    if digest(HERE/'challenge.kao')!=GENERATOR or digest(HERE/'challenge.py')!=COMPILED:
        raise ValueError('Restore the original challenge generator and its Python build')
    if START<REPEATS or STOP<=START:
        raise ValueError('Holdout indices must be disjoint from the development set')


def passed(tp,fp,eligible):
    # Test the inclusive floors with integers before rounding the rates.
    return tp>0 and eligible>0 and 100*tp>=95*(tp+fp) and 4*tp>=eligible


def decisions(report):
    from remontada import rank_ids
    from remontada.identity import _model, _select
    from remontada.selection import select_ids
    from remontada.verification import verify_ids
    from study import _baseline, METHODS as BASELINES
    plain = rank_ids(ablate(report,'no_optional_cues'))['links']
    _baseline(plain)
    _select(plain,BASELINES['one_way'],_model()['baselines']['one_way'],'one_way')
    selected = select_ids(ablate(report,'full'))['links']
    verified = verify_ids(ablate(report,'full'))['links']
    return dict(one_way=_chosen(plain,'one_way'),selected=_chosen(selected,'selected'),
                verified=_chosen(verified,'verified'))


def evaluate(pairs,truth):
    gold = _expected(truth)
    decoy = tuple(next(key for key,l in truth.items() if person in l.values()) for person in (10,11))
    return {k:(len(edges & gold),len(edges-gold),int(decoy in edges)) for k,edges in pairs.items()}


def pooled(rows):
    eligible = 10*len(rows)
    metrics = {}
    for method in METHODS:
        tp,fp,decoys = map(sum,zip(*(r[method] for r in rows)))
        metrics[method] = dict(counts(tp,fp,eligible),decoy_links=decoys,passes=passed(tp,fp,eligible))
    return dict(clips=len(rows),positives=eligible,methods=metrics)


def intervals(groups,draws=2000):
    """Reuse the same sampled clips for each method and preserve regime counts."""
    rng = Random('remontada-holdout-resample-v1')
    sample = {name:[] for name in ('precision','recall','f1')}
    delta = {name:[] for name in METHODS if name!='verified'}
    for _ in range(draws):
        clips = [rng.choice(rows) for rows in groups.values() for _ in rows]
        metrics = pooled(clips)['methods']
        for field,values in sample.items():
            values.append(metrics['verified'][field])
        for method,values in delta.items():
            values.append(metrics['verified']['f1']-metrics[method]['f1'])
    low = (draws-1)//40
    for series in (sample,delta):
        for key,values in series.items():
            values.sort()
            series[key] = [values[low],values[-1-low]]
    return dict(draws=draws,verified=sample,verified_minus_method_f1=delta)


def run():
    check_generator()
    library = HERE.parent/'src/remontada'
    inputs = ('identity.py','weights.json','selection.py','selection.json','verification.py','verification.kao')
    hashes = {name:digest(library/name) for name in inputs}
    checksum = sha256()
    groups = {name:[] for name in REGIMES}
    for regime,rows in groups.items():
        for index in range(START,STOP):
            report,truth = generate(regime,index)
            checksum.update(_encoded(regime,index,report,truth))
            pairs = decisions(report)
            rows.append(evaluate(pairs,truth))
    if checksum.hexdigest()!=CORPUS:
        raise ValueError('Unexpected holdout corpus')
    if hashes!={name:digest(library/name) for name in inputs}:
        raise ValueError('Model or implementation changed during the evaluation')
    return dict(first_index=START,last_index=STOP-1,corpus_sha256=CORPUS,
                generator_sha256=GENERATOR,library_sha256=hashes,
                targets=dict(precision=0.95,recall=0.25),
                total=pooled([r for rows in groups.values() for r in rows]),
                paired_resampling=intervals(groups),
                regimes={k:pooled(v) for k,v in groups.items()})


if __name__ == '__main__':
    data = run()
    output = HERE/'verification.json'
    output.write_text(json.dumps(data,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    print(json.dumps(data['total'],indent=2))
