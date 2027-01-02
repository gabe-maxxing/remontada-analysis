"""Optional shot-local appearance and camera evidence for the video tracker.

All coordinates are in the resized report image. No names or biometric
templates are inferred. Camera offsets are estimates for translation only.
"""
from collections import defaultdict
from itertools import chain, groupby, product
from math import ceil, floor, isfinite
from sys import float_info

import numpy as np

# Absolute allowance for roundoff in unit-vector dot products, as in verification.
_KIT_ROUNDOFF = 64*float_info.epsilon
# Box edges can miss the actual occluder in the resized image.
_BLOCKER_PAD = 3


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


def _recover_shirt(centre,bounds,blockers):
    """Keep the largest feasible clearance, preferring a single-axis extension."""
    left,top,right,bottom = centre
    x_min,y_min,x_max,y_max = bounds
    for pad in range(_BLOCKER_PAD,0,-1):
        # Reuse the outer mask for all smaller crops at this clearance.
        x0,y0 = max(x_min,left-pad),max(y_min,top-pad)
        x1,y1 = min(x_max,right+pad),min(y_max,bottom+pad)
        mask = _visible_pixels(x0,y0,x1,y1,blockers,pad)
        if mask is None:
            return left,top,right,bottom,None
        if np.count_nonzero(mask)<9:
            continue
        original = mask[top-y0:bottom-y0,left-x0:right-x0]
        if np.count_nonzero(original)>=9:
            return left,top,right,bottom,original
        # A wider sample can preserve the shirt rows, and a taller one
        # can preserve its columns. Try both before admitting corner pixels.
        fallback = None
        for extra in range(1,pad+1):
            x_lo,x_hi = max(x0,left-extra),min(x1,right+extra)
            y_lo,y_hi = max(y0,top-extra),min(y1,bottom+extra)
            wide = mask[top-y0:bottom-y0,x_lo-x0:x_hi-x0]
            tall = mask[y_lo-y0:y_hi-y0,left-x0:right-x0]
            nw,nt = np.count_nonzero(wide),np.count_nonzero(tall)
            if nw>=9 and nw>=nt:
                return x_lo,top,x_hi,bottom,wide
            if nt>=9:
                return left,y_lo,right,y_hi,tall
            if fallback is None:
                both = mask[y_lo-y0:y_hi-y0,x_lo-x0:x_hi-x0]
                if np.count_nonzero(both)>=9:
                    fallback = x_lo,y_lo,x_hi,y_hi,both
        if fallback is not None:
            return fallback
    return None


def kit_embedding(bgr, box, *, blockers=()):
    """64-D unit vector of square-rooted soft RGB counts in the centre torso.

    Blockers may be a single-pass iterable of xyxy boxes. Exclude pixels
    touched by other player boxes before trilinear binning.
    Require a 3-by-3 or larger crop and at least nine unmasked pixels.
    No image is stored in the report.
    """
    x,y,x2,y2 = box
    w,h = x2-x,y2-y
    # Round half-pixels toward the higher coordinate on both edges. Ties
    # to even alternate a ten-pixel player's shirt between two and four rows.
    x0,y0 = x+.24*w,y+.25*h
    left,right = max(0,floor(x0+.5)),min(bgr.shape[1],floor(x+.76*w+.5))
    top,bottom = max(0,floor(y0+.5)),min(bgr.shape[0],floor(y+.55*h+.5))
    # If support falls short, include the other equally near edge at an
    # exact tie. The right and bottom edges already round outwards.
    if right-left<3:
        left = max(0,ceil(x0-.5))
    if bottom-top<3:
        top = max(0,ceil(y0-.5))
    if right-left<3 or bottom-top<3:
        return None
    # Reuse the same half-open rectangles on each retry. Convert to Python
    # integers before padding so fixed-width coordinates cannot wrap.
    blockers = tuple((floor(x0),floor(y0),ceil(x1),ceil(y1))
                     for x0,y0,x1,y1 in blockers)
    visible = _visible_pixels(left,top,right,bottom,blockers,_BLOCKER_PAD)
    if visible is not None and np.count_nonzero(visible)<9:
        left,top = max(0,ceil(x0-.5)),max(0,ceil(y0-.5))
        # Never recover a shirt if the original centre itself was hidden.
        centre = _visible_pixels(left,top,right,bottom,blockers,0)
        if centre is not None and np.count_nonzero(centre)<9:
            return None
        bounds = (max(0,ceil(x)),max(0,ceil(y)),min(bgr.shape[1],floor(x2)),min(bgr.shape[0],floor(y2)))
        recovered = _recover_shirt((left,top,right,bottom),bounds,blockers)
        if recovered is None:
            return None
        left,top,right,bottom,visible = recovered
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


