"""Sculpted parts of the stylised child/young character. Returns plain meshes + colour + bones.

A part is: dict(verts, faces, col (N,3) linear multiplier, bones=[(name, radius)] or rigid=bone).
"""
from __future__ import annotations

import numpy as np

from . import sdf as S
from .skeleton import FINGERS, S45

HC = np.array([0.0, 0.0, 1.080])  # centre of the head
D = np.array([S45, 0, -S45])


FACE = dict(jaw=1.0, cheek=1.0, chin=1.0, chin_drop=0.0, nose=1.0, nose_len=0.0, ear=1.0, brow_ridge=0.0)


def head_core(p, f=None):
    """f: face shape numbers (see FACE). One set per age keeps the same person recognisable."""
    f = {**FACE, **(f or {})}
    jaw, ck, ch, dr = f["jaw"], f["cheek"], f["chin"], f["chin_drop"]
    d = S.ellipsoid(p, HC + (0, 0.012, 0.026), (0.146, 0.150, 0.138))
    d = S.smin(d, S.ellipsoid(p, HC + (0, -0.030, -0.062 - dr * 0.5), (0.125 * jaw, 0.106, 0.088 + dr * 0.5)), 0.055)
    for m in (1, -1):
        d = S.smin(d, S.ellipsoid(p, HC + (m * 0.066 * jaw, -0.070, -0.056), (0.052 * ck, 0.046 * ck, 0.048 * ck)), 0.035)
    return S.smin(d, S.ellipsoid(p, HC + (0, -0.084, -0.116 - dr), (0.044 * ch, 0.030, 0.024)), 0.050)


def head(p, f=None):
    f = {**FACE, **(f or {})}
    d = head_core(p, f)
    n, nl, er = f["nose"], f["nose_len"], f["ear"]
    if f["brow_ridge"]:
        for m in (1, -1):
            d = S.smin(d, S.capsule(p, HC + (m * 0.022, -0.137, 0.058), HC + (m * 0.080, -0.116, 0.056), 0.010 * f["brow_ridge"], 0.006), 0.022)
    for m in (1, -1):  # shallow sockets so that eyes sit in the face, not on it
        d = S.smax(d, -S.ellipsoid(p, HC + (m * 0.057, -0.150, 0.004), (0.043, 0.030, 0.046)), 0.022)
    d = S.smin(d, S.capsule(p, HC + (0, -0.128 - nl * 0.3, 0.016), HC + (0, -0.147 - nl * 0.4, -0.030 - nl), 0.0085 * n, 0.013 * n), 0.024)
    d = S.smin(d, S.ellipsoid(p, HC + (0, -0.153 - nl * 0.4, -0.034 - nl), (0.0175 * n, 0.0165 * n, 0.0145 * n)), 0.010)
    for m in (1, -1):
        d = S.smin(d, S.ellipsoid(p, HC + (m * 0.0150 * n, -0.142 - nl * 0.3, -0.038 - nl), (0.0092 * n, 0.0110 * n, 0.0085 * n)), 0.007)
        R = S.rot(rx=0.12, rz=m * 0.42)
        e = S.ellipsoid(p, HC + (m * 0.150, 0.016, -0.014), (0.015 * er, 0.031 * er, 0.043 * er), R)
        e = S.smax(e, -S.ellipsoid(p, HC + (m * 0.163, 0.006, -0.008), (0.010, 0.018, 0.026), R), 0.006)
        d = S.smin(d, e, 0.012)
    neck = S.capsule(p, (0, 0.014, 0.985), (0, 0.016, 0.84), 0.042, 0.048)
    return S.smin(d, neck, 0.028)


def _gauss(v, c, r):
    return np.exp(-((v - np.asarray(c)) ** 2).sum(-1) / r ** 2)


def _tint(v, spots):
    c = np.ones((len(v), 3))
    for pos, r, rgb, k in spots:
        w = (_gauss(v, pos, r) * k)[:, None]
        c = c * (1 - w) + np.asarray(rgb) * w
    return c


def make_head(face=None, beard=0.0, lips=0.0, moustache=0.0, res=0.0040):
    v, f = S.polygonise(lambda q: head(q, face), (-0.19, -0.19, 0.86), (0.19, 0.19, 1.26), res, 2)
    warm = (1.35, 0.72, 0.62)
    spots = [((m * 0.072, -0.115, 1.028), 0.036, warm, 0.55) for m in (1, -1)]
    spots += [((m * 0.16, 0.0, 1.066), 0.045, (1.25, 0.75, 0.68), 0.5) for m in (1, -1)]
    spots += [((0, -0.165, 1.046), 0.020, warm, 0.45)]
    spots += [((m * 0.057, -0.12, 1.128), 0.026, (0.80, 0.70, 0.70), 0.35) for m in (1, -1)]
    spots += [((0, -0.05, 0.955), 0.05, (0.72, 0.62, 0.62), 0.6)]
    # a real face is redder in the middle, yellower on the forehead and cooler along the jaw
    spots += [((0, -0.13, 1.175), 0.055, (1.12, 1.03, 0.86), 0.45), ((0, -0.12, 1.06), 0.065, (1.12, 0.90, 0.86), 0.35)]
    spots += [((m * 0.10, -0.06, 0.990), 0.05, (0.86, 0.86, 0.92), 0.4) for m in (1, -1)]
    col = _tint(v, spots)
    if lips:  # fuller painted lips around the drawn mouth line
        q = (v - HC - np.array([0, 0, -0.0835])) / np.array([0.034, 1, 0.0125])
        k = (np.clip(1.25 - np.hypot(q[:, 0], q[:, 2]), 0, 0.45) / 0.45 * (v[:, 1] < -0.09) * lips)[:, None]
        col = col * (1 - k) + np.array([1.02, 0.60, 0.60]) * k
    if beard:  # soft stubble painted along the jaw, chin and upper lip; the lips and cheeks stay clear
        q = v - HC
        az = np.abs(np.arctan2(q[:, 0], -q[:, 1]))
        edge = np.interp(az, [0, 0.45, 0.8, 1.15, 1.5], [-0.098, -0.090, -0.074, -0.046, 0.0])
        jaw = np.clip((edge - q[:, 2]) / 0.022, 0, 1) * np.clip((q[:, 2] + 0.158) / 0.02, 0, 1) * np.clip((1.62 - az) / 0.16, 0, 1)
        lip = np.exp(-((q[:, 2] + 0.0615) / 0.0062) ** 2) * np.clip((0.036 - np.abs(q[:, 0])) / 0.012, 0, 1) * (q[:, 1] < -0.09)
        goatee = _gauss(v, HC + (0, -0.115, -0.108), 0.022) * 0.7
        grain = 0.92 + 0.10 * np.random.default_rng(4).standard_normal(len(v))
        k = (np.clip(np.maximum.reduce([jaw, lip * 0.95, goatee]), 0, 1) * beard * grain).clip(0, 0.92)[:, None]
        col = col * (1 - k) + np.array([0.16, 0.13, 0.14]) * k
    if moustache:
        q = v - HC
        droop = 0.10 * np.abs(q[:, 0]) + 2.2 * q[:, 0] ** 2
        k = np.exp(-((q[:, 2] + 0.0575 + droop) / 0.0098) ** 4) * np.clip((0.050 - np.abs(q[:, 0])) / 0.012, 0, 1) * (q[:, 1] < -0.08)
        k = (k * moustache * (0.94 + 0.08 * np.random.default_rng(4).standard_normal(len(v)))).clip(0, 0.95)[:, None]
        col = col * (1 - k) + np.array([0.10, 0.08, 0.09]) * k
    w = np.clip((v[:, 2] - 0.885) / 0.075, 0, 1)
    w = w * w * (3 - 2 * w)
    return dict(verts=v, faces=f, col=col, weights={"head": w, "neck": (1 - w) * 0.6, "chest": (1 - w) * 0.4})


