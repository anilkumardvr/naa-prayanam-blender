"""A single railway line through empty land, and beside it an enormous banyan with hanging roots over dense bushes.

The track runs along y at x = 0.9; the footpath is at x = -0.6. The tree stands at x = -4.6, y = 9, and its crown reaches over the path."""
from __future__ import annotations

import math

import numpy as np

from .. import geo as G
from ..materials import painted
from .common import dusty_ground
from .village_lane import _far, _grass, _leaves

TREE = np.array([-4.6, 9.0, 0.0])


def _track(coll, rng, x=0.9, y0=-8.0, y1=60.0):
    stone = painted("NP_Ballast", "#7d746c", dark="#55504c", light="#a39a90", scale=16, amount=0.7, rim=0.05, toon=0, use_attr=True)
    v, f = G.box((0, 0, 0), (1.45, (y1 - y0) / 2, 0.10), 0.02, 3, 12)
    G.mesh("ballast_bed", v * (1, 1, 1) + (x, (y0 + y1) / 2, 0.02), f, stone, coll, np.ones((len(v), 3)))
    n = 5200
    sv, sf = G.lathe([(0, 0.8), (0.8, 0.4), (0.9, -0.3), (0, -0.7)], 5)
    p = np.stack([x + rng.normal(0, 0.62, n).clip(-1.6, 1.6), y0 + (y1 - y0) * rng.random(n) ** 1.7, np.full(n, 0.125)], -1)
    v, f, c = G.scatter(sv, sf, p, rng.uniform(0.025, 0.055, n), rng.uniform(0, 6.28, n), col=G.tone(rng, n, 0.35, 0.05))
    G.mesh("ballast", v, f, stone, coll, c)
    wood = painted("NP_Sleeper", "#5a4636", dark="#3a2c22", light="#7d6550", scale=5, stretch=(0.2, 1, 1), amount=0.8, toon=0.1, rim=0.05)
    G.mesh("sleepers", *G.join([G.box((x, y, 0.15), (1.08, 0.11, 0.055), 0.006, int(y * 7) % 50, 3) for y in np.arange(y0, y1, 0.62)]), wood, coll)
    iron = painted("NP_Rail", "#6d5a50", dark="#4a3a34", light="#c9c4c0", scale=9, amount=0.4, gloss=0.35, rim=0.25)
    for s in (-0.72, 0.72):
        G.mesh("rail", *G.join([G.box((x + s, (y0 + y1) / 2, z), (w, (y1 - y0) / 2, h), 0, 0, 1) for z, w, h in ((0.215, 0.060, 0.010), (0.255, 0.014, 0.035), (0.300, 0.034, 0.014))]), iron, coll)


def _banyan(coll, rng):
    bark = painted("NP_BanyanBark", "#6f5a4a", dark="#413329", light="#9a836d", scale=4, stretch=(1, 1, 0.22), amount=0.9, toon=0.2, rim=0.18)
    parts, tips = [], []
    for k in range(11):  # many stems grown into one trunk
        a, r = k * 0.571, rng.uniform(0.25, 0.75)
        q = np.array([math.cos(a) * r, math.sin(a) * r, 0])
        parts.append(G.tube([q * 1.7 + (0, 0, -0.1), q * 1.1 + (0, 0, 0.9), q * 0.8 + (rng.normal(0, .1), rng.normal(0, .1), 2.2), q * 0.9 + (0, 0, 3.4)], [0.42, 0.30, 0.26, 0.24], 10))
    for k in range(13):  # long level boughs, each held up and hung with roots
        a = k * 0.483 + rng.uniform(-0.12, 0.12)
        L, d = rng.uniform(4.2, 6.6), np.array([math.cos(a), math.sin(a), 0])
        u = np.linspace(0, 1, 10)
        side = np.array([-d[1], d[0], 0])
        Q = d * (L * u)[:, None] + side * (0.35 * np.sin(u * 5 + k))[:, None] + np.stack([0 * u, 0 * u, 3.1 + 1.5 * u ** 0.7 + 0.12 * np.sin(u * 9 + k)], -1)
        parts.append(G.tube(Q, np.linspace(0.23, 0.05, 10), 9))
        for q in Q[3:]:
            for _ in range(3):
                e = q + side * rng.normal(0, 0.8) + d * rng.normal(0, 0.4) + (0, 0, rng.uniform(0.25, 1.5))
                parts.append(G.tube([q, (q + e) / 2 + (0, 0, 0.1), e], [0.045, 0.03, 0.012], 5))
                tips += [e, (q + e) / 2 + (0, 0, 0.3)]
            for _ in range(5):  # hanging roots, some already in the ground
                b = q + side * rng.normal(0, 0.25) + d * rng.normal(0, 0.25)
                low = 0.0 if rng.random() < 0.22 else rng.uniform(0.9, 2.9)
                w = 0.045 if low == 0 else rng.uniform(0.006, 0.016)
                parts.append(G.tube([b, b * (1, 1, 0) + (rng.normal(0, .05), rng.normal(0, .05), (b[2] + low) / 2), b * (1, 1, 0) + (rng.normal(0, .08), rng.normal(0, .08), low)], [w, w * 0.8, w * 0.5 if low else w * 1.4], 5))
    v, f = G.join(parts)
    G.mesh("banyan_wood", v + TREE, f, bark, coll)
    tips = np.array(tips)
    v, f, c = _leaves(rng, tips + TREE, rng.uniform(0.55, 0.95, len(tips)), 210, 0.12)
    G.mesh("banyan_leaves", v, f, painted("NP_BanyanLeaf", "#4f7034", dark="#2f4a24", light="#8d9a48", scale=0.8, toon=0, rim=0, translucent=0.3, use_attr=True), coll, c)


def build(coll, params):
    rng = np.random.default_rng(params.get("seed", 11))
    dusty_ground(coll, rng, half=(20, 32), centre=(0, 14), grass=lambda X, Y: np.clip((np.abs(X + 0.6) - 0.55) / 0.5, 0, 1))
    _track(coll, rng)
    _banyan(coll, rng)
    _far(coll, rng, huts=False)
    m = 60  # bushes: a dark wall between the path and the tree
    cc = np.stack([rng.uniform(-6.5, -1.9, m), rng.uniform(4.2, 12.5, m), rng.uniform(0.15, 0.95, m)], -1)
    v, f, c = _leaves(rng, cc, rng.uniform(0.45, 0.85, m), 520, 0.085)
    G.mesh("bushes", v, f, painted("NP_Bush", "#4a6a35", dark="#2a4222", light="#7f8f45", scale=1, toon=0, rim=0, translucent=0.25, use_attr=True), coll, c)
    n = 2200
    s = rng.choice([-1, 1], n)
    gx = np.where(s < 0, -1.25 - rng.exponential(1.2, n), 2.6 + rng.exponential(1.6, n))
    gy = rng.uniform(-5, 28, n)
    _grass(coll, rng, "grass", np.stack([gx, gy, np.zeros(n)], -1), 0.12, 0.42, 9)
    return {}
