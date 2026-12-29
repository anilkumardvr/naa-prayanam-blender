"""Frames + audio + subtitles -> graded MP4 and thumbnail."""
from __future__ import annotations

import os
import shutil
from concurrent.futures import ThreadPoolExecutor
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


def assemble(ep, frames, out, audio=None, words=None, width=1080, height=1920, label=None, shared=None):
    """Final frame size is always 9:16. `label` burns a visible preview mark.

    The episode is encoded in pieces, one per processor core, and joined without loss. `shared`: a folder for pieces that a
    second version of the same episode can use again; only the last shot (the end screen) differs between platforms."""
    gone = missing_frames(ep, frames)
    if gone:
        raise RuntimeError(f"{len(gone)} frames are missing (first: {gone[0]}); render again to resume")
    fps, tl, out = ep["video"]["fps"], timeline(ep), Path(out)
    total = sum(n for *_, n in tl)
    dur, last = total / fps, tl[-1][1] - 1
    tmp = Path(shared) if shared else out.with_suffix(".segments")
    tmp.mkdir(parents=True, exist_ok=True)
    cores = os.cpu_count() or 2
    cuts = [round(last * i / cores) for i in range(cores + 1)] if last > 96 else [0, last] if last else [0]
    jobs = [(a, b, tmp / f"{a:05d}.mp4") for a, b in zip(cuts, cuts[1:])] + [(last, total, tmp / f"end_{out.stem}.mp4")]
    todo = [j for j in jobs if not j[2].exists()]
    with ThreadPoolExecutor(cores) as pool:
        list(pool.map(lambda j: _segment(ep, Path(frames), words, width, height, label, *j), todo))
    lst = tmp / f"{out.stem}.txt"
    lst.write_text("".join(f"file '{p.resolve()}'\n" for *_, p in jobs), "utf-8")
    sound = ["-i", audio, "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "192k", "-ar", "48000"] if audio else ["-map", "0:v"]
    ff(["-f", "concat", "-safe", 0, "-i", lst, *sound, "-c:v", "copy", "-movflags", "+faststart", "-t", f"{dur:.4f}", out])
    if not shared:
        shutil.rmtree(tmp)
    return out


def _segment(ep, frames, words, width, height, label, a, b, out):
    """Frames a..b-1 (counted from 0) as a graded piece of video."""
    fps, tl, ext = ep["video"]["fps"], timeline(ep), frame_type(frames)
    v = [f"scale={width}:{height}:flags=lanczos" + (":in_range=pc:in_color_matrix=bt601" if ext == "jpg" else ""), "format=rgb24", GRADE]
    if tl[0][0].get("transition") == "fade_in" and a == 0:
        v.append("fade=t=in:st=0:d=0.5")
    if tl[-1][0].get("transition") == "fade_out" and b == sum(n for *_, n in tl):
        v.append(f"fade=t=out:st={(b - a) / fps - 0.7:.3f}:d=0.7")
    # split, blur at quarter size, screen back: soft painterly bloom
    g = f"[0:v]{','.join(v)},format=gbrp,split[a][b];[b]scale=iw/4:-2,gblur=sigma=9,scale={width}:{height}:flags=bilinear,format=gbrp[c];[a][c]blend=all_mode=screen:all_opacity=0.13"
    if words:  # painted by subtitle_engine.paint: one transparent picture for every frame
        g += ",format=gbrp[p];[1:v]format=rgba[w];[p][w]overlay=0:0:format=gbrp:shortest=0:eof_action=pass"
    if label:
        g += f",drawtext=fontfile='{FONT}':text='{''.join(c for c in label if c.isalnum() or c in ' -')}':fontsize={width // 30}:fontcolor=white@0.55:x=(w-tw)/2:y=h*0.045"
    g += ",scale=in_range=pc:out_range=tv:out_color_matrix=bt709:sws_dither=bayer,format=yuv420p[v]"  # RGB -> BT.709: without this players show a green cast
    pics = lambda d, e: ["-framerate", fps, "-start_number", a + 1, "-i", Path(d) / f"%05d.{e}"]
    part = out.with_suffix(".tmp.mp4")
    ff([*pics(frames, ext), *(pics(words, "png") if words else []), "-filter_complex", g, "-map", "[v]", "-frames:v", b - a,
        "-c:v", "libx264", "-preset", "medium", "-crf", 17, "-profile:v", "high", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv", "-video_track_timescale", fps * 512, part])
    part.replace(out)


def thumbnail(video, at, out):
    ff(["-ss", at, "-i", video, "-frames:v", 1, "-q:v", 2, out])
    return Path(out)
