"""Football-aware temporal preprocessing and decoded-frame quality checks.

Work in 8-bit YUV420 without an RGB conversion. The AV1 encoder performs
the final motion estimation, prediction and residual coding.
"""
from contextlib import contextmanager
from fractions import Fraction
from math import log10
from pathlib import Path
import subprocess
from tempfile import TemporaryFile

import numpy as np
from .media import _read
from .compact import _packets, _streams


def inspect_clip(path,report=None):
    if Path(path).suffix.lower()!='.mp4' or not Path(path).is_file():
        raise ValueError('Choose a local MP4')
    streams=_streams(Path(path).absolute())['streams']
    video=[s for s in streams if s['codec_type']=='video']
    if (len(video)!=1 or len(streams)>2 or any(s['codec_type'] not in ('audio','video') for s in streams)
            or any(s['codec_name']!='aac' for s in streams if s['codec_type']=='audio')):
        raise ValueError('Expected one video track and at most one AAC track')
    v=dict(video[0],source_index=streams.index(video[0]))
    try:
        w,h,n,rate=v['width'],v['height'],int(v['nb_frames']),Fraction(v['avg_frame_rate'])
    except (ValueError,KeyError,ZeroDivisionError) as error:
        raise ValueError('Missing video frame count or frame rate') from error
    if (v['codec_name'] not in ('h264','hevc','av1') or v.get('pix_fmt')!='yuv420p'
            or w%2 or h%2 or min(w,h)<64 or w*h>4096*2160 or not 1<=n<=50000
            or not 1<=rate<=120 or v.get('color_range')=='pc'
            or v.get('color_transfer') in ('smpte2084','arib-std-b67')
            or v.get('sample_aspect_ratio') not in ('1:1','N/A',None)
            or any(s.get('rotation',0) for s in v.get('side_data_list',[]))):
        raise ValueError('Expected upright square-pixel 8-bit SDR YUV420 video, 1–50000 frames')
    pts,_=_packets(Path(path).absolute())
    if len(pts)!=n or any(abs(t-i/float(rate))>.000002 for i,t in enumerate(sorted(map(float,pts)))):
        raise ValueError('Expected constant frame rate and zero start time')
    if report is not None:
        frames=report['frames']
        if (len(frames)!=n or any(f['frame']!=i for i,f in enumerate(frames))
                or abs(float(rate)-report['fps'])>1e-4 or abs(report['height']-report['width']*h/w)>1.01):
            raise ValueError('Track report must cover exactly this clip and use the same frame rate and aspect ratio')
    return w,h,n,rate,v


@contextmanager
def _pipe(command,mode):
    with TemporaryFile() as log:
        proc=subprocess.Popen(command,stderr=log,stdin=subprocess.PIPE if mode=='w' else subprocess.DEVNULL,
                              stdout=subprocess.PIPE if mode=='r' else subprocess.DEVNULL)
        try:
            with (proc.stdout if mode=='r' else proc.stdin) as f:
                yield f
        except BrokenPipeError:
            pass
        except BaseException:
            proc.kill()
            proc.wait()
            raise
        if proc.wait():
            log.seek(0)
            raise ValueError('FFmpeg failed: '+log.read(1000).decode(errors='replace'))


FF=['ffmpeg','-nostdin','-v','error','-xerror','-threads','2','-protocol_whitelist','file']


def _reader(src):
    return _pipe(FF+['-i',str(Path(src).absolute()),'-map','0:v:0','-an','-threads','1',
                     '-fps_mode','passthrough','-pix_fmt','yuv420p','-f','rawvideo','pipe:1'],'r')


