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


def fixation(t, seed, interval=0.9, travel=0.16):
    """Deterministic eye targets with a short, eased saccade; no frame-to-frame random jumps."""
    t = max(t, 0.0)
    i = int(t / interval)
    target = lambda n: np.random.default_rng([seed, n]).uniform(-1, 1, 2)
    a, b = target(max(0, i - 1)), target(i)
    k = ease(t - i * interval, 0, travel)
    return a * (1 - k) + b * k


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
    c = {"hips": (0, 0, 0), "hips_loc": (0, 0, 0), "root": (0, 0, 0, 0), "spine": (0.03, 0, 0), "chest": (-0.02, 0, 0), "neck": (0.05, 0, 0), "head": (-0.06, 0, 0)}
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


def auto_blinks(duration, seed=0, first=None):
    r = np.random.default_rng(seed)
    t, out = r.uniform(0.35, 2.6) if first is None else first, []
    while t < duration:
        out.append(t)
        if r.random() < 0.18:
            out.append(t + 0.26)
        t += r.uniform(1.7, 3.9)
    return out


MOTION = dict(bounce=1.0, arms=1.0, twist=1.0, sway=1.0, lift=1.0, lean=0.0, head=1.0, lag=1.0, chest=0.0, elbow=0.0, phase=0.0, idle=1.0, skip=0.0)
# How each life stage moves. A character's YAML picks one with `motion: {style: ...}` and may override any number.
STYLES = {
    "playful": dict(bounce=1.75, arms=1.30, twist=1.25, sway=1.25, lift=1.45, lean=0.03, head=1.7, elbow=-0.25, idle=1.6, skip=0.35, lag=1.25),
    "schoolboy": dict(bounce=1.05, arms=0.92, twist=1.0, sway=1.05, lift=1.0, lean=0.05, head=1.0, chest=0.05, idle=1.0),
    "composed": dict(bounce=0.72, arms=0.72, twist=0.82, sway=0.70, lift=0.86, lean=-0.01, head=0.55, chest=-0.06, elbow=-0.05, idle=0.7, lag=0.9),
}
PUSH, PUSH_POWER, HEEL_OFF = 0.50, 2.6, 0.95  # heel-off starts this many half strides before toe-off and speeds up; its angle there
ANKLE, BALL, HEEL = 0.075, 0.075, 0.030  # ankle height; ball ahead of and heel behind the ankle


def motion(spec=None):
    spec = dict(spec or {})
    return {**MOTION, **STYLES.get(spec.pop("style", ""), {}), **spec}


def roll(pitch):
    """Ankle shift (forward, up) when the foot pivots about the ball (heel up) or the heel (toes up)."""
    a = abs(pitch)
    arm = BALL if pitch > 0 else -HEEL
    c, s = math.cos(a), math.sin(a)
    return arm - (arm * c - (ANKLE * s if pitch > 0 else -ANKLE * s)), ANKLE * c + abs(arm) * s - ANKLE


