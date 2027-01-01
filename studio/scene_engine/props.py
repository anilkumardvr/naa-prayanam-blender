"""Animated props and atmosphere."""
from __future__ import annotations

import math

import numpy as np
from mathutils import Vector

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

    def hide(self, x=False, indoors=False):
        """Dust stays indoors; leaves and birds do not come in."""
        self.dust.hide_render = x
        for o, *_ in [*self.leaves, *self.birds]:
            o.hide_render = x or indoors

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


def _bat():
    blade = G.box((0, 0, 0.29), (0.052, 0.017, 0.27), 0.002, 1, 6)
    v = blade[0].copy()
    v[:, 1] -= 0.018 * np.clip(1 - np.abs(v[:, 0]) / 0.05, 0, 1) * (v[:, 1] < 0)
    return [((v, blade[1]), painted("NP_Willow", "#d9b27a", dark="#b98c55", light="#efd3a0", scale=9, stretch=(1, 1, 0.12), amount=0.6, rim=0.1)),
            (G.tube([(0, 0, 0.55), (0, 0, 0.60), (0, 0, 0.80)], [0.026, 0.0165, 0.0165], 10), painted("NP_Grip", "#8e2f2a", scale=40, stretch=(1, 1, 3), amount=0.6, rim=0.1))]


def _plate():
    steel = painted("NP_Steel", "#b9bfc4", dark="#8f979e", light="#e8edf0", scale=6, amount=0.3, gloss=0.45, rim=0.3, rough=0.28)
    rng = np.random.default_rng(3)
    a, r = rng.uniform(0, 6.28, 260), 0.062 * rng.random(260) ** 0.6
    grain = G.lathe([(0, 0.5), (0.25, 0.25), (0.25, -0.25), (0, -0.5)], 5)
    p = np.stack([r * np.cos(a) - 0.022, r * np.sin(a), 0.030 - 6 * r ** 2 + 0.006], -1)
    v, f, _ = G.scatter(grain[0], grain[1], p, np.full((260, 3), 0.017) * (0.6, 0.6, 1), rng.uniform(0, 6.28, 260), tilt=rng.uniform(0.6, 2.4, 260))
    bits = [(G.lathe([(0, 0.016), (0.013, 0.010), (0.016, 0), (0.010, -0.010), (0, -0.012)], 8)[0] * (1.15, 0.85, 1) + (0.066 + 0.018 * math.cos(q), 0.026 * math.sin(q * 1.7), 0.022), G.lathe([(0, 0.016), (0.013, 0.010), (0.016, 0), (0.010, -0.010), (0, -0.012)], 8)[1]) for q in range(5)]
    return [(G.lathe([(0, 0.004), (0.105, 0.004), (0.118, 0.022), (0.122, 0.023), (0.112, 0.0), (0, 0.0)], 34), steel), ((v, f), painted("NP_Rice", "#f6f0e2", scale=20, amount=0.15, rim=0.05, glow=0.05)),
            (G.join([(np.asarray(G.lathe([(0, 0.013), (0.038, 0.012), (0.042, 0.006)], 16)[0]) + (0.066, 0, 0), G.lathe([(0, 0.013), (0.038, 0.012), (0.042, 0.006)], 16)[1])]), painted("NP_Curry", "#a8391a", dark="#7c2410", light="#d9622a", scale=30, gloss=0.25, rim=0.05)),
            (G.join(bits), painted("NP_Chicken", "#b5552a", dark="#84341a", light="#dd8a48", scale=40, gloss=0.18, rim=0.05))]


def _ball_mesh(r):
    return G.lathe([(r * math.sin(a), r * math.cos(a)) for a in np.linspace(0, math.pi, 13)], 20)


def _badam():
    u = np.linspace(0, math.pi, 13)
    v, f = G.lathe([(0.021 * math.sin(a) ** 0.85 if 0 < a < 3.14 else 0, 0.033 * math.cos(a)) for a in u], 16)
    v = v * (1, 0.72, 1)
    return [((v, f), painted("NP_Badam", "#b7a23c", dark="#8d6a2a", light="#c9683a", scale=22, amount=0.75, rim=0.15))]