def scalp_radius(dirs, face=None):
    """Distance from the head centre to the head surface along unit directions."""
    lo, hi = np.zeros(len(dirs)), np.full(len(dirs), 0.25)
    for _ in range(24):
        mid = (lo + hi) / 2
        inside = head_core((HC + dirs * mid[:, None]).astype(np.float32), face) < 0
        lo, hi = np.where(inside, mid, lo), np.where(inside, hi, mid)
    return lo


def _dir(az, el):
    """az 0 = front (-Y), +90 = character's left (+X)."""
    return np.array([np.sin(az) * np.cos(el), -np.cos(az) * np.cos(el), np.sin(el)])


# Hair styles: hairline (elevation in degrees at |azimuth| 0,38,62,80,100,118,150,180), lock layers and fringe.
# under/upper: count, radius, lift, sideways bend. fringe rows: azimuth, elevation, bend, radius, lift, tip-out.
HAIR = {
    "cropped": dict(line=(44, 41, 26, 10, 14, -12, -24, -27), ends=(40, 36, 20, 4, 6, -20, -30), under=(26, 0.021, 0.010, 0.10), upper=(17, 0.023, 0.019, 0.16), crown=(150, 66),
                    fringe=((-56, 24, .26, .021, .022, .012), (-38, 28, .30, .024, .022, .012), (-20, 31, .33, .026, .022, .012), (-2, 32, .32, .025, .022, .012), (15, 34, .26, .022, .022, .012), (31, 35, .16, .019, .022, .012), (47, 29, .05, .018, .022, .012)), cowlick=True),
    # drape: count, start (az, el) first and last, end first and last, radius, lift, tip-out. Combed from a parting.
    # thick, springy and full on top, parted on the left
    "fluffy": dict(line=(46, 42, 28, 11, 15, -10, -22, -25), ends=(46, 40, 24, 8, 9, -17, -27), under=(28, 0.022, 0.018, 0.08), upper=(16, 0.027, 0.036, 0.14), crown=(168, 70),
                   drape=((9, (46, 50), (34, 82), (10, 33), (-72, 17), 0.0225, 0.044, 0.012), (6, (44, 58), (24, 86), (-4, 38), (-62, 40), 0.0215, 0.058, 0.014), (5, (50, 56), (74, 74), (52, 30), (82, 12), 0.020, 0.026, 0.008)), cowlick=False),
    # long and straight: smooth fringe falling from a left parting across the right brow, ear tops and nape covered
    "long_fringe": dict(line=(40, 36, 20, 2, 4, -26, -38, -42), ends=(38, 30, 10, -6, -4, -38, -46), under=(38, 0.019, 0.014, 0.04), upper=(20, 0.025, 0.022, 0.06), crown=(-172, 76),
                        drape=((13, (46, 46), (30, 84), (12, 27), (-80, -9), 0.0190, 0.022, 0.001), (9, (44, 56), (0, 86), (-10, 30), (-78, 14), 0.0185, 0.032, 0.002), (7, (50, 54), (84, 76), (50, 24), (88, -2), 0.0180, 0.018, 0.003)), cowlick=False),
    # combed straight back into a low bun
    "bun": dict(line=(47, 41, 27, 10, 12, -12, -24, -28), ends=(49, 43, 28, 10, 12, -14, -27), under=(46, 0.0165, 0.006, 0.02), upper=(20, 0.019, 0.013, 0.03), crown=(180, 14), cowlick=False, bun=(0.050, 0.040, 0.050)),
    # flat and short, for wearing under a cap
    "under_cap": dict(line=(38, 36, 22, 9, 13, -12, -24, -27), ends=(36, 32, 18, 4, 6, -20, -30), under=(30, 0.0150, 0.002, 0.06), upper=(10, 0.012, 0.000, 0.05), crown=(150, 66), cowlick=False),
    # short sides, front combed up and across with volume
    "quiff": dict(line=(49, 44, 32, 13, 16, -10, -22, -25), ends=(56, 49, 31, 10, 12, -16, -26), under=(34, 0.0150, 0.004, 0.05), upper=(18, 0.022, 0.024, 0.12), crown=(170, 60), cowlick=False,
                  drape=((7, (-52, 40), (6, 53), (30, 72), (84, 40), 0.0255, 0.052, 0.006), (6, (-34, 58), (24, 53), (62, 78), (80, 36), 0.0235, 0.062, 0.010), (5, (12, 53), (48, 41), (74, 50), (92, 28), 0.0190, 0.030, 0.006))),
}


