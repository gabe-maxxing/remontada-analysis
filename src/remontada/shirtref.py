"""Optional per-shot shirt calibration from analyst-selected local IDs."""
from collections import Counter, defaultdict
from copy import deepcopy

import numpy as np

from .identity import _groups
from .selection import _valid_vector


# The 4 × 4 × 4 soft RGB bins used by vision.kit_embedding.
_RGB = np.array(list(np.ndindex(4,4,4)),dtype=float)*85


def _describe(vector):
    rgb = np.square(vector) @ _RGB
    level = max(12.,float(rgb.mean()))
    return vector,rgb/level,level


def _read(p):
    for name in ('occlusion','team_confidence'):
        value = p.get(name,0.)
        if type(value) not in (float,int) or not 0<=value<=1:
            raise ValueError('Expected occlusion and team confidence in [0,1]')
    v = p.get('embedding')
    if v is None:
        return None
    if not _valid_vector(v,64,64) or min(v)<0 or abs(np.linalg.norm(v)-1)>.001:
        raise ValueError('Expected the 64-bin unit shirt descriptor from --enrich')
    if p.get('occlusion',0.)>=.4 or p.get('confidence',1.)<.2:
        return None
    return _describe(np.asarray(v,dtype=float))


def _similarity(one,two):
    a,x,u = one
    b,y,v = two
    raw = float(a @ b)
    colour = float(np.max(np.abs(x-y)))
    gain = max(u/v,v/u)
    if colour>.16 or gain>1.55:
        return 0.
    # A moderate change of brightness may move a shirt to different RGB bins.
    # Require both hue agreement and some histogram overlap for that exception.
    exposure = .9-.65*colour-.1*(gain-1) if raw>=.5 and colour<.12 else 0.
    return min(1.,max(raw,exposure))


def _centre(samples):
    # Median within a track, then one vote per reference track.
    v = np.median([s[0] for s in samples],axis=0)
    norm = np.linalg.norm(v)
    if norm<.1:
        raise ValueError('Inconsistent shirt samples')
    return _describe(v/norm)


def _references(tracks,groups):
    if not isinstance(groups,dict) or set(groups)!={'A','B'}:
        raise ValueError('Each seeded shot requires A and B lists')
    selected,prototypes = {},[]
    for team in 'AB':
        keys = groups[team]
        if not isinstance(keys,list) or not keys:
            raise ValueError('Choose at least one track for each kit')
        centres = []
        for key in keys:
            if type(key) not in (str,int) or str(key) not in tracks or str(key) in selected:
                raise ValueError('Unknown or repeated reference ID in this shot')
            key = str(key)
            selected[key] = team
            samples = [v for _,p,v in tracks[key] if v is not None and p.get('occlusion',0.)<.25]
            if len(samples)<3:
                raise ValueError('Each reference needs three clear --enrich descriptors')
            centre = _centre(samples)
            if sum(_similarity(centre,v)>=.78 for v in samples)<.8*len(samples):
                raise ValueError('Unstable reference, inspect the track for an ID switch')
            centres.append(centre)
        prototype = _centre(centres)
        if any(_similarity(prototype,c)<.8 for c in centres):
            raise ValueError('Conflicting references for one kit')
        prototypes.append(prototype)
    if _similarity(*prototypes)>.65:
        raise ValueError('Kits too similar for a reliable comparison')
    return selected,prototypes


def _vote(sample,prototypes):
    if sample is None:
        return None,0.
    a,b = [_similarity(sample,c) for c in prototypes]
    best,margin = max(a,b),abs(a-b)
    if best<.78 or margin<.18:
        return None,0.
    score = .9*min(1.,(best-.66)/.28,margin/.40)
    return ('A' if a>b else 'B'),score


def _assign(rows,prototypes,reference):
    votes = {t:_vote(v,prototypes) for t,_,v in rows}
    counts = Counter(k for k,_ in votes.values() if k is not None)
    if reference and counts['B' if reference=='A' else 'A']>=2:
        raise ValueError('Opposing shirts on a reference track, check for an ID switch')
    available = sum(v is not None for _,_,v in rows)
    # A sustained conflicting shirt invalidates the track, not just its minority.
    stable = (min(counts['A'],counts['B'])<2 and max(counts['A'],counts['B'])>=max(3,.65*available))
    for t,p,_ in rows:
        label,score = votes[t]
        neighbour = any(votes.get(t+delta,(None,))[0]==label for delta in (-1,1))
        if (not stable or label is None or counts[label]<3 or not neighbour
                or (reference and label!=reference)):
            p.update(team=None,team_confidence=0.)
            continue
        score = round(score*(1-p.get('occlusion',0.)),4)
        previous = p.get('team_confidence',0.)
        if previous>0 or (p.get('team') is not None and 'team_confidence' in p):
            score = min(previous,score)
        p.update(team=label if score else None,team_confidence=score)


def calibrate_teams(report,seeds):
    """Return a separate report. Only listed shots receive new kit estimates."""
    _groups(report)
    if not isinstance(seeds,dict) or not seeds:
        raise ValueError('Supply a mapping from shot numbers to kit examples')
    result = deepcopy(report)
    shots = defaultdict(list)
    for frame in result['frames']:
        shots[str(frame['shot'])].append(frame)
    for shot,groups in seeds.items():
        if type(shot)!=str or shot not in shots:
            raise ValueError('Expected a shot number as a JSON string key')
        tracks = defaultdict(list)
        for frame in shots[shot]:
            for p in frame['people']:
                tracks[str(p['id'])].append((frame['frame'],p,_read(p)))
        selected,prototypes = _references(tracks,groups)
        for key,rows in tracks.items():
            _assign(rows,prototypes,selected.get(key))
    return result