def _blanket():
    n, m = 40, 30
    x, y = np.meshgrid(np.linspace(-0.36, 0.36, n), np.linspace(-0.80, 0.16, m), indexing="ij")
    r = np.abs(x) / 0.17
    z = 0.155 * np.exp(-(r ** 3.2)) * np.interp(y, [-0.80, -0.62, -0.2, 0.05, 0.16], [0.55, 0.75, 0.90, 1.0, 0.62]) + 0.012 * np.sin(x * 26 + 5 * np.sin(y * 7)) + 0.008 * np.sin(y * 31 + x * 9)
    z = np.maximum(z, 0.004) - 0.10 * np.clip(np.abs(x) - 0.31, 0, 1)
    q = np.array([[i * m + j, (i + 1) * m + j, (i + 1) * m + j + 1, i * m + j + 1] for i in range(n - 1) for j in range(m - 1)])
    return [((np.stack([x, y, z], -1).reshape(-1, 3), q), painted("NP_Blanket", "#a24a3a", dark="#7c3430", light="#d58a4e", scale=11, stretch=(1, 0.12, 1), amount=0.8, toon=0.1, rim=0.12, translucent=0.1))]


MARBLES = {"marble_green": "#0f7a3c", "marble_blue": "#143fa8", "marble_red": "#b3160f", "marble_amber": "#d07a08"}


def guava():
    skin = painted("NP_Guava", "#a9c24a", dark="#6f9430", light="#e4e48a", scale=14, amount=0.7, rim=0.2, gloss=0.12, bump=(120, 0.35, 0.0015))
    body = G.lathe([(0, -0.036), (0.012, -0.040), (0.026, -0.034), (0.037, -0.014), (0.036, 0.006), (0.026, 0.028), (0.013, 0.042), (0, 0.045)], 18)
    crown = G.lathe([(0.004, -0.036), (0.013, -0.046), (0.010, -0.038)], 9)
    return [(body, skin), (crown, painted("NP_GuavaCrown", "#5e4a2c", scale=30, rim=0.1))]


MEND = dict(w=0.21, d=0.15, tear=0.062, done=0.018)  # half width, half depth, half length of the tear, and how far along it is sewn


def mend_height(x, y):
    """The saree lies over a lap: soft folds that calm down around the tear, and edges that fall away."""
    calm = 1 - np.exp(-((x / 0.085) ** 2 + (y / 0.050) ** 2))
    fold = 0.009 * np.sin(38 * x + 16 * y) + 0.006 * np.sin(61 * x - 22 * y + 1.3) + 0.004 * np.sin(70 * y + 20 * x)
    return fold * calm - 0.9 * np.maximum(np.abs(x) - 0.13, 0) ** 1.35 - 1.3 * np.maximum(-y - 0.075, 0) ** 1.2 - 2.2 * np.maximum(y - 0.035, 0) ** 1.15