class Walk:
    """Path-driven walk with world-locked planted feet (no sliding by construction) and a personal style."""

    def __init__(self, start, end, t0, t1, stride=0.40, style=None):
        self.a, self.b = np.array(start, float), np.array(end, float)
        d = self.b - self.a
        self.len = float(np.linalg.norm(d))
        self.dir = d / self.len
        self.yaw = math.atan2(self.dir[0], -self.dir[1])
        self.t0, self.t1, self.m = t0, t1, motion(style)
        self.n = max(2, round(self.len / (stride / 2)))
        self.half = self.len / self.n
        self.first = "L" if self.m["phase"] < 0.5 else "R"

    def progress(self, t):
        """Distance along the path: steady speed with a short ease in and out."""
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
        lead = 1 if side == self.first else 0
        n = math.floor((s / h - lead + r) / 2)
        p0, p1 = (lead + 2 * n) * h, (lead + 2 * n + 2) * h
        a, b = max(p0 + r * h, 0.0), min(p1 - r * h, self.len)
        q0, q1 = min(max(p0, 0.0), self.len), min(max(p1, 0.0), self.len)
        if q1 - q0 < 1e-6 or b - a < 1e-6:
            return q0, 0.0, 0.0
        x = min(max((s - a) / (b - a), 0), 1)
        d = q0 + (q1 - q0) * (0.6 * x * x * (3 - 2 * x) + 0.4 * x)
        size = min((q1 - q0) / (2 * h), 1)
        lift = (0.050 * self.m["lift"] * math.sin(math.pi * x ** 0.8) if 0 < x < 1 else 0.0) * size
        if a <= 0:  # first step, from standing
            off = ease(x, 0.0, 0.25) * (1 - ease(x, 0.25, 0.65))
        elif x <= 0:
            off = min(max((s - a) / (PUSH * h) + 1, 0), 1) ** PUSH_POWER
        else:  # the heel is still rising as the toes leave the ground; stopping there would snap the knee straight
            u, rate = min(x / 0.55, 1), PUSH_POWER / (PUSH * h) * (b - a) * 0.55
            off = (1 + 2 * u) * (1 - u) ** 2 + rate * u * (1 - u) ** 2
        # toes stay up through contact, then the sole rolls down onto the ground during the next part of the stride
        landed = ease(s, p0 - r * h, p0 - r * h + 0.30 * h) if p0 > 0 and x <= 0 else 1.0
        up = ease(x, 0.45, 0.92) if x > 0 else (1 - landed)
        return d, max(lift, 0.0), (off * HEEL_OFF - up * 0.34 * (0.8 + 0.2 * self.m["lift"])) * size

    def at(self, t):
        m, s = self.m, self.progress(t)
        speed = (self.progress(t + 0.02) - self.progress(t - 0.02)) / 0.04
        w = min(speed / (self.len / (self.t1 - self.t0)), 1.15)
        ph = s / self.half * math.pi + (0 if self.first == "L" else math.pi)
        irregular = 1 + 0.10 * drift(t, 17 + int(100 * m["phase"]), 0.4)  # no two strides are identical
        sw, lag = math.sin(ph - 0.5), math.sin(ph - 0.5 - 0.55 * m["lag"])
        late = math.sin(ph - 0.5 - 1.15 * m["lag"])
        p = self.a + self.dir * s
        hop = m["skip"] * max(math.sin(ph + 0.35), 0) ** 2  # a small skip on every other step
        down = math.cos(2 * ph + 0.5)
        k, tw, hd, ar = w * irregular, m["twist"], m["head"], m["arms"]
        c = {"root": (p[0], p[1], p[2] if len(p) > 2 else 0, self.yaw),
             "hips_loc": (0.013 * math.sin(ph + 0.3) * m["sway"] * k, -0.012 * w, (-0.012 + 0.0105 * down * m["bounce"] + 0.022 * hop) * w),
             "hips": ((0.04 + m["lean"]) * w, 0.055 * math.sin(ph + 0.2) * m["sway"] * k, -0.12 * sw * tw * k),
             "spine": ((0.05 + m["lean"]) * w, -0.045 * math.sin(ph) * m["sway"] * k, 0.09 * sw * tw * k),
             "chest": (m["chest"] + 0.012 * math.cos(2 * ph - 0.3) * w, -0.03 * math.sin(ph) * m["sway"] * k, 0.12 * lag * tw * k),
             "neck": (-(0.04 + m["lean"]) * w - 0.5 * m["chest"], 0.02 * math.sin(ph - 0.4) * hd * w, -0.05 * sw * tw * w),
             "head": (-(0.05 + m["lean"]) * w - 0.5 * m["chest"] + 0.022 * math.cos(2 * ph - 0.5) * hd * w, 0.028 * lag * hd * k, -0.05 * lag * tw * w)}
        for side, g in (("L", 1), ("R", -1)):
            a, f, h = g * lag, g * math.sin(ph - 0.5 - 0.95 * m["lag"]), g * late
            c[f"shoulder.{side}"] = (0.06 * a * ar * w, 0, -g * 0.05 * a * ar * w)
            c[f"upper_arm.{side}"] = ((0.44 * a - 0.05) * ar * k, g * 0.04 * ar * w, 0)
            c[f"forearm.{side}"] = ((min(0.40 * f - 0.24, 0.12) * ar + m["elbow"]) * w, 0, 0)
            c[f"hand.{side}"] = (0.20 * h * ar * w, 0, 0)
            d, z, pitch = self.foot(side, s)
            fwd, up = roll(pitch)
            n = np.array([math.cos(self.yaw), math.sin(self.yaw)])
            q = self.a[:2] + self.dir[:2] * (d + fwd) + n * g * 0.050
            c[f"ankle.{side}"] = (q[0], q[1], ANKLE + z + up + (self.a[2] if len(self.a) > 2 else 0), pitch, self.yaw + g * 0.10)
        return c


