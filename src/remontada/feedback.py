"""Local uncertainty sampling for the original inspector's suggested links.

The adapter learns a log-odds correction for queue ordering only. Refit from
all saved reviews after another round. No ID, threshold or selection changes.
"""
from hashlib import sha256
from math import exp, log
import re

import numpy as np

from .review import _prepare, review_summary
from .selection import select_ids


SCHEMA = 'remontada-feedback-v1'
PENALTY = 2.0
DIM = 5


def _key(row):
    return row['shot'],row['source'],row['target']


def _token(report_id, row):
    # Review IDs have a numeric shot.track format. Keep no raw label examples.
    key = '|'.join([report_id, *map(str,_key(row))])
    return sha256(key.encode('utf-8')).hexdigest()


def _features(link, fps):
    # The base remains frozen. Normalize distances expressed in image widths.
    p = max(1e-6,min(1-1e-6,link['selection_score']))
    d = link['distance']
    miss = max(link['forward'],link['backward'])
    x = [1.0,2*p-1,link['gap']/fps,d/(d+.01),miss/(miss+.01)]
    return log(p/(1-p)),x


def _fit(rows):
    """Minimize penalized logistic loss with a fixed base offset and damped Newton steps."""
    baseline,x,y = (np.asarray(column,dtype=float) for column in zip(*rows))
    beta = np.zeros(DIM)
    for _ in range(50):
        logits = baseline+x@beta
        p = np.exp(-np.logaddexp(0,-logits))
        grad = x.T@(p-y)+PENALTY*beta
        hessian = (x.T*(p*(1-p)))@x+PENALTY*np.eye(DIM)
        delta = np.linalg.solve(hessian,grad)
        if np.max(np.abs(delta))<1e-8:
            return beta.tolist()
        # Backtrack if Newton overshoots on a large, imbalanced review set.
        value = np.logaddexp(0,(1-2*y)*logits).sum()+PENALTY/2*(beta@beta)
        for step in range(32):
            trial = beta-delta/(2**step)
            loss = np.logaddexp(0,(1-2*y)*(baseline+x@trial)).sum()+PENALTY/2*(trial@trial)
            if loss<=value:
                beta = trial
                break
        else:
            raise ValueError('Feedback optimization failed to reduce the loss')
    raise ValueError('Feedback optimization did not converge')


def fit_feedback(samples):
    """Fit from one (report, review document) pair or an iterable of pairs.

    Supply both same and different decisions. Unsure is excluded from fitting,
    but all reviewed pairs are excluded from the next queue for the same report.
    Repeated identical labels count once. Resolve conflicting labels first.
    """
    seen = set()
    rows = {}
    version = None
    if isinstance(samples,(tuple,list)) and len(samples)==2 and isinstance(samples[0],dict):
        samples = [samples]
    for sample in samples:
        if not isinstance(sample,(tuple,list)) or len(sample)!=2:
            raise ValueError('Expected pairs of tracking report and review document')
        report,doc = sample
        summary = review_summary(report,doc)
        selection = select_ids(report)
        if version is not None and version!=selection['selection_model']:
            raise ValueError('Cannot mix selection model versions')
        version = selection['selection_model']
        links = {_key(e):e for e in selection['links'] if e['suggested']}
        for row in doc['decisions']:
            token = _token(summary['reportId'],row)
            seen.add(token)
            if row['decision']=='unsure':
                continue
            label = int(row['decision']=='same')
            entry = (*_features(links[_key(row)],report['fps']),label)
            if token in rows and rows[token]!=entry:
                raise ValueError('Conflicting labels or features for the same pair')
            rows[token] = entry
    same = sum(row[-1] for row in rows.values())
    if not 0<same<len(rows):
        raise ValueError('Supply at least one same and one different decision')
    counts = dict(same=same,different=len(rows)-same,unsure=len(seen)-len(rows))
    return dict(schema=SCHEMA,selection_model=version,counts=counts,
                coef=_fit([rows[k] for k in sorted(rows)]),reviewed=sorted(seen))


def _validate(adapter, version):
    if (not isinstance(adapter,dict) or set(adapter)!={'schema','selection_model','coef','reviewed','counts'}
            or adapter['schema']!=SCHEMA or adapter['selection_model']!=version):
        raise ValueError('Invalid feedback adapter or selection model')
    coef,seen,counts = adapter['coef'],adapter['reviewed'],adapter['counts']
    if (not isinstance(coef,list) or len(coef)!=DIM
            or any(type(c) not in (int,float) or not -1e6<=c<=1e6 for c in coef)
            or not isinstance(seen,list) or any(not isinstance(k,str) or not re.fullmatch('[a-f0-9]{64}',k) for k in seen)
            or len(set(seen))!=len(seen)
            or not isinstance(counts,dict) or set(counts)!={'same','different','unsure'}
            or any(type(n)!=int or n<0 for n in counts.values())
            or not counts['same'] or not counts['different'] or sum(counts.values())!=len(seen)):
        raise ValueError('Invalid feedback coefficients, counts or review keys')


def review_queue(report, adapter=None, decisions=None, *, order='uncertainty'):
    """Rank pending suggestions for labeling or error discovery.

    'uncertainty' prioritizes scores close to 0.5. 'lowest' starts with the
    weakest proposed links and gives high priority to scores close to zero.

    estimated_score is an uncalibrated score. Never use it to automatically
    merge IDs. Pass decisions to omit additional labels without refitting.
    """
    if order not in ('uncertainty','lowest'):
        raise ValueError('Choose uncertainty or lowest for review order')
    seen = set()
    if decisions is None:
        report_id = _prepare(report)['reportId']
    else:
        report_id = review_summary(report,decisions)['reportId']
        seen.update(_token(report_id,row) for row in decisions['decisions'])
    selection = select_ids(report)
    if adapter is not None:
        _validate(adapter,selection['selection_model'])
        seen.update(adapter['reviewed'])
    queue = []
    for link in selection['links']:
        if not link['suggested'] or _token(report_id,link) in seen:
            continue
        estimate = link['selection_score']
        if adapter is not None:
            base,x = _features(link,report['fps'])
            logit = base+sum(a*b for a,b in zip(adapter['coef'],x,strict=True))
            estimate = 1/(1+exp(-max(-40,min(40,logit))))
        shot,source,target = _key(link)
        priority = 1-estimate if order=='lowest' else 1-abs(2*estimate-1)
        queue.append(dict(shot=shot,source=source,target=target,
                          estimated_score=estimate,priority=priority))
    if order=='lowest':
        return sorted(queue,key=lambda r:(r['estimated_score'],_key(r)))
    return sorted(queue,key=lambda r:(-r['priority'],_key(r)))
