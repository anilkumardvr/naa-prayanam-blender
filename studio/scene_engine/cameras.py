"""Cinematic camera templates: pure functions of time -> (position, look-at, lens)."""
from __future__ import annotations

import math

import numpy as np

from ..animation_engine.clips import drift, ease


def _v(*a):
    return np.array(a, float)


def _polar(target, dist, yaw, height):
    """yaw 0 = in front of a character that faces -Y."""
    return _v(target[0] + dist * math.sin(yaw), target[1] - dist * math.cos(yaw), height)


# default framing per template: distance, height, look height, lens, movement
TEMPLATES = {
    "establishing": dict(dist=5.4, height=2.3, look=1.05, lens=30, push=0.10, crane=-0.9, orbit=0.0),
    "wide": dict(dist=4.2, height=1.0, look=0.85, lens=35, push=0.05, crane=0.0, orbit=0.05),
    "medium": dict(dist=2.3, height=1.05, look=0.92, lens=50, push=0.06, crane=0.0, orbit=0.04),
    "close_up": dict(dist=1.55, height=1.12, look=1.06, lens=70, push=0.05, crane=0.0, orbit=0.03),
    "reaction": dict(dist=1.75, height=1.02, look=1.05, lens=68, push=0.12, crane=0.0, orbit=0.06),
    "push_in": dict(dist=2.6, height=1.05, look=1.0, lens=55, push=0.34, crane=0.0, orbit=0.0),
    "tracking": dict(dist=3.0, height=0.95, look=0.80, lens=40, push=0.0, crane=0.0, orbit=0.10),
    "extreme_close_up": dict(dist=0.95, height=1.09, look=1.07, lens=85, push=0.06, crane=0.0, orbit=0.02),
    "side_tracking": dict(dist=3.0, height=0.80, look=0.72, lens=38, push=0.0, crane=0.05, orbit=0.06, yaw=84),
    "low_angle": dict(dist=2.7, height=0.24, look=0.86, lens=28, push=0.10, crane=0.05, orbit=0.04),
    "pov": dict(dist=0.0, height=1.05, look=0.95, lens=30, push=0.0, crane=0.0, orbit=0.0),
    "reveal": dict(dist=3.0, height=1.0, look=1.0, lens=28, push=-0.75, crane=2.6, orbit=0.10, tilt=0.55),
    "over_shoulder": dict(dist=1.9, height=1.15, look=1.5, lens=32, push=0.06, crane=0.0, orbit=0.05),
}


# aperture per template: shallow for feelings, deep for places (0 = everything sharp)
FSTOP = {"close_up": 2.8, "extreme_close_up": 2.8, "reaction": 3.2, "push_in": 3.2, "medium": 4.0, "side_tracking": 5.6, "low_angle": 5.6, "over_shoulder": 5.6}


def camera_at(spec, t, dur, subject, tall=1.0):
    """subject(t) -> world position of the character's root. spec: template + overrides."""
    p = {**TEMPLATES[spec["template"]], **{k: v for k, v in spec.items() if k != "template"}}
    t = max(0.0, min(t, dur))
    u = ease(t, 0, dur) if dur > 0 else 0.0  # zero velocity at shot boundaries
    yaw = math.radians(p.get("yaw", 20)) + p["orbit"] * (u - 0.5) * 2
    follow = p.get("follow", spec["template"] in ("tracking", "side_tracking", "pov"))
    def sample(x):
        return np.asarray(subject(max(0.0, min(x, dur))), float)

    s = sample(t if follow else p.get("anchor_time", dur))
    if follow and spec["template"] != "pov":
        # Symmetric temporal filter avoids a jerky camera on gait starts without introducing lag.
        h = min(.10, t, dur - t)  # shrink at cuts to keep the window symmetric
        s = .25 * sample(t - h) + .5 * s + .25 * sample(t + h)
    if spec["template"] == "pov":  # through the character's eyes: yaw is where they look, 0 = towards the viewer's side
        d = _v(math.sin(yaw), -math.cos(yaw), 0)
        bob = 0.010 * math.sin(2 * math.pi * 1.9 * t) * float(np.linalg.norm(sample(t + 0.05) - sample(t - 0.05)) > 0.01)
        eye = _v(s[0], s[1], p["height"] * tall + bob) + d * 0.18
        return eye, eye + d * 3 + _v(0, 0, (p["look"] - p["height"]) * 3 + p.get("tilt", 0.0) * u), p["lens"]
    offx = p.get("shift", 0.0)
    pos = _polar(s, p["dist"] * (1 - p["push"] * u), yaw, (p["height"] + p["crane"] * u) * tall)
    look = _v(s[0] + offx, s[1] + p.get("look_ahead", 0.0), (p["look"] + p.get("tilt", 0.0) * u) * tall)
    sway = 0.006 * p["dist"] * p.get("handheld", 0.5)
    pos = pos + _v(drift(t, 71, 0.22), drift(t, 72, 0.2), drift(t, 73, 0.25)) * sway
    return pos, look, p["lens"]