class Run(Walk):
    """Faster gait with a flight phase, forward lean and bent, driving arms."""

    def foot(self, side, s):
        h = self.half
        lead = 1 if side == self.first else 0
        r = 0.34  # short support: both feet are off the ground in between
        n = math.floor((s / h - lead + r) / 2)
        p0, p1 = (lead + 2 * n) * h, (lead + 2 * n + 2) * h
        a, b = max(p0 + r * h, 0.0), min(p1 - r * h, self.len)
        q0, q1 = min(max(p0, 0.0), self.len), min(max(p1, 0.0), self.len)
        if q1 - q0 < 1e-6 or b - a < 1e-6:
            return q0, 0.0, 0.0
        x = min(max((s - a) / (b - a), 0), 1)
        size = min((q1 - q0) / (2 * h), 1)
        d = q0 + (q1 - q0) * (0.75 * x * x * (3 - 2 * x) + 0.25 * x)
        before = ease(s, a - 0.4 * h, a) if a > 0 else 0.0
        off = ease(x, 0, 0.2) * (1 - ease(x, 0.4, 0.8)) if a <= 0 else (before * 0.7 if x <= 0 else 0.7 + 0.5 * pulse(x, 0, 0.25, 0.05, 0.35) - 0.7 * ease(x, 0.3, 0.85))
        return d, 0.17 * math.sin(math.pi * x ** 0.75) * size if 0 < x < 1 else 0.0, off * size

    def at(self, t):
        c = super().at(t)
        s = self.progress(t)
        speed = (self.progress(t + 0.02) - self.progress(t - 0.02)) / 0.04
        w = min(speed / (self.len / (self.t1 - self.t0)), 1.1)
        ph = s / self.half * math.pi + (0 if self.first == "L" else math.pi)
        add(c, {"hips_loc": (0, 0, (-0.020 + 0.022 * math.cos(2 * ph + math.pi)) * w), "hips": (0.10 * w, 0, 0), "spine": (0.12 * w, 0, 0), "head": (-0.16 * w, 0, 0)})
        for side, g in (("L", 1), ("R", -1)):
            add(c, {f"upper_arm.{side}": (0.35 * g * math.sin(ph - 0.7) * w, 0, 0), f"forearm.{side}": (-1.15 * w, 0, 0), f"fingers.{side}": (0, g * 0.5 * w, 0)})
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
    "tender": {"face:mouth:smile": 0.72, "face:lid:squint": 0.20, "face:brow:sad": 0.55, "face:brow:up": 0.15, "head": (0.02, 0.05, 0)},  # a soft smile, brows relaxed
    "absorbed": {"face:brow:sad": 0.62, "face:lid:sad": 0.15, "face:mouth:smile": 0.12},  # quiet work, thoughts elsewhere
    "joy": {"face:mouth:laugh": 0.95, "face:lid:squint": 0.62, "face:brow:up": 0.55, "chest": (-0.07, 0, 0), "head": (-0.05, 0, 0)},
    "wonder": {"face:mouth:surprise": 0.55, "face:lid:wide": 0.85, "face:brow:up": 1.0, "chest": (-0.05, 0, 0)},
    "sad": {"face:mouth:sad": 0.9, "face:lid:sad": 0.8, "face:brow:sad": 0.9, "chest": (0.10, 0, 0), "neck": (0.10, 0, 0), "head": (0.12, 0, 0)},
    "worried": {"face:mouth:worried": 0.9, "face:brow:worried": 1.0, "face:lid:wide": 0.25, "chest": (0.05, 0, 0), "neck": (0.05, 0, 0), "head": (0.03, 0.05, 0)},
    "curious": {"face:mouth:vis_oh": 0.22, "face:lid:wide": 0.45, "face:brow:up": 0.65, "head": (-0.02, 0.13, 0), "neck": (0.05, 0, 0)},
    "thinking": {"face:mouth:vis_mm": 0.6, "face:brow:up": 0.4, "face:lid:squint": 0.25, "head": (0, 0.08, 0.10), "gaze": (0.30, 0.25)},
    "angry": {"face:mouth:sad": 0.62, "face:brow:angry": 1.0, "face:lid:squint": 0.45, "head": (0.07, 0, 0), "chest": (-0.03, 0, 0), "shoulder.L": (0, -0.08, 0), "shoulder.R": (0, 0.08, 0)},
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


