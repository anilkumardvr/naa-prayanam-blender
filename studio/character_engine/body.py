"""Sculpted parts of the stylised child/young character. Returns plain meshes + colour + bones.

A part is: dict(verts, faces, col (N,3) linear multiplier, bones=[(name, radius)] or rigid=bone).
"""
from __future__ import annotations

import numpy as np

from . import sdf as S
from .skeleton import S45

HC = np.array([0.0, 0.0, 1.080])  # centre of the head
D = np.array([S45, 0, -S45])


def head_core(p, jaw=1.0):
    d = S.ellipsoid(p, HC + (0, 0.012, 0.026), (0.146, 0.150, 0.138))
    d = S.smin(d, S.ellipsoid(p, HC + (0, -0.030, -0.062), (0.125 * jaw, 0.106, 0.088)), 0.055)
    for m in (1, -1):
        d = S.smin(d, S.ellipsoid(p, HC + (m * 0.066, -0.070, -0.056), (0.052, 0.046, 0.048)), 0.035)
    return S.smin(d, S.ellipsoid(p, HC + (0, -0.084, -0.116), (0.044, 0.030, 0.024)), 0.050)


def head(p, jaw=1.0):
    d = head_core(p, jaw)
    for m in (1, -1):  # shallow sockets so that eyes sit in the face, not on it
        d = S.smax(d, -S.ellipsoid(p, HC + (m * 0.057, -0.150, 0.004), (0.043, 0.030, 0.046)), 0.022)
    d = S.smin(d, S.capsule(p, HC + (0, -0.128, 0.012), HC + (0, -0.147, -0.030), 0.008, 0.013), 0.024)
    d = S.smin(d, S.ellipsoid(p, HC + (0, -0.153, -0.034), (0.0175, 0.0165, 0.0145)), 0.010)
    for m in (1, -1):
        d = S.smin(d, S.ellipsoid(p, HC + (m * 0.0135, -0.142, -0.038), (0.0085, 0.0105, 0.0080)), 0.007)
        R = S.rot(rx=0.12, rz=m * 0.42)
        e = S.ellipsoid(p, HC + (m * 0.150, 0.016, -0.014), (0.015, 0.031, 0.043), R)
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


def make_head(res=0.0042):
    v, f = S.polygonise(head, (-0.19, -0.19, 0.86), (0.19, 0.19, 1.26), res, 2)
    warm = (1.35, 0.72, 0.62)
    spots = [((m * 0.072, -0.115, 1.028), 0.036, warm, 0.55) for m in (1, -1)]
    spots += [((m * 0.16, 0.0, 1.066), 0.045, (1.25, 0.75, 0.68), 0.5) for m in (1, -1)]
    spots += [((0, -0.165, 1.046), 0.020, warm, 0.45)]
    spots += [((m * 0.057, -0.12, 1.128), 0.026, (0.80, 0.70, 0.70), 0.35) for m in (1, -1)]
    spots += [((0, -0.05, 0.955), 0.05, (0.72, 0.62, 0.62), 0.6)]
    w = np.clip((v[:, 2] - 0.885) / 0.075, 0, 1)
    w = w * w * (3 - 2 * w)
    return dict(verts=v, faces=f, col=_tint(v, spots), weights={"head": w, "neck": (1 - w) * 0.6, "chest": (1 - w) * 0.4})


def scalp_radius(dirs):
    """Distance from the head centre to the head surface along unit directions."""
    lo, hi = np.zeros(len(dirs)), np.full(len(dirs), 0.25)
    for _ in range(24):
        mid = (lo + hi) / 2
        inside = head_core((HC + dirs * mid[:, None]).astype(np.float32)) < 0
        lo, hi = np.where(inside, mid, lo), np.where(inside, hi, mid)
    return lo


def _dir(az, el):
    """az 0 = front (-Y), +90 = character's left (+X)."""
    return np.array([np.sin(az) * np.cos(el), -np.cos(az) * np.cos(el), np.sin(el)])


