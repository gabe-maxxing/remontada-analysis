"""Replay noisy SportsMOT football boxes through ByteTrack for offline evaluation.

Run sportsmot.py --fetch first. Local outputs include source identities for
scoring only. Do not redistribute. Credit Cui et al., SportsMOT (ICCV 2023),
https://github.com/MCG-NJU/SportsMOT (CC BY-NC 4.0).

Keep 1-based frame numbers and use every tracker output, including the first
two observations. No pitch, trail or field filter. Camera cuts are not
inferred from labels. One new tracker per clip, as a single shot. The input
has omissions and translated boxes, no fabricated false positives. Probabilities
and IDs from a real detector are unavailable. This is a controlled stress test.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import supervision as sv
from sportsmot import _labels, _verified


OUTPUT = Path(__file__).resolve().parents[1] / "data" / "replay"


def noisy_frames(raw, split, name):
    """Use PCG64 seeded by the first 8 bytes of SHA-256(split/name), big endian."""
    seed = int.from_bytes(hashlib.sha256(f"{split}/{name}".encode()).digest()[:8], "big")
    rng = np.random.Generator(np.random.PCG64(seed))
    rows = {}
    for row in csv.reader(raw.decode("ascii").splitlines()):
        f, pid, x, y, w, h, valid, category, visibility = map(int, row)
        if f < 1 or valid != 1 or category != 1 or min(w,h) <= 0:
            raise ValueError(f"Unexpected SportsMOT label in {name}, frame {f}")
        rows.setdefault(f, []).append((pid, x, y, w, h))

    for f in range(1, max(rows)+1):
        inputs = np.asarray(rows.get(f, []), dtype=np.int64).reshape(-1,5)
        kept = inputs[rng.random(len(inputs)) >= 0.12]
        rng.shuffle(kept)
        corners = kept[:,1:3] + rng.standard_normal((len(kept),2)) * (0.06 * kept[:,4:5])
        boxes = np.hstack((corners, corners + kept[:,3:5]))
        # Keep clean annotations and noisy-box provenance outside tracker inputs.
        yield f, inputs, kept[:,0], boxes


def replay(raw, split, name):
    tracker = sv.ByteTrack(frame_rate=25, track_activation_threshold=0.25)
    frames, truth = [], {}
    for f, _, origins, boxes in noisy_frames(raw, split, name):
        # data only carries an opaque row index, never a source identity.
        # ByteTrack consumes only boxes and scores. The side table maps
        # retained detections to source labels after the tracker returns.
        detections = sv.Detections(xyxy=boxes, confidence=np.full(len(boxes),0.9),
                                   data={"row": np.arange(len(boxes))})
        tracked = tracker.update_with_detections(detections)
        people = []
        for i, tid in enumerate(tracked.tracker_id):
            j = tracked.data["row"][i]
            key = f"1.{int(tid)}"
            labels = truth.setdefault(key, {})
            if str(f) in labels:
                raise ValueError(f"Duplicate tracking ID {key} at frame {f}")
            labels[str(f)] = int(origins[j])
            x1,y1,x2,y2 = tracked.xyxy[i]
            people.append(dict(id=key, xy=[float((x1+x2)/2),float(y2)], confidence=0.9))
        frames.append(dict(frame=f, shot=1, people=people))
    report = dict(width=1280, height=720, fps=25, frames=frames)
    return dict(report=report, truth=truth)


def write_clip(entry):
    split, name, relative, digest = entry
    data = replay(_verified(relative, digest), split, name)
    folder = OUTPUT / split
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / (name + ".json")
    with TemporaryDirectory(dir=folder) as temp:
        path = Path(temp) / "clip.json"
        path.write_text(json.dumps(data, separators=(",",":"), allow_nan=False), encoding="utf-8")
        path.replace(target)
    return str(target.relative_to(OUTPUT.parent.parent))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=("train","val","both"), default="both")
    parser.add_argument("--workers", type=int, choices=(1,2), default=2)
    args = parser.parse_args()
    splits = ("train","val") if args.split=="both" else (args.split,)
    jobs = [(s, *entry) for s in splits for entry in _labels(s)]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for path in pool.map(write_clip, jobs):
            print(path, flush=True)
