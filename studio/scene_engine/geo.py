"""Mesh helpers shared by all environments. Merged scatters keep render sync fast on CPU runners."""
from __future__ import annotations

import math

import bpy
import numpy as np


def mesh(name, v, f, mat, coll, col=None, smooth=True):
    me = bpy.data.meshes.new(name)
    v = np.asarray(v, np.float32)
    if isinstance(f, np.ndarray):
        n, k = f.shape
        me.vertices.add(len(v))
        me.vertices.foreach_set("co", v.ravel())
        me.loops.add(n * k)
        me.loops.foreach_set("vertex_index", f.astype(np.int32).ravel())
        me.polygons.add(n)
        me.polygons.foreach_set("loop_start", np.arange(0, n * k, k, dtype=np.int32))
        me.update(calc_edges=True)
    else:
        me.from_pydata(v.tolist(), [], f)
    me.polygons.foreach_set("use_smooth", np.full(len(me.polygons), smooth))
    if col is not None:
        a = me.color_attributes.new("col", "FLOAT_COLOR", "POINT")
        c = np.ones((len(v), 4), np.float32)
        c[:, :3] = col
        a.data.foreach_set("color", c.ravel())
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    coll.objects.link(o)
    return o


def frames(P):
    P = np.asarray(P, float)
    T = np.gradient(P, axis=0)
    T /= np.linalg.norm(T, axis=1)[:, None]
    up = np.array([0, 0, 1.0]) if abs(T[0, 2]) < 0.9 else np.array([1.0, 0, 0])
    N = np.cross(T, up)
    N /= np.linalg.norm(N, axis=1)[:, None] + 1e-9
    return T, N, np.cross(N, T)


def tube(P, r, seg=10, cap=True):
    P = np.asarray(P, float)
    r = np.broadcast_to(np.asarray(r, float), len(P))
    _, N, B = frames(P)
    a = np.linspace(0, 2 * math.pi, seg, endpoint=False)
    v = (P[:, None] + r[:, None, None] * (np.cos(a)[None, :, None] * N[:, None] + np.sin(a)[None, :, None] * B[:, None])).reshape(-1, 3)
    f = [[i * seg + j, i * seg + (j + 1) % seg, (i + 1) * seg + (j + 1) % seg, (i + 1) * seg + j] for i in range(len(P) - 1) for j in range(seg)]
    if cap:
        for e, base in ((0, 0), (len(P) - 1, (len(P) - 1) * seg)):
            v = np.concatenate([v, P[e][None]])
            c = len(v) - 1
            f += [[base + j, base + (j + 1) % seg, c, c] for j in range(seg)]
    return v, np.array(f)


def lathe(profile, seg=24):
    pr = np.asarray(profile, float)
    a = np.linspace(0, 2 * math.pi, seg, endpoint=False)
    v = np.stack([pr[:, None, 0] * np.cos(a), pr[:, None, 0] * np.sin(a), np.broadcast_to(pr[:, None, 1], (len(pr), seg))], -1).reshape(-1, 3)
    f = [[i * seg + j, i * seg + (j + 1) % seg, (i + 1) * seg + (j + 1) % seg, (i + 1) * seg + j] for i in range(len(pr) - 1) for j in range(seg)]
    return v, np.array(f)


def box(c, half, wobble=0.0, seed=0, n=4):
    """Hand-built block: subdivided with rounded, slightly uneven faces."""
    half = np.asarray(half, float)
    V, F = [], []
    g = np.linspace(-1, 1, n + 1)
    for ax in range(3):
        for s in (1, -1):
            a, b = (ax + 1) % 3, (ax + 2) % 3
            A, B = np.meshgrid(g, g, indexing="ij")
            p = np.zeros((*A.shape, 3))
            p[..., ax], p[..., a], p[..., b] = s, A, B
            k = len(V) * (n + 1) ** 2
            V.append(p.reshape(-1, 3))
            for i in range(n):
                for j in range(n):
                    q = [i * (n + 1) + j, (i + 1) * (n + 1) + j, (i + 1) * (n + 1) + j + 1, i * (n + 1) + j + 1]
                    F.append([k + x for x in (q if s > 0 else q[::-1])])
    v = np.concatenate(V) * half
    if wobble:
        r = np.random.default_rng(seed)
        w, ph = r.normal(size=(5, 3)) * 2.2, r.uniform(0, 6.28, (5, 3))
        v = v + wobble * np.sin(v[:, None, :] @ np.transpose(w[None], (0, 2, 1)) + ph[:, 0]).squeeze(1) @ (r.normal(size=(5, 3)) / 5)
    return v + np.asarray(c, float), np.array(F)


def join(parts):
    V, F, k = [], [], 0
    for v, f in parts:
        V.append(np.asarray(v))
        F.append(np.asarray(f) + k)
        k += len(v)
    return np.concatenate(V), np.concatenate(F)


def scatter(base_v, base_f, pos, scale, yaw, tilt=None, tilt_dir=None, col=None, extra_scale=None):
    """Replicate a small mesh N times into one mesh. Returns v, f, per-vertex colour."""
    n, m = len(pos), len(base_v)
    s = np.asarray(scale, float).reshape(n, -1)
    v = base_v[None] * (s[:, None, :] if s.shape[1] == 3 else s[:, None])
    if tilt is not None:
        c, q = np.cos(tilt)[:, None], np.sin(tilt)[:, None]
        v = np.stack([v[..., 0], v[..., 1] * c - v[..., 2] * q, v[..., 1] * q + v[..., 2] * c], -1)
    c, q = np.cos(yaw)[:, None], np.sin(yaw)[:, None]
    v = np.stack([v[..., 0] * c - v[..., 1] * q, v[..., 0] * q + v[..., 1] * c, v[..., 2]], -1) + np.asarray(pos)[:, None]
    f = base_f[None] + (np.arange(n) * m)[:, None, None]
    colr = np.repeat(np.asarray(col, float), m, 0) if col is not None else None
    return v.reshape(-1, 3), f.reshape(-1, base_f.shape[1]), colr


def tone(rng, n, amount=0.35, warm=0.12):
    """Random painterly brightness + hue multiplier."""
    b = 1 + rng.uniform(-amount, amount, n)
    w = rng.uniform(-warm, warm, n)
    return np.stack([b * (1 + w), b, b * (1 - w)], -1)