def laugh(t, t0, t1, amount=1.0):
    """Whole-body laughter: quick chest bounces that swell and fade, head tipping back."""
    k = ease(t, t0, t0 + 0.35) * (1 - ease(t, t1 - 0.6, t1)) * amount * (0.75 + 0.25 * drift(t, 61, 0.8))
    x = TAU * 4.3 * (t - t0)
    b = math.sin(x)
    return {"chest": (-0.06 * k + 0.030 * b * k, 0, 0), "spine": (0.05 * k + 0.012 * b * k, 0, 0), "head": (-0.12 * k + 0.030 * math.sin(x - 0.9) * k, 0.05 * k * math.sin(1.7 * t), 0),
            "shoulder.L": (0, -(0.10 + 0.05 * b) * k, 0), "shoulder.R": (0, (0.10 + 0.05 * b) * k, 0), "hips_loc": (0, 0, 0.004 * b * k),
            "face:mouth:laugh": 0.95 * k + 0.12 * b * k, "face:lid:squint": 0.75 * k, "face:brow:up": 0.35 * k}


def cry(t, t0, t1, amount=1.0):
    """Hands come up to wipe the eyes; breath catches in uneven sobs."""
    k = ease(t, t0, t0 + 0.7) * (1 - ease(t, t1 - 0.8, t1)) * amount
    sob = max(math.sin(TAU * 1.35 * t + 1.3 * math.sin(1.1 * t)), 0) ** 3
    wipe = math.sin(TAU * 0.8 * t)
    out = {"spine": (0.12 * k, 0, 0), "chest": ((0.16 - 0.07 * sob) * k, 0, 0), "neck": (0.14 * k, 0, 0), "head": ((0.16 + 0.03 * sob) * k, 0, 0),
           "face:mouth:sad": 0.9 * k, "face:mouth:vis_aa": 0.22 * sob * k, "face:lid:sad": 0.55 * k, "face:lid:blink": 0.62 * k, "face:brow:sad": 1.0 * k}
    for s, g in (("L", 1), ("R", -1)):
        out[f"shoulder.{s}"] = (0, -g * (0.10 + 0.07 * sob) * k, 0)
        out[f"face_ik.{s}"] = np.array([g * (0.082 + 0.010 * wipe), -0.190, 1.005, 0]) + np.array([0, 0, 0, k])
        out[f"hand.{s}"] = (-0.35 * k, 0, g * 0.25 * k)
        out[f"fingers.{s}"] = (0, g * 1.0 * k, 0)
    return out


def sit(t, t0, seat=0.36, settle=0.9):
    """Lower onto a seat: lean forward first, then the weight drops back. Feet stay where they were."""
    k = ease(t, t0, t0 + settle)
    lean = pulse(t, t0 - 0.05, settle * 0.5, 0.0, settle * 0.7)
    drop = 0.56 - (seat + 0.075)
    return {"hips_loc": (0, 0.20 * k, -drop * k), "hips": (0.10 * lean - 0.06 * k, 0, 0), "spine": (0.45 * lean + 0.05 * k, 0, 0), "chest": (0.12 * lean + 0.04 * k, 0, 0),
            "neck": (-0.25 * lean, 0, 0), "head": (-0.20 * lean, 0, 0), "upper_arm.L": (-0.62 * k, -0.06 * k, 0), "upper_arm.R": (-0.62 * k, 0.06 * k, 0),
            "forearm.L": (-0.62 * k, 0, 0), "forearm.R": (-0.62 * k, 0, 0), "hand.L": (0.35 * k, 0, 0), "hand.R": (0.35 * k, 0, 0)}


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
    for k in ("wide", "squint", "sad"):  # a blink always wins
        if f"face:lid:{k}" in ch:
            ch[f"face:lid:{k}"] *= 1 - b
    ch["face:lid:blink_half"], ch["face:lid:blink"] = (2 * b, 0.0) if b < 0.5 else (2 - 2 * b, 2 * b - 1)
    return ch


# -- actions that change what the legs stand on. Each edits the finished pose in place, because sitting replaces standing ---------
def _local(ch, x, fwd, z):
    r = ch["root"]
    c, s = math.cos(r[3]), math.sin(r[3])
    return np.array([r[0] + x * c + fwd * s, r[1] + x * s - fwd * c, r[2] + z])


