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


GAP = 0.16


def schedule(ep, length):
    """When every line is spoken. length(line) -> seconds. Returns [(shot, line, start in the episode, start in the shot)].

    Narration may run on over a cut inside its scene; a character's words never leave the shot in which the lips move."""
    fps, out, busy = ep["video"]["fps"], [], 0.0
    for s, f0, _ in timeline(ep):
        t0, prev = (f0 - 1) / fps, None
        for ln in s.get("lines", []):
            at = prev if ln.get("together") and prev is not None else max(t0 + ln.get("at", 0.15), busy + (GAP if busy else 0))
            out.append((s, ln, at, at - t0))
            prev, busy = at, max(busy, at + length(ln))
    return out


def late_lines(ep, length):
    """[(shot id, seconds missing)]: where a shot is too short for its words, or narration has slipped too far behind its picture."""
    fps, tl, out = ep["video"]["fps"], timeline(ep), {}
    pos = {s["id"]: i for i, (s, *_) in enumerate(tl)}
    for s, ln, _, inside in schedule(ep, length):
        i, d = pos[s["id"]], length(ln)
        end = inside + d
        if ln.get("character"):
            need = end + 0.12 - s["duration"]
        else:  # may continue over following shots of the same scene, as far as nobody speaks there
            room, k = s["duration"], i + 1
            while k < len(tl) and tl[k][0]["id"][:3] == s["id"][:3]:
                nxt = tl[k][0]
                if nxt.get("lines"):
                    room += min(0.9, nxt["duration"] * 0.4)
                    break
                room += nxt["duration"]
                k += 1
            else:
                room -= 0.15
            need = end - room
        slip = inside - ln.get("at", 0.15) - 1.3
        if need > 1 / fps:
            out[s["id"]] = max(out.get(s["id"], 0), need)
        elif slip > 0 and i and ln is s["lines"][0]:  # a later line waits for its own shot, not for the one before
            p = tl[i - 1][0]["id"]
            out[p] = max(out.get(p, 0), slip)
    return sorted(out.items(), key=lambda x: pos[x[0]])


def fit(ep, length, limit=180.0):
    """Lengthen shots until every line fits. Shots never get shorter, so the acting is untouched. Returns the changes made."""
    fps, done = ep["video"]["fps"], {}
    for _ in range(400):
        late = late_lines(ep, length)
        if not late:
            break
        sid, need = late[0]
        s = next(x for x in ep["shots"] if x["id"] == sid)
        s["duration"] = round((int((s["duration"] + need) * fps) + 1) / fps, 4)
        done[sid] = round(done.get(sid, 0) + need, 2)
    total = sum(s["duration"] for s in ep["shots"])
    if total > limit:
        raise ValueError(f"the words need {total:.1f}s in all; the limit is {limit:.0f}s. Shorten lines or silent shots.")
    return done


def tuned(mp3, al, voice):
    """Age a voice: `pitch` 1.1 = ten percent higher, `tempo` 0.95 = a little slower. Timings follow."""
    p, q = float(voice.get("pitch", 1.0)), float(voice.get("tempo", 1.0))
    if p == 1.0 and q == 1.0:
        return mp3, al
    out = Path(mp3).with_name(f"{Path(mp3).stem}_p{round(p * 1000)}_t{round(q * 1000)}.wav")
    if not out.exists():
        ff(["-i", mp3, "-af", f"aresample=48000,asetrate={round(48000 * p)},aresample=48000,atempo={q / p:.5f}", "-c:a", "pcm_s16le", out])
    k = 1 / q
    return out, {**al, **{n: [x * k for x in al[n]] for n in ("character_start_times_seconds", "character_end_times_seconds")}}


def spoken(f, al):
    """Seconds until the voice really stops: recordings often end with a stretch of silence."""
    total = duration(f)
    t = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(f), "-af", "silencedetect=n=-42dB:d=0.12", "-f", "null", "-"], capture_output=True, text=True).stderr
    a, b = re.findall(r"silence_start: ([\d.]+)", t), re.findall(r"silence_end: ([\d.]+)", t)
    if a and (len(b) < len(a) or float(b[-1]) > total - 0.05) and float(a[-1]) > 0.2:
        total = min(total, float(a[-1]) + 0.10)
    return total