def _shirt_rows(rows):
    """Use inverse lengths for cosine scores and equal-weight kit votes."""
    width = len(rows[0])
    if any(len(row)!=width for row in rows):
        raise ValueError('Expected shirt vectors of equal length')
    matrix = np.fromiter(chain.from_iterable(rows),dtype=float,count=width*len(rows)).reshape(-1,width)
    squared = np.einsum('ij,ij->i',matrix,matrix)
    # Scale finite extremes before squaring again. Damaged rows cannot
    # contribute to the three-sample minimum or either team's score.
    valid = (squared>=float_info.min) & np.isfinite(squared)
    if not valid.all():
        for i in np.flatnonzero(~valid):
            scale = np.max(np.abs(matrix[i]))
            if scale>0 and isfinite(scale):
                matrix[i] /= scale
                squared[i] = matrix[i] @ matrix[i]
            else:
                matrix[i] = 0
                squared[i] = np.inf
    return matrix,np.reciprocal(np.sqrt(squared))


def _centres(tracks):
    # Sum unit directions before giving each supported track one vote.
    if len(tracks)<6:
        return None
    vectors = []
    for rows in tracks.values():
        if len(rows)<3:
            continue
        matrix,weights = _shirt_rows(rows)
        if np.count_nonzero(weights)>=3:
            vectors.append(weights @ matrix)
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
        neighbours = (similarity>=.80-_KIT_ROUNDOFF) & available[:,None] & available[None,:]
        best = (similarity*neighbours).sum(axis=1).argmax()
        if neighbours[best].sum()<3:
            return None
        centre = sample[neighbours[best]].mean(axis=0)
        centre /= np.linalg.norm(centre)
        centres.append(centre)
        available &= sample @ centre < .70-_KIT_ROUNDOFF
    if centres[0] @ centres[1] >= .70-_KIT_ROUNDOFF:
        return None
    return np.array(centres)


def _visible_shirt(p,limit):
    return p.get('occlusion',0)<limit and p.get('confidence',1)>0 and any(p['embedding'])


def assign_teams(frames):
    """Annotate each shot in place. A/B are anonymous, shot-local kit groups.

    Abstain for missing, ambiguous or heavily overlapped shirts and when the
    two groups lack simultaneous support. Shirt direction determines the kit.
    Confidence is a heuristic margin independent of descriptor magnitude.
    """
    for _,shot in groupby(frames,key=lambda f:f['shot']):
        tracks,group = defaultdict(list),[]
        for frame in shot:
            people = frame['people']
            group.append(people)
            for p in people:
                p['team'],p['team_confidence'] = None,0.0
                if p.get('embedding') is not None and _visible_shirt(p,.25):
                    # Match identity._groups across numeric and string IDs.
                    tracks[str(p['id'])].append(p['embedding'])
        centres = _centres(tracks)
        del tracks
        if centres is None:
            continue
        supported = False
        # Bound matrix storage independently of shot duration. A frame
        # must still contain both teams to establish simultaneous support.
        batch = 4
        for start in range(0,len(group),batch):
            block = [[p for p in people if p.get('embedding') is not None and _visible_shirt(p,.40)]
                     for people in group[start:start+batch]]
            rows = [p['embedding'] for people in block for p in people]
            if not rows:
                continue
            vectors,weights = _shirt_rows(rows)
            scores = iter(((vectors @ centres.T)*weights[:,None]).tolist())
            del vectors
            for people in block:
                counts = [0,0]
                for p in people:
                    a,b = next(scores)
                    best,margin = max(a,b),abs(a-b)
                    if best<.76-_KIT_ROUNDOFF or margin<.12-_KIT_ROUNDOFF:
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
