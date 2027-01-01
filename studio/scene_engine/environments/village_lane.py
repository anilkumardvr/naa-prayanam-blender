"""A Telugu village lane: tiled-roof house with arugu (veranda), muggu, compound wall, neem tree,
coconut palms, distant gopuram and hills. All geometry is original and generated here.

The lane runs along Y. House on -X, wall and tree on +X.
"""
from __future__ import annotations

import math

import bpy
import numpy as np

from .. import geo as G
from ..materials import flat, painted


def ground_z(x, y):
    lane = np.exp(-(np.asarray(x) / 1.7) ** 4)
    bumps = 0.05 * np.sin(x * 1.3 + 0.7) * np.sin(y * 0.9) + 0.03 * np.sin(x * 2.9 + y * 1.7)
    ruts = -0.018 * (np.exp(-((np.abs(x + 0.05) - 0.72) / 0.16) ** 2)) * (0.7 + 0.3 * np.sin(y * 2.1))
    return bumps * (1 - lane) + ruts + 0.05 * (1 - lane)


def _ground(coll, rng):
    xs = np.concatenate([np.linspace(-30, -4, 28)[:-1], np.linspace(-4, 4, 130), np.linspace(4, 30, 28)[1:]])
    ys = np.concatenate([np.linspace(-9, 12, 260), np.linspace(12, 90, 80)[1:]])
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    Z = ground_z(X, Y) + rng.normal(0, 0.0022, X.shape)
    v = np.stack([X, Y, Z], -1).reshape(-1, 3)
    a, b = X.shape
    i, j = np.meshgrid(np.arange(a - 1), np.arange(b - 1), indexing="ij")
    q = (i * b + j).ravel()
    f = np.stack([q, q + b, q + b + 1, q + 1], -1)
    edge = 1.55 + 0.35 * np.sin(Y * 0.8) + 0.22 * np.sin(Y * 2.3 + X)
    k = np.clip((np.abs(X) - edge) / 0.7, 0, 1)
    k = np.where(X < -1.4, k * 0.25 * (Y < 8) + k * (Y >= 8), k)
    dirt, grass = np.array([1.0, 1.0, 1.0]), np.array([0.42, 0.72, 0.38])
    c = dirt + (grass - dirt) * k[..., None]
    wet = np.exp(-((np.abs(X + 0.05) - 0.72) / 0.2) ** 2)[..., None] * 0.18
    c = c * (1 - wet)
    G.mesh("ground", v, f, painted("NP_Dirt", "#b98a5c", dark="#8f6643", light="#d3aa7a", scale=1.5, amount=0.42, toon=0.0, rim=0.0, use_attr=True, bump=(26, 0.55, 0.010)), coll, c.reshape(-1, 3))
    # pebbles
    pv, pf = G.lathe([(0.0, 0.6), (0.6, 0.45), (1.0, 0.0), (0.7, -0.3)], 7)
    n = 1500
    p = np.stack([rng.choice([-1, 1], n) * rng.beta(2.4, 1.6, n) * 2.2, rng.uniform(-4, 14, n), np.zeros(n)], -1)  # stones gather away from the wheel tracks
    p[:, 2] = ground_z(p[:, 0], p[:, 1])
    s = rng.uniform(0.004, 0.020, (n, 1)) * rng.uniform(0.7, 1.3, (n, 3)) * np.array([1, 1, 0.7])
    v, f, c = G.scatter(pv, pf, p, s, rng.uniform(0, 6, n), col=G.tone(rng, n))
    G.mesh("pebbles", v, f, painted("NP_Pebble", "#b08c6a", scale=8, toon=0.2, rim=0, use_attr=True), coll, c)


def _blade(n=4, w=0.09, bend=0.45):
    t = np.linspace(0, 1, n)
    ww = w * (1 - t ** 1.6) + 0.004
    v = np.concatenate([np.stack([-ww, -bend * t ** 2, t - 0.18 * t ** 3], -1), np.stack([ww, -bend * t ** 2, t - 0.18 * t ** 3], -1)])
    return v, np.array([[i, n + i, n + i + 1, i + 1] for i in range(n - 1)])


def _grass(coll, rng, name, pos, hmin, hmax, blades=11, color="#7f9a3c"):
    bv, bf = _blade()
    n = len(pos) * blades
    p = np.repeat(pos, blades, 0) + np.concatenate([rng.normal(0, 0.035, (n, 2)), np.zeros((n, 1))], 1)
    h = rng.uniform(hmin, hmax, n)
    s = np.stack([h * rng.uniform(0.5, 0.9, n), h * rng.uniform(0.5, 1.6, n), h], -1)
    v, f, c = G.scatter(bv, bf, p, s, rng.uniform(0, 6.283, n), col=G.tone(rng, n, 0.35, 0.18))
    grad = np.tile(np.concatenate([np.linspace(0.55, 1.25, 4)] * 2), n)[:, None]
    return G.mesh(name, v, f, painted("NP_Grass", color, dark="#56752c", light="#b9bf5a", scale=1.5, toon=0.0, rim=0, translucent=0.35, use_attr=True), coll, c * grad)


def _leaves(rng, centers, radii, per, size, flat_=0.75):
    """Leaf cards in clumps, denser near the clump surface, shaded darker inside."""
    n = len(centers) * per
    d = rng.normal(size=(n, 3))
    d /= np.linalg.norm(d, axis=1)[:, None]
    r = rng.uniform(0.35, 1, n) ** 0.5
    p = np.repeat(centers, per, 0) + d * (r * np.repeat(radii, per))[:, None] * np.array([1, 1, flat_])
    bv = np.array([[0, 0, 0], [0.32, 0.45, 0.06], [0, 1, 0], [-0.32, 0.45, 0.06]], float)
    s = rng.uniform(0.6, 1.3, n) * size
    v, f, _ = G.scatter(bv, np.array([[0, 1, 2, 3]]), p, s, rng.uniform(0, 6.283, n), tilt=rng.uniform(-1.0, 0.9, n))
    lum = 0.62 + 0.42 * r + 0.28 * d[:, 2]
    c = G.tone(rng, n, 0.22, 0.12) * lum[:, None]
    return v, f, np.repeat(c, 4, 0)