def make_hair(style="cropped", seed=3, res=0.0036, face=None):
    """Layered, combed locks: sculpted, not a helmet."""
    st = HAIR[style]
    rng = np.random.default_rng(seed)
    crown = _dir(*np.radians(st["crown"]))
    lo, hi = np.array([-0.245, -0.250, 0.90]), np.array([0.245, 0.245, 1.35])
    n = np.ceil((hi - lo) / res).astype(int) + 1
    ax = [lo[i] + np.arange(n[i]) * res for i in range(3)]
    grid = np.stack(np.meshgrid(*ax, indexing="ij"), -1).astype(np.float32)
    q = grid - HC
    rad = np.linalg.norm(q, axis=-1) + 1e-6
    az, el = np.arctan2(q[..., 0], -q[..., 1]), np.arcsin(np.clip(q[..., 2] / rad, -1, 1))
    line = np.interp(np.abs(az), np.radians([0, 38, 62, 80, 100, 118, 150, 180]), np.radians(st["line"]))
    cap = np.maximum(head_core(grid, face) - 0.012, (line - el) * 0.13)
    vol = np.where(cap > 0.02, 0.02, cap)

    strands = []

    def stroke(P, radii, k=0.0045):
        nonlocal vol
        strands.append(np.asarray(P, float))
        a0 = np.maximum(((P.min(0) - 0.050 - lo) / res).astype(int), 0)
        b0 = np.minimum(((P.max(0) + 0.050 - lo) / res).astype(int) + 1, n)
        sl = tuple(slice(i, j) for i, j in zip(a0, b0))
        vol[sl] = S.smin(vol[sl], S.path(grid[sl], P, radii, 0.004), k)

    def lock(end_az, end_el, r0, lift, bend, tip_out):
        e = _dir(end_az, end_el)
        t = np.linspace(0, 1, 9)
        om = np.arccos(np.clip(crown @ e, -1, 1))
        pts = (np.sin((1 - t) * om)[:, None] * crown + np.sin(t * om)[:, None] * e) / np.sin(om)
        side = np.cross(crown, e)
        side /= np.linalg.norm(side)
        pts = pts + side * (np.sin(t * np.pi * 0.9) * bend)[:, None] + side * (bend * -0.6 * t ** 3)[:, None]
        pts /= np.linalg.norm(pts, axis=1)[:, None]
        r = scalp_radius(pts, face) + 0.006 + lift * np.sin(np.pi * np.clip(t * 0.95 + 0.05, 0, 1)) + tip_out * t ** 3
        stroke(HC + pts * r[:, None], r0 * np.interp(t, [0, 0.35, 0.75, 1], [0.55, 1.0, 0.72, 0.10]))

    c, r0, lift, bend = st["under"]
    for az0 in np.linspace(-180, 180, c, endpoint=False):
        z = np.interp(abs(az0), [0, 40, 65, 82, 105, 130, 180], st["ends"])
        lock(np.radians(az0 + rng.uniform(-4, 4)), np.radians(z + rng.uniform(-4, 4)), r0 * rng.uniform(0.86, 1.14), lift * rng.uniform(0.8, 1.25), rng.uniform(-bend, bend), rng.uniform(0.001, 0.007))
    c, r0, lift, bend = st["upper"]
    for az0 in np.linspace(-165, 165, c):
        lock(np.radians(az0), np.radians(rng.uniform(40, 54)), r0 * rng.uniform(0.87, 1.13), lift * rng.uniform(0.84, 1.16), rng.uniform(-bend, bend), rng.uniform(0.004, 0.011))
    for a, e, b, r, li, tip in st.get("fringe", ()):
        lock(np.radians(a), np.radians(e), r, li, b, tip)
    for num, s0, s1, e0, e1, r, li, tip in st.get("drape", ()):
        for u in np.linspace(0, 1, num):
            j = rng.uniform(-1, 1, 4)
            p0 = _dir(*np.radians(np.array(s0) * (1 - u) + np.array(s1) * u + j[:2] * 2))
            p1 = _dir(*np.radians(np.array(e0) * (1 - u) + np.array(e1) * u + j[2:] * 1.6))
            t = np.linspace(0, 1, 11)
            om = np.arccos(np.clip(p0 @ p1, -1, 1))
            pts = (np.sin((1 - t) * om)[:, None] * p0 + np.sin(t * om)[:, None] * p1) / np.sin(om)
            rr = scalp_radius(pts, face) + 0.005 + li * np.sin(np.pi * np.clip(t * 0.86 + 0.10, 0, 1)) ** 0.8 + tip * t ** 3
            rr += rng.uniform(-0.0045, 0.0055)  # locks overlap instead of melting together
            stroke(HC + pts * rr[:, None], k=0.0016, radii=r * rng.uniform(0.78, 1.18) * np.interp(t, [0, 0.3, 0.72, 1], [0.60, 1.0, 0.80, 0.14]))
    if st["cowlick"]:
        lock(np.radians(-165), np.radians(62), 0.010, 0.020, 0.25, 0.034)
    if st.get("bun"):
        c0 = HC + np.array([0, 0.170, 0.010])
        a = np.arctan2(grid[..., 2] - c0[2], grid[..., 0])
        b = S.ellipsoid(grid, c0, st["bun"]) + 0.0022 * np.sin(5 * a + np.linalg.norm(grid - c0.astype(np.float32), axis=-1) * 160)
        vol = S.smin(vol, b, 0.006)
    from skimage.measure import marching_cubes

    v, f, _, _ = marching_cubes(vol, 0.0, spacing=(res,) * 3)
    v = S.laplacian(v + lo, f, 1)
    uv, lock_tone = _strand_uv(v, strands, rng)
    fall = np.clip((1.215 - v[:, 2]) / 0.13, 0, 1) * 0.55  # tips move more than roots
    return dict(verts=v, faces=f, col=np.repeat(lock_tone[:, None], 3, 1), uv=(uv, uv), weights={"head": 1 - fall, "hair": fall})


def _strand_uv(v, strands, rng):
    """Across-lock and along-lock coordinates, so the material can draw fine combed strands."""
    from scipy.spatial import cKDTree

    pts, tan, idx, arc = [], [], [], []
    for i, P in enumerate(strands):
        t = np.linspace(0, len(P) - 1, 40)
        q = np.stack([_catmull(P[:, k], t) for k in range(3)], -1)
        g = np.gradient(q, axis=0)
        n = np.linalg.norm(g, axis=1)
        pts.append(q)
        tan.append(g / n[:, None])
        idx.append(np.full(40, i))
        arc.append(np.cumsum(n))
    pts, tan, idx, arc = map(np.concatenate, (pts, tan, idx, arc))
    _, k = cKDTree(pts).query(v)
    out = v - HC
    out /= np.linalg.norm(out, axis=1)[:, None]
    side = np.cross(tan[k], out)
    side /= np.linalg.norm(side, axis=1)[:, None] + 1e-9
    lat = ((v - pts[k]) * side).sum(1)
    return np.stack([lat + idx[k] * 0.37, arc[k], np.zeros(len(v))], -1), rng.uniform(0.80, 1.22, len(strands))[idx[k]]


SH = np.array([0.092, 0.005, 0.846])
SLEEVES = {"short": 0.112, "rolled": 0.190, "long": 0.300}


def cloth_uv(v):
    """Metres across / along the cloth for the torso and for the sleeve, plus where the shoulder seam runs.
    The material picks a side per pixel, so patterns bend with the garment and the seam stays clean."""
    m = np.where(v[:, 0] < 0, -1.0, 1.0)
    x = np.abs(v[:, 0]) - SH[0]
    along, across = (x - (v[:, 2] - SH[2])) * S45, (x + (v[:, 2] - SH[2])) * S45
    seam = np.minimum(np.minimum(along - 0.030, np.abs(v[:, 0]) - 0.112), 0.080 - np.abs(across))  # near the arm axis only
    torso = np.stack([np.arctan2(v[:, 0], -v[:, 1] * 1.25) * 0.105, v[:, 2], seam], -1)
    return torso, np.stack([m * (np.arctan2(across, -v[:, 1]) * 0.050 + 0.30), along + 0.4, seam * 0], -1)


