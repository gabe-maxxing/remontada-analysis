"""Evaluate tracker association and hypothetical joins on the same SportsMOT boxes.

Use the reference TrackEval implementation. Neither the trackers nor any
linker receive the source IDs assigned to the clean or perturbed boxes.
"""
import argparse
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import platform
from time import perf_counter_ns

HERE = Path(__file__).resolve().parent
TRACKERS = ('supervision', 'ultralytics', 'botsort', 'ocsort', 'deepocsort', 'fasttrack', 'tracktrack', 'ultralytics-tracker')
JOINS = ('suggested', 'audit', 'selected')


def compact_ids(frames):
    """TrackEval needs dense IDs local to one sequence, with no duplicates per frame."""
    mapping = {}
    result = []
    for frame in frames:
        if len(set(frame)) != len(frame):
            raise ValueError('Duplicate ID within a frame')
        result.append([mapping.setdefault(key, len(mapping)) for key in frame])
    return len(mapping), result


def join_map(frames, links):
    """Build evaluation-only aliases for temporal one-to-one chains."""
    first, last = {}, {}
    for i, frame in enumerate(frames):
        for key in frame:
            first.setdefault(key, i)
            last[key] = i
    prev, used = {}, set()
    for a,b in links:
        if a not in last or b not in first or last[a] >= first[b]:
            raise ValueError('Missing endpoint or non-forward link')
        if a in used or b in prev:
            raise ValueError('Competing links')
        prev[b] = a
        used.add(a)
    aliases = {}
    # The insertion order of first is chronological. All predecessors are known.
    for key in first:
        aliases[key] = aliases[prev[key]] if key in prev else key
    return aliases


def join_ids(frames, links):
    aliases = join_map(frames, links)
    return [[aliases[key] for key in frame] for frame in frames]


def update_fn(method):
    """Receive only a shuffled N x 4 array. Return assigned IDs and matched input boxes."""
    import numpy as np
    if method == 'supervision':
        import supervision as sv
        tracker = sv.ByteTrack(frame_rate=25, track_activation_threshold=0.25)

        def update(boxes):
            det = sv.Detections(xyxy=boxes, confidence=np.full(len(boxes),0.9),
                                data={'row':np.arange(len(boxes))})
            out = tracker.update_with_detections(det)
            return list(map(int,out.tracker_id)), out.xyxy
        return update

    from ultralytics.trackers.track import TRACKER_MAP
    from ultralytics.engine.results import Boxes
    from ultralytics.utils import IterableSimpleNamespace, YAML, ROOT
    kind = 'bytetrack' if method=='ultralytics' else method
    args = IterableSimpleNamespace(**YAML.load(ROOT / 'cfg' / 'trackers' / (kind+'.yaml')))
    args.gmc_method = 'none'
    args.with_reid = False
    tracker = TRACKER_MAP[kind](args)
    time_step = dict(dt=1/25) if method=='ultralytics-tracker' else {}

    def update(boxes):
        det = np.column_stack((boxes,np.full(len(boxes),0.9),np.zeros(len(boxes))))
        out = tracker.update(Boxes(det,(720,1280)),**time_step)
        if not len(out):
            return [], boxes[:0]
        rows = out[:,-1].astype(int)
        if len(set(rows)) != len(rows) or min(rows)<0 or max(rows)>=len(boxes):
            raise ValueError('Invalid detection indices')
        return list(map(int,out[:,4])), boxes[rows]
    return update


def run_tracker(method, detections):
    update = update_fn(method)
    start = perf_counter_ns()
    sequence = [update(boxes) for boxes in detections]
    elapsed = perf_counter_ns() - start
    ids, boxes = zip(*sequence)
    return ids, boxes, elapsed


def report_for(ids, boxes):
    frames = []
    for f, (keys,rects) in enumerate(zip(ids,boxes,strict=True),start=1):
        people = [dict(id=key,xy=[float((x+xx)/2),float(yy)],confidence=0.9)
                  for key,(x,y,xx,yy) in zip(keys,rects,strict=True)]
        frames.append(dict(frame=f,shot=1,people=people))
    return dict(width=1280,height=720,fps=25,frames=frames)


def project(ids, boxes, choose):
    start = perf_counter_ns()
    keys = [['1.'+str(i) for i in frame] for frame in ids]
    pairs = choose(report_for(keys,boxes))
    joined = join_ids(keys,pairs)
    return joined, len(pairs), perf_counter_ns()-start


def metrics():
    from trackeval.metrics import HOTA, Identity, CLEAR
    return [HOTA(),Identity({'PRINT_CONFIG':False}),CLEAR({'PRINT_CONFIG':False})]


def evaluate(scorers, reference, ids, boxes):
    import numpy as np
    from trackeval.datasets._base_dataset import _BaseDataset
    sim = []
    for gt, pred in zip(reference, boxes, strict=True):
        clean = gt[:,1:].astype(float)
        clean[:,2:] += clean[:,:2]
        sim.append(_BaseDataset._calculate_box_ious(clean,pred,box_format='x0y0x1y1'))
    n, truth = compact_ids([row[:,0] for row in reference])
    m, predicted = compact_ids(ids)
    if len(predicted)!=len(sim) or any(x.shape!=(len(y),len(z)) for x,y,z in zip(sim,truth,predicted)):
        raise ValueError('Tracker IDs and boxes do not align')
    data = dict(num_timesteps=len(truth),num_gt_ids=n,num_tracker_ids=m,
                num_gt_dets=sum(map(len,truth)), num_tracker_dets=sum(map(len,predicted)),
                gt_ids=[np.asarray(frame,dtype=int) for frame in truth],
                tracker_ids=[np.asarray(frame,dtype=int) for frame in predicted],similarity_scores=sim)
    return [metric.eval_sequence(data) for metric in scorers]


