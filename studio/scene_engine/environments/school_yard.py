"""A small government primary school in Andhra Pradesh, early 2000s: one veranda, a painted name board, a dusty
playground and a big badam (Indian almond) tree. The yard is level; the school faces -Y at y = 9.

`school_gate` builds a larger, unfamiliar school behind a tall iron gate.
"""
from __future__ import annotations

import math

import numpy as np

from .. import geo as G
from ..materials import painted
from .common import block, dusty_ground, sign
from .village_lane import _far, _grass, _haystack, _palms, _pole, _tree


def _building(coll, rng, y=9.0, x0=-4.6, x1=4.6, floors=1, wash="#efe0ae", band="#8a3b2c", name="మండల ప్రాథమిక పాఠశాల", bays=5):
    lime = painted(f"NP_School{floors}", wash, light="#fbf2cf", scale=0.9, amount=0.55, toon=0.0, rim=0.05, bump=(9, 0.4, 0.010))
    low = painted(f"NP_SchoolBand{floors}", band, scale=1.6, amount=0.6, toon=0.0, rim=0.04, bump=(11, 0.4, 0.008))
    blue, dark = painted("NP_DoorBlue", "#3f8a94", dark="#2a6470", light="#6fb3b2", scale=5, stretch=(1, 1, 0.2), amount=0.7, toon=0.2, rim=0.1), painted("NP_Inside", "#2a1c18", amount=0.2, toon=0, rim=0)
    floor = painted("NP_Slab", "#a9a196", dark="#7d766c", light="#c6bfb2", scale=3, amount=0.6, toon=0, rim=0.05, bump=(18, 0.6, 0.008))
    xm, hx = (x0 + x1) / 2, (x1 - x0) / 2
    block(coll, "plinth", (xm, y - 0.2, 0.15), (hx + 0.15, 1.75, 0.15), floor, 0.006)
    for k in range(3):
        block(coll, "step", (xm, y - 2.05 - 0.22 * k, 0.125 - 0.05 * k), (0.9, 0.13, 0.125 - 0.05 * k), floor, 0.004, k)
    for fl in range(floors):
        z = 0.30 + 3.0 * fl
        block(coll, f"wall_{fl}", (xm, y + 1.6, z + 1.45), (hx, 2.0, 1.45), lime, 0.010, fl, 10)
        block(coll, f"band_{fl}", (xm, y - 0.405, z + 0.48), (hx, 0.010, 0.48), low, 0.0, fl, 8)
        block(coll, f"slab_{fl}", (xm, y - 0.1, z + 2.98), (hx + 0.28, 1.95, 0.085), lime, 0.006, 5 + fl, 8)
        block(coll, f"fascia_{fl}", (xm, y - 2.06, z + 2.98), (hx + 0.29, 0.015, 0.10), low, 0.0, 9 + fl, 6)
        for i in range(bays + 1):
            px = x0 + 0.12 + (x1 - x0 - 0.24) * i / bays
            block(coll, "pillar", (px, y - 1.78, z + 1.45), (0.115, 0.115, 1.45), lime, 0.004, i)
            block(coll, "pillar_low", (px, y - 1.78, z + 0.40), (0.122, 0.122, 0.40), low, 0.002, i)
            if fl and i < bays:
                q = x0 + 0.12 + (x1 - x0 - 0.24) * (i + 0.5) / bays
                block(coll, "rail", (q, y - 1.78, z + 0.9), ((x1 - x0) / bays / 2, 0.03, 0.03), low, 0)
                for g in np.linspace(-0.7, 0.7, 7):
                    block(coll, "baluster", (q + g, y - 1.78, z + 0.45), (0.018, 0.018, 0.45), low, 0, 0, 1)
        for i in range(bays):
            q = x0 + (x1 - x0) * (i + 0.5) / bays
            if i % 2 == (0 if floors > 1 else 1):  # doors
                block(coll, "door_void", (q, y - 0.42, z + 1.05), (0.42, 0.012, 1.05), dark, 0)
                for s in (1, -1):
                    block(coll, "door", (q + s * 0.60, y - 0.52, z + 1.04), (0.20, 0.020, 1.00), blue, 0.003, i)
                block(coll, "lintel", (q, y - 0.44, z + 2.16), (0.52, 0.04, 0.05), low, 0)
            else:
                block(coll, "window_void", (q, y - 0.42, z + 1.45), (0.52, 0.012, 0.48), dark, 0)
                for g in np.linspace(-0.45, 0.45, 8):
                    G.mesh("bar", *G.tube([(q + g, y - 0.45, z + 0.97), (q + g, y - 0.45, z + 1.93)], 0.012, 6), blue, coll)
                for g in (-0.54, 0, 0.54):
                    block(coll, "win_v", (q + g, y - 0.45, z + 1.45), (0.03, 0.03, 0.52), blue, 0)
                for g in (-0.50, 0.50):
                    block(coll, "win_h", (q, y - 0.45, z + 1.45 + g), (0.56, 0.035, 0.035), blue, 0)
    if name:
        sign(coll, "school_board", name, (xm, y - 2.10, 0.30 + 3.0 * floors - 0.42), 3.4 if floors == 1 else 4.4, 0.50 if floors == 1 else 0.62)
    if floors == 1:  # a bench and a chalkboard left out on the veranda
        wood, slate = painted("NP_Wood", "#6e4427"), painted("NP_Slate", "#2c3a35", dark="#22302b", light="#56665e", scale=2.2, amount=0.55, toon=0, rim=0.03)
        block(coll, "bench", (-2.55, y - 1.25, 0.72), (0.72, 0.15, 0.022), wood, 0.004)
        for s in (-1, 1):
            block(coll, "bench_leg", (-2.55 + s * 0.6, y - 1.25, 0.50), (0.03, 0.13, 0.20), wood, 0.002)
        block(coll, "blackboard", (2.75, y - 0.47, 1.62), (0.78, 0.02, 0.46), slate, 0)
        for a, b in (((2.75, 2.11), (0.82, 0.03)), ((2.75, 1.13), (0.82, 0.03)), ((1.95, 1.62), (0.03, 0.50)), ((3.55, 1.62), (0.03, 0.50))):
            block(coll, "board_frame", (a[0], y - 0.49, a[1]), (b[0], 0.03, b[1]), wood, 0.002)


