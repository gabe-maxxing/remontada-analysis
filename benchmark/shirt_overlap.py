"""Synthetic pixel-to-link check for the optional hybrid team guard."""
from copy import deepcopy
from itertools import product
import json

import numpy as np

from audit import counts
from remontada import hybrid_ids
from remontada.prepared import prepared_ids
from remontada.vision import assign_teams, observations

RED,BLUE = (0,0,255),(255,0,0)


def scene(colour=None,span=0,right=False,shift=0,*,player=(80,0,120,100),band=False):
    image = np.zeros((140,960,3),dtype=np.uint8)
    # Three persistent players in each kit support the two anonymous teams.
    boxes = []
    for i in range(6):
        x = 230+90*i
        boxes.append([x,0,x+40,100])
        image[:,x:x+40] = RED if i<3 else BLUE
    if colour:
        left,top,right_edge,bottom = player
        boxes.append(list(player))
        image[top:bottom,left:right_edge] = colour
        if band:
            # Keep the shirt on the original rows, with a contrasting
            # collar and shorts. Only horizontal recovery is clean.
            image[top:25,left:right_edge] = (0,255,0)
            image[55:bottom,left:right_edge] = (0,255,0)
        if span:
            x = 110-span if right else 90
            boxes.append([x+shift,20,x+span+shift,65])
            image[20:65,x:x+span] = RED
    people = observations(image,boxes)
    for i,(p,(x,_,x2,y2)) in enumerate(zip(people,boxes,strict=True)):
        p.update(id=str(i),xy=[(x+x2)/2,y2],confidence=.95)
    return people


def handover(start,end,missing):
    start[6]['id'] = 'first'
    gap = scene()
    frames = [dict(frame=t,shot=1,people=deepcopy(start if t<12 else gap if t==12 else end))
              for t in range(25)]
    assign_teams(frames)
    if missing:
        # Keep the earlier team vote while withholding its shirt vector.
        for frame in frames[:12]:
            del frame['people'][6]['embedding']
    report = dict(width=960,height=140,fps=25,frames=frames)
    result = hybrid_ids(report,team_guard=True)
    if result!=prepared_ids(report,team_guard=True):
        raise ValueError('Hybrid decisions disagree')
    return result['links']


def trial(span,right,same,missing,shift,*,band=False):
    return handover(scene(BLUE if same else RED),scene(BLUE,span,right,shift,band=band),missing)


def translations(height,missing):
    """Move the same eight-pixel-wide box and its pixels together, without blockers."""
    tp = fp = eligible = 0
    for foot,same in product(range(12,20),(False,True)):
        # Keep the source visible in both versions. Only the returning
        # player's height varies, with no change in foot position.
        start = scene(BLUE if same else RED,player=(96,foot-11,104,foot))
        end = scene(BLUE,player=(96,foot-height,104,foot))
        eligible += same
        for link in handover(start,end,missing):
            if same and link['source']=='first' and link['target']=='6':
                tp += link['selected']
            else:
                fp += link['selected']
    return counts(tp,fp,eligible)


def measure(spans,missing,shifts=(0,),*,band=False):
    tp = fp = eligible = wrong_verified = 0
    for span,right,same,shift in product(spans,(False,True),(False,True),shifts):
        # Mirroring clear and fully covered shirts gives identical images.
        if right and span in (0,20):
            continue
        eligible += same
        for link in trial(span,right,same,missing,shift,band=band):
            # The blocker is a distractor. Count a link to it as a mistake.
            if same and link['source']=='first' and link['target']=='6':
                tp += link['selected']
            else:
                fp += link['selected']
                wrong_verified += link['verified']
    return dict(counts(tp,fp,eligible),wrong_verified=wrong_verified)


if __name__=='__main__':
    groups = dict(clear=[0],partial=range(1,20),covered=[20])
    results = {name:{case:measure(spans,missing) for case,spans in groups.items()}
               for name,missing in [('full',False),('missing',True)]}
    for name in results:
        results[name]['shifted'] = measure(groups['partial'],name=='missing',(-1,1))
        results[name]['shifted_2px'] = measure(groups['partial'],name=='missing',(-2,2))
        results[name]['narrow_2px'] = measure((18,19),name=='missing',(-2,2))
        results[name]['shifted_3px'] = measure(groups['partial'],name=='missing',(-3,3))
        results[name]['band'] = measure(groups['partial'],name=='missing',band=True)
        results[name]['band_3px'] = measure(groups['partial'],name=='missing',(-3,3),band=True)
        for height in (9,10,11):
            results[name][f'height_{height}'] = translations(height,name=='missing')
    print(json.dumps(results,indent=2,allow_nan=False))