def _feet(ch, k, width, fwd, z, pitch, out):
    for s, m in (("L", 1), ("R", -1)):
        q = _local(ch, m * width, fwd + 0.012 * m, z)
        ch[f"ankle.{s}"] = np.asarray(ch[f"ankle.{s}"], float) * (1 - k) + np.array([*q, pitch, ch["root"][3] + m * out]) * k


def squat(ch, k, t=0.0):
    """Down on the haunches, elbows free: how children play marbles."""
    add(ch, {"hips_loc": (0, 0.055 * k, -0.335 * k), "hips": (0.30 * k, 0, 0), "spine": (0.26 * k, 0, 0), "chest": (0.14 * k, 0, 0), "neck": (-0.22 * k, 0, 0), "head": (-0.20 * k, 0, 0)})
    _feet(ch, k, 0.100, 0.035, 0.108, 0.42, 0.35)
    ch["knees"] = np.array([0.55, 1.0, 0.45, k])
    for s, m in (("L", 1), ("R", -1)):
        add(ch, {f"upper_arm.{s}": (-0.70 * k, -m * 0.12 * k, 0), f"forearm.{s}": (-0.75 * k, 0, 0)})


def floor_sit(ch, k, t=0.0):
    """Cross-legged on the floor."""
    add(ch, {"hips_loc": (0, 0.04 * k, -0.435 * k), "hips": (-0.05 * k, 0, 0), "spine": (0.12 * k, 0, 0), "chest": (0.08 * k, 0, 0), "neck": (-0.04 * k, 0, 0)})
    for s, m in (("L", 1), ("R", -1)):
        q = _local(ch, -m * 0.055, 0.155 + 0.045 * m, 0.062)
        ch[f"ankle.{s}"] = np.asarray(ch[f"ankle.{s}"], float) * (1 - k) + np.array([*q, 0.25, ch["root"][3] - m * 1.05]) * k
        add(ch, {f"upper_arm.{s}": (-0.52 * k, 0.10 * m * k, 0), f"forearm.{s}": (-0.80 * k, 0, m * 0.30 * k)})
    ch["knees"] = np.array([1.0, 0.45, 0.30, k])


def tiptoe(ch, k, t=0.0):
    """Stretching to see over something. The balance is never quite still."""
    up = 0.052 * k
    wob = 0.010 * drift(t, 77, 0.7) * k
    add(ch, {"hips_loc": (wob, -0.022 * k, up), "spine": (-0.05 * k, 0, 0), "chest": (-0.06 * k, 0, 0), "neck": (-0.10 * k, 0, 0), "head": (0.05 * k, 0, 0)})
    f, u = 0.075 * (1 - math.cos(0.72 * k)) + 0.075 * math.sin(0.72 * k), 0.075 * math.cos(0.72 * k) + 0.075 * math.sin(0.72 * k) - 0.075
    for s in "LR":
        a = np.asarray(ch[f"ankle.{s}"], float)
        y = ch["root"][3]
        ch[f"ankle.{s}"] = a + np.array([math.sin(y) * f, -math.cos(y) * f, u, 0.72 * k, 0])


def lie(ch, k, t=0.0, surface=0.0, tucked=False):
    """Asleep on the back, head turned a little. Slow, deep breaths. tucked: both arms rest along the body."""
    for s in "LR":
        ch.pop(f"ankle.{s}", None)
    b = math.sin(TAU * t / 4.2)
    for n in ("hips", "spine", "chest", "neck", "head"):
        ch[n] = np.asarray(ch[n], float) * 0.15
    add(ch, {"hips": (-math.pi / 2, 0, 0), "hips_loc": (0, 0, -0.455 + surface), "chest": (-0.022 * b, 0, 0), "neck": (0.22, 0, 0.10), "head": (0.12, 0.10, 0.34)})
    ch["upper_arm.R"], ch["forearm.R"] = np.array([-0.42, -0.42, 0.0]), np.array([-1.35, 0, 0.55])
    ch["upper_arm.L"], ch["forearm.L"] = np.array([-0.10, 0.52, 0.0]), np.array([-0.35, 0, 0])
    if tucked:
        for s in "LR":
            ch[f"upper_arm.{s}"], ch[f"forearm.{s}"] = np.zeros(3), np.array([-0.06, 0, 0])
    ch["thigh.L"], ch["shin.L"] = np.array([-0.10, 0.06, 0]), np.array([0.20, 0, 0])
    ch["thigh.R"], ch["shin.R"] = np.array([-0.10, -0.05, 0]), np.array([0.18, 0, 0])
    ch["face:lid:blink"] = 1.0