def _tree(coll, rng, base, height=5.0, name="neem"):
    parts, tips = [], []

    def grow(p, d, L, r, depth):
        n = 7
        P = [np.array(p, float)]
        for _ in range(n - 1):
            d = d + rng.normal(0, 0.13, 3) + np.array([0, 0, 0.03])
            d /= np.linalg.norm(d)
            P.append(P[-1] + d * L / (n - 1))
        parts.append(G.tube(P, np.linspace(r, r * 0.62, n), 12 if depth < 2 else 6))
        if depth >= 3:
            tips.append(P[-1])
            return
        for k in range(3 if depth < 2 else 2):
            a = rng.uniform(0, 6.28)
            e = d * 0.75 + np.array([math.cos(a), math.sin(a), rng.uniform(0.0, 0.5)]) * 0.75
            grow(P[-1 - (k % 2)], e / np.linalg.norm(e), L * rng.uniform(0.62, 0.8), r * 0.58, depth + 1)
        if depth >= 2:
            tips.append(P[-1])

    grow(np.array(base) + (0, 0, -0.1), np.array([-0.10, -0.03, 1.0]), height * 0.40, 0.20, 0)
    for k in range(6):  # root flare
        a = k * 1.05 + 0.3
        q = np.array(base, float)
        parts.append(G.tube([q + (0, 0, 0.38), q + (math.cos(a) * 0.20, math.sin(a) * 0.20, 0.12), q + (math.cos(a) * 0.46, math.sin(a) * 0.46, -0.05)], [0.10, 0.08, 0.03], 8))
    v, f = G.join(parts)
    G.mesh(name + "_wood", v, f, painted("NP_Bark", "#7a5a42", dark="#4c3427", light="#a88058", scale=5, stretch=(1, 1, 0.25), amount=0.8, toon=0.2, rim=0.15), coll)
    tips = np.array(tips)
    v, f, c = _leaves(rng, tips, rng.uniform(0.50, 0.92, len(tips)), 1150, 0.074)
    G.mesh(name + "_leaves", v, f, painted("NP_Leaf", "#6f9440", dark="#48702f", light="#b9b84c", scale=0.9, toon=0.0, rim=0, translucent=0.42, use_attr=True), coll, c)


def _palm_meshes(rng):
    t = np.linspace(0, 1, 26)
    P = np.stack([0.9 * t ** 2.1, 0.1 * np.sin(t * 3), 6.4 * t], -1)
    r = 0.15 - 0.075 * t + 0.10 * np.exp(-t * 14)
    r = r * (1 + 0.07 * (np.arange(26) % 2))
    trunk = G.tube(P, r, 12)
    V, F, C, k = [], [], [], 0
    top = P[-1]
    for i in range(19):
        a = i * 2.399 + rng.uniform(-0.2, 0.2)
        lift = np.interp(i, [0, 18], [1.15, -0.45]) + rng.uniform(-0.1, 0.1)
        s = np.linspace(0, 1, 24)
        L = rng.uniform(2.1, 2.7)
        h = np.stack([s * L * math.cos(lift * 0.7), np.zeros(24), L * (math.sin(lift * 0.8) * s - (0.62 + 0.25 * max(lift, 0)) * s ** 2.2)], -1)
        R = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]])
        rib, rf = G.tube(h, np.linspace(0.028, 0.004, 24), 5)
        V.append(rib @ R.T + top); F.append(rf + k); C.append(np.full((len(rib), 3), 1.1)); k += len(rib)
        for side in (1, -1):
            for q in range(2, 24):
                for sub in (0, 0.5):
                    if q == 23 and sub:
                        continue
                    b = h[q] * (1 - sub) + h[min(q + 1, 23)] * sub
                    ll = 0.62 * math.sin(math.pi * min(0.12 + 0.86 * s[q], 1)) ** 0.7 + 0.05
                    d = np.array([0.55, side * 0.95, -0.30 - 0.35 * s[q]])
                    d /= np.linalg.norm(d)
                    m = b + d * ll * 0.55 + (0, 0, 0.02)
                    e = b + d * ll + (0, 0, -0.16 * ll)
                    w = np.array([0.021, 0, 0.004])
                    V.append(np.array([b - w * 0.6, b + w * 0.6, m + w, e, e, m - w]) @ R.T + top)
                    F.append(np.array([[0, 1, 2, 5], [5, 2, 3, 4]]) + k)
                    C.append(np.repeat(G.tone(rng, 1, 0.22, 0.12), 6, 0)); k += 6
    fr = np.concatenate(V), np.concatenate(F), np.concatenate(C)
    nuts = G.join([(np.array(G.lathe([(0.0, 0.13), (0.08, 0.09), (0.105, 0.0), (0.075, -0.1), (0.0, -0.13)], 10)[0]) + top + (0.2 * math.cos(a), 0.2 * math.sin(a), -0.18),
                    G.lathe([(0.0, 0.13), (0.08, 0.09), (0.105, 0.0), (0.075, -0.1), (0.0, -0.13)], 10)[1]) for a in np.linspace(0, 5.4, 6)])
    return trunk, fr, nuts


def _palms(coll, rng, spots):
    trunk, fr, nuts = _palm_meshes(rng)
    mt = painted("NP_PalmTrunk", "#8c7158", dark="#5e4838", light="#b79873", scale=3, stretch=(1, 1, 4), amount=0.7, toon=0.2, rim=0.2)
    mf = painted("NP_Palm", "#6f9138", dark="#456b2c", light="#c2b94e", scale=0.8, toon=0.0, rim=0, translucent=0.38, use_attr=True)
    mn = painted("NP_Coconut", "#8c8a38", scale=4, rim=0.1)
    a = G.mesh("palm_trunk", *trunk, mt, coll)
    b = G.mesh("palm_fronds", fr[0], fr[1], mf, coll, fr[2])
    c = G.mesh("palm_nuts", *nuts, mn, coll)
    out = []
    for i, (x, y, s, yaw) in enumerate(spots):
        e = bpy.data.objects.new(f"palm_{i}", None)
        coll.objects.link(e)
        e.location, e.scale, e.rotation_euler = (x, y, float(ground_z(x, y)) - 0.05), (s, s, s), (0, 0, yaw)
        for o in (a, b, c):
            q = o if i == 0 else bpy.data.objects.new(f"{o.name}_{i}", o.data)
            if i:
                coll.objects.link(q)
            q.parent = e
        out.append(e)
    return out