def _mend():
    """A worn piece of Amma's saree with a tear that is half sewn up."""
    w, d, T = MEND["w"], MEND["d"], MEND["tear"]
    n, m = 90, 64
    U, V = np.meshgrid(np.linspace(-w, w, n), np.linspace(-d, d, m), indexing="ij")

    def sheet(U, V, lift=0.0):
        P = np.stack([U, V, mend_height(U, V) + lift], -1).reshape(-1, 3)
        a, b = U.shape
        return P, np.array([[i * b + j, (i + 1) * b + j, (i + 1) * b + j + 1, i * b + j + 1] for i in range(a - 1) for j in range(b - 1)])

    def line(pts, r):
        return G.tube([(x, y, float(mend_height(np.array(x), np.array(y))) + z) for x, y, z in pts], r, 6)

    cloth = painted("NP_MendSaree", "#c4742f", light="#d58a4a", scale=9, stretch=(3, 0.6, 1), amount=0.26, toon=0.12, rim=0.18, haze=False, bump=(620, 0.5, 0.0009))
    border = painted("NP_MendBorder", "#8a3a22", light="#c9913c", scale=40, stretch=(1, 4, 1), amount=0.55, toon=0.1, rim=0.15, haze=False, bump=(620, 0.5, 0.0008))
    dark = painted("NP_MendHole", "#4a1d12", scale=20, amount=0.2, toon=0, rim=0, haze=False)
    thread = painted("NP_MendThread", "#f1e2c0", scale=60, amount=0.2, toon=0.2, rim=0.2, haze=False)
    fray = painted("NP_MendFray", "#e0a468", scale=60, amount=0.3, toon=0.2, rim=0.2, haze=False)
    q = np.linspace(-1, 1, 41)
    mid = lambda x: 0.006 * np.sin(x * 38)
    gap = np.where(q * T < MEND["done"], 0.0007, 0.0007 + 0.0080 * np.sin(np.clip((q * T - MEND["done"]) / (T - MEND["done"]), 0, 1) * math.pi) ** 0.7)
    X = np.repeat((q * T)[:, None], 5, 1)
    hole = sheet(X, mid(X) + gap[:, None] * np.linspace(-1, 1, 5)[None], 0.0011)
    edge = sheet(*np.meshgrid(np.linspace(-w, w, n), np.linspace(-d, -d + 0.040, 10), indexing="ij"), 0.0012)
    sewn = []
    for i, x in enumerate(np.linspace(-T - 0.004, MEND["done"], 12)):
        k = 0.0068 + 0.0012 * math.sin(i * 2.3)
        y = float(mid(x))
        sewn.append(line([(x - 0.0018, y - k, 0.0008), (x - 0.0006, y - k * 0.4, 0.0026), (x + 0.0006, y + k * 0.4, 0.0026), (x + 0.0018, y + k, 0.0008)], 0.00085))
    loose = []
    for i, x in enumerate(np.linspace(MEND["done"] + 0.006, T - 0.004, 9)):
        g, s = float(np.interp(x, q * T, gap)), 1 if i % 2 else -1
        y = float(mid(x)) + s * g
        loose.append(line([(x, y + s * 0.001, 0.0014), (x + 0.001, y - s * g * 0.5, 0.0030), (x + 0.002 * math.sin(i), y - s * g * 0.9, 0.0036)], 0.00042))
    return [(sheet(U, V), cloth), (edge, border), (hole, dark), (G.join(sewn), thread), (G.join(loose), fray)]


def _needle():
    """The origin is the eye of the needle; the point is 42 mm below it."""
    steel = painted("NP_NeedleSteel", "#cdd3d8", dark="#a2aab1", light="#ffffff", scale=8, amount=0.3, gloss=0.6, rim=0.35, rough=0.2, haze=False)
    return [(G.tube([(0, 0, 0.003), (0, 0, 0), (0, 0, -0.028), (0, 0, -0.042)], [0.0007, 0.00125, 0.00105, 0.0002], 8), steel)]


def _tin(money=True):
    """The round spice box of an Andhra kitchen, open. Savings hide between the cups."""
    steel = painted("NP_Steel", "#b9bfc4", dark="#8f979e", light="#e8edf0", scale=6, amount=0.3, gloss=0.45, rim=0.3, rough=0.28)
    out = [(G.lathe([(0, 0.0), (0.108, 0.0), (0.112, 0.004), (0.112, 0.066), (0.115, 0.069), (0.110, 0.070), (0.108, 0.006), (0, 0.006)], 44), steel)]
    cup = G.lathe([(0, 0.008), (0.027, 0.008), (0.031, 0.046), (0.0325, 0.047), (0.029, 0.046), (0.026, 0.012), (0, 0.012)], 22)
    fill = G.lathe([(0, 0.039), (0.018, 0.037), (0.0285, 0.032)], 18)
    spice = ("#2b211c", "#d9a22e", "#b5452a", "#8a6a3a", "#c9b27a", "#5e4a2c")  # mustard, turmeric, chilli, cumin, dal, fenugreek
    for i, c in enumerate(spice):
        a = i * math.tau / 6 + 0.3
        q = np.array([0.073 * math.cos(a), 0.073 * math.sin(a), 0.0])
        out.append(((np.asarray(cup[0]) + q, cup[1]), steel))
        out.append(((np.asarray(fill[0]) + q, fill[1]), painted(f"NP_Spice{i}", c, scale=220, amount=0.8, toon=0.1, rim=0.05, bump=(420, 0.9, 0.0015))))
    if money:
        out += _money(0.014)
    return out


