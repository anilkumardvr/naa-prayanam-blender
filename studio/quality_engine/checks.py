"""Automatic quality gates. They catch technical faults; they never replace the human review."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import yaml

from ..paths import REPO

PASS, FAIL, WARN, HUMAN = "pass", "fail", "warn", "needs_human"


def _r(name, status, detail=""):
    return {"check": name, "status": status, "detail": detail}


def probe(video):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(video)], capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


def _ff(args):
    return subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", *map(str, args)], capture_output=True, text=True).stderr


def video_checks(video, ep=None, expect_audio=True):
    out, p = [], probe(video)
    v = next(s for s in p["streams"] if s["codec_type"] == "video")
    a = next((s for s in p["streams"] if s["codec_type"] == "audio"), None)
    w, h = v["width"], v["height"]
    out.append(_r("aspect_ratio", PASS if w * 16 == h * 9 else FAIL, f"{w}x{h}"))
    n, d = map(int, v["avg_frame_rate"].split("/"))
    fps, dur = n / d, float(v.get("duration") or p["format"]["duration"])
    out.append(_r("frame_rate", PASS if round(fps) in (24, 30) else FAIL, f"{fps:g}"))
    if ep:
        want = sum(round(s["duration"] * ep["video"]["fps"]) for s in ep["shots"]) / ep["video"]["fps"]
        out.append(_r("duration", PASS if abs(dur - want) < 0.1 else FAIL, f"{dur:.2f}s, storyboard {want:.2f}s"))
        if not ep["source"]["kind"] == "fictional_demo":
            out.append(_r("episode_length", PASS if 60 <= dur <= 180 else WARN, f"{dur:.0f}s, target 60-180s"))
    t = _ff(["-i", video, "-vf", "blackdetect=d=0.12:pix_th=0.06,freezedetect=n=0.0004:d=1.2", "-an", "-f", "null", "-"])
    black = [(float(x), float(y)) for x, y in re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", t)]
    black = [b for b in black if min(b[1], dur - 0.7) - max(b[0], 0.6) > 0]  # opening and closing fades are fine
    out.append(_r("black_frames", FAIL if black else PASS, str(black) if black else ""))
    freeze = re.findall(r"freeze_start: ([\d.]+)", t)
    out.append(_r("frozen_picture", FAIL if freeze else PASS, f"at {', '.join(freeze)}s" if freeze else ""))
    if a is None:
        out.append(_r("audio_present", FAIL if expect_audio else WARN, "no audio track" + ("" if expect_audio else " (silent preview)")))
        return out
    ad = float(a.get("duration") or p["format"]["duration"])
    out.append(_r("audio_present", PASS))
    out.append(_r("audio_video_length", PASS if abs(ad - dur) < 0.12 else FAIL, f"audio {ad:.2f}s, video {dur:.2f}s"))
    s = _ff(["-i", video, "-vn", "-af", "loudnorm=print_format=json,silencedetect=n=-50dB:d=2.5", "-f", "null", "-"])
    m = re.search(r"\{[^{}]*\}", s)
    ld = json.loads(m.group(0)) if m else {}
    tp, lufs = float(ld.get("input_tp", "nan")), float(ld.get("input_i", "nan"))
    out.append(_r("audio_clipping", PASS if tp <= -0.8 else FAIL, f"true peak {tp} dBTP"))
    out.append(_r("loudness", PASS if -17 <= lufs <= -11 else FAIL, f"{lufs} LUFS"))
    q = re.findall(r"silence_start: ([\d.]+)", s)
    out.append(_r("long_silence", WARN if q else PASS, f"from {', '.join(q)}s" if q else ""))
    return out


def subtitle_checks(cues, dur):
    from ..subtitle_engine.ass import overflow

    from ..subtitle_engine import paint

    letters = _r("telugu_lettering", PASS if paint.joined() else FAIL, "" if paint.joined() else "joined letters fall apart on this machine")
    if not cues:
        return [letters, _r("subtitles", WARN, "no speech, so no subtitles")]
    bad = overflow(cues)
    late = [c[0] for c in cues if c[2] > dur + 0.2]
    return [letters, _r("subtitle_overflow", FAIL if bad else PASS, "; ".join(bad)), _r("subtitle_timing", FAIL if late else PASS, "; ".join(late))]


def shot_variety(ep):
    s = [(x["camera"]["template"], x["environment"], round(x["camera"].get("yaw", 20) / 15)) for x in ep["shots"]]
    out = []
    run = max((sum(1 for _ in g) for _, g in __import__("itertools").groupby(s)), default=1)
    out.append(_r("repeated_shots_in_a_row", FAIL if run > 2 else PASS, f"longest run {run}"))
    top = max(s.count(x) for x in s) / len(s)
    out.append(_r("shot_variety", WARN if len(s) >= 5 and top > 0.4 else PASS, f"most-used framing: {top:.0%} of shots"))
    long = [x["id"] for x in ep["shots"] if x["duration"] > 9]
    out.append(_r("long_static_shots", WARN if long else PASS, ", ".join(long)))
    emo = {e["name"] for x in ep["shots"] for a in x.get("actors", []) for e in a.get("emotions", [])}
    out.append(_r("emotional_variation", PASS if len(emo) >= 2 else WARN, ", ".join(sorted(emo))))
    return out


def is_pop(v, before, fps):
    """A pop is a sudden change of speed. A brisk stride is fast but builds up and dies away; a jump does not.

    v, before: metres moved by each joint in this frame and in the previous one.
    """
    import numpy as np

    k = 24 / fps
    if max(np.linalg.norm(x) for x in v.values()) > 0.25 * k:
        return True
    return before is not None and max(np.linalg.norm(v[n] - before[n]) for n in v) > 0.10 * k


def motion_checks(ep):
    """Character stability: valid joints, no pops, planted feet. Runs without rendering."""

    from ..animation_engine.performance import Performance
    from ..character_engine.skeleton import Pose
    from ..storyboard_engine.loader import load_character

    pose, fps, pops, under = Pose(), ep["video"]["fps"], [], []
    for s in ep["shots"]:
        for a in s.get("actors", []):
            p, prev, vel = Performance(a, s["duration"], ep["video"].get("seed", 0), motion=load_character(a["character"]).get("motion")), None, None
            for i in range(round(s["duration"] * fps)):
                _, G, P = pose.solve(p.at(i / fps))
                if prev is not None:
                    v = {n: P[n] - prev[n] for n in P}
                    if is_pop(v, vel, fps):
                        pops.append(f"{s['id']}@{i / fps:.2f}s")
                    vel = v
                if min(P["foot.L"][2], P["foot.R"][2]) < 0.05:
                    under.append(f"{s['id']}@{i / fps:.2f}s")
                prev = P
    return [_r("animation_pops", FAIL if pops else PASS, ", ".join(pops[:5])), _r("feet_through_ground", FAIL if under else PASS, ", ".join(under[:5]))]


def ending_checks(ep, previous=None):
    """Every real episode closes its own story, then leaves one honest question for the next."""
    if ep["source"]["kind"] == "fictional_demo":
        return []
    tl = [(s, sum(x["duration"] for x in ep["shots"][:i])) for i, s in enumerate(ep["shots"])]
    total, c, out = sum(s["duration"] for s in ep["shots"]), ep.get("cliffhanger"), []
    out.append(_r("cliffhanger", PASS if c else FAIL, c["question"]["te"] if c else "add `cliffhanger`: the unanswered question that leads to the next episode"))
    e = [(s, a) for s, a in tl if "end_card" in s]
    out.append(_r("end_screen", PASS if e and e[-1][0] is ep["shots"][-1] else FAIL, "question, YouTube and Instagram lines" if e else "the last shot needs `end_card`"))
    if c and e and e[-1][0]["end_card"]["question"] != c["question"]["te"]:
        out.append(_r("end_screen_matches", FAIL, "the question on screen is not the cliffhanger question"))
    if previous:  # {id: episode}; the newest one that ended on a question
        old = [p for k, p in previous.items() if k < ep["id"] and p.get("cliffhanger")]  # only earlier ones
        if old and not (c or {}).get("answers"):
            out.append(_r("answers_last_question", FAIL, f"say where this episode answers: {old[-1]['cliffhanger']['question']['te']}"))
    out.append(_r("three_minute_limit", PASS if total <= 180 else FAIL, f"{total:.1f}s of 180s"))
    return out


def _shingles(ep):
    t = " ".join(ln["text"] for s in ep["shots"] for ln in s.get("lines", [])) or " ".join(s["description"] for s in ep["shots"])
    t = re.sub(r"\W+", " ", t.lower()).strip()
    return {t[i:i + 9] for i in range(max(len(t) - 8, 1))}


def duplicate_story(ep, previous):
    """previous: {episode id: episode dict} already made."""
    a, best = _shingles(ep), (0, "")
    for k, o in previous.items():
        if k != ep["id"]:
            b = _shingles(o)
            best = max(best, (len(a & b) / max(len(a | b), 1), k))
    return _r("duplicate_story", FAIL if best[0] > 0.5 else WARN if best[0] > 0.25 else PASS, f"{best[0]:.0%} similar to {best[1]}" if best[1] else "")


ALLOWED = {"original", "OFL-1.1", "CC0-1.0", "CC-BY-4.0", "elevenlabs-paid-plan"}


def licence_checks(root=REPO):
    inv = yaml.safe_load((root / "assets/licenses.yaml").read_text("utf-8"))["assets"]
    bad, seen = [], set()
    for a in inv:
        seen.add(a["path"])
        if a.get("license") not in ALLOWED or not a.get("source") or a.get("commercial_use") is not True:
            bad.append(f"{a['path']}: licence details incomplete or not allowed")
        if a["license"] == "CC-BY-4.0" and not a.get("attribution"):
            bad.append(f"{a['path']}: attribution text missing")
        if not (root / a["path"]).exists():
            bad.append(f"{a['path']}: listed but missing")
    exts = {".png", ".jpg", ".jpeg", ".webp", ".hdr", ".exr", ".mp3", ".wav", ".ogg", ".ttf", ".otf", ".blend", ".fbx", ".glb", ".gltf", ".obj", ".mp4", ".mov", ".gif", ".svg"}
    tracked = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=root, capture_output=True, text=True).stdout.split("\n")
    bad += [f"{f}: not in assets/licenses.yaml" for f in tracked if Path(f).suffix.lower() in exts and not any(f == s or f.startswith(s.rstrip("/") + "/") for s in seen)]
    return _r("asset_licences", FAIL if bad else PASS, "; ".join(bad))


SECRET = re.compile(r"(sk_[a-f0-9]{40,}|sk-(?:ant-|proj-)?[A-Za-z0-9_-]{24,}|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_\w{30,}|AIza[\w-]{30,}|ya29\.[\w-]{20,}|1//0[\w-]{30,}|EAA[A-Za-z0-9]{40,}|GOCSPX-[\w-]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY-----)")


def secret_scan(root=REPO):
    """Names files only, never the match, so that the scanner itself cannot leak a key into public logs."""
    hits = []
    for f in subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=root, capture_output=True, text=True).stdout.split("\n"):
        p = root / f
        if f and p.is_file() and p.stat().st_size < 2_000_000:
            for i, line in enumerate(p.read_text("utf-8", "ignore").split("\n"), 1):
                if SECRET.search(line):
                    hits.append(f"{f}:{i}")
    return _r("committed_secrets", FAIL if hits else PASS, ", ".join(hits))


def privacy_checks(ep):
    out = []
    pend = [c["person"] for c in ep.get("consent", []) if c["status"] == "pending"]
    out.append(_r("consent", FAIL if pend else PASS, ", ".join(pend)))
    if ep["source"]["kind"] == "personal_memory" and "consent" not in ep:
        out.append(_r("consent_list", FAIL, "list every real person shown, or an empty list if there are none"))
    return out


HUMAN_ITEMS = ["story is true to the memory", "real people are shown fairly", "acting and lip sync look natural", "Telugu wording sounds right", "music and sound suit the scene"]


def report(ep, video, cues=None, previous=None, expect_audio=True):
    r = video_checks(video, ep, expect_audio) + shot_variety(ep) + motion_checks(ep) + ending_checks(ep, previous) + privacy_checks(ep)
    dur = sum(s["duration"] for s in ep["shots"])
    r += subtitle_checks(cues or [], dur) + [duplicate_story(ep, previous or {}), licence_checks()]
    r += [_r(x, HUMAN) for x in HUMAN_ITEMS]
    return {"episode": ep["id"], "ok": not any(x["status"] == FAIL for x in r), "checks": r}
