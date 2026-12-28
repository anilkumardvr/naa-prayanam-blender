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
    "over_shoulder": dict(dist=1.9, height=1.15, look=1.5, lens=32, push=0.06, crane=0.0, orbit=0.05),
}


def camera_at(spec, t, dur, subject, tall=1.0):
    """subject(t) -> world position of the character's root. spec: template + overrides."""
    p = {**TEMPLATES[spec["template"]], **{k: v for k, v in spec.items() if k != "template"}}
    u = ease(t, 0, dur) * 0.75 + 0.25 * t / dur  # soft start/stop without a dead hold
    yaw = math.radians(p.get("yaw", 20)) + p["orbit"] * (u - 0.5) * 2
    s = np.asarray(subject(t if p.get("follow", spec["template"] == "tracking") else p.get("anchor_time", dur)), float)
    offx = p.get("shift", 0.0)
    pos = _polar(s, p["dist"] * (1 - p["push"] * u), yaw, (p["height"] + p["crane"] * u) * tall)
    look = _v(s[0] + offx, s[1] + p.get("look_ahead", 0.0), (p["look"] + p.get("tilt", 0.0) * u) * tall)
    sway = 0.006 * p["dist"] * p.get("handheld", 0.5)
    pos = pos + _v(drift(t, 71, 0.22), drift(t, 72, 0.2), drift(t, 73, 0.25)) * sway
    return pos, look, p["lens"]