def _badam(coll, rng, base=(3.0, 4.6, 0)):
    """Indian almond: a straight trunk with tiers of level branches and big, paddle-shaped leaves, some turning red."""
    bark = painted("NP_Bark", "#7a5a42", dark="#4c3427", light="#a88058", scale=5, stretch=(1, 1, 0.25), amount=0.8, toon=0.2, rim=0.15)
    b = np.asarray(base, float)
    parts, tips = [G.tube([b + (0, 0, -0.1), b + (0.03, 0, 0.9), b + (-0.02, 0.03, 2.4), b + (0.03, 0, 4.0), b + (0, 0, 5.6)], [0.27, 0.205, 0.165, 0.115, 0.035], 16)], []
    for k in range(8):
        a = k * 0.785 + 0.2
        parts.append(G.tube([b + (0, 0, 0.45), b + (math.cos(a) * 0.25, math.sin(a) * 0.25, 0.12), b + (math.cos(a) * 0.55, math.sin(a) * 0.55, -0.05)], [0.12, 0.10, 0.03], 8))
    for z, R, n in ((2.35, 3.0, 7), (3.25, 2.5, 6), (4.15, 1.85, 6), (4.95, 1.15, 5)):
        for i in range(n):
            a, L = i * 6.283 / n + z * 1.7 + rng.uniform(-0.2, 0.2), R * rng.uniform(0.85, 1.1)
            u = np.linspace(0, 1, 7)
            d = np.array([math.cos(a), math.sin(a), 0])
            P = b + d * (L * u)[:, None] + np.stack([0.10 * np.sin(u * 4 + i), 0.10 * np.cos(u * 3 + i) - 0.10, z + 0.35 * np.sin(u * 2.2) - 0.05 * u ** 2], -1)
            parts.append(G.tube(P, np.linspace(0.065, 0.016, 7) * (R / 3) ** 0.5, 7))
            for q in range(2, 7):
                tips.append(P[q])
                if q > 2:
                    s = np.cross(d, (0, 0, 1)) * rng.choice([-1, 1]) * rng.uniform(0.35, 0.7) * L / 3
                    e = P[q] + s + d * 0.2 + (0, 0, 0.08)
                    parts.append(G.tube([P[q], (P[q] + e) / 2 + (0, 0, 0.05), e], [0.020, 0.014, 0.008], 5))
                    tips.append(e)
    G.mesh("badam_wood", *G.join(parts), bark, coll)
    T = np.array(tips)
    per = 74
    n = len(T) * per
    a = rng.uniform(0, 6.283, n)
    r = rng.uniform(0.02, 0.34, n)
    p = np.repeat(T, per, 0) + np.stack([np.cos(a) * r, np.sin(a) * r, rng.normal(0.03, 0.07, n)], -1)
    leaf = np.array([[0, 0, 0], [0.16, 0.42, 0.05], [0.24, 0.74, 0.05], [0, 1.0, -0.03], [-0.24, 0.74, 0.05], [-0.16, 0.42, 0.05]], float)
    v, f, _ = G.scatter(leaf, np.array([[0, 1, 4, 5], [1, 2, 3, 4]]), p, rng.uniform(0.13, 0.23, n), a - math.pi / 2, tilt=rng.uniform(-0.45, 0.55, n))
    c = G.tone(rng, n, 0.25, 0.10) * (0.72 + 0.35 * np.clip((p[:, 2] - np.repeat(T[:, 2], per)) / 0.15, -1, 1))[:, None]
    red = rng.random(n) < 0.035
    c[red] = np.array([2.6, 0.55, 0.35]) * rng.uniform(0.7, 1.1, (int(red.sum()), 1))
    G.mesh("badam_leaves", v, f, painted("NP_BadamLeaf", "#6b9640", dark="#466f2e", light="#b3b950", scale=0.9, toon=0.0, rim=0, translucent=0.42, use_attr=True), coll, np.repeat(c, 6, 0))
    # fallen leaves and fruit
    n = 210
    a, r = rng.uniform(0, 6.283, n), 2.9 * rng.random(n) ** 0.7
    p = np.stack([b[0] + np.cos(a) * r, b[1] + np.sin(a) * r, np.full(n, 0.010)], -1)
    c = np.array([[1.0, 0.75, 0.40], [1.25, 0.42, 0.25], [0.75, 0.62, 0.42], [0.7, 0.95, 0.35]])[rng.integers(0, 4, n)] * rng.uniform(0.7, 1.15, (n, 1))
    v, f, c = G.scatter(leaf, np.array([[0, 1, 4, 5], [1, 2, 3, 4]]), p, rng.uniform(0.12, 0.20, n), rng.uniform(0, 6.283, n), tilt=rng.normal(0, 0.10, n), col=c)
    G.mesh("badam_fallen", v, f, painted("NP_FallenBadam", "#c08a3c", scale=6, rim=0, toon=0, use_attr=True), coll, c)
    n = 46
    a, r = rng.uniform(0, 6.283, n), 0.5 + 2.1 * rng.random(n)
    p = np.stack([b[0] + np.cos(a) * r, b[1] + np.sin(a) * r, np.full(n, 0.016)], -1)
    fv, ff = G.lathe([(0.021 * math.sin(q) ** 0.85 if 0 < q < 3.14 else 0, 0.033 * math.cos(q)) for q in np.linspace(0, math.pi, 9)], 10)
    c = np.array([[0.75, 1.05, 0.5], [1.1, 0.95, 0.5], [1.15, 0.55, 0.4]])[rng.integers(0, 3, n)]
    v, f, c = G.scatter(fv, ff, p, np.ones(n), rng.uniform(0, 6.283, n), tilt=np.full(n, 1.5), col=c)
    G.mesh("badam_fruit", v, f, painted("NP_BadamFruit", "#b7a23c", scale=22, amount=0.4, rim=0.12, use_attr=True), coll, c)