def _planes(f,w,h):
    data=f.read(3*w*h//2)
    if len(data)!=3*w*h//2:
        raise ValueError('Incomplete YUV frame')
    raw=np.frombuffer(data,dtype=np.uint8)
    return raw[:w*h].reshape(h,w),*raw[w*h:].reshape(2,h//2,w//2)


def _regions(frame,w,h,sx,sy):
    # A missing box falls back to a generous region around the foot point.
    for p in frame['people']:
        a,b=p['xy']
        box=p.get('box') or [a-.025*w/sx,b-.12*h/sy,a+.025*w/sx,b]
        x,y,u,v=box
        yield 'players',int(x*sx),int(y*sy),round(u*sx),round(v*sy)
    ball=frame.get('ball') or {}
    if ball.get('xy') is not None:
        x,y=ball['xy']
        radius=max(5,round(.007*w))
        a,b=round(x*sx),round(y*sy)
        yield 'ball',a-radius,b-radius,a+radius+1,b+radius+1


def _shift(frame,neighbour,sx,sy):
    if neighbour is None or frame['shot']!=neighbour['shot']:
        return None
    a,b=frame.get('camera',[0,0])
    x,y=neighbour.get('camera',[0,0])
    return round((b-y)*sy),round((a-x)*sx)


def smooth(previous,current,following,frames,i,sx,sy):
    """Suppress only low-amplitude texture on turf consistent with BOTH neighbours."""
    y,u,v=current
    h,w=y.shape
    if previous is None or following is None:
        return y,0
    before=_shift(frames[i],frames[i-1],sx,sy)
    after=_shift(frames[i],frames[i+1],sx,sy)
    if before is None or after is None:
        return y,0
    # Grass has negative offsets in both chroma channels. Preserve white lines,
    # saturated graphics, dark detail and a halo around people and the ball.
    grass=(u<125)&(v<124)&(u>62)&(v>50)
    allow=grass.repeat(2,axis=0).repeat(2,axis=1)&(y>36)&(y<200)
    pad=max(5,w//150)
    for _,x,t,r,b in _regions(frames[i],w,h,sx,sy):
        allow[max(0,t-pad):max(0,b+pad),max(0,x-pad):max(0,r+pad)]=False
    total=y.astype(np.int16)
    for neighbour,(dy,dx) in ((previous,before),(following,after)):
        if abs(dx)>w//7 or abs(dy)>h//7:
            return y,0
        if dy:
            allow[:abs(dy)]=False
            allow[-abs(dy):]=False
        if dx:
            allow[:,:abs(dx)]=False
            allow[:,-abs(dx):]=False
        other=np.roll(neighbour[0],(dy,dx),axis=(0,1)).astype(np.int16)
        allow &= np.abs(other-y)<=9
        total+=other
    # Bin the local prediction, never changing the luminance by more than 8.
    prediction=((total+6)//12*4).astype(np.uint8)
    return np.where(allow,prediction,y),int(allow.sum())


def transcode(src,target,info,report,crf,encoder='libsvtav1'):
    w,h,n,rate,v=info
    src=str(Path(src).absolute())
    raw=report is not None
    command=['ffmpeg','-v','error','-nostdin','-xerror','-n']
    if raw:
        command+=['-f','rawvideo','-pix_fmt','yuv420p','-s',f'{w}x{h}','-framerate',str(rate),'-i','pipe:0']
    # Packet equality includes the original stream index, including AAC-first sources.
    maps=['0:v:0','1:a?' if raw else '0:a?']
    if v['source_index']==1:
        maps.reverse()
    command+=['-threads','2','-protocol_whitelist','file','-i',src,'-map',maps[0],'-map',maps[1],
              '-map_metadata','1' if raw else '0','-c:a','copy','-c:v',encoder,'-crf',str(crf)]
    if encoder=='libsvtav1':
        command+=['-preset','7','-svtav1-params','lp=2:film-grain=0:tune=0']
    elif encoder=='libaom-av1':
        command+=['-cpu-used','6','-row-mt','1','-threads:v','3','-b:v','0']
    elif encoder=='libx264':
        command+=['-preset','slow','-threads:v','2']
    else:
        raise ValueError('Unknown encoder')
    for key,flag in [('color_space','-colorspace'),('color_transfer','-color_trc'),('color_primaries','-color_primaries'),('color_range','-color_range')]:
        if v.get(key) not in (None,'unknown','unspecified'):
            command+=[flag,v[key]]
    command+=['-pix_fmt','yuv420p','-fps_mode','passthrough','-movflags','+faststart',str(target)]
    if not raw:
        _read(*command)
        return 0
    sx,sy=w/report['width'],h/report['height']
    total=0
    with _reader(src) as inp,_pipe(command,'w') as out:
        previous,current=None,_planes(inp,w,h)
        for i in range(n):
            following=_planes(inp,w,h) if i+1<n else None
            y,count=smooth(previous,current,following,report['frames'],i,sx,sy)
            total+=count
            for plane in (y,current[1],current[2]):
                out.write(plane.tobytes())
            previous,current=current,following
        if inp.read(1):
            raise ValueError('More frames than declared')
    return round(100*total/(w*h*n),3)


def score_regions(src,candidate,info,report):
    """Pixel-weighted luma PSNR on track rectangles and ball neighbourhoods."""
    w,h,n,rate,v=info
    totals={key:[0,0,0] for key in ('players','ball')}
    sx,sy=w/report['width'],h/report['height']
    with _reader(src) as a,_reader(candidate) as b:
        for i in range(n):
            left,right=_planes(a,w,h)[0],_planes(b,w,h)[0]
            for k,x,t,r,z in _regions(report['frames'][i],w,h,sx,sy):
                cut=(slice(max(t,0),max(0,z)),slice(max(0,x),max(0,r)))
                diff=left[cut].astype(np.int32)-right[cut]
                if diff.size:
                    totals[k][0]+=int((diff*diff).sum())
                    totals[k][1]+=diff.size
                    totals[k][2]+=1
        if a.read(1) or b.read(1):
            raise ValueError('More frames than declared')
    result={}
    for key,(sse,pixels,regions) in totals.items():
        result[key]=dict(regions=regions,psnr_y_db=round(10*log10(255**2*pixels/sse),3) if sse else None)
    return result
