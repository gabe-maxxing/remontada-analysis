"""A display-only kit overlay. All masks sample the original camera frame."""
from fractions import Fraction
from functools import lru_cache
import math
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory, TemporaryFile

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .compact import _packets, _streams
from .media import _local


# RGB swatches. The light group always has a round marker.
PALETTES = {'contrast':('#FFE052','#132554'), 'protan':('#FCEEA1','#183479'),
            'deutan':('#FFD874','#14275C'), 'tritan':('#90F7EA','#63153D')}
MODES = tuple(PALETTES)


def _geometry(row,field,count,sx,sy):
    coords = row.get(field)
    if coords is None:
        return None
    if (not isinstance(coords,(list,tuple)) or len(coords)!=count
            or any(type(v) not in (int,float) or not -1e8<=v<=1e8 for v in coords)):
        raise ValueError('Invalid '+field+' coordinates')
    points = tuple(v*(sy if i%2 else sx) for i,v in enumerate(coords))
    if count==4 and (points[0]>=points[2] or points[1]>=points[3]):
        raise ValueError('Expected ordered xyxy boxes')
    return points


def _green_mask(source,box,top,bottom,b,g,r,mask):
    """Keep ambiguous greens protected. Require similar turf on both sides."""
    green = (g>1.10*r+5) & (g>1.08*b+5)
    if (green & mask).sum()<mask.size*.25:
        return green
    x,_,u,_ = box
    w = u-x
    samples = []
    for a,d in ((x-.60*w,x-.10*w),(u+.10*w,u+.60*w)):
        if a<0 or d>source.shape[1]:
            return green
        strip = source[top:bottom,round(a):round(d)].astype(np.float32)
        blue,lime,red = strip.transpose(2,0,1)
        grass = (lime>1.10*red+5) & (lime>1.08*blue+5)
        if grass.sum()<max(8,grass.size*.65):
            return green
        chroma = (lime-np.minimum(red,blue))[grass]
        saturation = chroma/lime[grass]
        samples.append((np.median(chroma),np.median(saturation)))
    (c1,s1),(c2,s2) = samples
    if abs(c1-c2)>15 or abs(s1-s2)>.12:
        return green
    # Require both higher chroma and higher saturation. A patch of brighter
    # turf or a simple shadow alone should not pass this test.
    chroma = g-np.minimum(r,b)
    distinct = green & (chroma>max(c1,c2)+14) & (chroma>g*(max(s1,s2)+.10))
    if (distinct & mask).sum()<max(5,mask.size*.25):
        return green
    return green & ~distinct


def _shirt(source,output,box,others,swatch):
    x,y,u,v = box
    height,width = source.shape[:2]
    w,h = u-x,v-y
    left,right = max(0,round(x+.18*w)),min(width,round(x+.82*w))
    top,bottom = max(0,round(y+.21*h)),min(height,round(y+.54*h))
    if right-left<3 or bottom-top<3:
        return
    crop = source[top:bottom,left:right].astype(np.float32)
    b,g,r = crop.transpose(2,0,1)
    # Taper the crop toward the waist. Avoid foliage, even from a second
    # camera, without fitting colours to a particular club's jersey.
    yy,xx = np.ogrid[top:bottom,left:right]
    mask = abs(xx+.5-(x+u)/2) < w*(.32-.28*((yy+.5-y)/h-.21))
    for other in others:
        if other is None or other is box:
            continue
        a,c,d,e = other
        if d>left and a<right and e>top and c<bottom:
            mask[max(0,math.floor(c)-top):math.ceil(e)-top,
                 max(0,math.floor(a)-left):math.ceil(d)-left] = False
    mask &= ~_green_mask(source,box,top,bottom,b,g,r,mask)
    if mask.sum()<max(5,mask.size*.18):
        return
    # Anchor the median to the target, retaining local folds and highlights.
    luma = (.114*b+.587*g+.299*r)[mask]
    shade = 38*np.tanh((luma-np.median(luma))/64)
    target = np.array(list(bytes.fromhex(swatch[1:]))[::-1],dtype=np.float32)
    output[top:bottom,left:right][mask] = (target+shade[:,None]).clip(0,255).round().astype(np.uint8)


