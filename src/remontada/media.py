"""Local video I/O. Only the encoder accepts a raw pixel pipe."""
import io
import json
import math
import os
import subprocess
from fractions import Fraction
from itertools import chain
from pathlib import Path
from tempfile import TemporaryDirectory, TemporaryFile

from PIL import Image, ImageDraw, ImageOps


def _local(path):
    source = Path(path).absolute()
    if not source.is_file():
        raise FileNotFoundError(f"Expected a local video file: {path}")
    return str(source)


def _read(*command):
    result = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True)
    if result.returncode:
        raise ValueError(result.stderr.decode(errors="replace").strip() or "Invalid video")
    return result.stdout


def probe(path):
    """Inspect the first video stream. Flag frame counts inferred from duration."""
    raw = _read("ffprobe", "-v", "error", "-protocol_whitelist", "file",
                "-select_streams", "v:0", "-show_entries",
                "stream=codec_name,pix_fmt,width,height,avg_frame_rate,r_frame_rate,nb_frames,duration:format=duration",
                "-of", "json", _local(path))
    data = json.loads(raw)
    if not data.get("streams"):
        raise ValueError("No video stream")
    stream = data["streams"][0]
    for key in ("avg_frame_rate", "r_frame_rate"):
        try:
            fps = float(Fraction(stream[key]))
            if fps > 0:
                break
        except (KeyError, ValueError, ZeroDivisionError):
            continue
    else:
        raise ValueError("Missing video frame rate")
    frames = int(stream.get("nb_frames", 0))
    duration = float(stream.get("duration") or data.get("format", {}).get("duration") or frames / fps)
    if duration <= 0 or not math.isfinite(duration):
        raise ValueError("Missing video duration")
    return dict(width=stream["width"], height=stream["height"], codec=stream["codec_name"],
                pix_fmt=stream.get("pix_fmt"), fps=fps, duration=duration,
                frames=frames or max(1, round(duration * fps)), frames_estimated=not frames)


def _write(sequence, size, target, rate, crf):
    command = ["ffmpeg", "-nostdin", "-v", "error", "-protocol_whitelist", "pipe",
                   "-f", "rawvideo", "-pixel_format", "rgb24", "-video_size", f"{size[0]}x{size[1]}",
                   "-framerate", str(rate), "-i", "pipe:0", "-an", "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2",
                   "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", str(crf),
                   "-movflags", "+faststart", str(target)]
    # A file keeps FFmpeg diagnostics from filling a pipe and blocking the writer.
    with TemporaryFile() as log:
        with subprocess.Popen(command, stdin=subprocess.PIPE, stderr=log) as process:
            try:
                with process.stdin as pixels:
                    for count, image in enumerate(sequence, 1):
                        if not isinstance(image, Image.Image) or image.size != size:
                            raise ValueError(f"Frame {count} must be a PIL image of size {size}")
                        pixels.write(image.convert("RGB").tobytes())
            except BrokenPipeError:
                if process.wait() == 0:
                    raise
            except BaseException:
                process.kill()
                raise
            if process.wait():
                log.seek(0)
                raise RuntimeError(log.read().decode(errors="replace").strip() or "FFmpeg failed")
    return count


def encode(frames, path, *, fps=30, crf=16, overwrite=False):
    """Stream same-sized PIL images to a silent MP4, padding odd dimensions."""
    dest = Path(path).absolute()
    if dest.suffix.lower() != ".mp4" or "://" in str(path):
        raise ValueError("Expected a local .mp4 output path")
    rate = Fraction(str(fps)).limit_denominator(100000)
    if rate <= 0 or not isinstance(crf, int) or not 0 <= crf <= 51:
        raise ValueError("Expected a positive fps and integer crf in 0..51")
    if not overwrite and os.path.lexists(dest):
        raise FileExistsError(dest)
    items = iter(frames)
    first = next(items, None)
    if not isinstance(first, Image.Image) or min(first.size) < 1:
        raise ValueError("At least one non-empty PIL image is required")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=dest.parent) as temp:
        target = Path(temp) / "clip.mp4"
        count = _write(chain([first], items), first.size, target, rate, crf)
        info = probe(target)
        if info["frames"] != count or info["codec"] != "h264" or info["pix_fmt"] != "yuv420p":
            raise RuntimeError("Encoded video failed verification")
        if overwrite:
            os.replace(target, dest)
        else:
            # Exclusive publication also protects a destination created during encoding.
            os.link(target, dest)
    return info


def extract_frame(path, seconds):
    """Decode one RGB image at or immediately after a source timestamp."""
    if not math.isfinite(seconds) or seconds < 0:
        raise ValueError("Invalid frame timestamp")
    raw = _read("ffmpeg", "-nostdin", "-v", "error", "-protocol_whitelist", "file",
                "-ss", f"{seconds:.6f}", "-i", _local(path), "-map", "0:v:0",
                "-frames:v", "1", "-f", "image2pipe", "-c:v", "png", "pipe:1")
    if not raw:
        raise ValueError(f"No frame at {seconds}s")
    with Image.open(io.BytesIO(raw)) as image:
        return image.convert("RGB")


def contact_sheet(path, *, count=6, columns=3, width=240):
    """Return aspect-fitted tiles. Labels are source seek times, not match times."""
    if not all(isinstance(n, int) and n > 0 for n in (count, columns, width)):
        raise ValueError("Expected positive count, columns and tile width")
    info = probe(path)
    columns = min(columns, count)
    height = max(1, round(width * info["height"] / info["width"]))
    rows = (count + columns - 1) // columns
    sheet = Image.new("RGB", (columns * width, rows * (height + 20)), "#091526")
    draw = ImageDraw.Draw(sheet)
    # Choose known frame boundaries. Short clips may repeat a frame.
    for i in range(count):
        index = round((info["frames"] - 1) * (i / (count - 1) if count > 1 else .5))
        seconds = index / info["fps"]
        frame = extract_frame(path, seconds)
        tile = ImageOps.contain(frame, (width, height))
        x, y = i % columns * width, i // columns * (height + 20)
        sheet.paste(tile, (x + (width - tile.width) // 2, y + (height - tile.height) // 2))
        minutes, ms = divmod(round(seconds * 1000), 60000)
        draw.text((x + 3, y + height + 3), f"{minutes:02d}:{ms / 1000:06.3f}", fill="white")
    return sheet


def soundtrack(video, audio, path, *, overwrite=False, comment=None):
    """Attach local audio to MP4 without recompressing video. Trim or pad to picture."""
    dest = Path(path).absolute()
    if dest.suffix.lower() != '.mp4' or '://' in str(path):
        raise ValueError('Expected a local .mp4 output path')
    if not overwrite and os.path.lexists(dest):
        raise FileExistsError(dest)
    original = probe(video)
    dest.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=dest.parent) as tmp:
        target = Path(tmp)/'mix.mp4'
        tags = [] if comment is None else ['-metadata','comment='+comment]
        _read('ffmpeg','-nostdin','-v','error','-protocol_whitelist','file','-i',_local(video),
              '-protocol_whitelist','file','-i',_local(audio),'-map','0:v:0','-map','1:a:0',
              '-c:v','copy','-c:a','aac','-b:a','192k','-af','apad','-t',str(original['duration']),
              *tags,'-movflags','+faststart',str(target))
        info = probe(target)
        if not original['frames_estimated'] and info['frames']!=original['frames']:
            raise RuntimeError('Frame count changed during mux')
        if overwrite:
            os.replace(target,dest)
        else:
            os.link(target,dest)
    return info
