"""Reusable performance clips as pure functions of time, blended into one channel dictionary.

Channels: '<bone>' (rx, ry, rz), 'hips_loc', 'root', 'ankle.L/R', 'hand_ik.L/R', 'face:<key>' weight,
'gaze' (yaw, pitch). Everything is additive over a natural standing pose, so clips layer and blend.
No Blender import: the performance can be tested (foot sliding, joint limits) without rendering.
"""
from __future__ import annotations

import math

import numpy as np

TAU = 2 * math.pi


def ease(t, a=0.0, b=1.0):
    """Smootherstep from 0 at a to 1 at b."""
    x = min(max((t - a) / max(b - a, 1e-6), 0), 1)
    return x * x * x * (x * (6 * x - 15) + 10)


def pulse(t, start, attack, hold, release):
    return ease(t, start, start + attack) * (1 - ease(t, start + attack + hold, start + attack + hold + release))


def overshoot(t, a, b, amount=0.12):
    """0 -> 1 with a soft settle past the target: weight and follow-through."""
    if t <= a:
        return 0.0
    x = (t - a) / (b - a)
    return 1 - math.exp(-5.2 * x) * (math.cos(6.0 * x) + 0.6 * math.sin(6.0 * x)) * (1 if x < 1 else math.exp(-(x - 1))) if amount else ease(t, a, b)


def drift(t, seed, speed=0.35):
    """Smooth, non-repeating wander in [-1, 1]; keeps holds alive without looping."""
    r = np.random.default_rng(seed)
    f, p = r.uniform(0.5, 1.6, 4) * speed, r.uniform(0, TAU, 4)
    return float(np.sin(TAU * f * t + p) @ np.array([0.45, 0.30, 0.16, 0.09]))


def add(dst, src, w=1.0):
    for k, v in src.items():
        if np.isscalar(v):
            dst[k] = dst.get(k, 0.0) + v * w
        else:
            v = np.asarray(v, float)
            dst[k] = np.asarray(dst.get(k, np.zeros(len(v))), float) + v * w
    return dst


def stand():
    """Relaxed base: arms hang from the sculpted A-pose with soft elbows and curled fingers."""
    c = {"spine": (0.03, 0, 0), "chest": (-0.02, 0, 0), "neck": (0.05, 0, 0), "head": (-0.06, 0, 0)}
    for s, m in (("L", 1), ("R", -1)):
        c[f"shoulder.{s}"] = (0, m * 0.06, 0)
        c[f"upper_arm.{s}"] = (0.04, m * 0.60, 0)
        c[f"forearm.{s}"] = (-0.30, 0, m * -0.10)
        c[f"fingers.{s}"] = (0, m * 0.35, 0)
    return {k: np.array(v, float) for k, v in c.items()}


def breathe(t, seed=0, amount=1.0):
    b = math.sin(TAU * t / 3.1 + seed)
    return {"chest": (-0.018 * b * amount, 0, 0), "shoulder.L": (0, -0.018 * b * amount, 0), "shoulder.R": (0, 0.018 * b * amount, 0),
            "hips_loc": (0.004 * drift(t, seed + 1) * amount, 0, 0.0015 * b * amount), "spine": (0, 0.012 * drift(t, seed + 2), 0.02 * drift(t, seed + 3)),
            "head": (0.025 * drift(t, seed + 4), 0.02 * drift(t, seed + 5), 0.03 * drift(t, seed + 6))}


def blink(t, times, dur=0.17):
    b = 0.0
    for k in times:
        x = (t - k) / dur
        if 0 < x < 1:
            b = max(b, ease(x, 0, 0.32) * (1 - ease(x, 0.42, 1.0)))
    return {"face:lid:blink": b}


def auto_blinks(duration, seed=0, first=0.8):
    r, t, out = np.random.default_rng(seed), first, []
    while t < duration:
        out.append(t)
        if r.random() < 0.18:
            out.append(t + 0.26)
        t += r.uniform(1.7, 3.9)
    return out