@lru_cache(maxsize=256)
def _badge(team,swatch,radius,focused,owner):
    edge = 2*radius+1
    image = Image.new('RGBA',(edge,edge))
    draw = ImageDraw.Draw(image)
    shape = draw.ellipse if team=='A' else draw.rectangle
    if focused:
        draw.ellipse((0,0,edge-1,edge-1),fill='#101524')
        draw.ellipse((1,1,edge-2,edge-2),fill='#FFCA42')
    pad = 4 if focused else 0
    shape((pad,pad,edge-1-pad,edge-1-pad),fill=swatch,outline='black',width=2)
    shape((pad+1,pad+1,edge-2-pad,edge-2-pad),outline='white')
    label = team or '?'
    font = ImageFont.load_default(size=round((radius-pad)*1.46))
    a,b,u,v = draw.textbbox((0,0),label,font=font)
    draw.text((radius-(a+u)/2,radius-(b+v)/2),label,
              fill='black' if team=='A' else 'white',font=font)
    if owner:
        image = _flag(image,radius)
    return np.array(image)


def _flag(badge,radius):
    side = badge.width
    image = Image.new('RGBA',(side,side+radius))
    image.paste(badge)
    draw = ImageDraw.Draw(image)
    draw.polygon([(2,side),(side-3,side),(radius,side+radius-1)],fill='white',outline='black')
    return image


def _render(bgr,people,mode,focus,owner,sx,sy):
    if mode not in MODES:
        raise ValueError('Unknown kit mode')
    if (not isinstance(bgr,np.ndarray) or bgr.dtype!=np.uint8 or bgr.ndim!=3
            or bgr.shape[2]!=3 or min(bgr.shape)<1):
        raise ValueError('Expected an unsigned 8-bit BGR image')
    if not isinstance(people,(tuple,list)) or not all(isinstance(p,dict) for p in people):
        raise ValueError('Expected a list of people')
    out = bgr.copy()
    height,width = out.shape[:2]
    boxes = [_geometry(p,'box',4,sx,sy) for p in people]
    badges = []
    for p,box in zip(people,boxes):
        key = str(p.get('id',''))
        focused = focus is not None and key==str(focus)
        owns = owner is not None and key==str(owner)
        team = p.get('team')
        confidence = p.get('team_confidence',1.)
        if team not in ('A','B') or type(confidence) not in (int,float) or not .4<=confidence<=1:
            team = None
        if team is None and not (focused or owns):
            continue
        colour = PALETTES[mode][team=='B'] if team else '#414756'
        if box:
            if team:
                _shirt(bgr,out,box,boxes,colour)
            x,y = (box[0]+box[2])/2,box[1]
        else:
            point = _geometry(p,'xy',2,sx,sy)
            if point is None:
                continue
            x,y = point
        if not (0<=x<width and 0<=y<=height):
            continue
        radius = max(8,min(24,round(width/105)))+4*focused
        badge = _badge(team,colour,radius,focused,owns)
        left = round(x)-radius
        top = round(y)-badge.shape[0]-2
        if top<0 and box:
            top = min(height-badge.shape[0],round(box[3])+2)
        badges.append((focused or owns,left,top,badge))
    for _,x,y,badge in sorted(badges,key=lambda row:row[0]):
        a,b = max(0,x),max(0,y)
        d,e = min(width,x+badge.shape[1]),min(height,y+badge.shape[0])
        if d>a and e>b:
            part = badge[b-y:e-y,a-x:d-x]
            mask = part[:,:,3]>0
            out[b:e,a:d][mask] = part[:,:,2::-1][mask]
    return out


def contrast_frame(bgr,people,mode='contrast',focus=None,owner=None):
    """Return a new BGR frame. Person coordinates must match the input image."""
    return _render(bgr,people,mode,focus,owner,1.,1.)


