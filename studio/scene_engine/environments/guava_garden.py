"""A guava garden (jama tota): low, wide trees full of fruit behind a low mud wall at y = 0. The road is on the -y side."""
from __future__ import annotations

import math

import numpy as np

from .. import geo as G
from ..materials import painted
from ..props import guava
from .common import block, dusty_ground
from .school_yard import roadside
from .village_lane import _far, _grass, _palms


def _guava_tree(coll, rng, x, y, s, k):
    """Smooth mottled trunk that forks low, a round crown, pale fruit hanging under the leaves."""
    bark = painted("NP_GuavaBark", "#a9835c", dark="#7a5638", light="#d8b68a", scale=4, stretch=(1, 1, 0.5), amount=0.9, toon=0.2, rim=0.15)
    parts, tips = [G.tube([(0, 0, -0.1), (0.03, 0, 0.35), (0.0, 0.03, 0.75)], [0.13, 0.10, 0.09], 12)], []
    for i in range(6):
        a = i * 1.047 + rng.uniform(-0.25, 0.25)
        d, u = np.array([math.cos(a), math.sin(a), 0]), np.linspace(0, 1, 7)
        Q = d * (1.25 * u ** 0.9)[:, None] + np.stack([0 * u, 0.03 * (1 - u), 0.72 + 1.15 * u ** 0.75 - 0.10 * u ** 3], -1)
        parts.append(G.tube(Q, np.linspace(0.065, 0.014, 7), 8))
        for q in (3, 4, 5, 6):
            tips.append(Q[q])
            for g in (-1, 1):
                e = Q[q] + np.array([-d[1], d[0], 0]) * g * rng.uniform(0.25, 0.5) + (0, 0, rng.uniform(-0.05, 0.35))
                parts.append(G.tube([Q[q], (Q[q] + e) / 2 + (0, 0, 0.04), e], [0.017, 0.012, 0.007], 5))
                tips.append(e)
    tips += [np.array([rng.normal(0, 0.45), rng.normal(0, 0.45), rng.uniform(1.75, 2.25)]) for _ in range(14)]
    v, f = G.join(parts)
    G.mesh(f"guava_wood{k}", v * s + (x, y, 0), f, bark, coll)
    T, per = np.array(tips), 64
    n = len(T) * per
    dirs = rng.normal(size=(n, 3))
    dirs /= np.linalg.norm(dirs, axis=1)[:, None]
    p = np.repeat(T, per, 0) + dirs * (0.27 * rng.random(n) ** 0.5)[:, None]
    leaf = np.array([[0, 0, 0], [0.20, 0.45, 0.05], [0, 1.0, -0.05], [-0.20, 0.45, 0.05]], float)
    v, f, _ = G.scatter(leaf, np.array([[0, 1, 2, 3]]), p, rng.uniform(0.085, 0.145, n), rng.uniform(0, 6.283, n), tilt=rng.uniform(-0.8, 0.5, n))
    c = G.tone(rng, n, 0.25, 0.10) * (0.62 + 0.45 * np.clip((p[:, 2] - 1.0) / 1.3, 0, 1))[:, None]
    G.mesh(f"guava_leaves{k}", v * s + (x, y, 0), f, painted("NP_GuavaLeaf", "#6f9a42", dark="#48702e", light="#b6c45c", scale=0.9, toon=0.0, rim=0, translucent=0.40, use_attr=True), coll, np.repeat(c, 4, 0))
    m = 30
    at = T[rng.integers(0, len(T), m)] + np.stack([rng.uniform(-0.2, 0.2, m), rng.uniform(-0.2, 0.2, m), rng.uniform(-0.34, -0.20, m)], -1)
    for mesh, mat in guava():
        v, f, _ = G.scatter(mesh[0], mesh[1], at, np.full(m, 1.25), rng.uniform(0, 6.283, m), tilt=rng.uniform(-0.2, 0.2, m))
        G.mesh(f"guavas{k}", v * s + (x, y, 0), f, mat, coll)


def build(coll, params):
    rng = np.random.default_rng(params.get("seed", 11))
    dusty_ground(coll, rng, half=(18, 26), centre=(0, 6), grass=lambda X, Y: 0.75 * np.clip((Y - 0.3) / 0.8, 0, 1) + np.clip((-Y - 5) / 1.0, 0, 1))
    m, cap = painted("NP_MudWall", "#c9a27a", dark="#a27c58", light="#e2c49a", scale=1.6, amount=0.70, toon=0.0, rim=0.04, bump=(8, 0.75, 0.020)), painted("NP_WallCap", "#a35f3c", scale=2.5, amount=0.6, toon=0.1, rim=0.1)
    for i in range(-6, 7):
        block(coll, "wall", (i * 1.5, 0, 0.36), (0.76, 0.11, 0.36), m, 0.02, i + 6, 8)
        block(coll, "wall_cap", (i * 1.5, 0, 0.755), (0.76, 0.155, 0.035), cap, 0.012, i + 20, 6)
    k = 0
    for y in (2.6, 5.4, 8.6, 12.0):
        for x in (-6.2, -3.1, 0.35, 3.4, 6.4):
            _guava_tree(coll, rng, x + rng.uniform(-0.3, 0.3), y + rng.uniform(-0.3, 0.3), rng.uniform(0.92, 1.12), k)
            k += 1
    _far(coll, rng)
    roadside(coll, rng)
    palms = _palms(coll, rng, [(-5.2, -4.6, 1.0, 1.0), (4.8, 15.5, 1.1, 2.4), (-3.0, 16.5, 1.05, 0.6)])
    n = 1300
    gx, gy = rng.uniform(-9, 9, n), np.concatenate([rng.uniform(0.2, 14, n - 260), rng.uniform(-0.42, -0.14, 260)])
    _grass(coll, rng, "grass", np.stack([gx, gy, np.zeros(n)], -1), 0.06, 0.20, 8)
    return {"sway": palms}