def _tile_roof(coll, rng, name, x_eave, x_ridge, y0, y1, z_eave, z_ridge, mat):
    """Country clay tiles laid course by course, each slightly off true."""
    a = np.linspace(-1.35, 1.35, 7)
    prof = np.stack([np.sin(a) * 0.082, np.cos(a) * 0.072 - 0.03], -1)
    v0 = np.concatenate([np.stack([prof[:, 0] * w, np.full(7, y), prof[:, 1]], -1) for y, w in ((0.0, 1.10), (0.36, 0.88))])
    base = np.concatenate([v0, v0 * 1.0 - (0, 0, 0.013)])
    f = [[i, i + 1, 7 + i + 1, 7 + i] for i in range(6)] + [[14 + i, 14 + 7 + i, 14 + 7 + i + 1, 14 + i + 1] for i in range(6)] + [[i, 14 + i, 14 + i + 1, i + 1] for i in range(6)]
    L = math.hypot(x_ridge - x_eave, z_ridge - z_eave)
    rows, cols = int(L / 0.27), int((y1 - y0) / 0.158)
    r, c = np.meshgrid(np.arange(rows), np.arange(cols), indexing="ij")
    r, c = r.ravel(), c.ravel()
    n = len(r)
    u = r / rows
    sag = -0.05 * np.sin(np.pi * u) - 0.05 * np.sin(np.pi * c / cols)
    p = np.stack([x_eave + (x_ridge - x_eave) * u, y0 + (c + 0.5) * 0.158 + rng.normal(0, 0.006, n), z_eave + (z_ridge - z_eave) * u + sag + rng.normal(0, 0.005, n)], -1)
    slope = math.atan2(z_ridge - z_eave, abs(x_ridge - x_eave))
    yaw = (math.pi / 2 if x_ridge < x_eave else -math.pi / 2) + rng.normal(0, 0.035, n)
    v, ff, col = G.scatter(base, np.array(f), p, np.ones(n), yaw, tilt=np.full(n, slope) - 0.05 + rng.normal(0, 0.015, n), col=G.tone(rng, n, 0.30, 0.10))
    G.mesh(name, v, ff, mat, coll, col)


def _muggu(coll, cx, cy, R=0.62):
    """Original kolam: two interlaced looping curves, a dot grid and a petal rim."""
    m = painted("NP_Muggu", "#fbf4e6", amount=0.12, toon=0, rim=0, glow=0.10)
    parts = []

    def ribbon(P, w=0.011):
        P = np.asarray(P)
        T = np.roll(P, -1, 0) - np.roll(P, 1, 0)
        T /= np.linalg.norm(T, axis=1)[:, None] + 1e-9
        N = np.stack([-T[:, 1], T[:, 0]], -1) * w
        k = len(P)
        q = np.concatenate([P - N, P + N])
        z = ground_z(q[:, 0] + cx, q[:, 1] + cy) + 0.007
        parts.append((np.concatenate([q + (cx, cy), z[:, None]], 1), np.array([[i, (i + 1) % k, k + (i + 1) % k, k + i] for i in range(k)])))

    t = np.linspace(0, 2 * math.pi, 361)[:-1]
    for ph in (0, math.pi / 8):
        r = R * (0.56 + 0.24 * np.cos(8 * t + ph * 8))
        ribbon(np.stack([r * np.cos(t), r * np.sin(t)], -1))
    r = R * (0.24 + 0.10 * np.cos(4 * t))
    ribbon(np.stack([r * np.cos(t), r * np.sin(t)], -1))
    r = R * (0.96 + 0.07 * np.abs(np.sin(8 * t)))
    ribbon(np.stack([r * np.cos(t), r * np.sin(t)], -1), 0.013)
    d = np.linspace(0, 2 * math.pi, 9)[:-1]
    for rr, off, w in ((0.52, 0, 0.016), (0.88, math.pi / 8, 0.018), (0.0, 0, 0.03)):
        for a in d + off:
            c = np.array([math.cos(a), math.sin(a)]) * R * rr
            s = np.linspace(0, 2 * math.pi, 11)[:-1]
            ribbon(c + 0.5 * w * np.stack([np.cos(s), np.sin(s)], -1), 0.5 * w)
    G.mesh("muggu", *G.join(parts), m, coll)


