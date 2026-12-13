"""Exploratory offline triage of the frozen SportsMOT replay, without relinking.

Run with PYTHONPATH=src. The fit stage reads training data only and replaces
audit.json. The validate stage reads the saved threshold and adds validation
results. These validation clips already featured in the original study.
"""
import argparse
from collections import defaultdict
import hashlib
from itertools import groupby
import json
from pathlib import Path

from metrics import positives
from sportsmot import _labels


HERE = Path(__file__).resolve().parent
OUTPUT = HERE / 'audit.json'
TARGET_PERCENT = 95


def choose_threshold(suggestions):
    """Retain as many links as possible at the target pooled train precision.

    Rows are (score, correct) pairs. Include an entire tie group or none.
    Precision need not decrease monotonically as the threshold falls.
    """
    retained = hits = 0
    best = None
    ranked = sorted(suggestions, key=lambda row: row[0], reverse=True)
    for score, tied in groupby(ranked, key=lambda row: row[0]):
        for _, correct in tied:
            retained += 1
            hits += int(correct)
        if 100 * hits >= TARGET_PERCENT * retained:
            best = score
    if best is None:
        raise ValueError('No nonempty group meets the training precision target')
    return best


def counts(tp, fp, eligible):
    return dict(count=tp+fp, tp=tp, fp=fp, fn=eligible-tp,
                precision=tp/(tp+fp) if tp+fp else 0.0,
                recall=tp/eligible if eligible else 0.0,
                f1=2*tp/(eligible+tp+fp) if eligible+tp+fp else 0.0)


def measure(clips, threshold):
    """Pool within a split or source. Flagged positives still count in recall's denominator."""
    eligible = sum(n for n, rows in clips)
    rows = [row for n, suggestions in clips for row in suggestions]
    total_tp = sum(hit for score, hit in rows)
    original = counts(total_tp, len(rows)-total_tp, eligible)
    keep = [hit for score, hit in rows if score >= threshold]
    retained = counts(sum(keep), len(keep)-sum(keep), eligible)
    flagged_fp = original['fp'] - retained['fp']
    flagged = dict(count=len(rows)-len(keep), tp=total_tp-retained['tp'], fp=flagged_fp,
                   share_of_original_fp=flagged_fp/original['fp'] if original['fp'] else 0.0)
    return dict(clips=len(clips), positives=eligible, original=original,
                retained=retained, flagged=flagged)


def evaluate(split, model_hash, threshold=None):
    """No new assignments. The truth table is used for labelling only."""
    from remontada import rank_ids
    source_clips = defaultdict(list)
    for name, _, _ in _labels(split):
        path = HERE.parent / 'data' / 'replay' / split / (name + '.json')
        clip = json.loads(path.read_text(encoding='utf-8'))
        result = rank_ids(clip['report'])
        gold = positives(result['tracks'], result['links'], clip['truth'])
        suggestions = [(e['score'], (e['source'], e['target']) in gold)
                       for e in result['links'] if e['suggested']]
        source_clips[name.rsplit('_c',1)[0]].append((len(gold), suggestions))
    clips = [clip for group in source_clips.values() for clip in group]
    if threshold is None:
        if split != 'train':
            raise ValueError('Use the cutoff selected on training clips')
        threshold = choose_threshold(row for n, rows in clips for row in rows)
    total = measure(clips, threshold)
    baseline = json.loads((HERE / (split+'.json')).read_text(encoding='utf-8'))
    links = baseline['total']['links']
    if (model_hash != baseline['model_sha256'] or total['positives'] != links['positives']
        or any(total['original'][k] != links['suggested'][k] for k in ('tp','fp','fn'))):
        raise ValueError('The model or replay differs from the original study')
    sources = {key:measure(group, threshold) for key, group in source_clips.items()}
    return threshold, dict(total=total, sources=sources)


def run(stage):
    from remontada import identity
    model = Path(identity.__file__).with_name('weights.json')
    digest = hashlib.sha256(model.read_bytes()).hexdigest()
    if stage == 'fit':
        threshold, train = evaluate('train', digest)
        report = dict(model_sha256=digest, target_precision=TARGET_PERCENT/100,
                      threshold=threshold, train=train)
    elif stage == 'validate':
        report = json.loads(OUTPUT.read_text(encoding='utf-8'))
        if report['model_sha256'] != digest or report['target_precision'] != TARGET_PERCENT/100:
            raise ValueError('Use the same model and policy as in the fit stage')
        threshold = report['threshold']
        if not 0 <= threshold <= 1:
            raise ValueError('Invalid cutoff')
        _, validation = evaluate('val', digest, threshold)
        if set(report['train']['sources']) & set(validation['sources']):
            raise ValueError('Training and validation share a source video')
        report['val'] = validation
    else:
        raise ValueError('Unknown audit stage')
    OUTPUT.write_text(json.dumps(report, indent=2, allow_nan=False)+'\n', encoding='utf-8')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['fit','validate'])
    result = run(parser.parse_args().stage)
    print('Inclusive score threshold', result['threshold'])
    for split in ('train','val'):
        if split in result:
            print(split, json.dumps(result[split]['total'], indent=2))
