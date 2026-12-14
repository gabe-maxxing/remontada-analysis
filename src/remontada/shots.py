"""Local shot snapshots and hypothetical ground passes. No inferred pass choices."""
from .football import _events
from .visionlab import MODEL, CAVEAT, analyse

LIMIT = 2**53


def _metres(location):
    if not isinstance(location,(tuple,list)) or len(location)<2 or not all(
            type(x) in (float,int) and 0<=x<=n for x,n in zip(location[:2],(120,80))):
        raise ValueError('Expected shot coordinates on a 120 × 80 StatsBomb pitch')
    return [location[0]*105/120,location[1]*68/80]


def _simulate(event,player,trials,seed):
    index = event.get('index')
    if type(index)!=int or not 0<=index<LIMIT:
        raise ValueError('Expected a StatsBomb event index')
    result = dict(event_index=index,observed_action='shot',chosen_pass=None,
                  observed_teammates=None,observed_opponents=None,alternatives=[])
    frame = event['shot'].get('freeze_frame')
    if frame is None:
        return dict(result,status='missing_frame')
    if not isinstance(frame,list):
        raise ValueError('Expected a shot freeze-frame list')
    origin = _metres(event.get('location'))
    teammates,opponents,seen = [],[],set()
    for person in frame:
        actor = person.get('player') if isinstance(person,dict) else None
        key = actor.get('id') if isinstance(actor,dict) else None
        if type(key)!=int or not 0<=key<LIMIT or key in seen or type(person.get('teammate'))!=bool:
            raise ValueError('Expected distinct player IDs with observed team flags')
        seen.add(key)
        if key==player:
            continue
        group = teammates if person['teammate'] else opponents
        group.append(dict(id=str(key),xy=_metres(person.get('location'))))
    if len(opponents)>11 or len(teammates)>10:
        raise ValueError('Too many visible players')
    result.update(observed_teammates=len(teammates),observed_opponents=len(opponents))
    if not teammates:
        return dict(result,status='no_visible_receivers')
    # Vision Lab uses a reference for its optional tradeoff fields. The
    # reference does not affect scores. No choice or tradeoff is exported.
    scene = dict(origin=origin,teammates=teammates,opponents=opponents,
                 chosen=min(t['id'] for t in teammates))
    result['trial_seed'] = (seed+index)%LIMIT
    simulation = analyse(scene,trials=trials,seed=result['trial_seed'])
    for row in simulation['alternatives']:
        result['alternatives'].append(dict(
            receiver_id=int(row['id']),rank=row['rank'],distance_m=row['distance'],
            simulated_completions=row['completed'],simulated_share=row['probability'],
            sampling_interval=row['interval'],pass_score=row['score']))
    return dict(result,status='simulated')


def options(events,player=5503,trials=2000,seed=10):
    """Return a JSON-ready table for one player's shots in local event data."""
    if type(player)!=int or not 0<=player<LIMIT or type(seed)!=int or not 0<=seed<LIMIT:
        raise ValueError('Invalid player ID or seed')
    if type(trials)!=int or not 1<=trials<=100000:
        raise ValueError('Expected 1 to 100000 trials per target')
    shots = []
    for event in _events(events):
        if 'shot' not in event:
            continue
        if not isinstance(event['shot'],dict) or not isinstance(event.get('player'),dict):
            raise ValueError('Expected an attributed shot event')
        if event['player'].get('id')==player:
            shots.append(_simulate(event,player,trials,seed))
    if len({s['event_index'] for s in shots})!=len(shots):
        raise ValueError('Duplicate shot event index')
    return dict(player=player,model=MODEL,trials=trials,seed=seed,shots=shots,
                simulated_shots=sum(s['status']=='simulated' for s in shots),
                targets=sum(len(s['alternatives']) for s in shots),
                caveat=CAVEAT+' Only visible players are included. No pass was taken. '
                       'These hypothetical options cannot be compared to the shot.')
