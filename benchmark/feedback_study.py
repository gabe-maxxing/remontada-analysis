"""Replay two rounds of local label feedback and compare review queues."""
from hashlib import sha256
import json
from pathlib import Path
from metrics import positives
from sportsmot import _labels
from remontada.feedback import fit_feedback, review_queue
from remontada.review import _prepare, SCHEMA
from remontada.selection import WEIGHTS


HERE = Path(__file__).resolve().parent
METHODS = ('original_low','selection_low','uncertainty','adapted_uncertainty')


def _key(link):
    return link['shot'],link['source'],link['target']


def _read(split):
    clips = {}
    for name,_,_ in _labels(split):
        raw = json.loads((HERE.parent/'data/replay'/split/(name+'.json')).read_text())
        report = raw['report']
        # The offline inspector numbers frames from zero. Keep the replay's
        # time differences, relative positions and ground-truth alignment.
        for f,frame in enumerate(report['frames']):
            if frame['frame']!=f+1:
                raise ValueError('Expected consecutive one-based replay frames')
            frame['frame'] = f
        truth = {k:{str(int(t)-1):v for t,v in track.items()} for k,track in raw['truth'].items()}
        data = _prepare(report)
        gold = positives(data['tracks'],data['links'],truth)
        links = [e for e in data['links'] if e['suggested']]
        doc = dict(schema=SCHEMA,model=data['model'],reportId=data['reportId'],decisions=[])
        clips[name] = dict(report=report,doc=doc,gold=gold,links=links,budget=(len(links)+9)//10)
    expected = json.loads((HERE/(split+'.json')).read_text())['total']['links']['suggested']
    total = sum(len(c['links']) for c in clips.values())
    tp = sum(_key(e)[1:] in c['gold'] for c in clips.values() for e in c['links'])
    if tp!=expected['tp'] or total-tp!=expected['fp']:
        raise ValueError('Review pool differs from the original replay')
    return clips


def _train(clips):
    adapter = None
    rounds = []
    for step in (1,2):
        for c in clips.values():
            budget = c['budget']
            take = (budget+1)//2 if step==1 else budget//2
            pending = review_queue(c['report'],adapter)
            for row in pending[:take]:
                shot,a,b = _key(row)
                decision = 'same' if (a,b) in c['gold'] else 'different'
                c['doc']['decisions'].append(dict(shot=shot,source=a,target=b,decision=decision))
        adapter = fit_feedback([(c['report'],c['doc']) for c in clips.values()])
        rounds.append(adapter['counts'])
    if sum(rounds[-1].values())!=sum(c['budget'] for c in clips.values()):
        raise ValueError('Training reviews did not match budget')
    return adapter,rounds


def _evaluate(c,adapter):
    report,gold,budget = c['report'],c['gold'],c['budget']
    links = c['links']
    orders = dict(original_low=sorted(links,key=lambda e:(e['score'],_key(e))),
                  selection_low=review_queue(report,order='lowest'),
                  uncertainty=review_queue(report),adapted_uncertainty=review_queue(report,adapter))
    pool = {_key(e) for e in c['links']}
    counts = dict(suggestions=len(pool),errors=sum(k[1:] not in gold for k in pool),budget=budget)
    for method,rows in orders.items():
        if len(rows)!=len(pool) or {_key(e) for e in rows}!=pool:
            raise ValueError('Review queues must cover the same pool')
        counts[method] = sum(_key(e)[1:] not in gold for e in rows[:budget])
    return counts


def _pool(rows):
    names = ('suggestions','errors','budget')
    summary = {k:sum(r[k] for r in rows) for k in names}
    methods = {}
    for method in METHODS:
        found = sum(r[method] for r in rows)
        methods[method] = dict(found=found,errors_per_review=found/summary['budget'] if summary['budget'] else 0,
                               share_of_errors=found/summary['errors'] if summary['errors'] else 0)
    return dict(**summary,methods=methods)


def run():
    sources = {s:{n.rsplit('_c',1)[0] for n,_,_ in _labels(s)} for s in ('train','val')}
    if sources['train'] & sources['val']:
        raise ValueError('Training and validation sources overlap')
    train = _read('train')
    adapter,rounds = _train(train)
    rows = {name:_evaluate(c,adapter) for name,c in _read('val').items()}
    pooled = {s:_pool([r for n,r in rows.items() if n.rsplit('_c',1)[0]==s]) for s in sorted(sources['val'])}
    return dict(selection_sha256=sha256(WEIGHTS.read_bytes()).hexdigest(),
                model_sha256=sha256(WEIGHTS.with_name('weights.json').read_bytes()).hexdigest(),
                train=dict(suggestions=sum(len(c['links']) for c in train.values()),cumulative_rounds=rounds),
                val=dict(total=_pool(list(rows.values())),sources=pooled))


if __name__=='__main__':
    data = run()
    (HERE/'feedback_study.json').write_text(json.dumps(data,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    print(data['train'],data['val']['total'])