POSTURES = {"squat": squat, "floor_sit": floor_sit, "tiptoe": tiptoe, "lie": lie}


def cheer(t, t0, t1, amount=1.0):
    """Both fists up with small bounces."""
    k = ease(t, t0, t0 + 0.62) * (1 - ease(t, t1 - 0.5, t1)) * amount
    b = math.sin(TAU * 1.25 * (t - t0)) ** 2
    out = {"hips_loc": (0, 0, (0.035 * b - 0.012) * k), "chest": (-0.10 * k, 0, 0), "head": (-0.10 * k, 0, 0)}
    for s, m in (("L", 1), ("R", -1)):
        w = math.sin(TAU * 1.25 * (t - t0) + (0.6 if m > 0 else 0))
        out[f"shoulder.{s}"], out[f"upper_arm.{s}"] = (0, -m * 0.25 * k, 0), (-0.35 * k, -m * (1.95 + 0.10 * w) * k, 0)
        out[f"forearm.{s}"], out[f"fingers.{s}"] = ((-0.35) * k, -m * (0.35 + 0.12 * w) * k, 0), (0, m * 0.9 * k, 0)
    return out


def recoil(t, t0, t1, amount=1.0):
    """Startled: the body jerks away, both hands come up in front of the chest, then slowly settle."""
    k = ease(t, t0, t0 + 0.42) * (1 - 0.45 * ease(t, t0 + 0.8, t0 + 2.0)) * (1 - ease(t, t1 - 0.5, t1)) * amount
    j = math.sin(TAU * 2.4 * (t - t0)) * math.exp(-1.8 * max(t - t0, 0)) * k
    out = {"hips_loc": (0, 0.10 * k, -0.035 * k), "chest": (-0.20 * k, 0, 0), "head": (0.06 * k, 0.05 * j, 0)}
    for s, m in (("L", 1), ("R", -1)):
        out[f"upper_arm.{s}"], out[f"forearm.{s}"], out[f"hand.{s}"] = (-0.75 * k, -m * 0.40 * k, 0), (-1.45 * k + 0.05 * j, 0, 0), (-0.55 * k, 0, 0)
    return out


def bowl(t, t0, side="R"):
    """Street-cricket bowling: arm goes back, whips over the top, body follows through. Release is 0.62 s after t0."""
    m = 1 if side == "L" else -1
    a, b, c = ease(t, t0, t0 + 0.38), ease(t, t0 + 0.24, t0 + 1.08), ease(t, t0 + 1.0, t0 + 1.7)
    k = a * (1 - c)
    return {f"upper_arm.{side}": ((1.10 * a - 3.20 * b) * (1 - c), -m * (0.85 * math.sin(math.pi * min(a, 1) * 0.5) + 0.55 * b * (1 - b) * 4) * (1 - c), 0), f"forearm.{side}": (0.24 * k, 0, 0),
            "hips": (0, 0, m * (0.35 * a - 0.60 * b) * (1 - c)), "chest": ((-0.16 * a + 0.40 * b) * (1 - c), 0, m * (0.30 * a - 0.55 * b) * (1 - c)), "spine": ((-0.10 * a + 0.28 * b) * (1 - c), 0, 0),
            "head": ((0.10 * a - 0.30 * b) * (1 - c), 0, -m * (0.45 * a - 0.75 * b) * (1 - c)), f"upper_arm.{'R' if side == 'L' else 'L'}": (-1.0 * a * (1 - b), 0, 0), "hips_loc": (0, -0.05 * b * (1 - c), -0.035 * b * (1 - c))}


def swagger(t, t0, t1):
    """Chest out, chin up, elbows wide: a very small captain."""
    k = ease(t, t0, t0 + 0.4) * (1 - ease(t, t1 - 0.4, t1))
    return {"chest": (-0.17 * k, 0, 0), "neck": (0.02 * k, 0, 0), "head": (-0.13 * k, 0.05 * math.sin(TAU * 0.8 * t) * k, 0), "shoulder.L": (0, -0.14 * k, 0), "shoulder.R": (0, 0.14 * k, 0),
            "upper_arm.L": (0, -0.24 * k, 0), "upper_arm.R": (0, 0.24 * k, 0)}