def make_hair(seed=3, res=0.0036, length=1.0, side_part=0.35):
    """Layered, combed locks radiating from a crown swirl: sculpted, not a helmet."""
    rng = np.random.default_rng(seed)
    crown = _dir(np.radians(150), np.radians(66))
    lo, hi = np.array([-0.225, -0.225, 0.95]), np.array([0.225, 0.235, 1.31])
    n = np.ceil((hi - lo) / res).astype(int) + 1
    ax = [lo[i] + np.arange(n[i]) * res for i in range(3)]
    grid = np.stack(np.meshgrid(*ax, indexing="ij"), -1).astype(np.float32)
    q = grid - HC
    rad = np.linalg.norm(q, axis=-1) + 1e-6
    az, el = np.arctan2(q[..., 0], -q[..., 1]), np.arcsin(np.clip(q[..., 2] / rad, -1, 1))
    a = np.abs(az)
    line = np.interp(a, np.radians([0, 38, 62, 80, 100, 118, 150, 180]), np.radians([44, 41, 26, 10, 14, -12, -24, -27]))
    cap = np.maximum(head_core(grid) - 0.012, (line - el) * 0.13)
    vol = np.where(cap > 0.02, 0.02, cap)

    def lock(end_az, end_el, r0, lift, bend, tip_out):
        nonlocal vol
        e = _dir(end_az, end_el)
        t = np.linspace(0, 1, 9)
        om = np.arccos(np.clip(crown @ e, -1, 1))
        pts = (np.sin((1 - t) * om)[:, None] * crown + np.sin(t * om)[:, None] * e) / np.sin(om)
        side = np.cross(crown, e)
        side /= np.linalg.norm(side)
        pts = pts + side * (np.sin(t * np.pi * 0.9) * bend)[:, None] + side * (bend * -0.6 * t ** 3)[:, None]
        pts /= np.linalg.norm(pts, axis=1)[:, None]
        r = scalp_radius(pts) + 0.006 + lift * np.sin(np.pi * np.clip(t * 0.95 + 0.05, 0, 1)) + tip_out * t ** 3
        P = HC + pts * r[:, None]
        radii = r0 * np.interp(t, [0, 0.35, 0.75, 1], [0.55, 1.0, 0.72, 0.10])
        a0 = np.maximum(((P.min(0) - 0.045 - lo) / res).astype(int), 0)
        b0 = np.minimum(((P.max(0) + 0.045 - lo) / res).astype(int) + 1, n)
        sl = tuple(slice(i, j) for i, j in zip(a0, b0))
        d = S.path(grid[sl], P, radii, 0.004)
        vol[sl] = S.smin(vol[sl], d, 0.0045)

    for az0 in np.linspace(-180, 180, 26, endpoint=False):  # under layer around the sides and back
        z = np.degrees(np.interp(abs(np.radians(az0)), np.radians([0, 40, 65, 82, 105, 130, 180]), np.radians([40, 36, 20, 4, 6, -20, -30])))
        lock(np.radians(az0 + rng.uniform(-5, 5)), np.radians(z + rng.uniform(-5, 4)), rng.uniform(0.018, 0.024) * length,
             rng.uniform(0.008, 0.013), rng.uniform(-0.10, 0.10), rng.uniform(0.001, 0.007))
    for az0 in np.linspace(-165, 165, 17):  # upper layer: volume
        lock(np.radians(az0), np.radians(rng.uniform(40, 54)), rng.uniform(0.020, 0.026), rng.uniform(0.016, 0.022),
             rng.uniform(-0.16, 0.16), rng.uniform(0.004, 0.011))
    for az0, e0, b0, r0 in ((-56, 24, 0.26, 0.021), (-38, 28, 0.30, 0.024), (-20, 31, 0.33, 0.026), (-2, 32, 0.32, 0.025),
                            (15, 34, 0.26, 0.022), (31, 35, 0.16, 0.019), (47, 29, 0.05, 0.018)):  # swept fringe
        lock(np.radians(az0), np.radians(e0), r0, 0.022, b0, 0.012)
    lock(np.radians(-165), np.radians(62), 0.010, 0.020, 0.25, 0.034)  # cowlick
    from skimage.measure import marching_cubes

    v, f, _, _ = marching_cubes(vol, 0.0, spacing=(res,) * 3)
    v = S.laplacian(v + lo, f, 1)
    tone = 1 + 0.22 * S.value_noise(v * np.array([1, 1, 0.35]), 60, 5)[:, None]
    return dict(verts=v, faces=f, col=np.repeat(np.clip(tone, 0.5, 1.7), 3, 1), rigid="head")


