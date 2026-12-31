"""Change only shirt magnitude on the fixed missing-kit clips, without fitting."""
import json

from challenge import REGIMES, REPEATS, _chosen, ablate, generate, pooled
from hybrid_eval import mask_tracks
from missing_kits import START
from recall_eval import frozen
from verification import check_generator, evaluate
from remontada.prepared import prepared_ids
from remontada.vision import assign_teams


def trial(regime,index,*,votes_only=False):
    report,truth = generate(regime,index)
    if not votes_only:
        mask_tracks(report,regime,index)
    sample = ablate(report,'without_team')
    people = [p for frame in sample['frames'] for p in frame['people']]
    shirts = [(p,p['embedding']) for p in people if p.get('embedding')]
    results = {}
    # A power of two preserves component ratios but its square underflows.
    for mode,scales in (('original',(1,)),('quarter',(.25,)),('mixed',(.25,4,1)),
                        ('tiny',(2.**-600,))):
        for i,(person,vector) in enumerate(shirts):
            factor = scales[i%len(scales)]
            person['embedding'] = [factor*x for x in vector]
        assign_teams(sample['frames'])
        labels = [(p['team'],p['team_confidence']) for p in people]
        # In the vote-only case we discard vectors after inferring the teams.
        inputs = ablate(sample,'without_embedding') if votes_only else sample
        pairs = _chosen(prepared_ids(inputs,team_guard=True)['links'],'selected')
        if mode=='original':
            reference,links = labels,pairs
        tp,fp,_ = evaluate({'guard':pairs},truth)['guard']
        results[mode] = dict(tp=tp,fp=fp,labels=sum(t is not None for t,_ in labels),
                             changed_votes=sum(a!=b for a,b in zip(labels,reference,strict=True)),
                             changed_links=len(pairs ^ links))
    return results


def run(votes_only):
    check_generator()
    frozen()
    groups = {name:[trial(name,i,votes_only=votes_only) for i in range(START,START+REPEATS)]
              for name in REGIMES}
    return dict(total=pooled([r for group in groups.values() for r in group]),
                regimes={name:pooled(group) for name,group in groups.items()})


if __name__=='__main__':
    print(json.dumps(dict(partial=run(False),votes_only=run(True)),indent=2,allow_nan=False))