def _wall(coll, rng, y0=-7.0, y1=11.0, x=6.4):
    m, cap = painted("NP_MudWall", "#c9a27a", dark="#a27c58", light="#e2c49a", scale=1.6, amount=0.70, toon=0.0, rim=0.04, bump=(8, 0.75, 0.020)), painted("NP_WallCap", "#a35f3c", scale=2.5, amount=0.6, toon=0.1, rim=0.1)
    for s in (-1, 1):
        for i in range(9):
            a = y0 + (y1 - y0) * (i + 0.5) / 9
            block(coll, "wall", (s * x, a, 0.55), (0.11, (y1 - y0) / 18 + 0.01, 0.55), m, 0.02, i, 8)
            block(coll, "wall_cap", (s * x, a, 1.13), (0.16, (y1 - y0) / 18 + 0.01, 0.04), cap, 0.012, i + 9, 6)


def roadside(coll, rng):
    """Trees, huts and hills on the -Y side, for shots that look back from the school."""
    _tree(coll, rng, (-3.9, -9.4, 0), 5.0, "road_tree")
    thatch, hut = painted("NP_Thatch", "#b99557", dark="#8a6a3a", light="#dcc07e", scale=3, stretch=(3, 3, 0.4), amount=0.8, toon=0.1, rim=0.1), painted("NP_HutWall", "#cf9466", dark="#ad7450", light="#e8b98a", scale=1.2, amount=0.5, toon=0.1, rim=0)
    for x, y, s in ((3.6, -11.5, 1.25), (-0.6, -15.5, 1.3), (7.2, -14.0, 1.2)):
        for pr, m in (([(1.35, 0), (1.35, 1.35)], hut), ([(1.95, 0.98), (1.98, 1.08), (1.35, 1.75), (0.7, 2.45), (0.12, 3.0), (0, 3.05)], thatch)):
            v, f = G.lathe(pr, 36)
            G.mesh("hut", v * s + (x, y, 0), f, m, coll)
    _haystack(coll, rng, 0.9, -11.0, 0.8)
    for k, (y, h, c) in enumerate(((-60, 5, "#8f9a78"), (-90, 10, "#9d9c94"))):
        xs = np.linspace(-90, 90, 120)
        z = h * (0.6 + 0.4 * np.sin(xs * 0.05 + k * 2) * np.cos(xs * 0.023))
        v = np.concatenate([np.stack([xs, np.full(120, y), np.full(120, -2.0)], -1), np.stack([xs, np.full(120, y), z], -1)])
        G.mesh(f"back_hill_{k}", v, np.array([[i + 1, i, 120 + i, 121 + i] for i in range(119)]), painted(f"NP_Hill{k}", c, scale=0.06, amount=0.35, toon=0, rim=0), coll)