def generate(ep, client):
    """Create (or reuse) all audio. Returns a plan the mixer, lip sync and subtitles share."""
    vs, plan, made = voices(), {"lines": [], "sounds": [], "music": []}, {}
    for s in ep["shots"]:
        for ln in s.get("lines", []):
            v = vs[ln["voice"]]
            f, al = tuned(*client.speech(ep["id"], v, ln["text"], ln.get("delivery")), v)
            made[id(ln)] = (f, al, spoken(f, al))
    changed = fit(ep, lambda ln: made[id(ln)][2], limit=1e9)
    plan["seconds"] = round(sum(s["duration"] for s in ep["shots"]), 2)
    if changed:
        plan["fitted"] = {x["id"]: x["duration"] for x in ep["shots"] if x["id"] in changed}
    for s, ln, at, inside in schedule(ep, lambda ln: made[id(ln)][2]):
        f, al, d = made[id(ln)]
        plan["lines"].append({"shot": s["id"], "character": ln.get("character"), "file": str(f), "start": at, "in_shot": inside, "duration": d, "text": ln["text"], "alignment": al, "gain_db": ln.get("gain_db", 0), "caption": not ln.get("together")})
    fps, tl = ep["video"]["fps"], timeline(ep)
    begin, finish = {s["id"]: (f0 - 1) / fps for s, f0, _ in tl}, {s["id"]: (f0 - 1 + n) / fps for s, f0, n in tl}
    for s, *_ in tl:
        for x in s.get("sounds", []):
            until = finish[x["until"]] if "until" in x else None
            t = begin[s["id"]] + x.get("at", 0)
            plan["sounds"].append({"file": str(client.sound(ep["id"], x["prompt"], x.get("duration", 4))), "start": t, "gain_db": x.get("gain_db", -14), "level": x.get("level"), "length": until - t if until else None})
    m = ep.get("music")
    for c in (m if isinstance(m, list) else [m] if m else []):
        a, b = begin[c["from"]] if "from" in c else 0.0, finish[c["to"]] if "to" in c else tl[-1][1] / fps + tl[-1][2] / fps
        plan["music"].append({"file": str(client.music(ep["id"], c["prompt"], c.get("duration", b - a))), "gain_db": c.get("gain_db", -20), "level": c.get("level"), "start": a + c.get("at", 0), "end": b, "fade": c.get("fade", 1.4)})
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
        fl.append(f"[{k}:a]aresample=48000,aformat=channel_layouts=stereo,volume={_gain(ln['file'], -17) + ln.get('gain_db', 0):.2f}dB,adelay={int(ln['start'] * 1000)}:all=1[v{k}]")
        voice.append(f"[v{k}]")
    n = len(plan["lines"])
    for s in plan["sounds"]:
        loop = s.get("length")
        inp += (["-stream_loop", "-1"] if loop else []) + ["-i", s["file"]]
        cut = f"atrim=0:{loop:.3f},afade=t=in:d=0.6,afade=t=out:st={max(loop - 0.7, 0):.3f}:d=0.7," if loop else "afade=t=in:d=0.02,"
        fl.append(f"[{n}:a]aresample=48000,aformat=channel_layouts=stereo,volume={bed_gain(s):.2f}dB,{cut}adelay={int(s['start'] * 1000)}:all=1[s{n}]")
        bed.append(f"[s{n}]")
        n += 1
    m = plan["music"]
    for q in (m if isinstance(m, list) else [{**m, "start": 0.0, "end": total, "fade": 1.6}] if m else []):
        d = q["end"] - q["start"]
        inp += ["-stream_loop", "-1", "-i", q["file"]]
        fl.append(f"[{n}:a]aresample=48000,aformat=channel_layouts=stereo,atrim=0:{d:.3f},volume={bed_gain(q) + c['music_base_gain_db']:.2f}dB,afade=t=in:d={min(q['fade'], d / 3):.2f},afade=t=out:st={max(d - q['fade'], 0):.3f}:d={min(q['fade'], d):.2f},adelay={int(q['start'] * 1000)}:all=1[s{n}]")
        bed.append(f"[s{n}]")
        n += 1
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
        fl.append(f"[B][Vk]sidechaincompress=threshold={c.get('duck_threshold', 0.02)}:ratio={c['duck_ratio']}:attack=60:release=500[Bd]")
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


def bed_gain(x):
    """`level` is the loudness we want to hear (LUFS): recordings arrive anywhere between -6 and -55, so a fixed gain says nothing.
    Very quiet room sounds may be lifted a lot, but peaks stay below -3 dB."""
    if x.get("level") is None:
        return x["gain_db"]
    m = loudness(x["file"])
    return min(x["level"] - m["lufs"], -3 - m["true_peak"]) if m["lufs"] > -69 else 0.0


def _gain(p, target):
    m = loudness(p)["lufs"]
    return max(min(target - m, 24.0), -30.0) if m > -69 else 0.0


def loudness(p):
    t = ff(["-i", p, "-map", "0:a", "-af", "loudnorm=print_format=json", "-f", "null", "-"])
    d = json.loads(re.search(r"\{[^{}]*\}\s*$", t.strip()).group(0))
    return {"lufs": float(d["input_i"]), "true_peak": float(d["input_tp"])}