def make_shirt(sleeve="short", res=0.0046):
    L = SLEEVES[sleeve]

    def fn(p):
        d = S.loft(p, [0.515, 0.60, 0.70, 0.80, 0.850, 0.892], [0.122, 0.112, 0.112, 0.114, 0.092, 0.046],
                   [0.094, 0.086, 0.084, 0.080, 0.066, 0.044], [0, -0.004, -0.004, 0.0, 0.006, 0.012])
        q = p.copy()
        q[..., 0] = np.abs(q[..., 0])
        if sleeve == "short":
            a = S.capsule(q, SH, SH + D * 0.130, 0.042, 0.058)
        else:
            a = S.path(q, [SH, SH + D * 0.10, SH + D * 0.20, SH + D * 0.33], [0.042, 0.047, 0.042, 0.034], 0.004)
            r = q - (SH + D * 0.17)
            t = r @ D.astype(np.float32)
            a = a + 0.0020 * np.sin(t * 190 + r[..., 1] * 30) * np.exp(-(t / 0.05) ** 2)  # creases at the elbow
        a = S.smax(a, S.plane(q, SH + D * L, D), 0.004)
        if sleeve == "rolled":  # two turns of folded cloth
            c = S.capsule(q, SH + D * (L - 0.030), SH + D * L, 0.0475, 0.0465)
            c = S.smax(S.smax(c, S.plane(q, SH + D * L, D), 0.004), S.plane(q, SH + D * (L - 0.030), -D), 0.004)
            a = np.minimum(a, c)
        d = S.smin(d, a, 0.026)
        r = np.linalg.norm(q - np.array([0.10, 0, 0.80]), axis=-1)
        folds = 0.0024 * np.sin(r * 150 + 2 * np.sin(q[..., 1] * 40)) * np.exp(-((r - 0.085) / 0.05) ** 2)
        # drag lines from shoulder to waist, and cloth resting on the hips, broken up so that they never look regular
        w = S.value_noise(p, 22, 6)
        diag = q[..., 0] * 0.55 + p[..., 2] + 0.018 * w
        folds = folds + 0.0020 * np.sin(diag * 92 + 1.7 * w) * np.clip(w + 0.35, 0, 1) * np.exp(-((p[..., 2] - 0.69) / 0.075) ** 2)
        folds = folds + 0.0026 * np.sin(p[..., 2] * 128 + 3.0 * w + np.arctan2(p[..., 0], -p[..., 1]) * 1.4) * np.exp(-((p[..., 2] - 0.595) / 0.030) ** 2) * (0.6 + 0.4 * w)
        hem = 0.0011 * np.sin(np.arctan2(p[..., 0], -p[..., 1]) * 9 + 1.3) * np.clip((0.63 - p[..., 2]) / 0.11, 0, 1)
        return d + folds + hem

    v, f = S.polygonise(fn, (-0.36, -0.13, 0.50), (0.36, 0.13, 0.91), res, 2)
    col = np.repeat(1 + 0.07 * S.value_noise(v, 38, 2)[:, None], 3, 1)
    low = np.clip((0.60 - v[:, 2]) / 0.1, 0, 1)[:, None]
    col *= 1 - low * np.array([0.05, 0.10, 0.16]) * (sleeve == "short")
    b = [("hips", .10), ("hem", .10), ("spine", .10), ("chest", .10), ("shoulder.L", .05), ("shoulder.R", .05), ("upper_arm.L", .05), ("upper_arm.R", .05)]
    if sleeve != "short":
        b += [("forearm.L", .045), ("forearm.R", .045)]
    return dict(verts=v, faces=f, col=col, uv=cloth_uv(v), bones=b, sigma=0.020 if sleeve == "short" else 0.014)


def _flat_uv(u, w):
    t = np.stack([u, w, np.full(len(u), -1.0)], -1)
    return t, t


def _front(z):
    """How far forward the chest is at height z."""
    return np.interp(z, [0.54, 0.60, 0.70, 0.80, 0.85, 0.892], [-0.094, -0.091, -0.0885, -0.081, -0.062, -0.034])


def make_collar(kind="pointed", res=0.0028):
    def fn(p):
        q = p.copy()
        q[..., 0] = np.abs(q[..., 0])
        rr = np.linalg.norm((p[..., :2] - np.array([0, 0.010])) / np.array([1.06, 1.0]), axis=-1) - 0.052
        ring = np.sqrt(rr ** 2 + ((p[..., 2] - (0.884 + 0.25 * (p[..., 1] - 0.01))) * 0.42) ** 2) - 0.0065
        if kind == "band":
            return S.smax(ring, -S.capsule(p, (0, -0.02, 0.905), (0, -0.09, 0.862), 0.0095), 0.003)
        ring = S.smax(ring, -S.capsule(p, (0, -0.02, 0.89), (0, -0.09, 0.875), 0.011), 0.003)
        flap = S.convex_plate(q, [(0.004, 0.880), (0.022, 0.829), (0.031, 0.827), (0.060, 0.868), (0.046, 0.892), (0.022, 0.896)],
                              lambda w: -0.0625 - (0.878 - w[..., 2]) * 0.42 + np.maximum(w[..., 0] - 0.02, 0) * 0.62 + np.maximum(w[..., 2] - 0.872, 0) * 0.35, 0.0036, 0.004)
        return S.smin(ring, flap, 0.005)

    v, f = S.polygonise(fn, (-0.08, -0.11, 0.80), (0.08, 0.08, 0.92), res, 2)
    return dict(verts=v, faces=f, col=np.ones((len(v), 3)), uv=_flat_uv(v[:, 0] * 0.9 + 0.013, v[:, 2] * 0.9), bones=[("chest", .10)], sigma=0.020)


def make_placket(kind="full", res=0.0028):
    """The button strip: full length on a shirt, short on a henley."""
    lo = 0.522 if kind == "full" else 0.775

    def fn(p):
        x0 = 0.0 if kind == "full" else 0.35 * (p[..., 2] - 0.775) * 0.10
        d = np.abs(p[..., 0] - x0) - 0.0095
        d = S.smax(d, np.abs(p[..., 1] - _front(p[..., 2]) + 0.0010) - 0.0034, 0.002)
        return S.smax(S.smax(d, lo - p[..., 2], 0.002), p[..., 2] - 0.872, 0.002)

    v, f = S.polygonise(fn, (-0.03, -0.11, lo - 0.02), (0.03, -0.02, 0.89), res, 2)
    return dict(verts=v, faces=f, col=np.ones((len(v), 3)), uv=_flat_uv(v[:, 0], v[:, 2]), bones=[("hips", .10), ("hem", .10), ("spine", .10), ("chest", .10)], sigma=0.020)


def make_buttons(zs, res=0.0022):
    def fn(p):
        d = np.full(p.shape[:-1], 1.0, np.float32)
        for z in zs:
            y = float(_front(z)) - 0.0040
            b = S.ellipsoid(p, (0.0, y, z), (0.0062, 0.0030, 0.0062))
            d = np.minimum(d, S.smax(b, -S.ellipsoid(p, (0.0, y - 0.0032, z), (0.0032, 0.0016, 0.0032)), 0.001))
        return d

    v, f = S.polygonise(fn, (-0.012, -0.112, min(zs) - 0.015), (0.012, -0.03, max(zs) + 0.015), res, 1)
    return dict(verts=v, faces=f, col=np.ones((len(v), 3)), bones=[("hips", .10), ("hem", .10), ("spine", .10), ("chest", .10)], sigma=0.020)