def _house(coll, rng, x=-2.35, y0=0.6, y1=6.6):
    """Front faces +X (the lane). x = front edge of the arugu."""
    lime = painted("NP_Limewash", "#e6ddc8", dark="#c2b193", light="#f7f0df", scale=1.3, amount=0.60, toon=0.0, rim=0.05, bump=(9, 0.45, 0.012))
    ochre = painted("NP_Ochre", "#a8472c", dark="#823322", light="#c0603c", scale=2.2, amount=0.65, toon=0.0, rim=0.04, bump=(11, 0.45, 0.010))
    blue = painted("NP_DoorBlue", "#3f8a94", dark="#2a6470", light="#6fb3b2", scale=5, stretch=(1, 1, 0.2), amount=0.7, toon=0.2, rim=0.1)
    wood = painted("NP_Wood", "#6e4427", dark="#4a2b18", light="#94653d", scale=6, stretch=(1, 1, 0.15), amount=0.8, toon=0.2, rim=0.15)
    clay = painted("NP_Tile", "#bf6238", dark="#8d4128", light="#e08d55", scale=2.0, amount=0.6, toon=0.2, rim=0.12, use_attr=True)
    dark = painted("NP_Inside", "#2a1c18", amount=0.2, toon=0, rim=0)
    ym, wx = (y0 + y1) / 2, x - 1.15
    w = lambda c, h, m, n, s=0, wob=0.012: G.mesh(n, *G.box(c, h, wob, s, 8), m, coll)
    w((x - 0.62, ym, 0.17), (0.64, (y1 - y0) / 2, 0.24), lime, "arugu")
    w((x - 0.60, ym, 0.425), (0.66, (y1 - y0) / 2 + 0.03, 0.03), ochre, "arugu_edge")
    w((x + 0.17, ym - 0.35, 0.08), (0.20, 0.55, 0.10), ochre, "step")
    w((wx - 1.1, ym, 1.35), (1.1, (y1 - y0) / 2 - 0.05, 1.20), lime, "wall")
    w((wx + 0.012, ym, 0.66), (0.012, (y1 - y0) / 2 - 0.05, 0.20), ochre, "wall_band")
    # painted border: white triangles over the ochre band, as on festival-ready houses
    tri = [(np.array([[wx + 0.028, y, 0.86], [wx + 0.028, y + 0.16, 0.86], [wx + 0.028, y + 0.08, 0.98], [wx + 0.028, y + 0.08, 0.98]]), np.array([[0, 1, 2, 3]])) for y in np.arange(y0 + 0.1, y1 - 0.25, 0.17)]
    G.mesh("wall_border", *G.join(tri), ochre, coll, smooth=False)
    dy = ym - 0.35
    w((wx + 0.01, dy, 1.33), (0.03, 0.40, 0.88), dark, "door_void")
    for s in (1, -1):
        w((wx + 0.035, dy + s * 0.195, 1.30), (0.022, 0.185, 0.83), blue, f"door_{s}", 3, 0.003)
        for z in (0.80, 1.30, 1.80):
            w((wx + 0.062, dy + s * 0.195, z), (0.010, 0.125, 0.19), blue, f"door_panel_{s}_{z}", 5, 0.002)
        w((wx + 0.05, dy + s * 0.435, 1.33), (0.05, 0.05, 0.90), wood, f"door_post_{s}", 4, 0.004)
    w((wx + 0.06, dy, 2.26), (0.06, 0.55, 0.06), wood, "lintel", 5, 0.004)
    for k, yy in enumerate((ym + 1.75,)):
        w((wx + 0.012, yy, 1.62), (0.02, 0.34, 0.40), dark, f"window_{k}")
        for q in np.linspace(-0.27, 0.27, 6):
            G.mesh("bar", *G.tube([(wx + 0.05, yy + q, 1.22), (wx + 0.05, yy + q, 2.02)], 0.013, 6), wood, coll)
        for q in ((0, 0.43), (0, -0.43)):
            w((wx + 0.045, yy, 1.62 + q[1]), (0.045, 0.42, 0.04), blue, "win_h", 2, 0.003)
        for q in (0.38, -0.38):
            w((wx + 0.045, yy + q, 1.62), (0.045, 0.04, 0.44), blue, "win_v", 2, 0.003)
    # turned pillars on the arugu
    prof = [(0.105, 0.455), (0.105, 0.58), (0.075, 0.62), (0.062, 0.75), (0.070, 1.2), (0.058, 1.75), (0.085, 1.82), (0.06, 1.88), (0.10, 1.96), (0.10, 2.03)]
    for yy in np.linspace(y0 + 0.25, y1 - 0.25, 5):
        v, f = G.lathe(prof, 16)
        G.mesh("pillar", v + (x - 0.16, yy, 0), f, wood, coll)
    w((x - 0.16, ym, 2.08), (0.06, (y1 - y0) / 2 + 0.12, 0.055), wood, "beam", 7, 0.006)
    for yy in np.linspace(y0 - 0.1, y1 + 0.1, 17):
        G.mesh("rafter", *G.tube([(x + 0.36, yy, 1.88), (wx - 1.05, yy, 3.20)], 0.028, 6), wood, coll)
    G.mesh("roof_board", *G.box((0, 0, 0), (0.001, 0.001, 0.001)), wood, coll)
    _tile_roof(coll, rng, "roof_front", x + 0.44, wx - 1.05, y0 - 0.30, y1 + 0.30, 1.93, 3.30, clay)
    _tile_roof(coll, rng, "roof_back", wx - 2.6, wx - 1.05, y0 - 0.30, y1 + 0.30, 2.25, 3.30, clay)
    v, f = G.tube([(wx - 1.05, y, 3.31 - 0.05 * math.sin(math.pi * (y - y0) / (y1 - y0))) for y in np.linspace(y0 - 0.33, y1 + 0.33, 40)], 0.085 + 0.012 * (np.arange(40) % 2), 10)
    G.mesh("ridge", v, f, clay, coll, np.ones((len(v), 3)))
    # thoranam: mango leaves and marigolds over the door and along the beam
    leaf = np.array([[0, 0, 0], [0.026, 0, -0.06], [0, 0, -0.16], [-0.026, 0, -0.06]], float)
    P = []
    for a_, b_, xx, z in ((dy - 0.5, dy + 0.5, wx + 0.13, 2.20), (y0 + 0.25, y1 - 0.25, x - 0.09, 2.05)):
        n = int((b_ - a_) / 0.062)
        for i in range(n):
            u = i / (n - 1)
            P.append((xx, a_ + (b_ - a_) * u, z - 0.05 * abs(math.sin(u * math.pi * max(1, round((b_ - a_) / 1.35)))) - 0.005))
    P = np.array(P)
    v, f, c = G.scatter(leaf, np.array([[0, 1, 2, 3]]), P, np.ones(len(P)), np.pi / 2 + rng.normal(0, 0.35, len(P)), tilt=rng.normal(0, 0.2, len(P)), col=G.tone(rng, len(P)))
    G.mesh("thoranam", v, f, painted("NP_Mango", "#5f8f35", scale=3, translucent=0.3, use_attr=True), coll, c)
    sv, sf = G.lathe([(0.0, 0.7), (0.7, 0.55), (1, 0), (0.7, -0.5), (0, -0.7)], 8)
    v, f, c = G.scatter(sv, sf, P[::2] + (0.012, 0, 0.012), np.full(len(P[::2]), 0.026), np.zeros(len(P[::2])), col=G.tone(rng, len(P[::2]), 0.2))
    G.mesh("marigold", v, f, painted("NP_Marigold", "#f39a1c", light="#ffd04a", scale=30, use_attr=True, glow=0.05), coll, c)
    # brass and clay pots
    pot = [(0.0, 0.0), (0.09, 0.005), (0.16, 0.08), (0.175, 0.16), (0.135, 0.25), (0.072, 0.295), (0.066, 0.33), (0.098, 0.355), (0.088, 0.36), (0.055, 0.335), (0.0, 0.33)]
    mc = painted("NP_ClayPot", "#b3613a", scale=6, amount=0.5, rim=0.25)
    mb = painted("NP_Brass", "#c99a35", light="#ffe08a", scale=5, amount=0.4, gloss=0.35, rim=0.4)
    for px, py, pz, s, mm in ((x - 0.42, y0 + 0.75, 0.455, 0.95, mc), (x - 0.70, y0 + 1.12, 0.455, 0.75, mc), (x - 0.36, y0 + 1.28, 0.455, 0.62, mb), (x + 0.28, y0 + 0.35, 0.0, 1.15, mc)):
        v, f = G.lathe(pot, 28)
        G.mesh("pot", v * s + (px, py, pz), f, mm, coll)
    # hanging lantern
    lx, ly = x - 0.16, y0 + 1.7
    G.mesh("lamp_cord", *G.tube([(lx, ly, 2.03), (lx, ly, 1.80)], 0.005, 5), dark, coll)
    v, f = G.lathe([(0.0, 0.17), (0.05, 0.14), (0.055, 0.12), (0.03, 0.12)], 12)
    G.mesh("lamp_top", v + (lx, ly, 1.64), f, mb, coll)
    v, f = G.lathe([(0.02, 0.11), (0.045, 0.07), (0.045, 0.03), (0.025, 0.0), (0, 0)], 12)
    G.mesh("lamp_glass", v + (lx, ly, 1.64), f, flat("NP_LampGlow", "#ffc56a", 3.2), coll)