def _check_report(report,focus):
    if (not isinstance(report,dict) or not isinstance(report.get('frames'),list)
            or not report['frames'] or any(type(report.get(k)) not in (int,float)
            or not 0<report[k]<=1e7 for k in ('width','height','fps'))):
        raise ValueError('Expected a tracking report with dimensions, fps and frames')
    found = focus is None
    for i,frame in enumerate(report['frames']):
        if (not isinstance(frame,dict) or frame.get('frame')!=i
                or not isinstance(frame.get('people'),list)
                or not all(isinstance(p,dict) for p in frame['people'])):
            raise ValueError('Expected one tracking frame per source frame starting at zero')
        if not found and any(str(p.get('id',''))==str(focus) for p in frame['people']):
            found = True
    if not found:
        raise ValueError('Unknown player ID')


def contrast_video(source,report,out,mode='contrast',focus=None):
    """Render a constant-rate local clip. Publish only after verifying packet timing."""
    src,dest = Path(_local(source)),Path(out).absolute()
    if dest.suffix.lower()!='.mp4' or '://' in str(out) or mode not in MODES:
        raise ValueError('Expected a local .mp4 output and a supported kit mode')
    if os.path.lexists(dest):
        raise FileExistsError(dest)
    _check_report(report,focus)
    streams = _streams(src)['streams']
    videos = [s for s in streams if s['codec_type']=='video']
    if len(videos)!=1:
        raise ValueError('Expected one video stream')
    info = videos[0]
    w,h = info['width'],info['height']
    try:
        rate = Fraction(info['avg_frame_rate'])
    except (ValueError,KeyError,ZeroDivisionError) as error:
        raise ValueError('Missing video frame rate') from error
    if (w%2 or h%2 or info.get('sample_aspect_ratio') not in (None,'1:1','N/A')
            or any(item.get('rotation',0) for item in info.get('side_data_list',[]))
            or abs(report['height']-report['width']*h/w)>1.01):
        raise ValueError('Expected matching aspect ratio and even, upright square-pixel video')
    if rate<=0 or not math.isclose(float(rate),report['fps'],rel_tol=1e-5):
        raise ValueError('Video and report frame rates differ')
    packets = _packets(src)
    if (len(packets[0])!=len(report['frames']) or
            any(abs(t-i/float(rate))>.000002 for i,t in enumerate(sorted(map(float,packets[0]))))):
        raise ValueError('Expected a full constant-rate report and video starting at zero')
    try:
        import cv2
    except ImportError as error:
        raise ValueError('Install the tracking dependencies to render a kit video') from error
    with TemporaryDirectory(dir=dest.parent) as temp, TemporaryFile() as log:
        target = Path(temp)/'view.mp4'
        maps = [('0:v:0' if s is info else '1:'+str(i)) for i,s in enumerate(streams)
                if s['codec_type'] in ('video','audio')]
        command = ['ffmpeg','-nostdin','-v','error','-protocol_whitelist','pipe',
                   '-f','rawvideo','-pixel_format','bgr24','-video_size',f'{w}x{h}',
                   '-framerate',str(rate),'-i','pipe:0','-protocol_whitelist','file',
                   '-i',str(src),*[a for m in maps for a in ('-map',m)],'-c:a','copy','-c:v','libx264',
                   '-crf','16','-pix_fmt','yuv420p','-movflags','+faststart',str(target)]
        clip = cv2.VideoCapture(str(src))
        try:
            with subprocess.Popen(command,stdin=subprocess.PIPE,stderr=log) as process:
                try:
                    with process.stdin as pipe:
                        for frame in report['frames']:
                            ok,image = clip.read()
                            if not ok or image.shape[:2]!=(h,w):
                                raise ValueError('Incomplete video or geometry change')
                            view = _render(image,frame['people'],mode,focus,frame.get('owner'),
                                           w/report['width'],h/report['height'])
                            pipe.write(view.tobytes())
                        if clip.read()[0]:
                            raise ValueError('Unreported video frames')
                except BrokenPipeError:
                    if process.wait()==0:
                        raise
                if process.wait():
                    log.seek(0)
                    raise ValueError(log.read().decode(errors='replace') or 'FFmpeg failed')
        finally:
            clip.release()
        if _packets(target)!=packets:
            raise ValueError('Could not preserve video timing or audio packets')
        os.link(target,dest)
    return Path(out)