def make_pocket(res=0.0028):
    def fn(p):
        x, z = p[..., 0], p[..., 2]
        y = -0.0815 + np.maximum(np.abs(x) - 0.02, 0) ** 2 * 7.0 - (0.80 - z) * 0.075
        d = S.smax(np.abs(x - 0.052) - 0.0235, np.abs(z - 0.752) - 0.0270, 0.005)
        d = S.smax(d, np.abs(p[..., 1] - y) - 0.0036, 0.002)
        return S.smax(d, -(np.abs(z - 0.7705) - 0.0008), 0.0006)

    v, f = S.polygonise(fn, (0.015, -0.11, 0.70), (0.09, -0.02, 0.80), res, 1)
    return dict(verts=v, faces=f, col=np.full((len(v), 3), 0.93), uv=_flat_uv(np.arctan2(v[:, 0], -v[:, 1] * 1.25) * 0.105, v[:, 2]), bones=[("spine", .10), ("chest", .10)], sigma=0.020)


def make_tilak():
    c = HC + np.array([0, -0.1375, 0.047])
    v, f = S.polygonise(lambda p: S.ellipsoid(p, c, (0.0042, 0.0050, 0.0058)), c - 0.012, c + 0.012, 0.0012, 0)
    return dict(verts=v, faces=f, col=np.ones((len(v), 3)), rigid="head")


def make_trousers(res=0.0052):
    def fn(p):
        q = p.copy()
        q[..., 0] = np.abs(q[..., 0])
        d = S.loft(p, [0.455, 0.515, 0.555, 0.60], [0.110, 0.106, 0.096, 0.088], [0.084, 0.079, 0.071, 0.063])
        a = S.path(q, [(0.056, 0, 0.51), (0.067, -0.006, 0.315), (0.068, 0.004, 0.20), (0.069, 0.008, 0.030)], [0.059, 0.049, 0.044, 0.044], 0.010)
        a = S.smax(a, 0.052 - p[..., 2], 0.004)
        a = np.maximum(a, 0.0035 - q[..., 0])
        d = S.smin(d, a, 0.014)
        z, th = q[..., 2], np.arctan2(q[..., 0] - 0.066, q[..., 1])
        d = d + 0.0024 * np.sin(z * 170 + th * 1.5) * np.exp(-((z - 0.31) / 0.035) ** 2)  # knee creases
        return d + 0.0030 * np.sin(z * 210 + th * 2) * np.exp(-((z - 0.085) / 0.028) ** 2)  # cloth stacking at the ankle

    v, f = S.polygonise(fn, (-0.16, -0.12, 0.03), (0.16, 0.12, 0.62), res, 2)
    seam = (np.abs(np.abs(v[:, 0]) - 0.066 - 0.045) < 0.0045)[:, None]
    col = np.repeat(1 + 0.10 * S.value_noise(v, 40, 9)[:, None], 3, 1)
    fade = np.exp(-((v[:, 2] - 0.40) / 0.07) ** 2)[:, None] * (v[:, 1:2] < -0.02) * 0.22  # worn thighs
    return dict(verts=v, faces=f, col=np.where(seam, col * 0.82, col + fade),
                bones=[("hips", .085), ("thigh.L", .052), ("thigh.R", .052), ("shin.L", .044), ("shin.R", .044)], sigma=0.016)


def make_shoe(side=1, res=0.0036):
    def fn(p):
        up = S.capsule(p, (0.068, 0.026, 0.040), (0.071, -0.062, 0.028), 0.033, 0.031)
        up = S.smin(up, S.ellipsoid(p, (0.071, -0.072, 0.026), (0.035, 0.034, 0.024)), 0.014)
        up = S.smin(up, S.capsule(p, (0.068, 0.014, 0.05), (0.068, 0.012, 0.088), 0.031, 0.028), 0.016)
        up = S.smax(up, p[..., 2] - 0.090, 0.004)
        sole = S.smin(S.ellipsoid(p, (0.073, -0.056, 0.005), (0.042, 0.062, 0.03)), S.ellipsoid(p, (0.068, 0.022, 0.005), (0.036, 0.044, 0.03)), 0.03)
        sole = S.smax(sole, np.abs(p[..., 2] - 0.009) - 0.0088, 0.002)
        for y in (-0.020, -0.036, -0.052):  # laces
            up = np.minimum(up, S.capsule(p, (0.056, y, 0.066 + y * 0.42), (0.086, y, 0.066 + y * 0.42), 0.0040))
        return np.minimum(S.smax(up, 0.006 - p[..., 2], 0.002), sole)

    v, f = S.polygonise(fn, (0.018, -0.15, -0.003), (0.128, 0.085, 0.10), res, 1)
    col = np.where(v[:, 2:3] < 0.0185, 3.2, 1.0) * np.ones(3)
    s = "L"
    if side < 0:
        v, f, s = v * np.array([-1, 1, 1]), f[:, ::-1], "R"
    return dict(verts=v, faces=f, col=col, rigid=f"foot.{s}")


def make_shorts(res=0.0052):
    def fn(p):
        q = p.copy()
        q[..., 0] = np.abs(q[..., 0])
        d = S.loft(p, [0.455, 0.515, 0.555, 0.60], [0.112, 0.108, 0.098, 0.090], [0.086, 0.080, 0.072, 0.064])
        a = S.capsule(q, (0.056, 0, 0.51), (0.069, -0.006, 0.325), 0.060, 0.066)
        a = S.smax(a, S.plane(q, (0.068, -0.006, 0.348), (0, 0, -1)), 0.005)
        a = np.maximum(a, 0.0035 - q[..., 0])
        d = S.smin(d, a, 0.014)
        return d + 0.0022 * np.sin(q[..., 2] * 95 + np.arctan2(q[..., 0] - 0.06, q[..., 1]) * 2) * np.clip((0.47 - p[..., 2]) / 0.08, 0, 1)

    v, f = S.polygonise(fn, (-0.16, -0.12, 0.32), (0.16, 0.12, 0.62), res, 2)
    col = np.repeat(1 + 0.08 * S.value_noise(v, 45, 9)[:, None], 3, 1)
    hem = (np.abs(v[:, 2] - 0.366) < 0.004)[:, None]
    return dict(verts=v, faces=f, col=np.where(hem, col * 0.72, col),
                bones=[("hips", .085), ("thigh.L", .055), ("thigh.R", .055), ("shin.L", .03), ("shin.R", .03)], sigma=0.018)


