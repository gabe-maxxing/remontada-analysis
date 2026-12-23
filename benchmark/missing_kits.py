"""Recompute anonymous team labels before scoring partially observed shirts."""
import json
import warnings

from challenge import REGIMES, REPEATS, _chosen, ablate, generate, pooled
from hybrid_eval import mask_tracks
from recall_eval import frozen
from team_guard import EXTRA
from verification import check_generator, evaluate
from remontada.prepared import prepared_ids
from remontada.vision import assign_teams

START = 60000


def predict(report,placeholder,*,mixed_ids=False):
    # Never inherit the simulator's independent team hints. Rebuild them from
    # exactly the visible vectors, keeping the omission mask identical.
    sample = ablate(report,'without_team')
    frames = sample['frames']
    people = [p for f in frames for p in f['people']]
    if mixed_ids:
        # The single-shot generator uses IDs 1.101 through 1.122.
        # Alternate JSON types without changing which track a sample belongs to.
        for frame in frames:
            for p in frame['people']:
                key = p['id'].removeprefix('1.')
                p['id'] = key if frame['frame']%2 else int(key)
    if placeholder!='omitted':
        blank = {'null':None,'empty':[],'zero':[0.0]*64,'short_zero':[0.0,0.0]}[placeholder]
        for p in people:
            p.setdefault('embedding',blank)
    assign_teams(frames)
    teams = [(p['team'],p['team_confidence']) for p in people]
    links = prepared_ids(sample,team_guard=True)['links']
    pairs = _chosen(links,'selected')
    if mixed_ids:
        pairs = {(f'1.{a}',f'1.{b}') for a,b in pairs}
    return teams,pairs


def trial(regime,index):
    report,truth = generate(regime,index)
    mask_tracks(report,regime,index)
    with warnings.catch_warnings():
        warnings.simplefilter('error',RuntimeWarning)
        teams,pairs = predict(report,'omitted')
        for placeholder in ('null','empty','zero','short_zero'):
            if predict(report,placeholder)!=(teams,pairs):
                raise ValueError(f'Inconsistent {placeholder} results for {regime}/{index}')
        if predict(report,'omitted',mixed_ids=True)!=(teams,pairs):
            raise ValueError(f'Inconsistent mixed ID results for {regime}/{index}')
    tp,fp,_ = evaluate({'guard':pairs},truth)['guard']
    return dict(guard=dict(tp=tp,fp=fp,labels=sum(t is not None for t,_ in teams)))


def run():
    check_generator()
    frozen()
    if START<EXTRA+REPEATS:
        raise ValueError('Draws overlap the team guard comparison')
    groups = {name:[trial(name,i) for i in range(START,START+REPEATS)] for name in REGIMES}
    return dict(total=pooled([r for group in groups.values() for r in group]),
                regimes={name:pooled(group) for name,group in groups.items()})


if __name__=='__main__':
    print(json.dumps(run(),indent=2,allow_nan=False))