def detail(results, frames, elapsed, joined=0):
    hota, identity, clear = results
    result = {k.lower():float(hota[k].mean()) for k in ('HOTA','DetA','AssA','LocA')}
    result.update({k.lower():int(identity[k]) for k in ('IDTP','IDFP','IDFN')})
    result.update({k.lower():float(identity[k]) for k in ('IDF1','IDP','IDR')})
    result.update(mota=float(clear['MOTA']), switches=int(clear['IDSW']), joined=joined,
                  ms_per_frame=round(elapsed/(frames*1e6),6))
    return result


def combine(scorers, rows, frames):
    combined = [metric.combine_sequences({name:row[0][i] for name,row in rows.items()})
                for i,metric in enumerate(scorers)]
    return detail(combined,frames,sum(r[1] for r in rows.values()),sum(r[2] for r in rows.values()))


def online(scorers):
    from sportsmot import _labels, _verified
    from replay import noisy_frames
    results = {k:{} for k in TRACKERS + JOINS}
    clips, bases = {}, {}
    for i, (name,path,digest) in enumerate(_labels('val')):
        seq = list(noisy_frames(_verified(path,digest),'val',name))
        detections = [s[3] for s in seq]
        reference = [s[1] for s in seq]
        frames = len(seq)
        if i==0:
            for k in TRACKERS:
                run_tracker(k,detections[:60])
        clips[name] = dict(frames=frames,ground_truth=sum(map(len,reference)),inputs=sum(map(len,detections)))
        # Rotate tracker order across clips to limit systematic timing effects.
        start = i%len(TRACKERS)
        for k in TRACKERS[start:] + TRACKERS[:start]:
            ids, rects, elapsed = run_tracker(k,detections)
            if k=='supervision':
                bases[name] = (reference,ids,rects,elapsed)
            scored = evaluate(scorers,reference,ids,rects)
            results[k][name] = (scored,elapsed,0)
            clips[name][k] = detail(scored,frames,elapsed)
        print('Evaluated trackers',name,flush=True)
    return clips,results,bases


def offline(scorers, clips, results, bases, selector):
    from remontada import rank_ids
    from remontada.review import REVIEW_CUTOFF

    def choose(report, cutoff):
        return [(l['source'],l['target']) for l in rank_ids(report)['links']
                if l['suggested'] and l['score']>=cutoff]

    methods = dict(suggested=lambda report:choose(report,0),audit=lambda report:choose(report,REVIEW_CUTOFF),
                   selected=lambda report:[(l['source'],l['target']) for l in selector(report)['links'] if l['selected']])
    for i,(name,(reference,ids,rects,elapsed)) in enumerate(bases.items()):
        if i==0:
            for policy in methods.values():
                project(ids[:60],rects[:60],policy)
        for k,policy in methods.items():
            linked, count, duration = project(ids,rects,policy)
            scored = evaluate(scorers,reference,linked,rects)
            results[k][name] = (scored,elapsed+duration,count)
            clips[name][k] = detail(scored,len(ids),elapsed+duration,count)
        print('Evaluated virtual links',name,flush=True)
    stats = {k:sum(row[k] for row in clips.values()) for k in ('frames','ground_truth','inputs')}
    total = {k:combine(scorers,rows,stats['frames']) for k,rows in results.items()}
    val = json.loads((HERE/'val.json').read_text())['total']
    baseline = total['supervision']
    if baseline['idtp']+baseline['idfp']!=val['obs']:
        raise ValueError('ByteTrack count does not match the original replay')
    if total['suggested']['joined']!=sum(val['links']['suggested'][k] for k in ('tp','fp')):
        raise ValueError('Suggestion count differs from the original study')
    deps = ('trackeval','ultralytics','lap','supervision','numpy','scipy','torch')
    environment = dict(python=platform.python_version(),machine=platform.machine(),
                       versions={k:version(k) for k in deps})
    digest = hashlib.sha256((HERE/'labels.sha256').read_bytes()).hexdigest()
    model = HERE.parent/'src/remontada/selection.json'
    model_hash = hashlib.sha256(model.read_bytes()).hexdigest()
    reference = json.loads((HERE/'selection_val.json').read_text())
    if model_hash!=reference['model_sha256'] or total['selected']['joined']!=reference['total']['count']:
        raise ValueError('Selector or link count differs from the selection study')
    return dict(split='val',manifest_sha256=digest,selection_sha256=model_hash,environment=environment,
                **stats,total=total,clips=clips)


if __name__ == '__main__':
    from remontada.selection import select_ids
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True,help='Fresh JSON file for metrics and timings')
    args = parser.parse_args()
    if args.out.exists():
        parser.error('Choose a new output file')
    scorers = metrics()
    report = offline(scorers,*online(scorers),select_ids)
    with args.out.open('x',encoding='utf-8') as output:
        output.write(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print(json.dumps(report['total'],indent=2))
