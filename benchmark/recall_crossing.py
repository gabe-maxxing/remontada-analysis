"""Stress-test the frozen recall model on the existing synthetic crossing corpus."""
from hashlib import sha256
import json
from pathlib import Path
from challenge import corpus, ablate, pooled, REGIMES, _encoded, _chosen, _expected
from remontada.recall import recall_ids, WEIGHTS


def evaluate(report,truth):
    gold = _expected(truth)
    decoy = tuple(next(key for key,l in truth.items() if person in l.values()) for person in (10,11))
    links = recall_ids(ablate(report,'full'))['links']
    old = _chosen(links,'previous_selected')
    new = _chosen(links,'selected')
    return {name:dict(tp=len(pairs & gold),fp=len(pairs-gold),decoy_links=int(decoy in pairs),
                      gained_tp=len((pairs-old)&gold),lost_tp=len((old-pairs)&gold))
            for name,pairs in [('full',old),('recall',new)]}


def checked(rows,expected):
    result = pooled(rows)
    baseline = expected['methods']['full']
    if any(v!=baseline[k] for k,v in result['methods']['full'].items() if k not in ('gained_tp','lost_tp')):
        raise ValueError('Previous results differ from the frozen synthetic study')
    return result


if __name__=='__main__':
    here = Path(__file__).resolve().parent
    base = json.loads((here/'challenge.json').read_text())
    model = sha256(WEIGHTS.read_bytes()).hexdigest()
    if model!=json.loads((here/'recall_train.json').read_text())['model_sha256']:
        raise ValueError('Unexpected recall model')
    groups = {r:[] for r in REGIMES}
    digest = sha256()
    for r,i,report,truth in corpus():
        digest.update(_encoded(r,i,report,truth))
        groups[r].append(evaluate(report,truth))
    if digest.hexdigest()!=base['corpus_sha256']:
        raise ValueError('Synthetic data changed')
    result = dict(corpus_sha256=digest.hexdigest(),model_sha256=model,
                  total=checked(sum(groups.values(),[]),base['total']),
                  regimes={r:checked(rows,base['regimes'][r]) for r,rows in groups.items()})
    Path(__file__).with_suffix('.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(result['total'])