def make_arm(side=1, res=0.0030):
    el, wr = np.array([0.105, 0.005, 0.852]) + D * 0.155, np.array([0.105, 0.005, 0.852]) + D * 0.30
    n = np.array([-S45, 0, -S45])  # palm normal
    Y = np.array([0, 1.0, 0])

    def fn(p):
        d = S.path(p, [el - D * 0.10, el, el + D * 0.05, wr], [0.031, 0.0265, 0.0285, 0.0195], 0.004)
        R = np.stack([D, Y, n], 1)
        d = S.smin(d, S.ellipsoid(p, wr + D * 0.034, (0.034, 0.026, 0.0145), R), 0.012)
        fingers = None
        for _, y, L in FINGERS:
            b = wr + D * 0.054 + Y * y
            k = b + D * L * 0.5 + n * 0.003 + Y * y * 0.10
            t = b + D * L + n * 0.009 + Y * y * 0.14
            s = S.path(p, [b, b * 0.5 + k * 0.5, k, k * 0.5 + t * 0.5, t], [0.0086, 0.0077, 0.0083, 0.0072, 0.0062], 0.0015)
            fingers = s if fingers is None else S.smin(fingers, s, 0.0022)
        d = S.smin(d, fingers, 0.008)
        th = S.path(p, [wr + D * 0.012 - Y * 0.014, wr + D * 0.032 - Y * 0.033 + n * 0.004, wr + D * 0.056 - Y * 0.040 + n * 0.008],
                    [0.0110, 0.0095, 0.0075], 0.003)
        d = S.smin(d, th, 0.010)
        d = S.smin(d, S.ellipsoid(p, wr + D * 0.022 - Y * 0.017 + n * 0.006, (0.017, 0.012, 0.010), R), 0.010)  # base of the thumb
        for _, y, _L in FINGERS:  # knuckles
            d = S.smin(d, S.ellipsoid(p, wr + D * 0.054 + Y * y - n * 0.0055, (0.0065, 0.0058, 0.0048), R), 0.005)
        return d

    v, f = S.polygonise(fn, (0.13, -0.06, 0.52), (0.42, 0.07, 0.83), res, 1)
    spots = [(wr + D * 0.105, 0.03, (1.18, 0.82, 0.76), 0.6), (el + (0.02, 0, 0), 0.03, (0.85, 0.72, 0.70), 0.5)]
    for _, y, L in FINGERS:
        spots.append((wr + D * (0.054 + L) + Y * y * 1.14 + n * 0.0025, 0.0055, (1.35, 1.10, 1.05), 0.8))  # nails
        spots.append((wr + D * (0.054 + L * 0.5) + Y * y * 1.1 - n * 0.006, 0.0060, (0.80, 0.66, 0.64), 0.5))  # joint creases
    col = _tint(v, spots)
    s = "L"
    if side < 0:
        v, f, s = v * np.array([-1, 1, 1]), f[:, ::-1], "R"
    return dict(verts=v, faces=f, col=col, bones=[(f"{x}.{s}", .0085) for x, *_ in FINGERS] + [(f"upper_arm.{s}", .03), (f"forearm.{s}", .024), (f"hand.{s}", .02),
                                                  (f"fingers.{s}", .016), (f"thumb.{s}", .010)], sigma=0.0045)


def make_leg(side=1, res=0.0040):
    def fn(p):
        d = S.path(p, [(0.064, 0, 0.44), (0.066, -0.004, 0.318), (0.066, 0.008, 0.235), (0.068, 0.012, 0.085)],
                   [0.044, 0.0345, 0.0365, 0.0225], 0.010)
        d = S.smin(d, S.ellipsoid(p, (0.066, -0.026, 0.320), (0.020, 0.016, 0.022)), 0.014)
        foot = S.capsule(p, (0.068, 0.022, 0.036), (0.071, -0.052, 0.026), 0.0265, 0.0245)
        foot = S.smin(foot, S.ellipsoid(p, (0.071, -0.058, 0.025), (0.034, 0.030, 0.016)), 0.014)
        d = S.smin(d, foot, 0.024)
        for x, y, r in (((0.050, -0.090, .0125), (0.067, -0.092, .0098), (0.081, -0.086, .0090), (0.092, -0.077, .0083), (0.1010, -0.066, .0076))):
            d = S.smin(d, S.capsule(p, (x, y + 0.016, 0.022), (x, y, 0.020), r, r), 0.006)
        return S.smax(d, 0.010 - p[..., 2], 0.004)

    v, f = S.polygonise(fn, (0.01, -0.12, 0.0), (0.125, 0.07, 0.42), res, 1)
    col = _tint(v, [((0.066, -0.03, 0.32), 0.035, (0.80, 0.68, 0.66), 0.55), ((0.07, -0.09, 0.02), 0.03, (1.12, 0.82, 0.78), 0.5),
                    ((0.07, 0.0, 0.0), 0.05, (0.95, 0.78, 0.62), 0.5)])
    s = "L"
    if side < 0:
        v, f, s = v * np.array([-1, 1, 1]), f[:, ::-1], "R"
    return dict(verts=v, faces=f, col=col, bones=[(f"thigh.{s}", .036), (f"shin.{s}", .03), (f"foot.{s}", .028)], sigma=0.010)


def make_sandal(side=1, res=0.0036):
    def fn(p):
        sole = S.smin(S.ellipsoid(p, (0.073, -0.050, 0.005), (0.043, 0.056, 0.02)), S.ellipsoid(p, (0.068, 0.020, 0.005), (0.032, 0.040, 0.02)), 0.03)
        sole = np.maximum(sole, np.abs(p[..., 2] - 0.006) - 0.0062)
        def strap(y0, w, h):
            q = (p - np.array([0.072, y0, 0.012])) / np.array([1.0, 1.0, h])
            return np.maximum(np.abs(np.sqrt(q[..., 0] ** 2 + q[..., 2] ** 2) - 0.0395) - 0.0028, np.abs(q[..., 1] - 0.25 * q[..., 0]) - w)
        s = np.maximum(np.minimum(strap(-0.044, 0.010, 1.02), strap(-0.012, 0.008, 1.24)), 0.006 - p[..., 2])
        return np.minimum(sole, s)

    v, f = S.polygonise(fn, (0.018, -0.12, -0.004), (0.128, 0.07, 0.075), res, 1)
    col = np.where(v[:, 2:3] < 0.013, 0.62, 1.0) * np.ones(3)
    s = "L"
    if side < 0:
        v, f, s = v * np.array([-1, 1, 1]), f[:, ::-1], "R"
    return dict(verts=v, faces=f, col=col, rigid=f"foot.{s}")


def make_bag(res=0.0050, hole=False):
    """hole: the worn bag that has 'a window' low on its back."""
    def fn(p):
        d = S.rounded_box(p, (0, 0.142, 0.705), (0.098, 0.050, 0.115), 0.032)
        d += 0.0035 * S.value_noise(p, 30, 4) * np.clip((0.80 - p[..., 2]) / 0.1, 0, 1)
        flap = S.rounded_box(p, (0, 0.146, 0.765), (0.103, 0.055, 0.064), 0.030)
        pocket = S.rounded_box(p, (0, 0.196, 0.655), (0.066, 0.017, 0.042), 0.013)
        d = np.minimum(S.smin(d, pocket, 0.004), flap)
        for m in (1, -1):
            d = np.minimum(d, S.rounded_box(p, (m * 0.045, 0.199, 0.705), (0.008, 0.006, 0.030), 0.004))
        return np.minimum(d, S.path(p, [(0.02, 0.13, 0.822), (0.012, 0.135, 0.848), (-0.012, 0.135, 0.848), (-0.02, 0.13, 0.822)], [0.006] * 4))

    v, f = S.polygonise(fn, (-0.12, 0.07, 0.57), (0.12, 0.23, 0.87), res, 1)
    col = np.repeat(1 + 0.10 * S.value_noise(v, 40, 8)[:, None], 3, 1)
    buckle = (np.abs(np.abs(v[:, 0]) - 0.045) < 0.0085) & (v[:, 1] > 0.196) & (np.abs(v[:, 2] - 0.705) < 0.031)
    col[buckle] = (1.9, 3.6, 4.0)
    seam = np.abs(v[:, 2] - 0.703) < 0.004
    col[seam & ~buckle] *= 0.6
    if hole:
        a = np.arctan2(v[:, 2] - 0.632, v[:, 0] - 0.040)
        r = np.hypot((v[:, 0] - 0.040) / 0.030, (v[:, 2] - 0.632) / 0.022) * (1 + 0.10 * np.sin(a * 5 + 0.6) + 0.07 * np.sin(a * 9))
        back = v[:, 1] > 0.15
        col[back & (r < 1.28)] = (1.55, 1.50, 1.35)  # frayed, paler cloth round the edge
        col[back & (r < 1.0)] = (0.10, 0.08, 0.07)
    return dict(verts=v, faces=f, col=col, bones=[("chest", .1), ("spine", .06)], sigma=0.05)