def _wall_and_flowers(coll, rng, x=2.35, y0=-3.5, y1=10.0):
    stone = painted("NP_MudWall", "#c9a27a", dark="#a27c58", light="#e2c49a", scale=1.6, amount=0.70, toon=0.0, rim=0.04, bump=(8, 0.75, 0.020))
    cap = painted("NP_WallCap", "#a35f3c", scale=2.5, amount=0.6, toon=0.1, rim=0.1)
    n = 9
    for i in range(n):
        a, b = y0 + (y1 - y0) * i / n, y0 + (y1 - y0) * (i + 1) / n
        h = 0.52 + rng.uniform(-0.02, 0.02)
        G.mesh("mudwall", *G.box((x + 0.14, (a + b) / 2, h), (0.14, (b - a) / 2 + 0.01, h), 0.03, i, 10), stone, coll)
        G.mesh("mudwall_cap", *G.box((x + 0.14, (a + b) / 2, h * 2 + 0.03), (0.20, (b - a) / 2 + 0.012, 0.045), 0.02, i + 20, 8), cap, coll)
    # bougainvillea spilling over the wall
    m = 26
    yy = np.concatenate([rng.normal(1.6, 0.55, m // 2), rng.normal(6.2, 0.8, m - m // 2)])
    cc = np.stack([x + rng.uniform(-0.12, 0.65, m), yy, rng.uniform(0.85, 1.75, m)], -1)
    v, f, c = _leaves(rng, cc, rng.uniform(0.24, 0.42, m), 330, 0.075)
    G.mesh("boug_leaves", v, f, painted("NP_BougLeaf", "#648a3a", dark="#42672c", light="#a9ae4a", scale=1, toon=0, rim=0, translucent=0.35, use_attr=True), coll, c)
    v, f, c = _leaves(rng, cc + rng.normal(0, 0.08, cc.shape) + (-0.05, 0, 0.05), rng.uniform(0.27, 0.45, m), 190, 0.068)
    G.mesh("boug_flowers", v, f, painted("NP_Boug", "#e0488a", dark="#b02a6c", light="#ff8fb8", scale=2, toon=0, rim=0, translucent=0.45, use_attr=True, glow=0.03), coll, c)


def _gopuram(coll, x, y, s):
    m = painted("NP_Gopuram", "#d9a878", dark="#b9805a", light="#f2cf9e", scale=0.5, amount=0.5, toon=0.1, rim=0)
    P, z = [], 0.0
    for i in range(8):
        w, h = 2.6 * (1 - i * 0.095), 0.95 * (1 - i * 0.045)
        P.append(G.box((x, y, (z + h / 2) * s), (w * s / 1.3, w * s / 2.2, h * s / 2.5), 0.0, i, 2))
        P.append(G.box((x, y, (z + h) * s), (w * s / 1.18, w * s / 2.0, h * s * 0.11), 0.0, i, 2))
        k = max(3, 9 - i)
        for q in np.linspace(-1, 1, k):
            v, f = G.lathe([(0.17, 0), (0.17, 0.3), (0.09, 0.45), (0, 0.55)], 8)
            P.append((v * s * (1 - i * 0.06) + (x + q * w * s / 1.36, y - w * s / 2.15, (z + h * 0.28) * s), f))
        z += h
    v, f = G.tube([(x + a * s * 0.72, y, (z + 0.55 * math.sqrt(max(1 - a * a, 0))) * s) for a in np.linspace(-1, 1, 15)], 0.42 * s, 10)
    P.append((v, f))
    for q in np.linspace(-0.55, 0.55, 5):
        v, f = G.lathe([(0.0, 0), (0.09, 0.1), (0.05, 0.2), (0.07, 0.28), (0, 0.55)], 8)
        P.append((v * s + (x + q * s, y, (z + 0.75) * s), f))
    G.mesh("gopuram", *G.join(P), m, coll, smooth=False)


def _far(coll, rng, huts=True):
    for k, (y, h, c) in enumerate(((70, 6.5, "#8f9a78"), (95, 11, "#9d9c94"), (125, 17, "#ab9fa5"))):
        xs = np.linspace(-90, 90, 160)
        r = np.random.default_rng(40 + k)
        z = h * (0.55 + 0.45 * sum(np.sin(xs * r.uniform(0.02, 0.09) * (i + 1) + r.uniform(0, 6)) / (i + 1) for i in range(5)) / 1.7)
        v = np.concatenate([np.stack([xs, np.full(160, y), np.full(160, -2.0)], -1), np.stack([xs, np.full(160, y), z], -1)])
        G.mesh(f"hill_{k}", v, np.array([[i, i + 1, 161 + i, 160 + i] for i in range(159)]), painted(f"NP_Hill{k}", c, scale=0.06, amount=0.35, toon=0, rim=0), coll)
    n = 46  # tree line softening the horizon
    cc = np.stack([rng.uniform(-26, 26, n), rng.uniform(26, 48, n), rng.uniform(0.8, 2.6, n)], -1)
    v, f, c = _leaves(rng, cc, rng.uniform(1.5, 2.9, n), 900, 0.24)
    G.mesh("treeline", v, f, painted("NP_FarLeaf", "#7f9a52", dark="#5d7c42", light="#b7b660", scale=0.3, toon=0, rim=0, translucent=0.3, use_attr=True), coll, c)
    if not huts:
        return
    # thatched hut down the lane
    m = painted("NP_Thatch", "#b99557", dark="#8a6a3a", light="#dcc07e", scale=3, stretch=(3, 3, 0.4), amount=0.8, toon=0.1, rim=0.1)
    wl = painted("NP_HutWall", "#cf9466", dark="#ad7450", light="#e8b98a", scale=1.2, amount=0.5, toon=0.1, rim=0)
    for x, y, s in ((3.9, 14.5, 1.15), (-4.4, 12.6, 1.05), (-3.7, 20, 1.2)):
        v, f = G.lathe([(1.35, 0), (1.35, 1.35)], 26)
        G.mesh("hut_wall", v * s + (x, y, 0), f, wl, coll)
        pr = [(1.95, 0.98), (1.98, 1.08), (1.35, 1.75), (0.7, 2.45), (0.12, 3.0), (0, 3.05)]
        v, f = G.lathe(pr, 40)
        v = v + rng.normal(0, 0.018, v.shape)
        G.mesh("hut_roof", v * s + (x, y, 0), f, m, coll)


def _pole(coll, x, y, x2, y2):
    m = painted("NP_Pole", "#6b5a4c", scale=3, toon=0.1, rim=0.1)
    for a, b in ((x, y), (x2, y2)):
        G.mesh("pole", *G.tube([(a, b, -0.1), (a + 0.03, b, 4.6)], [0.065, 0.045], 8), m, coll)
        G.mesh("pole_arm", *G.box((a, b, 4.25), (0.42, 0.03, 0.035), 0, 0, 1), m, coll)
    t = np.linspace(0, 1, 24)
    for o in (-0.36, 0.36):
        G.mesh("wire", *G.tube(np.stack([x + o + (x2 - x) * t, y + (y2 - y) * t, 4.32 - 1.5 * t * (1 - t)], -1), 0.007, 4), m, coll)


def _tulasi(coll, rng, x, y):
    """Tulasi kota: stepped, whitewashed planter with ochre stripes and a holy basil bush."""
    lime, ochre = painted("NP_Limewash", "#e6ddc8"), painted("NP_Ochre", "#a8472c")
    for h, z, half, m in ((0.05, 0.05, 0.30, ochre), (0.05, 0.14, 0.24, lime), (0.25, 0.42, 0.165, lime), (0.035, 0.68, 0.215, ochre), (0.05, 0.74, 0.195, lime)):
        G.mesh("tulasi_block", *G.box((x, y, z), (half, half, h), 0.006, int(z * 100), 6), m, coll)
    for q in (-0.10, 0.0, 0.10):
        for face in ((x + 0.168, y + q), (x + q, y - 0.168)):
            hx, hy = (0.004, 0.016) if face[0] > x + 0.15 else (0.016, 0.004)
            G.mesh("tulasi_stripe", *G.box((*face, 0.42), (hx, hy, 0.20), 0.0, 0, 1), ochre, coll)
    st = [G.tube([(x, y, 0.76), (x + 0.10 * math.cos(a), y + 0.10 * math.sin(a), 1.02), (x + 0.17 * math.cos(a), y + 0.17 * math.sin(a), 1.20)], [0.010, 0.007, 0.004], 5) for a in np.linspace(0, 5.4, 7)]
    G.mesh("tulasi_stem", *G.join(st), painted("NP_Bark", "#7a5a42"), coll)
    cc = np.stack([x + rng.normal(0, 0.10, 16), y + rng.normal(0, 0.10, 16), rng.uniform(0.92, 1.28, 16)], -1)
    v, f, c = _leaves(rng, cc, rng.uniform(0.07, 0.12, 16), 120, 0.038)
    G.mesh("tulasi_leaves", v, f, painted("NP_Tulasi", "#5d8a3c", dark="#3f6a30", light="#8fa850", scale=4, toon=0, rim=0, translucent=0.35, use_attr=True), coll, c)


def _hand_pump(coll, x, y):
    iron = painted("NP_Iron", "#4f6d63", dark="#6b4a35", light="#7f978a", scale=9, amount=0.75, toon=0.1, rim=0.2, bump=(60, 0.4, 0.002))
    slab = painted("NP_Slab", "#a9a196", dark="#7d766c", light="#c6bfb2", scale=3, amount=0.6, toon=0, rim=0.05, bump=(18, 0.6, 0.008))
    v, f = G.lathe([(0, 0.075), (0.56, 0.075), (0.60, 0.055), (0.62, -0.02)], 26)
    G.mesh("pump_slab", v + (x, y, 0), f, slab, coll)
    v, f = G.lathe([(0.10, 0.07), (0.10, 0.10), (0.052, 0.12), (0.050, 0.74), (0.085, 0.76), (0.085, 0.80), (0.070, 0.82), (0.070, 1.06), (0.095, 1.08), (0.095, 1.12), (0, 1.14)], 16)
    G.mesh("pump_body", v + (x, y, 0), f, iron, coll)
    G.mesh("pump_spout", *G.tube([(x, y - 0.05, 0.93), (x, y - 0.17, 0.94), (x, y - 0.25, 0.91), (x, y - 0.28, 0.83)], [0.032, 0.030, 0.027, 0.027], 10), iron, coll)
    G.mesh("pump_handle", *G.tube([(x, y - 0.02, 1.15), (x, y + 0.10, 1.20), (x, y + 0.34, 1.10), (x, y + 0.64, 0.78), (x, y + 0.70, 0.74)], [0.022, 0.018, 0.015, 0.014, 0.018], 8), iron, coll)


def _haystack(coll, rng, x, y, s=1.0):
    m = painted("NP_Thatch", "#b99557")
    v, f = G.lathe([(1.0, 0), (1.12, 0.35), (1.05, 0.9), (0.80, 1.45), (0.42, 1.90), (0.10, 2.15), (0, 2.2)], 44)
    G.mesh("hay", (v + rng.normal(0, 0.022, v.shape)) * s + (x, y, 0), f, m, coll)
    n = 2600
    a, h = rng.uniform(0, 6.283, n), rng.uniform(0.02, 2.05, n)
    r = np.interp(h, [0, 0.35, 0.9, 1.45, 1.9, 2.15], [1.0, 1.12, 1.05, 0.80, 0.42, 0.10])
    p = np.stack([np.cos(a) * r, np.sin(a) * r, h], -1) * s + (x, y, 0)
    bv = np.array([[-0.05, 0, 0], [0.05, 0, 0], [0.03, 0, 1], [-0.03, 0, 1]], float)
    v, f, c = G.scatter(bv, np.array([[0, 1, 2, 3]]), p, np.stack([np.full(n, 0.10), np.ones(n), rng.uniform(0.12, 0.30, n)], -1), a - math.pi / 2, tilt=rng.uniform(1.9, 2.9, n), col=G.tone(rng, n, 0.35, 0.10))
    G.mesh("hay_straw", v, f, painted("NP_Straw", "#cda660", dark="#9c7a40", light="#ecd292", scale=5, toon=0, rim=0, use_attr=True), coll, c)


def _banana(coll, rng, spots):
    leaf, stem = painted("NP_Banana", "#7ea23e", dark="#547c2f", light="#bccb5c", scale=2.5, toon=0, rim=0, translucent=0.45, use_attr=True), painted("NP_BananaStem", "#a3a35c", dark="#7a7a45", scale=6, stretch=(1, 1, 0.2), rim=0.05)
    V, F, C, T, k = [], [], [], [], 0
    for x, y, s in spots:
        z0 = float(ground_z(x, y))
        T.append(G.tube([(x, y, z0 - 0.05), (x + 0.02, y, z0 + 0.7 * s), (x + 0.03, y, z0 + 1.35 * s)], [0.10 * s, 0.08 * s, 0.05 * s], 10))
        for i in range(8):
            a, up, L = i * 2.4 + rng.uniform(-0.3, 0.3), rng.uniform(0.5, 1.2), rng.uniform(1.0, 1.45) * s
            u = np.linspace(0, 1, 16)
            rib = np.stack([np.cos(a) * L * u * math.cos(up * 0.6), np.sin(a) * L * u * math.cos(up * 0.6), 1.30 * s + L * (math.sin(up) * u - 0.95 * u ** 2.3)], -1) + (x + 0.03, y, z0)
            side = np.array([-math.sin(a), math.cos(a), 0])
            w = 0.19 * s * np.sin(np.pi * np.clip(u * 0.93 + 0.05, 0, 1)) ** 0.6 * (1 - 0.18 * (rng.random(16) < 0.25))  # wind-torn edges
            for g in (1, -1):
                e = rib + side * g * w[:, None] + np.stack([0 * u, 0 * u, 0.32 * w], -1)
                V.append(np.concatenate([rib, e])); F.append(np.array([[j, j + 1, 17 + j, 16 + j] for j in range(15)]) + k); k += 32
                C.append(np.concatenate([np.full((16, 3), 1.25), np.full((16, 3), 0.95)]) * G.tone(rng, 1, 0.15, 0.08))
    G.mesh("banana_stem", *G.join(T), stem, coll)
    G.mesh("banana_leaves", np.concatenate(V), np.concatenate(F), leaf, coll, np.concatenate(C))


def _washing(coll, a, b):
    """Two cotton saris and a towel drying on a line. They stir in the breeze."""
    a, b = np.array(a, float), np.array(b, float)
    wood = painted("NP_Wood", "#6e4427")
    for p in (a, b):
        G.mesh("line_post", *G.tube([(p[0], p[1], -0.1), (p[0] + 0.02, p[1], p[2])], [0.032, 0.026], 7), wood, coll)
    t = np.linspace(0, 1, 30)
    line = a + (b - a) * t[:, None] - np.array([0, 0, 1.0]) * (0.22 * t * (1 - t))[:, None]
    G.mesh("line", *G.tube(line, 0.005, 5), wood, coll)
    n = np.cross((b - a) / np.linalg.norm(b - a), (0, 0, 1.0))
    cloths = []
    for i, (u0, u1, drop, col, edge) in enumerate(((0.06, 0.40, 0.98, "#c23a5e", "#f0b03a"), (0.45, 0.76, 0.86, "#2f8a86", "#f2e3b8"), (0.81, 0.94, 0.50, "#e8dfc6", "#b5523a"))):
        nu, nv = 26, 18
        U, W = np.meshgrid(np.linspace(0, 1, nu), np.linspace(0, 1, nv), indexing="ij")
        s = u0 + (u1 - u0) * U
        base = a + (b - a) * s[..., None] - np.array([0, 0, 1.0]) * (0.22 * s * (1 - s) + W * drop)[..., None]
        c = np.where((W > 0.90)[..., None] | (np.abs(U - 0.5) > 0.47)[..., None], [1.0, 1.0, 1.0], [0.0, 0.0, 0.0])
        m = painted(f"NP_Sari{i}", col, scale=5, stretch=(1, 1, 0.3), amount=0.35, toon=0, rim=0.05, translucent=0.35)
        m2 = painted(f"NP_SariEdge{i}", edge, scale=9, amount=0.3, toon=0, rim=0.05, translucent=0.25)
        q = np.array([[x * nv + y, (x + 1) * nv + y, (x + 1) * nv + y + 1, x * nv + y + 1] for x in range(nu - 1) for y in range(nv - 1)])
        o = G.mesh(f"sari_{i}", base.reshape(-1, 3), q, m, coll)
        o.data.materials.append(m2)
        o.data.polygons.foreach_set("material_index", (c.reshape(-1, 3)[q, 0].mean(1) > 0.6).astype(np.int32))
        cloths.append((o, base, U, W, i))

    def move(t):
        for o, base, U, W, i in cloths:
            wave = np.sin(U * 17 + 1.5 * i) * 0.030 * (0.4 + W) + W ** 1.4 * (0.085 * math.sin(1.25 * t + i * 1.7) + 0.050 * np.sin(2.3 * t - 3.0 * W + U * 4 + i))
            o.data.vertices.foreach_set("co", (base + n * wave[..., None]).astype(np.float32).ravel())
            o.data.update()

    move(0)
    return move


def _hens(coll, spots):
    """Country hens that peck and look about, each on its own clock."""
    from ...animation_engine.clips import drift, ease

    beak, comb = painted("NP_Beak", "#d9a030", rim=0), painted("NP_Comb", "#c2261f", rim=0.1)
    out = []
    for i, (x, y, yaw, col) in enumerate(spots):
        m = painted(f"NP_Hen{i}", col, scale=26, amount=0.75, toon=0.1, rim=0.25, bump=(90, 0.5, 0.002))
        e, h = bpy.data.objects.new(f"hen_{i}", None), bpy.data.objects.new(f"hen_head_{i}", None)
        for q in (e, h):
            coll.objects.link(q)
        e.location, e.rotation_euler = (x, y, float(ground_z(x, y))), (0, 0, yaw)
        h.parent, h.location = e, (0, -0.085, 0.215)
        body = G.tube([(0, 0.20, 0.285), (0, 0.15, 0.245), (0, 0.08, 0.195), (0, 0.0, 0.180), (0, -0.07, 0.195), (0, -0.105, 0.235)], [0.010, 0.045, 0.082, 0.092, 0.072, 0.040], 14)
        tail = [G.tube([(0, 0.13, 0.24), (g * 0.02, 0.21, 0.32), (g * 0.035, 0.26, 0.30)], [0.030, 0.022, 0.006], 6) for g in (-1, 0, 1)]
        wing = [G.tube([(g * 0.072, -0.05, 0.215), (g * 0.092, 0.03, 0.200), (g * 0.070, 0.13, 0.215)], [0.018, 0.040, 0.008], 8) for g in (-1, 1)]
        head = G.tube([(0, 0.01, -0.02), (0, -0.015, 0.055), (0, -0.030, 0.100), (0, -0.050, 0.118), (0, -0.066, 0.112)], [0.042, 0.030, 0.026, 0.026, 0.012], 10)
        legs = [G.tube([(g * 0.032, 0.0, 0.12), (g * 0.034, 0.008, 0.055), (g * 0.034, -0.004, 0.006), (g * 0.036, -0.045, 0.004)], [0.012, 0.007, 0.007, 0.003], 5) for g in (-1, 1)]
        for part, mat, par in ((G.join([body, *tail, *wing]), m, e), (G.join(legs), beak, e), (head, m, h), (G.tube([(0, -0.070, 0.110), (0, -0.098, 0.102)], [0.010, 0.002], 6), beak, h),
                               (G.join([G.tube([(0, -0.02 - 0.014 * j, 0.128), (0, -0.022 - 0.014 * j, 0.150)], [0.008, 0.003], 5) for j in range(3)] + [G.tube([(0, -0.068, 0.098), (0, -0.066, 0.076)], [0.007, 0.008], 5)]), comb, h)):
            o = G.mesh(f"hen_part_{i}", *part, mat, coll)
            o.parent = par
        out.append((e, h, i, yaw))

    def move(t):
        for e, h, i, yaw in out:
            c = (t * 0.42 + i * 0.37) % 1.0
            peck = sum(ease(c, a, a + 0.045) - ease(c, a + 0.055, a + 0.11) for a in (0.12, 0.27, 0.42))
            h.rotation_euler = (1.55 * peck, 0, 0.5 * drift(t, 510 + i, 0.55) * (1 - peck))
            e.rotation_euler = (0.42 * peck, 0, yaw + 0.25 * drift(t, 530 + i, 0.15))

    move(0)
    return move


def build(coll, params):
    rng = np.random.default_rng(params.get("seed", 11))
    _ground(coll, rng)
    _house(coll, rng)
    _wall_and_flowers(coll, rng)
    _tree(coll, rng, (3.75, 4.3, 0), 5.4)
    palms = _palms(coll, rng, [(-1.75, 9.6, 0.92, 2.9), (4.7, 10.5, 1.05, 0.4), (-6.6, 8.6, 1.10, 0.2), (2.35, 18, 0.95, 2.2), (-2.6, 24, 1.15, 1.0)])
    _muggu(coll, -1.35, 1.95)
    _far(coll, rng)
    _gopuram(coll, 1.3, 58, 1.75)
    _pole(coll, 1.95, 11.2, -1.9, 27)
    n = 620
    side = rng.random(n) < 0.72
    gx = np.where(side, rng.uniform(1.75, 2.35, n), rng.uniform(-2.35, -1.9, n))
    gy = np.where(side, rng.uniform(-3.5, 12, n), rng.uniform(7.2, 13, n))
    _grass(coll, rng, "grass_edge", np.stack([gx, gy, ground_z(gx, gy) - 0.01], -1), 0.06, 0.21)
    n = 900
    gx, gy = rng.uniform(1.5, 14, n) * rng.choice([1, -1], n), rng.uniform(9, 30, n)
    _grass(coll, rng, "grass_far", np.stack([gx, gy, ground_z(gx, gy)], -1), 0.12, 0.36, 8)
    n = 90  # fallen neem leaves
    p = np.stack([rng.uniform(-1.6, 2.2, n), rng.uniform(-2, 9, n), np.zeros(n)], -1)
    p[:, 2] = ground_z(p[:, 0], p[:, 1]) + 0.008
    bv = np.array([[0, 0, 0], [0.3, 0.45, 0.10], [0, 1, 0.04], [-0.3, 0.45, 0.10]], float)
    v, f, c = G.scatter(bv, np.array([[0, 1, 2, 3]]), p, rng.uniform(0.04, 0.075, n), rng.uniform(0, 6.28, n), col=G.tone(rng, n, 0.3, 0.2))
    G.mesh("fallen", v, f, painted("NP_Fallen", "#c9a23c", dark="#9a6a2c", scale=3, rim=0, toon=0, use_attr=True), coll, c)
    _tulasi(coll, rng, -1.55, 0.05)
    _hand_pump(coll, 1.72, 6.9)
    _haystack(coll, rng, -4.9, 9.4, 0.85)
    _banana(coll, rng, ((3.1, 7.6, 0.95), (3.7, 8.3, 1.15), (3.0, 9.0, 0.8), (-2.9, 8.3, 0.9)))
    from ...animation_engine.clips import drift
    from .common import lamp

    night = params.get("lighting") in ("night", "midnight")
    moving = [_washing(coll, (-2.55, 7.35, 1.72), (-2.15, 10.3, 1.75)), *([] if night else [_hens(coll, ((-1.45, 4.3, 2.1, "#8a4a26"), (1.35, 5.2, -0.7, "#2f2724"), (1.62, 4.7, 1.2, "#c9a06a")))])]
    if night:  # the lantern of the house is the only warm light; the hens are asleep
        glow = lamp(params.get("lights", coll), "porch_lantern", (-2.40, 2.30, 1.55), "#ffac58", 16, 0.06)
        moving.append(lambda t: setattr(glow.data, "energy", 16 * (1 + 0.14 * drift(t, 300, 3.0) + 0.06 * drift(t, 320, 8.0))))
    return {"sway": palms, "animate": moving}
