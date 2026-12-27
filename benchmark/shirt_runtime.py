"""Time shirt extraction on fixed synthetic BGR frames, without a detector."""
import argparse
from hashlib import sha256
import json
import platform

import numpy as np

from remontada.vision import observations
from runtime import measure


def scenes():
    # Two rows of eleven players. Shift alternate players to overlap in pairs.
    rng = np.random.default_rng(20170308)
    for name,w,h,step in (('small',16,40,110),('normal',40,100,110),
                          ('crowded',40,100,20),('large',90,240,110)):
        image = rng.integers(0,256,size=(720,1280,3),dtype=np.uint8)
        boxes = []
        for row in range(2):
            for column in range(11):
                x = 10+110*column+(step-110)*(column%2)
                y = 20+280*row
                boxes.append([x,y,x+w,y+h])
        yield name,image,np.asarray(boxes,dtype=float)


def run(repeats):
    if repeats<1:
        raise ValueError('Expected at least one timed frame')
    results = {}
    for name,image,boxes in scenes():
        rows = observations(image,boxes)
        if len(rows)!=len(boxes) or any(len(p.get('embedding',()))!=64 for p in rows):
            raise ValueError('Incomplete shirt evidence in '+name)
        encoded = json.dumps(rows,sort_keys=True,allow_nan=False).encode()
        timing = measure(lambda:observations(image,boxes),repeats)
        results[name] = dict(players=len(rows),sha256=sha256(encoded).hexdigest(),**timing)
    return dict(repeats=repeats,python=platform.python_version(),numpy=np.__version__,
                scenes=results)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repeats',type=int,default=101)
    print(json.dumps(run(parser.parse_args().repeats),indent=2,allow_nan=False))
