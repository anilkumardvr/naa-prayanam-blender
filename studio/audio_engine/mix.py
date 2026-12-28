"""Schedule, normalise, duck and mix audio with FFmpeg."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import yaml

from ..paths import REPO
from ..storyboard_engine.loader import timeline
from . import visemes


def cfg():
    return yaml.safe_load((REPO / "config/audio.yaml").read_text("utf-8"))


def voices():
    d = yaml.safe_load((REPO / "config/voices.yaml").read_text("utf-8"))["voices"]
    return {k: {"name": k, **v} for k, v in d.items()}


def ff(args):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-y", *map(str, args)], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError("ffmpeg failed: " + r.stderr[-600:])
    return r.stderr


def duration(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)], capture_output=True, text=True, check=True)
    return float(r.stdout)


def generate(ep, client):
    """Create (or reuse) all audio. Returns a plan the mixer, lip sync and subtitles share."""
    fps, vs, plan = ep["video"]["fps"], voices(), {"lines": [], "sounds": [], "music": None}
    for s, f0, _ in timeline(ep):
        t0, cur = (f0 - 1) / fps, 0.15
        for ln in s.get("lines", []):
            mp3, al = client.speech(ep["id"], vs[ln["voice"]], ln["text"], ln.get("delivery"))
            at = max(ln.get("at", cur), cur if "at" not in ln else 0)
            d = duration(mp3)
            plan["lines"].append({"shot": s["id"], "character": ln.get("character"), "file": str(mp3), "start": t0 + at, "in_shot": at, "duration": d, "text": ln["text"], "alignment": al})
            cur = at + d + 0.2
        if cur - 0.2 > s["duration"] + 0.05:
            raise ValueError(f"shot '{s['id']}': speech needs {cur - 0.2:.1f}s but the shot is {s['duration']}s. Lengthen the shot or shorten the line.")
        for x in s.get("sounds", []):
            plan["sounds"].append({"file": str(client.sound(ep["id"], x["prompt"], x.get("duration", 4))), "start": t0 + x.get("at", 0), "gain_db": x.get("gain_db", -14)})
    if ep.get("music"):
        m = ep["music"]
        total = sum(n for *_, n in timeline(ep)) / fps
        plan["music"] = {"file": str(client.music(ep["id"], m["prompt"], m.get("duration", total))), "gain_db": m.get("gain_db", -20)}
    return plan


def speech_cues(plan):
    out = {}
    for ln in plan["lines"]:
        if ln["character"]:
            a = ln["alignment"]
            out.setdefault((ln["shot"], ln["character"]), []).extend(visemes.cues(a["characters"], a["character_start_times_seconds"], a["character_end_times_seconds"], ln["in_shot"]))
    return out


def mix(plan, total, out, c=None):
    """Voice at a steady level, music ducked under it, true peak kept below clipping, exact length."""
    c = c or cfg()
    inp, fl, voice, bed = [], [], [], []
    for ln in plan["lines"]:
        k = len(inp) // 2
        inp += ["-i", ln["file"]]
        fl.append(f"[{k}:a]aresample=48000,aformat=channel_layouts=stereo,volume={_gain(ln['file'], -17):.2f}dB,adelay={int(ln['start'] * 1000)}:all=1[v{k}]")
        voice.append(f"[v{k}]")
    for s in plan["sounds"]:
        k = len(inp) // 2
        inp += ["-i", s["file"]]
        fl.append(f"[{k}:a]aresample=48000,aformat=channel_layouts=stereo,volume={s['gain_db']}dB,afade=t=in:d=0.05,adelay={int(s['start'] * 1000)}:all=1[s{k}]")
        bed.append(f"[s{k}]")
    if plan["music"]:
        k = len(inp) // 2
        inp += ["-stream_loop", "-1", "-i", plan["music"]["file"]]
        k = sum(1 for x in inp if x == "-i") - 1
        fl.append(f"[{k}:a]aresample=48000,aformat=channel_layouts=stereo,atrim=0:{total:.3f},volume={plan['music']['gain_db'] + c['music_base_gain_db']}dB,afade=t=in:d=0.8,afade=t=out:st={max(total - 1.6, 0):.3f}:d=1.6[m]")
        bed.append("[m]")
    if not voice and not bed:
        raise ValueError("episode has no audio")

    def bus(names, tag):
        fl.append("".join(names) + (f"amix=inputs={len(names)}:normalize=0," if len(names) > 1 else "") + f"apad,atrim=0:{total:.3f}[{tag}]")

    if voice:
        bus(voice, "V")
    if bed:
        bus(bed, "B")
    if voice and bed:
        fl.append("[V]asplit=2[Va][Vk]")
        fl.append(f"[B][Vk]sidechaincompress=threshold=0.02:ratio={c['duck_ratio']}:attack=80:release=450[Bd]")
        fl.append("[Va][Bd]amix=inputs=2:normalize=0[X]")
    else:
        fl.append(f"[{'V' if voice else 'B'}]anull[X]")
    fl.append(f"[X]atrim=0:{total:.3f}[out]")
    raw = Path(out).with_suffix(".raw.wav")
    ff([*inp, "-filter_complex", ";".join(fl), "-map", "[out]", "-c:a", "pcm_f32le", raw])
    # two-pass: one measured gain for the whole episode, then a limiter for stray peaks only
    ceiling = 10 ** ((c["true_peak_db"] - 0.7) / 20)
    ff(["-i", raw, "-af", f"volume={_gain(raw, c['target_lufs']):.2f}dB,aresample=192000,alimiter=limit={ceiling:.4f}:attack=4:release=60:level=0,aresample=48000", "-c:a", "pcm_s16le", out])
    raw.unlink()
    return Path(out)


def _gain(p, target):
    m = loudness(p)["lufs"]
    return max(min(target - m, 24.0), -30.0) if m > -69 else 0.0


def loudness(p):
    t = ff(["-i", p, "-map", "0:a", "-af", "loudnorm=print_format=json", "-f", "null", "-"])
    d = json.loads(re.search(r"\{[^{}]*\}\s*$", t.strip()).group(0))
    return {"lufs": float(d["input_i"]), "true_peak": float(d["input_tp"])}