class Walk:
    """Path-driven walk with world-locked planted feet (no sliding by construction)."""

    def __init__(self, start, end, t0, t1, stride=0.40, scale=1.0, bounce=1.0, first="L"):
        self.a, self.b = np.array(start, float), np.array(end, float)
        d = self.b - self.a
        self.len = float(np.linalg.norm(d))
        self.dir = d / self.len
        self.yaw = math.atan2(self.dir[0], -self.dir[1])
        self.t0, self.t1, self.bounce = t0, t1, bounce
        self.n = max(2, round(self.len / (stride / 2)))  # steps
        self.half = self.len / self.n
        self.first = first
        self.scale = scale

    def progress(self, t):
        """Distance along the path: constant speed with a short ease in/out."""
        T = self.t1 - self.t0
        x = min(max((t - self.t0) / T, 0), 1)
        r = 0.16
        v = 1 / (1 - r)
        if x < r:
            s = v * x * x / (2 * r)
        elif x > 1 - r:
            s = 1 - v * (1 - x) ** 2 / (2 * r)
        else:
            s = v * (x - r / 2)
        return s * self.len

    def foot(self, side, s):
        """(distance along path, lift, pitch). A foot supports the body from 0.6 step ahead to 0.6 behind."""
        h, r = self.half, 0.6
        lead = 1 if side == self.first else 0  # the leading foot takes the first step
        n = math.floor((s / h - lead + r) / 2)
        p0, p1 = (lead + 2 * n) * h, (lead + 2 * n + 2) * h
        a, b = max(p0 + r * h, 0.0), min(p1 - r * h, self.len)
        q0, q1 = min(max(p0, 0.0), self.len), min(max(p1, 0.0), self.len)
        if q1 - q0 < 1e-6 or b - a < 1e-6:
            return q0, 0.0, 0.0
        x = min(max((s - a) / (b - a), 0), 1)
        d = q0 + (q1 - q0) * (0.6 * x * x * (3 - 2 * x) + 0.4 * x)
        size = min((q1 - q0) / (2 * h), 1)
        lift = (0.058 * math.sin(math.pi * x ** 0.8) if 0 < x < 1 else 0.0) * size
        before = ease(s, a - 0.45 * h, a) if a > 0 else 0.0  # heel peels off the ground
        off = ease(x, 0.0, 0.25) * (1 - ease(x, 0.25, 0.65)) if a <= 0 else (before if x <= 0 else 1 - ease(x, 0.0, 0.5))  # from standing, peel gently
        toe = off * 0.60
        strike = pulse(x, 0.45, 0.45, 1.0, 1.0) * 0.30 * (1 - ease(s, b, b + 0.35 * h)) if x > 0 else 0.0
        return d, max(lift, 0.0), (toe - strike) * size

    def at(self, t):
        s = self.progress(t)
        speed = (self.progress(t + 0.02) - self.progress(t - 0.02)) / 0.04
        w = min(speed / (self.len / (self.t1 - self.t0)), 1.15)
        ph = s / self.half * math.pi  # one step per pi
        lead = 0 if self.first == "L" else math.pi  # phase of the leading leg
        sw = math.sin(ph + lead - 0.5)
        lag = math.sin(ph + lead - 1.05)
        p = self.a + self.dir * s
        bob = -0.010 + 0.011 * math.cos(2 * ph + 0.5)
        c = {"root": (p[0], p[1], p[2] if len(p) > 2 else 0, self.yaw),
             "hips_loc": (0.011 * math.sin(ph + lead + 0.3) * w, -0.012 * w, (bob * self.bounce - 0.004) * w),
             "hips": (0.05 * w, 0.045 * math.sin(ph + lead + 0.2) * w, -0.11 * sw * w), "spine": (0.05 * w, -0.03 * math.sin(ph + lead) * w, 0.08 * sw * w),
             "chest": (0, -0.03 * math.sin(ph + lead) * w, 0.11 * lag * w), "neck": (-0.04 * w, 0, -0.04 * sw * w),
             "head": (-0.05 * w + 0.02 * math.cos(2 * ph) * w, 0.02 * sw * w, -0.05 * lag * w),
             "upper_arm.L": (0.45 * lag * w, 0, 0), "upper_arm.R": (-0.45 * lag * w, 0, 0),
             "forearm.L": (min(0.42 * lag - 0.22, 0.12) * w, 0, 0), "forearm.R": (min(-0.42 * lag - 0.22, 0.12) * w, 0, 0),
             "hand.L": (0.16 * math.sin(ph + lead - 1.6) * w, 0, 0), "hand.R": (-0.16 * math.sin(ph + lead - 1.6) * w, 0, 0)}
        n = np.array([math.cos(self.yaw), math.sin(self.yaw)])
        for side, m in (("L", 1), ("R", -1)):
            d, z, pitch = self.foot(side, s)
            q = self.a[:2] + self.dir[:2] * d + n * m * 0.052
            heel_up = max(pitch, 0) * 0.075
            c[f"ankle.{side}"] = (q[0], q[1], 0.075 + z + heel_up + (self.a[2] if len(self.a) > 2 else 0), pitch, self.yaw + m * 0.09)
        return c


