"""Optional shot-local appearance and camera evidence for the video tracker.

All coordinates are in the resized report image. No names or biometric
templates are inferred. Camera offsets are estimates for translation only.
"""
from collections import defaultdict
from itertools import groupby, product
from math import ceil, floor, isfinite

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


def _visible_pixels(left,top,right,bottom,blockers,pad):
    mask = None
    for x0,y0,x1,y1 in blockers:
        if x1+pad<=left or y1+pad<=top or x0-pad>=right or y0-pad>=bottom:
            continue
        if mask is None:
            mask = np.ones((bottom-top,right-left),dtype=bool)
        mask[max(0,y0-top-pad):y1-top+pad,max(0,x0-left-pad):x1-left+pad] = False
    return mask


def kit_embedding(bgr, box, *, blockers=()):
    """64-D unit vector of square-rooted soft RGB counts in the centre torso.

    Blockers may be a single-pass iterable of xyxy boxes. Exclude pixels
    touched by other player boxes before trilinear binning.
    Require a 3-by-3 or larger crop and at least nine unmasked pixels.
    No image is stored in the report.
    """
    x,y,x2,y2 = box
    w,h = x2-x,y2-y
    left,right = max(0,round(x+.24*w)),min(bgr.shape[1],round(x+.76*w))
    top,bottom = max(0,round(y+.25*h)),min(bgr.shape[0],round(y+.55*h))
    if right-left<3 or bottom-top<3:
        return None
    # Reuse the same half-open rectangles on each retry. Convert to Python
    # integers before padding so fixed-width coordinates cannot wrap.
    blockers = tuple((floor(x0),floor(y0),ceil(x1),ceil(y1))
                     for x0,y0,x1,y1 in blockers)
    # Allow for one pixel of localisation error along each box edge.
    visible = _visible_pixels(left,top,right,bottom,blockers,1)
    if visible is not None and np.count_nonzero(visible)<9:
        # Never recover a shirt if the original centre itself was hidden.
        centre = _visible_pixels(left,top,right,bottom,blockers,0)
        if centre is not None and np.count_nonzero(centre)<9:
            return None
        # Recover the same one-pixel margin inside this player's own box.
        left,right = max(0,ceil(x),left-1),min(bgr.shape[1],floor(x2),right+1)
        top,bottom = max(0,ceil(y),top-1),min(bgr.shape[0],floor(y2),bottom+1)
        visible = _visible_pixels(left,top,right,bottom,blockers,1)
        if np.count_nonzero(visible)<9:
            return None
    crop = bgr[top:bottom,left:right,::-1]
    if visible is not None:
        crop = crop[visible]
    rgb = crop.reshape(-1,3).astype(float)
    rgb *= 3/255
    lower = rgb.astype(int)
    np.minimum(lower,2,out=lower)
    # Compute the flat index once per pixel. The eight neighbouring bins
    # differ only by the RGB strides (16, 4, 1). Keep the R × G × B order.
    base = lower @ [16,4,1]
    rgb -= lower
    red,green,blue = rgb.T
    reds,greens = (1-red,red),(1-green,green)
    low_blue = 1-blue
    histogram = np.zeros(64)
    for r,wr in enumerate(reds):
        for g,wg in enumerate(greens):
            indices = base+(16*r+4*g)
            weight = wr*wg
            histogram += np.bincount(indices,weights=weight*low_blue,minlength=64)
            histogram += np.bincount(indices+1,weights=weight*blue,minlength=64)
    return np.sqrt(histogram/len(rgb)).round(6).tolist()


def observations(bgr, boxes):
    """Return one evidence row per tracked person, before drawing overlays.

    Occlusion is the largest fraction of this person's box covered by another
    box. It measures overlap risk, without assuming which person is in front.
    The shirt histogram excludes the union of all overlapping player boxes.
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
            blockers = boxes[covered>0] if risk else ()
            descriptor = kit_embedding(bgr,box,blockers=blockers)
            if descriptor is not None:
                row['embedding'] = descriptor
        rows.append(row)
    return rows


def _centres(tracks):
    # One vote per supported track. Remove invalid rows before averaging
    # so one damaged crop cannot erase the other samples of a player.
    if len(tracks)<6:
        return None
    vectors = []
    for rows in tracks.values():
        if len(rows)<3:
            continue
        matrix = np.asarray(rows,dtype=float)
        if not np.isfinite(matrix).all():
            matrix = matrix[np.isfinite(matrix).all(axis=1)]
            if len(matrix)<3:
                continue
        vectors.append(matrix.mean(axis=0))
        del matrix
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


def _visible_shirt(p,limit):
    vector = p.get('embedding')
    return (vector is not None and p.get('occlusion',0)<limit and
            p.get('confidence',1)>0 and any(vector))


def assign_teams(frames):
    """Annotate each shot in place. A/B are anonymous, shot-local kit groups.

    Abstain for missing, ambiguous or heavily overlapped shirts and when the
    two groups lack simultaneous support. Confidence is a heuristic margin.
    """
    for _,shot in groupby(frames,key=lambda f:f['shot']):
        tracks,group = defaultdict(list),[]
        for frame in shot:
            people = frame['people']
            group.append(people)
            for p in people:
                p['team'],p['team_confidence'] = None,0.0
                if _visible_shirt(p,.25):
                    # Match identity._groups across numeric and string IDs.
                    tracks[str(p['id'])].append(p['embedding'])
        centres = _centres(tracks)
        del tracks
        if centres is None:
            continue
        supported = False
        for people in group:
            candidates = [p for p in people if _visible_shirt(p,.40)]
            if not candidates:
                continue
            counts = [0,0]
            # Batch the two dot products per shirt within a single frame.
            # A damaged observation cannot vote for either team.
            vectors = np.asarray([p['embedding'] for p in candidates],dtype=float)
            finite = np.isfinite(vectors)
            if not finite.all():
                vectors[~finite.all(axis=1)] = 0
            scores = (centres @ vectors[:,:,None])[:,:,0].tolist()
            for p,(a,b) in zip(candidates,scores,strict=True):
                if not (isfinite(a) and isfinite(b)):
                    continue
                best,margin = max(a,b),abs(a-b)
                if best<.76 or margin<.12:
                    continue
                k = int(b>a)
                confidence = min(1.0,(best-.55)/.40,margin/.35)*(1-p.get('occlusion',0))
                counts[k] += 1
                p['team'],p['team_confidence'] = 'AB'[k],round(confidence,4)
            supported |= min(counts)>=2
        if not supported:
            # Undo provisional labels without retaining a second list of
            # every labelled observation in a long shot.
            for people in group:
                for p in people:
                    p['team'],p['team_confidence'] = None,0.0
