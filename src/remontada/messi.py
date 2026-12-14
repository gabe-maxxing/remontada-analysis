"""Lionel Messi • MESSI10 v1, a football clip with a synchronized track stream."""
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from struct import Struct
from tempfile import TemporaryDirectory

from .compact import _packets, _quality
from .pitchcodec import inspect_clip, transcode, score_regions
from .routes import encode_tracks, decode_tracks
from .touch import analyse

MAGIC=b'MESSI10\x01'
HEAD=Struct('<8sIIIII')
MAX_VIDEO=512*1024*1024
MAX_ROUTES=32*1024*1024+65536
MAX_BYTES=MAX_VIDEO+MAX_ROUTES+HEAD.size+32


def _check(value):
    if not value:
        raise ValueError('Invalid or over-limit MESSI10 clip')


def _timeline(tracks,n,rate):
    if tracks is not None:
        _check(len(tracks['frames'])==n and abs(float(rate)-tracks['fps'])<=1e-4)
        _check(all(f['frame']==i for i,f in enumerate(tracks['frames'])))


def _header(video,routes,n,rate):
    _check(isinstance(video,bytes) and isinstance(routes,bytes))
    _check(0<=len(video)<=MAX_VIDEO and len(routes)<=MAX_ROUTES and (routes or video))
    _check(not video or len(video)>=12 and video[4:8]==b'ftyp')
    _check(1<=n<=50000 and 1<=rate<=120 and max(rate.numerator,rate.denominator)<=2**32-1)
    return HEAD.pack(MAGIC,len(video),len(routes),n,rate.numerator,rate.denominator)


def _digest(header,video,routes):
    h=sha256(header)
    h.update(video)
    h.update(routes)
    return h.digest()


def _output(path,video,routes,n,rate):
    header=_header(video,routes,n,rate)
    digest=_digest(header,video,routes)
    with Path(path).open('xb') as f:
        for part in (header,digest,video,routes):
            f.write(part)
    return dict(bytes=len(video)+len(routes)+len(header)+32,video_bytes=len(video),
                track_bytes=len(routes),frames=n,fps=float(rate))


class MessiClip:
    """Verify the complete envelope before exposing either layer."""
    @classmethod
    def open(cls,path):
        p=Path(path)
        _check(p.is_file() and HEAD.size+32<p.stat().st_size<=MAX_BYTES)
        with p.open('rb') as f:
            header=f.read(HEAD.size)
            _check(len(header)==HEAD.size)
            magic,v,r,n,num,den=HEAD.unpack(header)
            _check(magic==MAGIC and den and v<=MAX_VIDEO and r<=MAX_ROUTES and v+r+HEAD.size+32==p.stat().st_size)
            digest=f.read(32)
            video,routes=f.read(v),f.read(r)
            _check(not f.read(1) and len(video)==v and len(routes)==r)
        rate=Fraction(num,den)
        _check(header==_header(video,routes,n,rate) and digest==_digest(header,video,routes))
        result=cls()
        result.video,result.routes,result.frames,result.rate=video,routes,n,rate
        result.tracks=decode_tracks(routes) if routes else None
        _timeline(result.tracks,n,rate)
        return result

    def extract(self,out):
        dest=Path(out)
        dest.mkdir(exist_ok=False)
        if self.video:
            with (dest/'match.mp4').open('xb') as f:
                f.write(self.video)
        if self.tracks is not None:
            import json
            with (dest/'review.json').open('x',encoding='utf-8') as f:
                json.dump(self.tracks,f,ensure_ascii=False,allow_nan=False)
        return dest

    def review(self,player=None):
        from .follow import follow_html
        if self.tracks is None:
            raise ValueError('This clip has no track stream. Extract its MP4 to watch it.')
        return follow_html(self.tracks,player=player,video=self.video or None)

    def tactics(self,out):
        if not self.routes:
            raise ValueError('There are no tracks to send')
        return _output(out,b'',self.routes,self.frames,self.rate)


def _video(path):
    _check(path.is_file() and 12<=path.stat().st_size<=MAX_VIDEO)
    with path.open('rb') as f:
        data=f.read(MAX_VIDEO+1)
    _check(data[4:8]==b'ftyp' and len(data)<=MAX_VIDEO)
    return data


def measure(source,candidate,info,report=None):
    """Check the decoded picture and packet timing. SSIM compares luma only."""
    w,h,n,rate,v=info
    shape=inspect_clip(candidate,report)
    if (w,h,n,rate)!=shape[:4] or _packets(source)!=_packets(candidate):
        raise ValueError('Video timestamps, dimensions or audio payload changed')
    mean,worst=_quality(source,candidate,n)
    regions=score_regions(source,candidate,info,report) if report else {}
    passed=mean>=.975 and worst>=.95
    for roi in regions.values():
        if roi['psnr_y_db'] is not None and roi['psnr_y_db']<32:
            passed=False
    return dict(video_bytes=candidate.stat().st_size,ssim_y_mean=round(mean,6),
                ssim_y_min=round(worst,6),regions=regions,quality_ok=passed)


def make_clip(source,out,report=None,*,profile='pitch',crf=None):
    """Create a new local review clip. Never modify a source or a previous export."""
    target,src=Path(out),Path(source).absolute()
    if target.exists() or target.is_symlink():
        raise FileExistsError(target)
    if target.suffix.lower()!='.messi':
        raise ValueError('Choose a new .messi destination')
    if profile not in ('pitch','pitch-slow','av1','graphics','copy'):
        raise ValueError('Unknown MESSI10 profile')
    if profile.startswith('pitch') and report is None:
        raise ValueError('Pitch mode needs --tracks. Choose av1, graphics or copy for video alone.')
    if crf is None:
        crf={'graphics':30,'pitch-slow':33}.get(profile,34)
    if type(crf)!=int or not 1<=crf<=55:
        raise ValueError('Choose a CRF between 1 and 55')
    _check(src.is_file() and src.stat().st_size<=MAX_VIDEO)
    info=inspect_clip(src,report)
    w,h,n,rate,v=info
    analysis=analyse(report) if report is not None else None
    routes=encode_tracks(analysis) if analysis else b''
    projection=None
    if analysis:
        # Keep shot-local camera offsets only in memory. The stream stores positions and decisions.
        projection=dict(analysis,frames=[dict(row,camera=raw.get('camera',[0.,0.]))
                          for row,raw in zip(analysis['frames'],report['frames'],strict=True)])
    result=dict(source_bytes=src.stat().st_size,profile=profile,stored='original')
    with TemporaryDirectory(dir=target.parent) as tmp:
        chosen=src
        if profile!='copy':
            candidate=Path(tmp)/'trial.mp4'
            result['crf']=crf
            result['encoder']='libaom-av1' if profile in ('pitch-slow','graphics') else 'libsvtav1'
            result['turf_eligible_pct']=transcode(src,candidate,info,projection if profile.startswith('pitch') else None,
                                                 crf,encoder=result['encoder'])
            stats=measure(src,candidate,info,projection)
            result['candidate']=stats
            if stats['quality_ok'] and stats['video_bytes']<result['source_bytes']:
                chosen=candidate
                result['stored']='av1'
            else:
                result['fallback']='quality_floor' if not stats['quality_ok'] else 'no_savings'
        result.update(_output(target,_video(chosen),routes,n,rate))
    result['saving_pct']=round(100*(1-result['bytes']/result['source_bytes']),3)
    return result