def plant(pos, yaw, width=0.060, z=0.0):
    """Standing feet as IK targets."""
    n = np.array([math.cos(yaw), math.sin(yaw)])
    f = np.array([math.sin(yaw), -math.cos(yaw)])
    c = {"root": (pos[0], pos[1], z, yaw)}
    for s, m, fw in (("L", 1, 0.012), ("R", -1, -0.012)):
        q = np.array(pos[:2]) + n * m * width + f * fw
        c[f"ankle.{s}"] = (q[0], q[1], 0.075 + z, 0, yaw + m * 0.16)
    return c


# -- emotions: weights for the face; bodies react too, not just mouths -------------------------
EMOTIONS = {
    "neutral": {},
    "happy": {"face:mouth:smile": 0.85, "face:lid:squint": 0.22, "face:brow:up": 0.20, "chest": (-0.03, 0, 0)},
    "joy": {"face:mouth:laugh": 0.95, "face:lid:squint": 0.62, "face:brow:up": 0.55, "chest": (-0.07, 0, 0), "head": (-0.05, 0, 0)},
    "wonder": {"face:mouth:surprise": 0.55, "face:lid:wide": 0.85, "face:brow:up": 1.0, "chest": (-0.05, 0, 0)},
    "sad": {"face:mouth:sad": 0.9, "face:lid:sad": 0.8, "face:brow:sad": 0.9, "chest": (0.10, 0, 0), "neck": (0.10, 0, 0), "head": (0.12, 0, 0)},
    "thinking": {"face:mouth:vis_mm": 0.6, "face:brow:up": 0.4, "face:lid:squint": 0.25, "head": (0, 0.08, 0.10), "gaze": (0.30, 0.25)},
    "angry": {"face:mouth:sad": 0.5, "face:brow:angry": 0.9, "face:lid:squint": 0.35, "head": (0.05, 0, 0)},
}


def emotion_track(t, keys):
    """keys: [(time, name, weight, transition_seconds)]. Cross-fades with brows leading the mouth slightly."""
    out = {}
    for i, (t0, name, w, tr) in enumerate(keys):
        for lead, pick in ((0.06, ("brow", "lid")), (0.0, None)):
            k = ease(t, t0 - lead, t0 - lead + tr) if i else 1.0
            if i + 1 < len(keys):
                n = keys[i + 1]
                k *= 1 - ease(t, n[0] - lead, n[0] - lead + n[3])
            part = {c: v for c, v in EMOTIONS[name].items() if (any(p in c for p in pick) if pick else not any(p in c for p in ("brow", "lid")))}
            add(out, part, k * w)
    return out


