"""Compare AV1 candidates on a local MP4. Only aggregate metrics leave memory."""
import argparse
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

if __name__=="__main__":
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))

from remontada.messi import make_clip, measure
from remontada.pitchcodec import inspect_clip, _reader, _planes, transcode
from remontada.touch import analyse


def changes(source,info):
    """Absolute 8-bit luma differences at fixed pixels, including camera motion."""
    w,h,n = info[:3]
    samples = (n-1)*w*h
    hist = np.zeros(256,dtype=np.int64)
    with _reader(source) as stream:
        prev = _planes(stream,w,h)[0]
        for _ in range(1,n):
            y = _planes(stream,w,h)[0]
            delta = np.abs(np.subtract(y,prev,dtype=np.int16))
            hist += np.bincount(delta.ravel(),minlength=256)
            prev = y
        if stream.read(1):
            raise ValueError('More frames than declared')
    rates = {str(k):round(100*int(hist[k+1:].sum())/samples,6) if samples else None
             for k in (0,2,5,10,20)}
    return dict(pixel_pairs=samples,abs_luma_change_gt_pct=rates)


def benchmark(source,report=None,*,crf=34,slow=False,changes_only=False):
    source = Path(source).absolute()
    info = inspect_clip(source,report)
    w,h,n,rate,_ = info
    size = source.stat().st_size
    result = dict(width=w,height=h,frames=n,fps=float(rate),source_bytes=size,**changes(source,info))
    if changes_only:
        return result
    if type(crf)!=int or not 1<=crf<=55:
        raise ValueError('Expected CRF between 1 and 55')
    encoder = 'libaom-av1' if slow else 'libsvtav1'
    projection = None
    if report is not None:
        projection = analyse(report)
        for row,raw in zip(projection['frames'],report['frames'],strict=True):
            row['camera'] = raw.get('camera',[0.,0.])
    with TemporaryDirectory() as work:
        # Measure actual KRT1 + envelope bytes once and charge each candidate equally.
        copy = make_clip(source,Path(work)/'copy.messi',report,profile='copy')
        extra = copy['bytes']-size
        result.update(encoder=encoder,crf=crf,track_bytes=copy['track_bytes'],
                      envelope_bytes=extra-copy['track_bytes'],candidates={})
        for label in (('ordinary','football') if projection else ('ordinary',)):
            candidate = Path(work)/(label+'.mp4')
            eligible = transcode(source,candidate,info,projection if label=='football' else None,crf,encoder)
            row = measure(source,candidate,info,projection)
            total = row['video_bytes']+extra
            row.update(turf_eligible_pct=eligible,candidate_with_overhead_bytes=total,
                       saving_vs_input_pct=round(100*(1-total/size),4))
            result['candidates'][label] = row
        if projection:
            ordinary,football = (r['candidate_with_overhead_bytes'] for r in result['candidates'].values())
            result['football_saving_vs_ordinary_pct'] = round(100*(1-football/ordinary),4)
    return result


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input',type=Path)
    parser.add_argument('--tracks',type=Path,help='Matching raw JSON report. Enables the football comparison.')
    parser.add_argument('--crf',type=int,default=34,help='Use 24 for the synthetic drill and 34 for match footage.')
    parser.add_argument('--slow',action='store_true',help='Use libaom-av1 instead of SVT-AV1.')
    parser.add_argument('--changes-only',action='store_true',help='Skip encoding and measure adjacent-frame changes only.')
    args = parser.parse_args()
    tracks = json.loads(args.tracks.read_text(encoding='utf-8')) if args.tracks else None
    result = benchmark(args.input,tracks,crf=args.crf,slow=args.slow,changes_only=args.changes_only)
    print(json.dumps(result,indent=2,allow_nan=False))
