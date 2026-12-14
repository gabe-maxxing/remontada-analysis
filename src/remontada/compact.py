"""Optional smaller delivery copies for trusted, local SDR H.264 MP4 masters."""
import json
import math
import os
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from .media import _local, _read


def _inspect(path,*options):
    return _read('ffprobe','-v','error','-protocol_whitelist','file',*options,str(path))


def _streams(path):
    fields = ('stream=codec_type,codec_name,pix_fmt,width,height,sample_aspect_ratio,'
              'color_range,color_space,color_transfer,color_primaries,r_frame_rate,'
              'avg_frame_rate,nb_frames,start_time,duration,sample_rate,channels,'
              'channel_layout:stream_side_data=rotation:format_tags=comment,title,artist')
    return json.loads(_inspect(path,'-show_entries',fields,'-of','json'))


def _packets(path):
    # Video packets can be reordered by the encoder. Compare presentation times.
    times = _inspect(path,'-select_streams','v:0','-show_packets','-show_entries',
                     'packet=pts_time','-of','csv=p=0')
    audio = _inspect(path,'-select_streams','a','-show_packets','-show_data_hash','sha256',
                     '-show_entries','packet=stream_index,pts_time,duration_time,data_hash','-of','json')
    return sorted(times.splitlines()),audio


def _quality(source,candidate,count):
    raw = _read('ffmpeg','-nostdin','-v','error','-xerror',
                '-protocol_whitelist','file','-threads','2','-i',str(source),
                '-protocol_whitelist','file','-threads','2','-i',str(candidate),
                '-filter_complex','[0:v:0][1:v:0]ssim=stats_file=-:shortest=1','-an','-f','null','-')
    scores = []
    for line in raw.splitlines():
        fields = dict(piece.split(b':',1) for piece in line.split() if b':' in piece)
        y = float(fields[b'Y'])
        if int(fields[b'n'])!=len(scores)+1 or not math.isfinite(y) or not 0<=y<=1:
            raise ValueError('Invalid frame comparison')
        scores.append(y)
    if not scores or len(scores)!=count:
        raise ValueError('Incomplete frame comparison')
    return math.fsum(scores)/count,min(scores)


def _attempt(source,candidate):
    info = _streams(source)
    videos = [s for s in info['streams'] if s['codec_type']=='video']
    if (len(videos)!=1 or videos[0]['codec_name']!='h264' or videos[0]['pix_fmt']!='yuv420p'
            or any(s['codec_type'] not in ('video','audio') for s in info['streams'])):
        return 'unsupported_streams',1.,1.
    _read('ffmpeg','-nostdin','-v','error','-xerror','-protocol_whitelist','file',
          '-threads','2','-i',str(source),'-map','0','-map_metadata','0','-c','copy',
          '-c:v:0','libx264','-preset','slow','-tune','stillimage','-crf','22',
          '-threads:v:0','3','-pix_fmt','yuv420p','-fps_mode','passthrough',
          '-movflags','+faststart','-n',str(candidate))
    if candidate.stat().st_size>=source.stat().st_size:
        return 'no_savings',1.,1.
    if _streams(candidate)!=info or _packets(candidate)!=_packets(source):
        return 'stream_mismatch',1.,1.
    mean,worst = _quality(source,candidate,int(videos[0]['nb_frames']))
    if mean<.99 or worst<.96:
        return 'quality_floor',1.,1.
    return 'compressed',mean,worst


def compact_video(source,target):
    """Write a verified copy to a fresh path. On fallback both returned SSIM values
    are 1 by identity with the original. No video or audio is changed in place.
    """
    src,dest = Path(_local(source)),Path(target).absolute()
    if '://' in str(target) or src.suffix.lower()!='.mp4' or dest.suffix.lower()!='.mp4':
        raise ValueError('Expected two local MP4 paths')
    if os.path.lexists(dest):
        raise FileExistsError(dest)
    dest.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=dest.parent) as temp:
        candidate = Path(temp)/'compact.mp4'
        try:
            reason,mean,worst = _attempt(src,candidate)
        except (FileNotFoundError,ValueError,KeyError):
            reason,mean,worst = 'verification_unavailable',1.,1.
        changed = reason=='compressed'
        if not changed:
            candidate = Path(temp)/'original.mp4'
            copyfile(src,candidate)
        result = dict(input_bytes=src.stat().st_size,output_bytes=candidate.stat().st_size,
                      ssim_y=mean,min_ssim_y=worst,changed=changed,reason=reason)
        os.link(candidate,dest)
    return result