def _coin_mesh(r=0.0125):
    return G.lathe([(0, 0), (r * 0.94, 0), (r, 0.0006), (r, 0.0020), (r * 0.94, 0.0026), (r * 0.86, 0.0021), (0, 0.0021)], 24)


def _coin_paint():
    return painted("NP_Coin", "#c9ccc6", dark="#9a9d96", light="#f2f3ec", scale=60, amount=0.35, gloss=0.5, rim=0.3, rough=0.25)


def _money(z=0.0):
    """A few coins and two small folded notes: everything she has saved."""
    coins = []
    for x, y, k, t in ((0.006, -0.004, 0, 0.0), (-0.012, 0.010, 0, 0.1), (0.004, 0.014, 1, -0.15), (-0.006, -0.014, 1, 0.12), (0.015, 0.006, 2, 0.2), (-0.002, 0.002, 2, -0.1), (0.003, 0.004, 3, 0.15)):
        v, f = _coin_mesh(0.0115 + 0.001 * (k % 2))
        v = np.asarray(v).copy()
        v[:, 2] += v[:, 0] * t
        coins.append((v + (x, y, z + 0.0030 * k), f))
    note = []
    for i, a in enumerate((0.5, -0.7)):
        v, f = G.box((0, 0, 0), (0.021, 0.010, 0.0016), 0, 0, 4)
        R = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]])
        note.append((np.asarray(v) @ R.T + (0.010 * (1 - 2 * i), 0.013 * (2 * i - 1), z + 0.016 + 0.003 * i), f))
    return [(G.join(coins), _coin_paint()), (G.join(note), painted("NP_Note", "#b98f7a", dark="#8c6a5c", light="#dcc2ac", scale=70, amount=0.5, rim=0.1))]


def _pencil():
    """Lies along X. Red and black, as every school shop sold them."""
    red = painted("NP_PencilRed", "#b3262a", dark="#7c171c", scale=30, stretch=(0.2, 1, 1), amount=0.3, gloss=0.25, rim=0.2)
    wood = painted("NP_PencilWood", "#dcb483", scale=40, amount=0.3, rim=0.1)
    lead = painted("NP_PencilLead", "#26221f", scale=10, amount=0.1, rim=0)
    return [(G.tube([(-0.075, 0, 0), (0.055, 0, 0)], 0.0046, 6), red), (G.tube([(0.055, 0, 0), (0.070, 0, 0)], [0.0046, 0.0016], 6), wood), (G.tube([(0.070, 0, 0), (0.076, 0, 0)], [0.0016, 0.0003], 6), lead), (G.tube([(-0.078, 0, 0), (-0.068, 0, 0)], 0.0050, 6), lead)]


