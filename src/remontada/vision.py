"""Optional shot-local appearance and camera evidence for the video tracker.

All coordinates are in the resized report image. No names or biometric
templates are inferred. Camera offsets are estimates for translation only.
"""
from collections import defaultdict
from itertools import groupby, product
from math import isfinite

import numpy as np


def camera_offset(previous, homography, width, height):
    """Accumulate the median grid displacement of the tracker's RANSAC map.

    Pass None at every cut. Subtract the result from raw foot coordinates.
    A single translation cannot remove zoom, perspective changes or parallax.
    """
    if homography is None:
        return [0.0,0.0]
    matrix = np.asarray(homography,dtype=float)
    offset = np.asarray(previous,dtype=float)
    if (matrix.shape != (3,3) or offset.shape != (2,) or min(width,height)<=0
            or not np.isfinite(matrix).all() or not np.isfinite(offset).all()):
        raise ValueError('Invalid camera geometry')
    grid = np.array([(width*x/4,height*y/4,1) for x,y in product((1,2,3),repeat=2)])
    mapped = grid @ matrix.T
    valid = np.abs(mapped[:,2])>1e-8
    if valid.sum()<5:
        raise ValueError('Invalid camera projection')
    motion = mapped[valid,:2]/mapped[valid,2:] - grid[valid,:2]
    return (offset+np.median(motion,axis=0)).round(6).tolist()


def kit_embedding(bgr, box):
    """64-D unit vector of square-rooted soft RGB counts in the centre torso.

    Trilinear binning avoids abrupt changes at colour boundaries. Small or
    out-of-view crops have no descriptor. No image is stored in the report.
    """
    x,y,x2,y2 = box
    w,h = x2-x,y2-y
    left,right = max(0,round(x+.24*w)),min(bgr.shape[1],round(x+.76*w))
    top,bottom = max(0,round(y+.25*h)),min(bgr.shape[0],round(y+.55*h))
    if right-left<3 or bottom-top<3:
        return None
    rgb = bgr[top:bottom,left:right,::-1].reshape(-1,3).astype(float)*(3/255)
    lower = np.minimum(rgb.astype(int),2)
    fraction = rgb-lower
    histogram = np.zeros(64)
    for corner in product((0,1),repeat=3):
        indices = (lower+corner) @ [16,4,1]
        weights = np.where(corner,fraction,1-fraction).prod(axis=1)
        histogram += np.bincount(indices,weights=weights,minlength=64)
    return np.sqrt(histogram/len(rgb)).round(6).tolist()


def observations(bgr, boxes):
    """Return one evidence row per tracked person, before drawing overlays.

    Occlusion is the largest fraction of this person's box covered by another
    box. It measures overlap risk, without assuming which person is in front.
    """
    if not len(boxes):
        return []
    boxes = np.asarray(boxes,dtype=float)
    if boxes.ndim!=2 or boxes.shape[1]!=4 or not np.isfinite(boxes).all():
        raise ValueError('Expected finite person boxes in xyxy format')
    size = boxes[:,2:]-boxes[:,:2]
    if (size<=0).any():
        raise ValueError('Expected positive person box dimensions')
    areas = size.prod(axis=1)
    rows = []
    for i,box in enumerate(boxes):
        overlap = np.minimum(boxes[:,2:],box[2:])-np.maximum(boxes[:,:2],box[:2])
        covered = np.maximum(overlap,0).prod(axis=1)
        covered[i] = 0
        risk = float(covered.max()/areas[i])
        row = dict(occlusion=round(risk,4),team=None,team_confidence=0.0)
        if risk<.60:
            descriptor = kit_embedding(bgr,box)
            if descriptor is not None:
                row['embedding'] = descriptor
        rows.append(row)
    return rows


def _centres(group):
    # One vote per supported track rather than one vote per frame. Use a
    # neighbourhood mode so an isolated referee cannot seed a kit cluster.
    tracks = defaultdict(list)
    for frame in group:
        for p in frame['people']:
            # Null and zero-filled placeholders cannot supply a third sample.
            vector = p.get('embedding')
            if vector is not None and p['occlusion']<.25 and any(vector):
                # Match identity._groups even if a track changes JSON type.
                tracks[str(p['id'])].append(vector)
    vectors = [np.mean(rows,axis=0) for rows in tracks.values() if len(rows)>=3]
    if len(vectors)<6:
        return None
    sample = np.array(vectors)
    if len(sample)>256:
        sample = sample[np.linspace(0,len(sample)-1,256,dtype=int)]
    norms = np.linalg.norm(sample,axis=1)
    valid = np.isfinite(norms) & (norms>0)
    if valid.sum()<6:
        return None
    sample = sample[valid]/norms[valid,None]
    similarity = sample @ sample.T
    centres = []
    available = np.ones(len(sample),dtype=bool)
    for _ in range(2):
        neighbours = (similarity>=.80) & available[:,None] & available[None,:]
        best = (similarity*neighbours).sum(axis=1).argmax()
        if neighbours[best].sum()<3:
            return None
        centre = sample[neighbours[best]].mean(axis=0)
        centre /= np.linalg.norm(centre)
        centres.append(centre)
        available &= sample @ centre < .70
    if centres[0] @ centres[1] >= .70:
        return None
    return np.array(centres)


def assign_teams(frames):
    """Annotate each shot in place. A/B are anonymous, shot-local kit groups.

    Abstain for missing, ambiguous or heavily overlapped shirts and when the
    two groups lack simultaneous support. Confidence is a heuristic margin.
    """
    for _,shot in groupby(frames,key=lambda f:f['shot']):
        group = list(shot)
        centres = _centres(group)
        labels = []
        supported = False
        for frame in group:
            counts = [0,0]
            for p in frame['people']:
                p.update(team=None,team_confidence=0.0)
                if centres is None:
                    continue
                vector = p.get('embedding')
                if vector is None or not len(vector) or p['occlusion']>=.40:
                    continue
                sim = centres @ vector
                a,b = sim[0],sim[1]
                if not (isfinite(a) and isfinite(b)):
                    continue
                k = 1 if b>a else 0
                margin = sim[k]-sim[1-k]
                if sim[k]<.76 or margin<.12:
                    continue
                confidence = min(1.0,(sim[k]-.55)/.40,margin/.35)*(1-p['occlusion'])
                counts[k] += 1
                labels.append((p,'AB'[k],round(float(confidence),4)))
            supported |= min(counts)>=2
        if supported:
            for p,team,confidence in labels:
                p.update(team=team,team_confidence=confidence)
