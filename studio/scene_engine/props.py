"""Animated props and atmosphere."""
from __future__ import annotations

import math

import numpy as np

from ..animation_engine.clips import drift
from . import geo as G
from .materials import flat, painted


def _spline(P, u):
    P = np.asarray(P, float)
    if len(P) == 1:
        return P[0]
    x = min(max(u, 0), 1) * (len(P) - 1)
    i = min(int(x), len(P) - 2)
    f = x - i
    a, b, c, d = P[max(i - 1, 0)], P[i], P[i + 1], P[min(i + 2, len(P) - 1)]
    return 0.5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f * f + (3 * b - a - 3 * c + d) * f ** 3)


class Kite:
    """Diamond paper kite with a tail whose wave travels along its length."""

    N = 26

    def __init__(self, coll, spec, idx):
        s = self.s = spec.get("scale", 1.0)
        self.path = spec["path"]
        k = np.array([[0, 0, .55], [.42, .03, .08], [0, 0, -.55], [-.42, .03, .08], [0, -.05, .08]]) * s
        red, yel = painted("NP_KiteRed", "#d8362f", toon=0.1, rim=0, amount=0.15, translucent=0.5, glow=0.16, haze=False), painted("NP_KiteYellow", "#ffc42e", toon=0.1, rim=0, amount=0.15, translucent=0.5, glow=0.16, haze=False)
        self.o = G.mesh(f"kite_{idx}", k, np.array([[0, 1, 4, 4], [1, 2, 4, 4], [2, 3, 4, 4], [3, 0, 4, 4]]), red, coll, smooth=False)
        self.o.data.materials.append(yel)
        self.o.data.polygons.foreach_set("material_index", [0, 1, 0, 1])
        self.o.rotation_mode = "XYZ"
        v, f = self._tail(0.0, np.zeros(3))
        self.t = G.mesh(f"kite_tail_{idx}", v, f, yel, coll)
        self.coll = coll

    def _tail(self, t, off):
        u = np.linspace(0, 1, self.N)
        w = 0.05 * self.s * (1 - 0.6 * u)
        x = 0.42 * u * np.sin(6.5 * u - t * 6.0) * self.s + off[0] * u
        y = 0.20 * u * np.cos(5 * u - t * 5.0) * self.s + 0.5 * u * self.s
        z = -0.55 * self.s - u * 2.1 * self.s + 0.10 * np.sin(8 * u - t * 6) * self.s * u
        c = np.stack([x, y, z], -1)
        n = np.stack([np.cos(5 * u - t * 3), np.sin(5 * u - t * 3), 0 * u], -1) * w[:, None]
        k = self.N
        return np.concatenate([c - n, c + n]), np.array([[i, i + 1, k + i + 1, k + i] for i in range(k - 1)])

    def pose(self, t, dur):
        p, q = _spline(self.path, t / dur), _spline(self.path, min(t / dur + 0.03, 1))
        gust = np.array([drift(t, 5, 0.7), 0, drift(t, 6, 0.9)]) * 0.22 * self.s
        self.o.location = p + gust
        bank = -np.clip((q - p)[0] * 0.8, -0.5, 0.5)
        self.o.rotation_euler = (0.25 + 0.10 * drift(t, 8, 1.1), 0.16 * drift(t, 7, 0.9) + bank, 0.2 * drift(t, 9, 0.6))
        self.t.location = self.o.location
        v, _ = self._tail(t, (p - q) * 3)
        self.t.data.vertices.foreach_set("co", v.astype(np.float32).ravel())
        self.t.data.update()

    def hide(self, x):
        self.o.hide_render = self.t.hide_render = x


