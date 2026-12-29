"""A dusty road between fields. It runs along y; the walker comes towards the camera (-y) and home is that way."""
from __future__ import annotations

import numpy as np

from .. import geo as G
from ..materials import painted
from .common import dusty_ground
from .school_yard import roadside
from .village_lane import _far, _grass, _haystack, _palms, _pole, _tree


def hut(coll, x, y, s=1.0):
    thatch, wall = painted("NP_Thatch", "#b99557", dark="#8a6a3a", light="#dcc07e", scale=3, stretch=(3, 3, 0.4), amount=0.8, toon=0.1, rim=0.1), painted("NP_HutWall", "#cf9466", dark="#ad7450", light="#e8b98a", scale=1.2, amount=0.5, toon=0.1, rim=0)
    for pr, m in (([(1.35, 0), (1.35, 1.35)], wall), ([(1.95, 0.98), (1.98, 1.08), (1.35, 1.75), (0.7, 2.45), (0.12, 3.0), (0, 3.05)], thatch)):
        v, f = G.lathe(pr, 36)
        G.mesh("hut", v * s + (x, y, 0), f, m, coll)


def build(coll, params):
    rng = np.random.default_rng(params.get("seed", 11))
    dusty_ground(coll, rng, half=(18, 30), centre=(0, 8), grass=lambda X, Y: np.clip((np.abs(X + 0.25 * np.sin(Y * 0.35)) - 1.55) / 0.5, 0, 1))
    _far(coll, rng)
    roadside(coll, rng)
    for x, y, h in ((-4.2, 5.5, 5.2), (4.6, 9.5, 5.6), (-5.4, 15.0, 5.8)):
        _tree(coll, rng, (x, y, 0), h)
    palms = _palms(coll, rng, [(3.6, 3.8, 1.0, 0.5), (-3.4, 11.5, 1.05, 2.6), (3.9, 16, 1.1, 0.2), (-7, 8, 1.0, 1.4), (5.8, -6.5, 1.0, 2.0)])
    hut(coll, 6.6, 14.5, 1.15)
    hut(coll, -7.4, 19.0, 1.2)
    _haystack(coll, rng, -4.6, 9.0, 0.8)
    _pole(coll, 2.6, 6.0, 2.9, 24)
    n = 1500
    side = rng.choice([-1, 1], n)
    gx, gy = side * (1.75 + rng.exponential(1.3, n)), rng.uniform(-6, 24, n)
    _grass(coll, rng, "grass", np.stack([gx, gy, np.zeros(n)], -1), 0.10, 0.34, 9)
    return {"sway": palms}
