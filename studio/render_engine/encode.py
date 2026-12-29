"""Frames + audio + subtitles -> graded MP4 and thumbnail."""
from __future__ import annotations

from pathlib import Path

from ..audio_engine.mix import ff
from ..storyboard_engine.loader import timeline
from ..subtitle_engine.ass import FONT

GRADE = "curves=master='0/0 0.25/0.24 0.75/0.77 1/1'"


def frame_type(frames):
    """Frames are PNG, or near-lossless JPEG (98, full colour) in the layered modes: a quarter of the size."""
    return "jpg" if next(Path(frames).glob("[0-9]*.jpg"), None) else "png"


def missing_frames(ep, frames):
    ext = frame_type(frames)
    last = sum(n for *_, n in timeline(ep))
    return [f for f in range(1, last + 1) if not (Path(frames) / f"{f:05d}.{ext}").exists()]


def assemble(ep, frames, out, audio=None, words=None, width=1080, height=1920, label=None):
    """Final frame size is always 9:16. `label` burns a visible preview mark."""
    gone = missing_frames(ep, frames)
    if gone:
        raise RuntimeError(f"{len(gone)} frames are missing (first: {gone[0]}); render again to resume")
    fps, total = ep["video"]["fps"], sum(n for *_, n in timeline(ep))
    dur = total / fps
    v = [f"scale={width}:{height}:flags=lanczos" + (":in_range=pc:in_color_matrix=bt601" if frame_type(frames) == "jpg" else ""), "format=rgb24", GRADE]
    tl = timeline(ep)
    if tl[0][0].get("transition") == "fade_in":
        v.append("fade=t=in:st=0:d=0.5")
    if tl[-1][0].get("transition") == "fade_out":
        v.append(f"fade=t=out:st={dur - 0.7:.3f}:d=0.7")
    # split, blur at quarter size, screen back: soft painterly bloom
    g = f"[0:v]{','.join(v)},format=gbrp,split[a][b];[b]scale=iw/4:-2,gblur=sigma=9,scale={width}:{height}:flags=bilinear,format=gbrp[c];[a][c]blend=all_mode=screen:all_opacity=0.13"
    n = 1 + bool(audio)
    if words:  # painted by subtitle_engine.paint: one transparent picture for every frame
        g += f",format=gbrp[p];[{n}:v]format=rgba[w];[p][w]overlay=0:0:format=gbrp:shortest=0:eof_action=pass"
    if label:
        g += f",drawtext=fontfile='{FONT}':text='{''.join(c for c in label if c.isalnum() or c in ' -')}':fontsize={width // 30}:fontcolor=white@0.55:x=(w-tw)/2:y=h*0.045"
    g += ",scale=in_range=pc:out_range=tv:out_color_matrix=bt709:sws_dither=bayer,format=yuv420p[v]"  # RGB -> BT.709: without this players show a green cast
    a = ["-i", audio, "-map", "[v]", "-map", "1:a", "-c:a", "aac", "-b:a", "192k", "-ar", "48000"] if audio else ["-map", "[v]"]
    ff(["-framerate", fps, "-start_number", 1, "-i", Path(frames) / f"%05d.{frame_type(frames)}", *(a[:2] if audio else []), *(["-framerate", fps, "-start_number", 1, "-i", Path(words) / "%05d.png"] if words else []), "-filter_complex", g, *(a[2:] if audio else a),
        "-c:v", "libx264", "-preset", "slow", "-crf", 17, "-profile:v", "high", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
        "-movflags", "+faststart", "-t", f"{dur:.4f}", out])
    return Path(out)


def thumbnail(video, at, out):
    ff(["-ss", at, "-i", video, "-frames:v", 1, "-q:v", 2, out])
    return Path(out)