def build(coll, params):
    rng = np.random.default_rng(params.get("seed", 11))
    grass = lambda X, Y: 0.9 * np.clip((np.abs(X) - 5.0 - 0.4 * np.sin(Y * 1.3)) / 0.9, 0, 1) + np.clip((Y - 13) / 2, 0, 1)
    dusty_ground(coll, rng, grass=grass)
    _building(coll, rng)
    _badam(coll, rng)
    _wall(coll, rng)
    for s in (-1, 1):  # the road side of the yard, seen when the camera turns round
        for i in range(3):
            block(coll, "front_wall", (s * (2.1 + 1.45 * (i + 0.5)), -6.6, 0.50), (0.735, 0.11, 0.50), painted("NP_MudWall", "#c9a27a"), 0.02, i, 8)
            block(coll, "front_cap", (s * (2.1 + 1.45 * (i + 0.5)), -6.6, 1.03), (0.735, 0.16, 0.04), painted("NP_WallCap", "#a35f3c"), 0.012, i, 6)
    roadside(coll, rng)
    _far(coll, rng)
    palms = _palms(coll, rng, [(1.9, -10.2, 1.0, 1.0), (-7.0, -12.5, 1.1, 2.2), (6.2, -9.0, 1.05, 0.2), (-5.6, 12.5, 1.05, 2.9), (5.7, 13.5, 1.15, 0.4), (-7.8, 6.5, 1.0, 1.2)])
    _pole(coll, 6.9, 5.0, 7.2, 24)
    n = 520
    gx, gy = rng.choice([-1, 1], n) * rng.uniform(5.3, 6.25, n), rng.uniform(-5, 11, n)
    _grass(coll, rng, "grass_edge", np.stack([gx, gy, np.zeros(n)], -1), 0.06, 0.20)
    iron = painted("NP_Iron", "#4f6d63", dark="#6b4a35", light="#7f978a", scale=9, amount=0.75, toon=0.1, rim=0.2)
    G.mesh("flag_pole", *G.tube([(-3.4, 5.6, 0), (-3.4, 5.6, 5.2)], [0.032, 0.022], 8), iron, coll)
    for k in range(3):
        v, f = G.lathe([(0.55 - 0.16 * k, 0), (0.55 - 0.16 * k, 0.13), (0, 0.13)], 24)
        G.mesh("flag_base", v + (-3.4, 5.6, 0.13 * k), f, painted("NP_Limewash", "#e6ddc8"), coll)
    bell = painted("NP_Brass", "#c99a35", light="#ffe08a", scale=5, amount=0.4, gloss=0.35, rim=0.4)
    G.mesh("bell", *G.lathe([(0.0, 0.20), (0.05, 0.19), (0.075, 0.10), (0.115, 0.0), (0.095, 0.0), (0.0, 0.12)], 20), bell, coll).location = (0.92, 7.16, 2.55)
    return {"sway": palms}