def make_shirt(res=0.0048):
    sh = np.array([0.092, 0.005, 0.846])

    def fn(p):
        d = S.loft(p, [0.515, 0.60, 0.70, 0.80, 0.850, 0.892], [0.122, 0.112, 0.112, 0.114, 0.092, 0.046],
                   [0.094, 0.086, 0.084, 0.080, 0.066, 0.044], [0, -0.004, -0.004, 0.0, 0.006, 0.012])
        q = p.copy()
        q[..., 0] = np.abs(q[..., 0])
        a = S.capsule(q, sh, sh + D * 0.130, 0.042, 0.058)
        a = S.smax(a, S.plane(q, sh + D * 0.112, D), 0.004)
        d = S.smin(d, a, 0.026)
        # hand-sculpted cloth folds: radiate from the armpit, gather at the hem
        r = np.linalg.norm(q - np.array([0.10, 0, 0.80]), axis=-1)
        folds = 0.0022 * np.sin(r * 150 + 2 * np.sin(q[..., 1] * 40)) * np.exp(-((r - 0.085) / 0.05) ** 2)
        hem = 0.0011 * np.sin(np.arctan2(p[..., 0], -p[..., 1]) * 9 + 1.3) * np.clip((0.63 - p[..., 2]) / 0.11, 0, 1)
        return d + folds + hem

    v, f = S.polygonise(fn, (-0.24, -0.13, 0.50), (0.24, 0.13, 0.91), res, 2)
    n = S.value_noise(v, 38, 2)[:, None]
    col = np.repeat(1 + 0.07 * n, 3, 1)
    low = np.clip((0.60 - v[:, 2]) / 0.1, 0, 1)[:, None]
    col *= 1 - low * np.array([0.05, 0.10, 0.16])  # dust picked up at the hem
    return dict(verts=v, faces=f, col=col, bones=[("hips", .10), ("spine", .10), ("chest", .10), ("shoulder.L", .05), ("shoulder.R", .05),
                                                  ("upper_arm.L", .05), ("upper_arm.R", .05)], sigma=0.020)


def make_trim(res=0.0030):
    """Collar, placket, pocket and buttons."""
    def fn(p):
        q = p.copy()
        q[..., 0] = np.abs(q[..., 0])
        ring = np.sqrt((np.linalg.norm((p[..., :2] - np.array([0, 0.010])) / np.array([1.06, 1.0]), axis=-1) - 0.052) ** 2
                       + ((p[..., 2] - (0.884 + 0.25 * (p[..., 1] - 0.01))) * 0.42) ** 2) - 0.0065
        ring = S.smax(ring, -S.capsule(p, (0, -0.02, 0.89), (0, -0.09, 0.875), 0.011), 0.003)
        flap = S.convex_plate(q, [(0.004, 0.878), (0.018, 0.845), (0.047, 0.838), (0.060, 0.868), (0.046, 0.892), (0.022, 0.896)],
                              lambda w: -0.0625 - (0.878 - w[..., 2]) * 0.42 + np.maximum(w[..., 0] - 0.02, 0) * 0.62 + np.maximum(w[..., 2] - 0.872, 0) * 0.35, 0.0040, 0.003)
        d = S.smin(ring, flap, 0.005)
        for z in (0.80, 0.735, 0.67, 0.605):
            y = np.interp(z, [0.60, 0.70, 0.80], [-0.091, -0.089, -0.081])
            d = np.minimum(d, S.ellipsoid(p, (0.0, y, z), (0.0062, 0.0035, 0.0062)))
        return d

    v, f = S.polygonise(fn, (-0.08, -0.11, 0.58), (0.08, 0.08, 0.92), res, 1)
    return dict(verts=v, faces=f, col=np.ones((len(v), 3)), bones=[("hips", .10), ("spine", .10), ("chest", .10)], sigma=0.020)


def make_shorts(res=0.0052):
    def fn(p):
        q = p.copy()
        q[..., 0] = np.abs(q[..., 0])
        d = S.loft(p, [0.455, 0.52, 0.60], [0.112, 0.114, 0.104], [0.086, 0.088, 0.078])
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


def make_arm(side=1, res=0.0034):
    el, wr = np.array([0.105, 0.005, 0.852]) + D * 0.155, np.array([0.105, 0.005, 0.852]) + D * 0.30
    n = np.array([-S45, 0, -S45])  # palm normal
    Y = np.array([0, 1.0, 0])

    def fn(p):
        d = S.path(p, [el - D * 0.10, el, el + D * 0.05, wr], [0.031, 0.0265, 0.0285, 0.0195], 0.004)
        R = np.stack([D, Y, n], 1)
        d = S.smin(d, S.ellipsoid(p, wr + D * 0.034, (0.034, 0.026, 0.0145), R), 0.012)
        fingers = None
        for _i, (y, L) in enumerate(((-0.0195, .043), (-0.0065, .049), (0.0065, .047), (0.0190, .037))):
            b = wr + D * 0.054 + Y * y
            k = b + D * L * 0.5 + n * 0.003 + Y * y * 0.10
            t = b + D * L + n * 0.011 + Y * y * 0.14
            s = S.path(p, [b, k, t], [0.0084, 0.0082, 0.0066], 0.002)
            fingers = s if fingers is None else S.smin(fingers, s, 0.0022)
        d = S.smin(d, fingers, 0.008)
        th = S.path(p, [wr + D * 0.012 - Y * 0.014, wr + D * 0.032 - Y * 0.033 + n * 0.004, wr + D * 0.056 - Y * 0.040 + n * 0.008],
                    [0.0110, 0.0095, 0.0075], 0.003)
        return S.smin(d, th, 0.010)

    v, f = S.polygonise(fn, (0.13, -0.06, 0.52), (0.42, 0.07, 0.83), res, 1)
    spots = [(wr + D * 0.105, 0.03, (1.18, 0.82, 0.76), 0.6), (el + (0.02, 0, 0), 0.03, (0.85, 0.72, 0.70), 0.5)]
    col = _tint(v, spots)
    s = "L"
    if side < 0:
        v, f, s = v * np.array([-1, 1, 1]), f[:, ::-1], "R"
    return dict(verts=v, faces=f, col=col, bones=[(f"upper_arm.{s}", .03), (f"forearm.{s}", .024), (f"hand.{s}", .02),
                                                  (f"fingers.{s}", .016), (f"thumb.{s}", .010)], sigma=0.007)


