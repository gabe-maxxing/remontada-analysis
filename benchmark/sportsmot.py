"""Load SportsMOT's football train and validation labels, without any video.

Cui et al., SportsMOT (ICCV 2023) https://arxiv.org/abs/2304.05170
Data license CC BY-NC 4.0 https://github.com/MCG-NJU/SportsMOT#license
https://creativecommons.org/licenses/by-nc/4.0/

The manifest intersects football.txt with train.txt and val.txt from
https://huggingface.co/datasets/MCG-NJU/SportsMOT/tree/1b0b418ea611a8e934f1e773313e719e4fa1265e/splits_txt
and pins the corresponding gt/gt.txt files from the authors' TrackEval tree
https://github.com/MCG-NJU/SportsMOT/tree/b06cfb4aacb0bb16c5778ac4ddb0d70ec6835444/codes/evaluation/TrackEval/data/ref

Run python benchmark/sportsmot.py --fetch once. Reading sequences is offline.
"""
import argparse
import csv
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen


HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "data" / "sportsmot"
BASE = ("https://raw.githubusercontent.com/MCG-NJU/SportsMOT/"
            "b06cfb4aacb0bb16c5778ac4ddb0d70ec6835444/codes/evaluation/TrackEval/data/ref/")


def _labels(split):
    if split not in ("train", "val"):
        raise ValueError("Choose train or val")
    entries = {}
    for line in (HERE / "labels.sha256").read_text(encoding="ascii").splitlines():
        digest, relative = line.split()
        group, name, folder, filename = relative.split("/")
        if group == "sportsmot-" + split:
            if not name.startswith("v_") or (folder, filename) != ("gt", "gt.txt") or name in entries:
                raise ValueError(f"Invalid manifest entry for {relative}")
            entries[name] = (relative, digest)
    if len(entries) != 15:
        raise ValueError(f"Expected 15 football clips for {split}")
    for name in sorted(entries):
        yield name, *entries[name]


def _verified(relative, digest, fetch=False):
    path = DATA / relative
    if path.exists():
        content = path.read_bytes()
    elif fetch:
        with urlopen(BASE + relative, timeout=40) as response:
            content = response.read()
    else:
        raise FileNotFoundError(f"Missing {relative}. Run python benchmark/sportsmot.py --fetch")
    if hashlib.sha256(content).hexdigest() != digest:
        raise ValueError(f"SHA-256 mismatch for {relative}")
    if fetch and not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=path.parent) as tmp:
            staged = Path(tmp) / "gt.txt"
            staged.write_bytes(content)
            staged.replace(path)
    return content


def sequences(split):
    """Yield (clip, person -> frame -> foot point) sorted by clip, ID and frame.

    Frames are one-based. IDs are local to a clip and include zero.
    Both coordinates are in image widths to preserve Euclidean distances.
    """
    for name, relative, digest in _labels(split):
        raw = _verified(relative, digest)
        people = {}
        for row in csv.reader(raw.decode("ascii").splitlines()):
            frame, person, x, y, w, h, valid, category, visibility = map(int, row)
            people.setdefault(person, {})[frame] = ((x + w / 2) / 1280, (y + h) / 1280)
        yield name, {pid: dict(sorted(people[pid].items())) for pid in sorted(people)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Verify SportsMOT football labels for non-commercial research.")
    parser.add_argument("--fetch", action="store_true", help="Download missing label files before verification")
    args = parser.parse_args()
    for split in ("train", "val"):
        for name, relative, digest in _labels(split):
            _verified(relative, digest, args.fetch)
            print(f"SHA-256 OK  {split}  {name}")