def _catmull(y, t):
    y = np.concatenate([[2 * y[0] - y[1]], y, [2 * y[-1] - y[-2]]])
    i = np.minimum(t.astype(int), len(y) - 4)
    f = t - i
    a, b, c, d = y[i], y[i + 1], y[i + 2], y[i + 3]
    return 0.5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f ** 2 + (3 * b - a - 3 * c + d) * f ** 3)


def make_straps(res=0.0036):
    def fn(p):
        q = p.copy()
        q[..., 0] = np.abs(q[..., 0])
        pts = np.array([(0.058, 0.098, 0.800), (0.062, 0.058, 0.880), (0.064, 0.012, 0.900), (0.066, -0.044, 0.872), (0.070, -0.081, 0.812),
                        (0.080, -0.086, 0.745), (0.102, -0.060, 0.690), (0.121, 0.0, 0.665), (0.104, 0.062, 0.645), (0.085, 0.100, 0.635)])
        t = np.linspace(0, len(pts) - 1, 28)  # resample to a smooth ribbon
        pts = np.stack([_catmull(pts[:, k], t) for k in range(3)], -1)
        d = None
        for i in range(len(pts) - 1):
            a, b = pts[i], pts[i + 1]
            u = (b - a) / np.linalg.norm(b - a)
            m = (a + b) / 2
            out = np.array([m[0] * 0.35, m[1], 0.10 if m[2] > 0.86 else 0.0])
            out = out - u * (out @ u)
            out /= np.linalg.norm(out)
            R = np.stack([u, np.cross(out, u), out], 1)
            s = S.rounded_box(q, m, (np.linalg.norm(b - a) / 2 + 0.005, 0.0125, 0.0042), 0.0030, R)
            d = s if d is None else S.smin(d, s, 0.004)
        return d

    v, f = S.polygonise(fn, (-0.14, -0.11, 0.61), (0.14, 0.12, 0.92), res, 2)
    return dict(verts=v, faces=f, col=np.full((len(v), 3), 0.8), bones=[("chest", .1), ("spine", .08), ("shoulder.L", .03), ("shoulder.R", .03)], sigma=0.03)


def _torso(p):
    d = S.loft(p, [0.515, 0.60, 0.70, 0.80, 0.850, 0.892], [0.122, 0.112, 0.112, 0.114, 0.092, 0.046], [0.094, 0.086, 0.084, 0.080, 0.066, 0.044], [0, -0.004, -0.004, 0.0, 0.006, 0.012])
    q = p.copy()
    q[..., 0] = np.abs(q[..., 0])
    return S.smin(d, S.capsule(q, SH, SH + D * 0.05, 0.044, 0.050), 0.026)


def make_saree(edge=(1.6, 1.3, 0.5), res=0.0056):
    """The draped skirt: gathered pleats in front, a woven border at the hem."""
    def fn(p):
        d = S.loft(p, [0.022, 0.10, 0.30, 0.47, 0.56, 0.635], [0.152, 0.142, 0.126, 0.126, 0.124, 0.110], [0.128, 0.120, 0.106, 0.100, 0.098, 0.086], [0.0, 0.0, 0.0, 0.0, 0.0, -0.002])
        a = np.arctan2(p[..., 0], -p[..., 1])
        low = np.clip((0.60 - p[..., 2]) / 0.45, 0, 1)
        front = np.exp(-((p[..., 0] - 0.015) / 0.045) ** 2) * (p[..., 1] < 0)
        d = d + 0.0060 * np.sin(p[..., 0] * 330) * front * (0.25 + 0.75 * low) + 0.0045 * low * np.sin(a * 9 + 1.5 * np.sin(p[..., 2] * 7))
        return d + 0.0022 * np.sin((p[..., 2] * 60 + p[..., 0] * 45)) * np.exp(-((p[..., 2] - 0.50) / 0.07) ** 2)

    v, f = S.polygonise(fn, (-0.18, -0.16, 0.01), (0.18, 0.16, 0.66), res, 2)
    col = np.repeat(1 + 0.07 * S.value_noise(v, 34, 5)[:, None], 3, 1)
    band = ((v[:, 2] < 0.075) & (v[:, 2] > 0.030)) | (np.abs(v[:, 2] - 0.090) < 0.004)
    col = np.where(band[:, None], np.asarray(edge), col)
    return dict(verts=v, faces=f, col=col, bones=[("hips", .11), ("thigh.L", .06), ("thigh.R", .06), ("shin.L", .06), ("shin.R", .06)], sigma=0.045)


def make_pallu(edge=(1.6, 1.3, 0.5), res=0.0050):
    """Saree end: from the right hip across the chest, over the left shoulder and down the back."""
    a, b = np.array([-0.120, 0.585]), np.array([0.062, 0.880])
    u = (b - a) / np.linalg.norm(b - a)

    def across(p):
        return (p[..., 0] - a[0]) * u[1] - (p[..., 2] - a[1]) * u[0]

    def fn(p):
        t = _torso(p)
        shell = S.smax(t - 0.0125, 0.0040 - t, 0.002)
        c = across(p)
        front = np.abs(c - 0.004) - np.interp(p[..., 2], [0.58, 0.88], [0.066, 0.044])
        back = np.maximum(np.abs(p[..., 0] - 0.058) - np.interp(p[..., 2], [0.50, 0.88], [0.066, 0.044]), 0.540 - p[..., 2])
        k = np.clip(p[..., 1] / 0.03 + 0.5, 0, 1)
        fold = 0.0022 * np.sin(c * 420) * (1 - k) + 0.0022 * np.sin(p[..., 0] * 380) * k
        return S.smax(shell + fold, front * (1 - k) + back * k, 0.004)

    v, f = S.polygonise(fn, (-0.19, -0.14, 0.52), (0.19, 0.15, 0.93), res, 1)
    c = np.where(v[:, 1] < 0, np.abs(across(v) - 0.004) - np.interp(v[:, 2], [0.58, 0.88], [0.054, 0.034]), np.maximum(np.abs(v[:, 0] - 0.058) - np.interp(v[:, 2], [0.50, 0.88], [0.054, 0.034]), 0.565 - v[:, 2]))
    col = np.where((c > 0)[:, None], np.asarray(edge), 1 + 0.06 * S.value_noise(v, 40, 3)[:, None])
    return dict(verts=v, faces=f, col=col, bones=[("hips", .10), ("spine", .10), ("chest", .10), ("shoulder.L", .05)], sigma=0.025)