def make_leg(side=1, res=0.0040):
    def fn(p):
        d = S.path(p, [(0.064, 0, 0.44), (0.066, -0.004, 0.318), (0.066, 0.008, 0.235), (0.068, 0.012, 0.085)],
                   [0.044, 0.0345, 0.0365, 0.0225], 0.010)
        d = S.smin(d, S.ellipsoid(p, (0.066, -0.026, 0.320), (0.020, 0.016, 0.022)), 0.014)
        foot = S.capsule(p, (0.068, 0.022, 0.036), (0.071, -0.052, 0.026), 0.0265, 0.0245)
        foot = S.smin(foot, S.ellipsoid(p, (0.071, -0.058, 0.025), (0.034, 0.030, 0.016)), 0.014)
        d = S.smin(d, foot, 0.024)
        for _i, (x, y, r) in enumerate(((0.050, -0.090, .0125), (0.067, -0.092, .0098), (0.081, -0.086, .0090), (0.092, -0.077, .0083), (0.1010, -0.066, .0076))):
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


def make_bag(res=0.0050):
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
    return dict(verts=v, faces=f, col=col, bones=[("chest", .1), ("spine", .06)], sigma=0.05)


def make_straps(res=0.0036):
    def fn(p):
        q = p.copy()
        q[..., 0] = np.abs(q[..., 0])
        pts = np.array([(0.058, 0.098, 0.800), (0.062, 0.058, 0.880), (0.064, 0.012, 0.900), (0.066, -0.044, 0.872), (0.070, -0.081, 0.812),
                        (0.080, -0.086, 0.745), (0.102, -0.060, 0.690), (0.121, 0.0, 0.665), (0.104, 0.062, 0.645), (0.085, 0.100, 0.635)])
        d = None
        for i in range(len(pts) - 1):
            a, b = pts[i], pts[i + 1]
            u = (b - a) / np.linalg.norm(b - a)
            m = (a + b) / 2
            out = np.array([m[0] * 0.35, m[1], 0.10 if m[2] > 0.86 else 0.0])
            out = out - u * (out @ u)
            out /= np.linalg.norm(out)
            R = np.stack([u, np.cross(out, u), out], 1)
            s = S.rounded_box(q, m, (np.linalg.norm(b - a) / 2 + 0.006, 0.0125, 0.0045), 0.0035, R)
            d = s if d is None else S.smin(d, s, 0.007)
        return d

    v, f = S.polygonise(fn, (-0.14, -0.11, 0.61), (0.14, 0.12, 0.92), res, 2)
    return dict(verts=v, faces=f, col=np.full((len(v), 3), 0.8), bones=[("chest", .1), ("spine", .08), ("shoulder.L", .03), ("shoulder.R", .03)], sigma=0.03)


def capsule_weights(v, spec, bone_table, sigma):
    names = [n for n, _ in spec]
    d = np.stack([S.segment_distance(v, bone_table[n][1], bone_table[n][2]) - r for n, r in spec], -1)
    w = np.exp(-(d - d.min(-1, keepdims=True)) / sigma)
    w[w < 0.02] = 0
    w /= w.sum(-1, keepdims=True)
    return {n: w[:, i] for i, n in enumerate(names)}


def build_parts(spec):
    """spec: wardrobe flags from the character YAML."""
    parts = {"head": make_head(), "hair": make_hair(**spec.get("hair", {})), "shirt": make_shirt(), "trim": make_trim(), "shorts": make_shorts(),
             "arm_L": make_arm(1), "arm_R": make_arm(-1), "leg_L": make_leg(1), "leg_R": make_leg(-1)}
    if spec.get("sandals", True):
        parts |= {"sandal_L": make_sandal(1), "sandal_R": make_sandal(-1)}
    if spec.get("school_bag", False):
        parts |= {"bag": make_bag(), "straps": make_straps()}
    return parts