def _bag_prop():
    """The new bag, not worn. The origin is its top loop; the front looks towards the viewer."""
    from ..character_engine.body import make_bag

    d = make_bag()
    v = np.asarray(d["verts"], float) - (0, 0.14, 0.848)
    v[:, :2] *= -1
    strap = [G.tube([(m * 0.05, 0.045, -0.06), (m * 0.062, 0.075, -0.12), (m * 0.064, 0.072, -0.20), (m * 0.055, 0.045, -0.235)], 0.008, 8) for m in (1, -1)]
    blue = painted("NP_NewBag", "#2f6fb8", dark="#1f4f8c", light="#5b97d6", scale=10, amount=0.4, toon=0.3, rim=0.3, haze=False)
    brass = painted("NP_Buckle", "#d9b04a", scale=20, amount=0.2, gloss=0.4, rim=0.3)
    buckles = [G.box((m * 0.045, -0.066, -0.143), (0.0095, 0.0035, 0.012), 0.002, 0, 3) for m in (1, -1)]
    return [((v, d["faces"]), blue), (G.join(strap), painted("NP_NewStrap", "#1f4a80", scale=14, amount=0.3, rim=0.2)), (G.join(buckles), brass)]


def _peeta():
    """A low wooden seat, the height of a hand."""
    wood = painted("NP_Wood", "#6e4427", dark="#4a2b18", light="#94653d", scale=6, stretch=(1, 1, 0.15), amount=0.8, toon=0.2, rim=0.15)
    return [(G.join([G.box((0, 0, 0.100), (0.19, 0.145, 0.014), 0.005, 1, 5), G.box((-0.13, 0, 0.044), (0.016, 0.12, 0.044), 0.003, 2, 3), G.box((0.13, 0, 0.044), (0.016, 0.12, 0.044), 0.003, 3, 3)]), wood)]


def make(kind):
    """[(mesh, material)] with the origin where a hand holds it or where it rests on the ground."""
    if kind == "bat":
        return _bat()
    if kind == "ball":
        return [(_ball_mesh(0.033), painted("NP_TennisBall", "#c8d43c", dark="#9aa82c", light="#e8f07a", scale=60, amount=0.4, rim=0.2))]
    if kind == "stump":
        return [(G.tube([(0, 0, -0.06), (0, 0, 0), (0, 0, 0.58), (0, 0, 0.60)], [0.004, 0.015, 0.0145, 0.010], 10), painted("NP_Stump", "#b98a52", dark="#8c6336", scale=12, stretch=(1, 1, 0.2), amount=0.6, rim=0.15))]
    if kind == "ladle":
        steel = painted("NP_Steel", "#b9bfc4", dark="#8f979e", light="#e8edf0", scale=6, amount=0.3, gloss=0.45, rim=0.3, rough=0.28)
        return [(G.join([G.lathe([(0, 0), (0.026, 0.006), (0.034, 0.026), (0.031, 0.026), (0.022, 0.010), (0, 0.006)], 16), G.tube([(0.032, 0, 0.022), (0.030, 0, 0.12), (0.012, 0, 0.30)], [0.0045, 0.0042, 0.0055], 7)]), steel)]
    if kind == "plate":
        return _plate()
    if kind == "badam":
        return _badam()
    if kind == "blanket":
        return _blanket()
    if kind == "laddu":
        return [(_ball_mesh(0.042), painted("NP_Laddu", "#d9962e", dark="#a8641c", light="#f4c560", scale=70, amount=0.9, rim=0.2, bump=(260, 0.7, 0.003)))]
    if kind == "guava":
        return guava()
    if kind == "saree_mend":
        return _mend()
    if kind == "needle":
        return _needle()
    if kind in ("tin_money", "tin_empty"):
        return _tin(kind == "tin_money")
    if kind == "money":
        return _money()
    if kind == "coin":
        return [(_coin_mesh(), _coin_paint())]
    if kind == "pencil":
        return _pencil()
    if kind == "new_bag":
        return _bag_prop()
    if kind == "peeta":
        return _peeta()
    if kind == "basket":
        cane = painted("NP_Basket", "#b98a4c", dark="#7c5628", light="#dcb878", scale=30, stretch=(1, 1, 5), amount=0.9, rim=0.15, bump=(70, 0.9, 0.006))
        ring = [G.tube([(r * math.cos(a), r * math.sin(a), z) for a in [i * math.tau / 40 for i in range(41)]], 0.013, 7) for r, z in ((0.335, 0.200), (0.265, 0.012), (0.300, 0.105))]
        return [(G.join([G.lathe([(0, 0.012), (0.255, 0.012), (0.330, 0.200), (0.315, 0.200), (0.245, 0.030), (0, 0.030)], 40), *ring]), cane)]
    if kind in MARBLES:
        return [(_ball_mesh(0.0125), painted(f"NP_{kind}", MARBLES[kind], scale=90, stretch=(1, 0.3, 1), amount=0.45, gloss=0.12, rim=0.20, glow=0.10, rough=0.10, haze=False))]
    raise ValueError(f"unknown prop '{kind}'")