def make_cap(res=0.0044):
    """A child's cotton cricket cap with a stiff peak."""
    def fn(p):
        d = S.smax(head_core(p) - 0.036, HC[2] + 0.052 - 0.10 * p[..., 1] - p[..., 2], 0.006)
        brim = S.ellipsoid(p, HC + (0, -0.168, 0.060), (0.100, 0.098, 0.030))
        brim = S.smax(brim, np.abs(p[..., 2] - (HC[2] + 0.066 + 0.30 * (p[..., 1] + 0.15) - 1.6 * p[..., 0] ** 2)) - 0.0042, 0.002)
        return S.smin(S.smin(d, brim, 0.006), S.ellipsoid(p, HC + (0, 0.012, 0.202), (0.010, 0.010, 0.007)), 0.003)

    v, f = S.polygonise(fn, (-0.24, -0.31, 1.09), (0.24, 0.24, 1.35), res, 2)
    az = np.arctan2(v[:, 0], -(v[:, 1] - 0.012))
    seam = np.abs((az / (np.pi / 3)) % 1 - 0.5) > 0.485
    return dict(verts=v, faces=f, col=np.where((seam & (v[:, 2] > 1.15))[:, None], 0.7, 1.0) * np.ones(3), rigid="head")


def make_bangles(side=1, count=4, res=0.0016):
    wr = np.array([0.105, 0.005, 0.852]) + D * 0.30

    def fn(p):
        out = None
        for i in range(count):
            q = p - (wr - D * (0.012 + 0.0075 * i))
            s = q @ D.astype(np.float32)
            r = np.linalg.norm(q - s[..., None] * D, axis=-1)
            d = np.hypot(r - 0.0262, s) - 0.0024
            out = d if out is None else np.minimum(out, d)
        return out

    c = wr - D * 0.024
    v, f = S.polygonise(fn, c - 0.048, c + 0.048, res, 0)
    tone = np.where((((v - wr) @ D) / 0.0075).round().astype(int)[:, None] % 2 == 0, (1.0, 1.0, 1.0), (0.75, 0.16, 0.30))
    s = "L"
    if side < 0:
        v, f, s = v * np.array([-1, 1, 1]), f[:, ::-1], "R"
    return dict(verts=v, faces=f, col=tone, rigid=f"forearm.{s}")


def capsule_weights(v, spec, bone_table, sigma):
    names = [n for n, _ in spec]
    d = np.stack([S.segment_distance(v, bone_table[n][1], bone_table[n][2]) - r for n, r in spec], -1)
    w = np.exp(-(d - d.min(-1, keepdims=True)) / sigma)
    w[w < 0.02] = 0
    w /= w.sum(-1, keepdims=True)
    return {n: w[:, i] for i, n in enumerate(names)}


def sculpt_parts(spec):
    """spec: the whole character design. Everything is sculpted at one size; `proportions` then ages it."""
    w, face = spec.get("wardrobe", {}), spec.get("face", {})
    shape = {k: v for k, v in face.items() if k in FACE}
    top = w.get("top", "shirt")
    parts = {"head": make_head(shape, face.get("beard", 0.0), face.get("lips", 0.0), face.get("moustache", 0.0)), "hair": make_hair(**w.get("hair", {}), face=shape), "shirt": make_shirt(w.get("sleeve", "short")),
             "arm_L": make_arm(1), "arm_R": make_arm(-1)}
    if top != "blouse":
        parts["collar"] = make_collar("band" if top == "henley" else "pointed")
        parts["placket"] = make_placket("henley" if top == "henley" else "full")
        parts["buttons"] = make_buttons((0.848, 0.806) if top == "henley" else (0.80, 0.735, 0.67, 0.605))
    if w.get("pocket"):
        parts["pocket"] = make_pocket()
    bottom = w.get("bottom", "shorts")
    if bottom == "trousers":
        parts["trousers"] = make_trousers()
    elif bottom == "saree":
        parts |= {"saree": make_saree(w.get("border", (1.6, 1.3, 0.5))), "pallu": make_pallu(w.get("border", (1.6, 1.3, 0.5)))}
    else:
        parts["shorts"] = make_shorts()
    feet = w.get("feet", "sandals")
    if feet == "shoes":
        parts |= {"shoe_L": make_shoe(1), "shoe_R": make_shoe(-1)}
    else:
        parts |= {"leg_L": make_leg(1), "leg_R": make_leg(-1)}
        if feet == "sandals":
            parts |= {"sandal_L": make_sandal(1), "sandal_R": make_sandal(-1)}
    if face.get("tilak"):
        parts["tilak"] = make_tilak()
    if w.get("cap"):
        parts["cap"] = make_cap()
    if w.get("bangles"):
        parts |= {"bangles_L": make_bangles(1), "bangles_R": make_bangles(-1)}
    if w.get("school_bag", False):
        parts |= {"bag": make_bag(hole=w.get("bag_hole", False)), "straps": make_straps()}
    return parts


def build_parts(spec):
    """As sculpt_parts, but each design is sculpted only once: later scenes, episodes and workers load it from disk."""
    import hashlib
    import json
    import os
    from pathlib import Path

    from ..paths import private_root

    look = {k: spec.get(k) for k in ("wardrobe", "face")}  # colours and proportions are applied later and need no new sculpt
    h = hashlib.sha256(json.dumps(look, sort_keys=True).encode())
    for f in ("body.py", "sdf.py", "skeleton.py"):
        h.update(Path(__file__).with_name(f).read_bytes())
    p = private_root() / "asset_cache" / f"{h.hexdigest()[:20]}.npz"
    if p.exists():
        with np.load(p, allow_pickle=False) as z:
            meta = json.loads(str(z["meta"]))
            out = {}
            for part, m in meta.items():
                d = {k: z[f"{part}/{k}"] for k in ("verts", "faces", "col")}
                if m["uv"]:
                    d["uv"] = (z[f"{part}/uv0"], z[f"{part}/uv1"])
                if m["weights"]:
                    d["weights"] = {n: z[f"{part}/w{i}"] for i, n in enumerate(m["weights"])}
                d |= m["rest"]
                out[part] = d
            return out
    parts, arr, meta = sculpt_parts(spec), {}, {}
    for part, d in parts.items():
        arr |= {f"{part}/{k}": np.asarray(d[k]) for k in ("verts", "faces", "col")}
        if d.get("uv"):
            arr[f"{part}/uv0"], arr[f"{part}/uv1"] = d["uv"]
        w = list(d.get("weights") or {})
        arr |= {f"{part}/w{i}": d["weights"][n] for i, n in enumerate(w)}
        meta[part] = {"uv": bool(d.get("uv")), "weights": w, "rest": {k: v for k, v in d.items() if k in ("rigid", "bones", "sigma")}}
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(f"{p.stem}_{os.getpid()}.tmp.npz")
    np.savez(tmp, meta=json.dumps(meta), **arr)
    tmp.replace(p)
    return parts
