"""Ageing by proportion. Every part is sculpted once at child size, then moved by one smooth map.

The same map moves mesh, bones and face shapes, so rigs, clips and expressions work at every age.
"""
from __future__ import annotations

import numpy as np

from .skeleton import S45, bones

D = np.array([S45, 0, -S45])
SH = np.array([0.105, 0.005, 0.852])
NECK = np.array([0.0, 0.005, 0.95])
CHILD = dict(leg=1.0, torso=1.0, neck=1.0, shoulders=1.0, waist=1.0, hips=1.0, depth=1.0, limb=1.0, arm=1.0, hand=1.0, foot=1.0, head=1.0, face_long=1.0, face_wide=1.0, eye=1.0, eye_tall=1.0)


class Proportions:
    def __init__(self, spec=None):
        bad = set(spec or {}) - set(CHILD)
        if bad:
            raise ValueError(f"unknown proportions: {', '.join(sorted(bad))}")
        self.p = p = {**CHILD, **(spec or {})}
        ank = 0.075 * p["foot"]
        hip = ank + 0.485 * p["leg"]
        sh = hip + 0.292 * p["torso"]
        self.z = np.array([0, 0.075, 0.56, 0.852, 0.95, 2.0]), np.array([0, ank, hip, sh, sh + 0.098 * p["neck"], sh + 0.098 * p["neck"] + 1.05])
        self.wz = np.array([0.0, 0.075, 0.12, 0.40, 0.53, 0.66, 0.83, 0.89, 0.95])
        f, lm = p["foot"], p["limb"]
        self.wx = np.array([f, f, lm, lm, p["hips"], p["waist"], p["shoulders"], (p["shoulders"] + p["limb"]) / 2, p["limb"]])
        self.wy = np.array([f, f, lm, lm, p["depth"], p["depth"], p["depth"], p["limb"], p["limb"]])
        self.hs = p["head"] * np.array([p["face_wide"], 1.0, p["face_long"]])
        self.neck = np.array([0, 0.005 * p["limb"], np.interp(0.95, *self.z)])
        self.leg_k, self.lat_k = hip / 0.56, float(np.interp(0.45, self.wz, self.wx))

    def body(self, v):
        v = np.asarray(v, float)
        z = v[..., 2]
        return np.stack([v[..., 0] * np.interp(z, self.wz, self.wx), v[..., 1] * np.interp(z, self.wz, self.wy), np.interp(z, *self.z)], -1)

    def head(self, v):
        return self.neck + (np.asarray(v, float) - NECK) * self.hs

    def arm(self, v):
        v = np.asarray(v, float)
        m = np.where(v[..., 0] < 0, -1.0, 1.0)
        q = np.stack([np.abs(v[..., 0]), v[..., 1], v[..., 2]], -1) - SH
        s = q @ D
        perp = q - s[..., None] * D
        L, hd = self.p["arm"], self.p["hand"]
        s2 = np.where(s < 0.30, s * L, 0.30 * L + (s - 0.30) * hd)
        g = np.interp(s, [0, 0.05, 0.26, 0.31], [self.p["limb"], self.p["limb"], self.p["limb"], hd])
        out = self.body(SH) + s2[..., None] * D + perp * g[..., None]
        out[..., 0] *= m
        return out

    def garment(self, v):
        """Torso clothing with sleeves: blend from body to arm across the shoulder."""
        v = np.asarray(v, float)
        q = np.stack([np.abs(v[..., 0]), v[..., 1], v[..., 2]], -1) - SH
        w = np.clip((q @ D + 0.015) / 0.055, 0, 1) * np.clip((np.abs(v[..., 0]) - 0.085) / 0.045, 0, 1)
        w = (w * w * (3 - 2 * w))[..., None]
        return self.body(v) * (1 - w) + self.arm(v) * w

    def head_part(self, v):
        """Head mesh: the neck follows the body, the face follows the head."""
        v = np.asarray(v, float)
        w = np.clip((v[..., 2:3] - 0.900) / 0.055, 0, 1)
        w = w * w * (3 - 2 * w)
        return self.body(v) * (1 - w) + self.head(v) * w

    def part(self, name, v):
        if name == "head":
            return self.head_part(v)
        if name in ("hair", "tilak", "cap"):
            return self.head(v)
        if name.startswith(("arm", "bangles")):
            return self.arm(v)
        return self.garment(v) if name in ("shirt", "straps", "pallu") else self.body(v)

    def skeleton(self):
        out = {}
        for n, (par, h, t) in bones().items():
            f = self.head if n in ("head", "hair") else self.arm if n.split(".")[0] in ("upper_arm", "forearm", "hand", "fingers", "thumb", "index", "middle", "ring", "pinky") else self.body
            h2, t2 = f(h), f(t)
            if n == "neck":
                t2 = self.neck
            if n.startswith("shoulder"):
                t2 = self.arm(t)
            out[n] = (par, h2, t2)
        return out

    @property
    def eye_height(self):
        return float(self.head(np.array([0, -0.1, 1.083]))[2])

    def retarget(self, ch):
        """Clips are authored on the child; scale ground contact and reach to this body."""
        from ..animation_engine.clips import roll
        from .sdf import rot

        c = dict(ch)
        root = np.asarray(c.get("root", (0, 0, 0, 0)), float)
        R = rot(rz=root[3])
        if "hips_loc" in c:
            c["hips_loc"] = np.asarray(c["hips_loc"], float) * self.leg_k
        for s in "LR":
            a = c.get(f"ankle.{s}")
            if a is not None:
                q = R.T @ (np.array([a[0], a[1], 0]) - (root[0], root[1], 0))
                q[0] *= self.lat_k
                q[1] -= (self.p["foot"] - 1) * roll(a[3])[0]  # bigger feet pivot further forward
                w = R @ q + (root[0], root[1], 0)
                c[f"ankle.{s}"] = (w[0], w[1], root[2] + (a[2] - root[2]) * self.p["foot"], a[3], a[4])
            e = c.get(f"face_ik.{s}")
            if e is not None:
                c[f"face_ik.{s}"] = (*self.head(np.asarray(e[:3], float)), e[3])
            h = c.get(f"hand_ik.{s}")
            if h is not None:
                w = R @ self.head(R.T @ (np.asarray(h[:3], float) - root[:3])) + root[:3]
                c[f"hand_ik.{s}"] = (*w, h[3])
            h = c.pop(f"hand_at.{s}", None)  # a real place in the set (a bat, a plate): never rescaled
            if h is not None and h[3] > 0:
                c[f"hand_ik.{s}"] = (*h[:4], 0.060 * self.p["hand"])
        return c