def wave(t, t0, t1, side="R", rate=2.1):
    """Greeting wave: shoulder leads, wrist trails."""
    m = 1 if side == "L" else -1
    k = ease(t, t0, t0 + 0.80) * (1 - ease(t, t1 - 0.5, t1))
    x = TAU * rate * (t - t0 - 0.55)
    on = ease(t, t0 + 0.55, t0 + 0.95)
    return {f"shoulder.{side}": (0, -m * 0.22 * k, 0), f"upper_arm.{side}": (-0.25 * k, -m * 1.80 * k, 0),
            f"forearm.{side}": ((0.30 - 0.15) * k, -m * (0.80 + 0.26 * math.sin(x) * on) * k, 0),
            f"hand.{side}": (0, -m * 0.30 * math.sin(x - 0.9) * on * k, 0), f"fingers.{side}": (0, -m * 0.42 * k, 0),
            "spine": (0, m * 0.05 * k, 0), "head": (0, -m * 0.06 * k, 0)}


def look(t, t0, dur, yaw=0.0, pitch=0.0, out=None):
    """Eyes arrive first, then head, then chest: how people actually look at things."""
    r = (lambda x: 1 - ease(x, out, out + 0.5)) if out else (lambda x: 1.0)
    e = ease(t, t0, t0 + 0.12) - 0.55 * ease(t, t0 + 0.12, t0 + dur + 0.15)
    h = ease(t, t0 + 0.07, t0 + 0.07 + dur)
    c = ease(t, t0 + 0.16, t0 + 0.30 + dur)
    k = r(t)
    return {"gaze": (yaw * e * k, pitch * e * k), "neck": (-pitch * 0.35 * h * k, 0, yaw * 0.35 * h * k), "head": (-pitch * 0.55 * h * k, 0, yaw * 0.50 * h * k),
            "chest": (-pitch * 0.12 * c * k, 0, yaw * 0.15 * c * k)}


def anticipate(t, t0, amount=1.0):
    """Tiny dip before a big action, and the rise that follows."""
    d = pulse(t, t0, 0.16, 0.02, 0.22) - 0.6 * pulse(t, t0 + 0.24, 0.18, 0.05, 0.35)
    return {"hips_loc": (0, 0, -0.022 * d * amount), "spine": (0.07 * d * amount, 0, 0), "chest": (0.05 * d * amount, 0, 0)}


def talk(t, cues):
    """cues: [(start, end, viseme, strength)] from the audio engine. Overlaps neighbours for co-articulation."""
    out = {}
    for a, b, v, s in cues:
        w = ease(t, a - 0.05, a + 0.03) * (1 - ease(t, b - 0.03, b + 0.06)) * s
        if w > 0:
            out[f"face:mouth:{v}"] = max(out.get(f"face:mouth:{v}", 0), w)
    return out


def normalise_face(ch):
    """Keep combined mouth and lid weights in a believable range."""
    mouth = [k for k in ch if k.startswith("face:mouth:")]
    vis = sum(ch[k] for k in mouth if ":vis_" in k)
    if vis > 0:  # speech takes priority over a held smile, but keeps some of it
        for k in mouth:
            if ":vis_" not in k:
                ch[k] *= 1 - 0.65 * min(vis, 1)
    tot = sum(max(ch[k], 0) for k in mouth)
    if tot > 1.05:
        for k in mouth:
            ch[k] *= 1.05 / tot
    b = min(max(ch.pop("face:lid:blink", 0.0), 0), 1)
    for k in ("wide", "squint", "sad"):
        if f"face:lid:{k}" in ch:
            ch[f"face:lid:{k}"] *= 1 - b
    ch["face:lid:blink_half"], ch["face:lid:blink"] = (2 * b, 0.0) if b < 0.5 else (2 - 2 * b, 2 * b - 1)
    return ch
