"""Signed-distance sculpting. Organic forms are smooth-blended volumes, polygonised once.

Pure numpy + scikit-image: no Blender import, so shapes can be unit-tested anywhere.
"""
from __future__ import annotations

import numpy as np


def smin(a, b, k):
    """Polynomial smooth union: like pressing two pieces of clay together."""
    if k <= 0:
        return np.minimum(a, b)
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b * (1 - h) + a * h - k * h * (1 - h)


def smax(a, b, k):
    return -smin(-a, -b, k)


def rot(rx=0.0, ry=0.0, rz=0.0):
    cx, sx, cy, sy, cz, sz = np.cos(rx), np.sin(rx), np.cos(ry), np.sin(ry), np.cos(rz), np.sin(rz)
    X = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    Y = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Z = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return Z @ Y @ X


def ellipsoid(p, c, r, R=None):
    q = p - np.asarray(c, np.float32)
    if R is not None:
        q = q @ np.asarray(R, np.float32)
    r = np.asarray(r, np.float32)
    k0 = np.linalg.norm(q / r, axis=-1)
    k1 = np.linalg.norm(q / (r * r), axis=-1)
    return np.where(k1 > 1e-9, k0 * (k0 - 1) / np.maximum(k1, 1e-9), -float(r.min()))


def capsule(p, a, b, ra, rb=None):
    rb = ra if rb is None else rb
    a, b = np.asarray(a, np.float32), np.asarray(b, np.float32)
    ab = b - a
    t = np.clip(((p - a) @ ab) / max(float(ab @ ab), 1e-12), 0, 1)
    d = np.linalg.norm(p - (a + t[..., None] * ab), axis=-1)
    return d - (ra + (rb - ra) * t)


def segment_distance(p, a, b):
    return capsule(p, a, b, 0.0)


def plane(p, point, normal):
    """Negative on the side the normal points away from."""
    n = np.asarray(normal, np.float32)
    n = n / np.linalg.norm(n)
    return (p - np.asarray(point, np.float32)) @ n


def rounded_box(p, c, half, r, R=None):
    q = p - np.asarray(c, np.float32)
    if R is not None:
        q = q @ np.asarray(R, np.float32)
    q = np.abs(q) - (np.asarray(half, np.float32) - r)
    return np.linalg.norm(np.maximum(q, 0), axis=-1) + np.minimum(q.max(-1), 0) - r


def loft(p, zs, rx, ry, cy=None, power=2.2):
    """Vertical garment/body loft with super-elliptic sections."""
    z = p[..., 2]
    X, Y = np.interp(z, zs, rx), np.interp(z, zs, ry)
    C = np.interp(z, zs, cy) if cy is not None else 0.0
    k = (np.abs(p[..., 0] / X) ** power + np.abs((p[..., 1] - C) / Y) ** power) ** (1 / power)
    side = (k - 1) * np.minimum(X, Y)
    return np.maximum(side, np.maximum(zs[0] - z, z - zs[-1]))


def path(p, pts, radii, k=0.0):
    d = None
    for i in range(len(pts) - 1):
        s = capsule(p, pts[i], pts[i + 1], radii[i], radii[i + 1])
        d = s if d is None else smin(d, s, k)
    return d


def polygonise(fn, lo, hi, res, smooth=2):
    """Evaluate fn on a grid and extract its surface. Returns (verts, faces)."""
    from skimage.measure import marching_cubes

    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    n = np.ceil((hi - lo) / res).astype(int) + 1
    ax = [lo[i] + np.arange(n[i]) * res for i in range(3)]
    grid = np.stack(np.meshgrid(*ax, indexing="ij"), -1).astype(np.float32)
    vol = fn(grid)
    if not (vol.min() < 0 < vol.max()):
        raise ValueError("shape is empty or fills the whole sampling volume")
    v, f, _, _ = marching_cubes(vol, 0.0, spacing=(res,) * 3)
    v = v + lo
    return laplacian(v, f, smooth), f


def laplacian(v, f, iterations=2, lam=0.5):
    if not iterations:
        return v
    e = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
    e = np.concatenate([e, e[:, ::-1]])
    deg = np.bincount(e[:, 0], minlength=len(v))[:, None]
    for _ in range(iterations):
        s = np.stack([np.bincount(e[:, 0], v[e[:, 1], i], minlength=len(v)) for i in range(3)], -1)
        v = v + lam * (s / np.maximum(deg, 1) - v)
    return v


def value_noise(p, scale, seed=0):
    """Cheap smooth noise in [-1, 1]: a sum of rotated sines."""
    rng = np.random.default_rng(seed)
    out = np.zeros(p.shape[:-1])
    for _ in range(6):
        w = rng.normal(size=3)
        w /= np.linalg.norm(w)
        out += np.sin((p @ w) * scale * rng.uniform(0.7, 1.4) + rng.uniform(0, 6.28))
    return out / 6 * 1.6


def convex_plate(p, poly, y_of_z, thickness, r=0.002):
    """Flat garment piece: a convex (x, z) outline (counter-clockwise from the front) laid on a sloped surface."""
    poly = np.asarray(poly, float)
    d = None
    for i in range(len(poly)):
        a, b = poly[i], poly[(i + 1) % len(poly)]
        e = (b - a) / np.linalg.norm(b - a)
        q = (p[..., 0] - a[0]) * e[1] - (p[..., 2] - a[1]) * e[0]
        d = q if d is None else smax(d, q, r)
    return smax(d, np.abs(p[..., 1] - y_of_z(p)) - thickness, r)
