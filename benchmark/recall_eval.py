"""Paired validation with the v0.4 endpoints and candidate set held fixed.

Never fit or choose a threshold here. Noise draws share all source videos.
"""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
from audit import counts
from metrics import positives
from sportsmot import _labels, _verified

HERE = Path(__file__).resolve().parent
LIB = HERE.parent/'src/remontada'
NEW_DRAWS = ('recall-holdout-1','recall-holdout-2')
CHANGES = ('gained_tp','lost_tp','added_fp','removed_fp')


def read(name):
    return json.loads((HERE/(name+'.json')).read_text(encoding='utf-8'))


def frozen():
    train = read('recall_train')
    model = sha256((LIB/'recall.json').read_bytes()).hexdigest()
    old = sha256((LIB/'selection.json').read_bytes()).hexdigest()
    if model!=train['model_sha256'] or old!=read('selection_val')['model_sha256']:
        raise ValueError('Mismatch with frozen selector')
    sources = {s:{n.rsplit('_c',1)[0] for n,_,_ in _labels(s)} for s in ('train','val')}
    if sources['train'] & sources['val'] or set(train['sources'])!=sources['train']:
        raise ValueError('Source leakage or unexpected training sources')
    return dict(model_sha256=model,selection_sha256=old)


def paired(gold,previous,selected):
    return dict(eligible=len(gold),
                previous=counts(len(previous & gold),len(previous-gold),len(gold)),
                selected=counts(len(selected & gold),len(selected-gold),len(gold)),
                gained_tp=len((selected-previous)&gold),lost_tp=len((previous-selected)&gold),
                added_fp=len(selected-previous-gold),removed_fp=len(previous-selected-gold))


def pool(rows):
    rows = list(rows)
    n = sum(r['eligible'] for r in rows)
    out = dict(eligible=n)
    for field in ('previous','selected'):
        out[field] = counts(sum(r[field]['tp'] for r in rows),sum(r[field]['fp'] for r in rows),n)
    for field in CHANGES:
        out[field] = sum(r[field] for r in rows)
    if rows and 'singleton' in rows[0]:
        for field in ('singleton','other'):
            out[field] = pool(r[field] for r in rows)
    return out


def _index(links):
    indexed = {(e['source'],e['target']):e for e in links}
    if len(indexed)!=len(links) or len({e['shot'] for e in links})>1:
        raise ValueError('Expected unique pairs in a single-shot replay')
    return indexed


def compare(reference,result,truth):
    # Derive all labels and track lengths from the unchanged candidate universe.
    ref,links = _index(reference['links']),_index(result['links'])
    if ref.keys()!=links.keys() or any((row['selected'],row['selection_score'])!=
            (links[k]['previous_selected'],links[k]['previous_score']) for k,row in ref.items()):
        raise ValueError('Changed candidate set or v0.4 baseline')
    gold = positives(reference['tracks'],reference['links'],truth)
    previous = {k for k,e in ref.items() if e['selected']}
    selected = {k for k,e in links.items() if e['selected']}
    for pairs in (gold,previous,selected):
        if any(len({pair[i] for pair in pairs})!=len(pairs) for i in (0,1)):
            raise ValueError('Repeated source or target in assignment')
    lengths = {t['id']:t['count'] for t in reference['tracks']}
    single = {(a,b) for a,b in ref if min(lengths[a],lengths[b])==1}
    row = paired(gold,previous,selected)
    row['singleton'] = paired(gold & single,previous & single,selected & single)
    row['other'] = paired(gold-single,previous-single,selected-single)

    return row,diagnose(reference,ref,gold,previous),diagnose(result,links,gold,selected)


def diagnose(model,indexed,gold,picks):
    used,occupied = {a for a,b in picks},{b for a,b in picks}
    best = Counter()
    for (a,b),e in indexed.items():
        if a not in used and b not in occupied:
            for endpoint in ((a,0),(b,1)):
                best[endpoint] = max(best[endpoint],e['selection_score'])
    misses = Counter()
    for a,b in sorted(gold-picks):
        reason = 'both' if a in used and b in occupied else 'source' if a in used else 'target' if b in occupied else 'free'
        misses[reason] += 1
        e = indexed[a,b]
        if reason=='free' and e['selection_score']==best[a,0]==best[b,1]:
            misses['free_without_higher_rival'] += 1
        if e['selection_score']<model['selection_threshold']:
            misses['below_cutoff'] += 1
        if e['suggested']:
            misses['in_original_suggestions'] += 1
        gap = e['gap']
        bucket = str(gap) if gap<=2 else '3-4' if gap<=4 else '5-9' if gap<=9 else '10+'
        misses['gap_'+bucket] += 1
    return misses


def score(report,truth):
    from remontada.selection import select_ids
    from remontada.recall import recall_ids
    return compare(select_ids(report),recall_ids(report),truth)


def check(row,expected):
    if any(v!=expected[k] for k,v in row['previous'].items()):
        raise ValueError('Cannot reproduce v0.4 counts')


def validate(hashes):
    from selection_study import examples
    base = read('selection_val')
    clips,misses = {},Counter(source=0,target=0,both=0,free=0)
    remaining = misses.copy()
    for name,report,truth in examples('val'):
        row,diagnosis,residual = score(report,truth)
        check(row,base['clips'][name])
        clips[name] = row
        misses.update(diagnosis)
        remaining.update(residual)
    total = pool(clips.values())
    check(total,base['total'])
    if clips.keys()!=base['clips'].keys() or total['eligible']!=740:
        raise ValueError('Expected the original 740 eligible handovers')
    sources = {s:pool(v for k,v in clips.items() if k.rsplit('_c',1)[0]==s) for s in base['sources']}
    return dict(**hashes,total=total,sources=sources,clips=clips,previous_misses=dict(sorted(misses.items())),
                remaining_misses=dict(sorted(remaining.items())))


def noisy(job):
    from replay import replay
    prefix,name,path,digest = job
    clip = replay(_verified(path,digest),prefix,name)
    return score(clip['report'],clip['truth'])[0]


def robustness(hashes):
    primary = read('recall_val')
    base = read('robustness')
    if any(primary[k]!=v for k,v in hashes.items()) or base['selection_sha256']!=hashes['selection_sha256']:
        raise ValueError('Run validation with the same models first')
    draws = dict(val=primary['total'])
    check(draws['val'],base['draws']['val'])
    labels = list(_labels('val'))
    with ProcessPoolExecutor(max_workers=2) as workers:
        for prefix in ('val-r1','val-r2','val-r3','val-r4',*NEW_DRAWS):
            entry = pool(workers.map(noisy,[(prefix,*item) for item in labels]))
            if prefix not in NEW_DRAWS:
                check(entry,base['draws'][prefix])
            draws[prefix] = entry
            print(prefix,entry['selected'],flush=True)
    return dict(**hashes,same_validation_clips=True,draws=draws)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',choices=('validate','robustness'))
    if parser.parse_args().stage=='validate':
        result = validate(frozen())
        target = HERE/'recall_val.json'
        print(result['total']['selected'],result['remaining_misses'])
    else:
        result = robustness(frozen())
        target = HERE/'recall_noise.json'
    target.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n',encoding='utf-8')