class Atmosphere:
    """Sunlit dust, drifting leaves and a distant flock."""

    def __init__(self, coll, seed=0, birds=9):
        r = self.r = np.random.default_rng(seed + 900)
        sv, sf = G.lathe([(0, 1), (.8, .5), (.8, -.5), (0, -1)], 5)
        self.n = 70
        self.p = np.stack([r.uniform(-2.2, 2.2, self.n), r.uniform(1.6, 8, self.n), r.uniform(0.15, 2.6, self.n)], -1)
        self.sc = r.uniform(0.0016, 0.0042, self.n)
        self.ph = r.uniform(0, 6.28, (self.n, 3))
        self.sv, self.sf = sv, sf
        self.dust = G.mesh("dust", *G.scatter(sv, sf, self.p, self.sc, np.zeros(self.n))[:2], flat("NP_Dust", "#ffd59a", 1.0), coll)
        self.dust.visible_shadow = False
        lv = np.array([[0, 0, 0], [0.32, 0.45, 0.10], [0, 1, 0.03], [-0.32, 0.45, 0.10]], float) * 0.075
        self.m = 9
        self.leaves = []
        mat = painted("NP_DriftLeaf", "#d3a93a", scale=20, rim=0, toon=0, translucent=0.4)
        for i in range(self.m):
            o = G.mesh(f"drift_leaf_{i}", lv, np.array([[0, 1, 2, 3]]), mat, coll)
            self.leaves.append((o, r.uniform([0.6, 0.5, 2.0], [3.6, 6.5, 4.4]), r.uniform(0, 6, 4)))
        self.birds = []
        ink = flat("NP_Bird", "#5a4048")
        for i in range(birds):
            o = G.mesh(f"bird_{i}", np.array([[-.5, .1, .0], [-.24, .05, .11], [0, -.12, 0], [0, .12, 0], [.24, .05, .11], [.5, .1, .0]]) * 0.9, np.array([[0, 1, 3, 2], [2, 3, 4, 5]]), ink, coll)
            self.birds.append((o, np.array([i * 1.15 - 3 + r.uniform(-.3, .3), abs(i - birds / 2) * 0.9, r.uniform(-.5, .5) - abs(i - birds / 2) * 0.35]), r.uniform(0, 6.28)))

    def pose(self, t):
        q = self.p + 0.13 * np.sin(t * 0.55 + self.ph) + np.array([-0.07, 0, 0.03]) * t
        v, _, _ = G.scatter(self.sv, self.sf, q, self.sc * (0.7 + 0.3 * np.sin(t * 1.6 + self.ph[:, 0])), np.zeros(self.n))
        self.dust.data.vertices.foreach_set("co", v.astype(np.float32).ravel())
        self.dust.data.update()
        for o, p, ph in self.leaves:
            z = (p[2] - 0.42 * t - ph[3]) % 4.2 + 0.02
            o.location = (p[0] - 0.22 * t + 0.28 * math.sin(1.7 * t + ph[0]), p[1] + 0.15 * math.cos(1.3 * t + ph[1]), z)
            o.rotation_euler = (1.2 * math.sin(1.9 * t + ph[1]), 1.1 * math.cos(1.6 * t + ph[2]), ph[3] + 0.8 * t)
        for o, off, ph in self.birds:
            o.location = np.array([-9 + 0.75 * t, 44, 17.5]) + off * 1.3 + (0, 0, 0.15 * math.sin(t + ph))
            o.scale = (1.35, 1.35, 1.35 * (0.6 + 1.5 * math.sin(t * 7.5 + ph)))


def sway(objs, t):
    for i, e in enumerate(objs):
        e.rotation_euler.x = 0.012 * drift(t, 300 + i, 0.25)
        e.rotation_euler.y = 0.018 * drift(t, 320 + i, 0.22)


class Rain:
    """Slanted streaks that fall continuously, with small splashes on the ground."""

    def __init__(self, coll, seed=0, n=1500):
        r = np.random.default_rng(seed + 77)
        self.n, self.p, self.v = n, np.stack([r.uniform(-5, 5, n), r.uniform(-3.5, 13, n), r.uniform(0, 5, n)], -1), r.uniform(6.5, 9.0, n)
        self.len = r.uniform(0.10, 0.24, n)
        f = np.arange(n * 4).reshape(n, 4)
        self.o = G.mesh("rain", self._verts(0), f, flat("NP_Rain", "#dfe8ee", 0.55), coll, smooth=False)
        self.o.visible_shadow = False
        ring, rf = G.lathe([(0.7, 0.0), (1.0, 0.25), (1.05, 0.0)], 8)
        self.m, self.ring = 260, ring
        self.sp, self.sph = np.stack([r.uniform(-3, 3, self.m), r.uniform(-3, 8, self.m), np.full(self.m, 0.01)], -1), r.uniform(0, 1, self.m)
        self.rf = rf
        self.s = G.mesh("splash", *G.scatter(ring, rf, self.sp, np.full(self.m, 0.01), np.zeros(self.m))[:2], flat("NP_Splash", "#d9e2e8", 0.5), coll)
        self.s.visible_shadow = False

    def _verts(self, t):
        q = self.p.copy()
        q[:, 2] = (q[:, 2] - self.v * t) % 5.0
        d = np.stack([np.full(self.n, 0.10), np.full(self.n, 0.04), np.ones(self.n)], -1) * self.len[:, None]
        w = np.array([0.0016, 0, 0])
        return np.stack([q - w, q + w, q + d + w, q + d - w], 1).reshape(-1, 3)

    def pose(self, t):
        self.o.data.vertices.foreach_set("co", self._verts(t).astype(np.float32).ravel())
        self.o.data.update()
        k = (t * 3.1 + self.sph) % 1.0
        v = G.scatter(self.ring, self.rf, self.sp, np.stack([0.006 + 0.03 * k, 0.006 + 0.03 * k, 0.03 * k * (1 - k) + 0.0005], -1), np.zeros(self.m))[0]
        self.s.data.vertices.foreach_set("co", v.astype(np.float32).ravel())
        self.s.data.update()