GRIP = {"bat": 0.70, "stump": 0.34, "ladle": 0.27}


class Prop:
    """Rests at, moves along or is held. `hold`: {character, side, until?}; afterwards it follows `path` between start and end."""

    def __init__(self, coll, spec, idx, name=""):
        import bpy

        self.spec, self.k = spec, spec.get("scale", 1.0)
        self.root = bpy.data.objects.new(f"prop_{name}{idx}", None)
        coll.objects.link(self.root)
        self.root.rotation_mode = "XYZ"
        self.parts = [G.mesh(f"prop_{name}{idx}_{i}", *m, mat, coll) for i, (m, mat) in enumerate(make(spec["kind"]))]
        for o in self.parts:
            o.parent = self.root
        self.thread = None
        if "thread_to" in spec:  # a thread from the needle's eye to the last stitch, one unit long along Z
            u = np.linspace(0, 1, 15)
            m = G.tube([(0.10 * math.sin(math.pi * x), 0.05 * math.sin(2 * math.pi * x), x) for x in u], 1.0, 6)
            self.thread = G.mesh(f"prop_{name}{idx}_thread", *m, painted("NP_MendThread", "#f1e2c0", scale=60, amount=0.2, toon=0.2, rim=0.2, haze=False), coll)

    def _pull(self, a, b, slack):
        """Redraw the thread from a to b. It hangs when loose and is straight when pulled."""
        u = np.linspace(0, 1, 15)[:, None]
        P = np.asarray(a)[None] * (1 - u) + np.asarray(b)[None] * u
        P[:, 2] -= slack * np.sin(math.pi * u[:, 0])
        P[:, 0] += 0.35 * slack * np.sin(2 * math.pi * u[:, 0])
        v, _ = G.tube([tuple(x) for x in P], 0.00075, 6)
        self.thread.data.vertices.foreach_set("co", np.asarray(v, np.float32).ravel())
        self.thread.data.update()

    def pose(self, t, dur, hands=None):
        s = self.spec
        h, held = s.get("hold"), False
        a, b = s.get("start", 0.0), s.get("end", dur)
        if h and h.get("since", -1) <= t < h.get("until", 1e9):
            p = np.asarray(hands[h["character"]][h.get("side", "R")]) + np.asarray(h.get("offset", (0, 0, 0)), float)
            held = True
        else:
            u = min(max((t - a) / max(b - a, 1e-6), 0), 1)
            p = _spline(s["path"], u if not s.get("ease_out") else 1 - (1 - u) ** 2)
        self.root.location = p
        T = s.get("turn")
        if T:  # [[time, x, y, z in degrees], ...]
            T = np.asarray(T, float)
            self.root.rotation_euler = [math.radians(float(np.interp(t, T[:, 0], T[:, i]))) for i in (1, 2, 3)]
        self.root.scale = (self.k,) * 3
        if held and s["kind"] in GRIP:  # hang it from where the hand closes, not from its base
            self.root.location = Vector(p) - self.root.rotation_euler.to_matrix() @ Vector((0, 0, GRIP[s["kind"]] * self.k))
        if self.thread:
            a, b = np.asarray(self.root.location, float), np.asarray(s["thread_to"], float)
            self._pull(a, b, max(0.0, 0.16 - float(np.linalg.norm(a - b))) * 0.30)

    def hide(self, x):
        for o in [*self.parts, *([self.thread] if self.thread else [])]:
            o.hide_render = x
