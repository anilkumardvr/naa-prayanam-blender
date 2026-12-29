"""Rest skeleton, forward kinematics and analytic two-bone IK (pure numpy).

Rotations are deltas in armature axes: x = pitch, y = roll, z = yaw. Character faces -Y.
"""
from __future__ import annotations

import numpy as np

from .sdf import rot

S45 = 0.70710678
FINGERS = (("index", -0.0195, .043), ("middle", -0.0065, .049), ("ring", 0.0065, .047), ("pinky", 0.0190, .037))


def bones():
    """name -> (parent, head, tail)"""
    d = np.array([S45, 0, -S45])
    sh = np.array([0.105, 0.005, 0.852])
    el, wr = sh + d * 0.155, sh + d * 0.30
    b = {
        "hips": (None, (0, 0, 0.56), (0, 0, 0.64)),
        "spine": ("hips", (0, 0, 0.64), (0, 0, 0.74)),
        "chest": ("spine", (0, 0, 0.74), (0, 0, 0.87)),
        "neck": ("chest", (0, 0.01, 0.875), (0, 0.005, 0.95)),
        "head": ("neck", (0, 0.005, 0.95), (0, 0, 1.22)),
    }
    b["hair"] = ("head", (0, 0.01, 1.10), (0, 0.01, 1.30))
    b["hem"] = ("hips", (0, 0, 0.64), (0, 0, 0.51))
    for s, m in (("L", 1), ("R", -1)):
        f = np.array([m, 1, 1])
        b[f"shoulder.{s}"] = ("chest", f * (0.03, 0.005, 0.85), f * sh)
        b[f"upper_arm.{s}"] = (f"shoulder.{s}", f * sh, f * el)
        b[f"forearm.{s}"] = (f"upper_arm.{s}", f * el, f * wr)
        b[f"hand.{s}"] = (f"forearm.{s}", f * wr, f * (wr + d * 0.055))
        b[f"fingers.{s}"] = (f"hand.{s}", f * (wr + d * 0.055), f * (wr + d * 0.105))
        b[f"thumb.{s}"] = (f"hand.{s}", f * (wr + d * 0.015 + (0, -0.02, 0)), f * (wr + d * 0.05 + (0, -0.045, 0)))
        for name, y, L in FINGERS:
            k, t = wr + d * (0.054 + L * 0.5) + (0, y * 1.1, 0), wr + d * (0.054 + L) + (0, y * 1.14, 0)
            b[f"{name}.{s}"] = (f"fingers.{s}", f * k, f * t)
        b[f"thigh.{s}"] = ("hips", f * (0.06, 0, 0.56), f * (0.066, -0.006, 0.315))
        b[f"shin.{s}"] = (f"thigh.{s}", f * (0.066, -0.006, 0.315), f * (0.068, 0.012, 0.075))
        b[f"foot.{s}"] = (f"shin.{s}", f * (0.068, 0.012, 0.075), f * (0.072, -0.085, 0.02))
    return {k: (p, np.array(h, float), np.array(t, float)) for k, (p, h, t) in b.items()}


def _frame(d, hint):
    """Orthonormal frame with first axis d."""
    d = d / np.linalg.norm(d)
    n = hint - d * (hint @ d)
    n /= np.linalg.norm(n)
    return np.stack([d, n, np.cross(d, n)], 1)


def two_bone_ik(hip, target, l1, l2, pole):
    """Return the middle-joint position, bending toward `pole` (a direction)."""
    v = target - hip
    dist = np.clip(np.linalg.norm(v), abs(l1 - l2) + 1e-4, (l1 + l2) * 0.9995)
    u = v / np.linalg.norm(v)
    a = (l1 * l1 - l2 * l2 + dist * dist) / (2 * dist)
    h = np.sqrt(max(l1 * l1 - a * a, 0))
    side = pole - u * (pole @ u)
    side /= np.linalg.norm(side)
    return hip + u * a + side * h, hip + u * dist


class Pose:
    """Solve a channel dictionary into per-bone local delta rotations and joint positions."""

    def __init__(self, table=None):
        self.b = table or bones()

    def solve(self, ch):
        """ch: '<bone>' -> (rx, ry, rz) radians; 'root' -> (x, y, z, yaw); 'hips_loc' -> offset;
        'ankle.L' / 'ankle.R' -> world (x, y, z, pitch, yaw) IK targets (optional);
        'hand_ik.L' -> world (x, y, z, weight) (optional)."""
        b, G, P, R = self.b, {}, {}, {}
        ch = dict(ch)
        rx = ch.get("root", (0, 0, 0, 0))
        root = rot(rz=rx[3])
        org = np.array(rx[:3], float)
        for n, (par, h, _) in b.items():
            local = rot(*ch.get(n, (0, 0, 0)))
            if par is None:
                P[n] = org + root @ (h + np.array(ch.get("hips_loc", (0, 0, 0)), float))
                G[n] = root @ local
                R[n] = local
                continue
            P[n] = P[par] + G[par] @ (h - b[par][1])
            G[n] = G[par] @ local
            R[n] = local
            side = n[-1]
            if n == "head":  # targets given on the face (eyes, chin) follow the head wherever it goes
                for q in "LR":
                    f = ch.get(f"face_ik.{q}")
                    if f is not None and f[3] > 0:
                        ch[f"hand_ik.{q}"] = (*(P[n] + G[n] @ (np.asarray(f[:3], float) - h)), f[3])
            if n.startswith("thigh") and f"ankle.{side}" in ch:
                self._leg(side, ch[f"ankle.{side}"], G, P, R, ch.get("knees"), root)
            elif n.startswith("shin") and f"ankle.{side}" in ch:
                G[n] = self._shin
                R[n] = G[par].T @ G[n]
            elif n.startswith("foot") and f"ankle.{side}" in ch:
                a = ch[f"ankle.{side}"]
                G[n] = rot(rz=a[4]) @ rot(rx=a[3])
                R[n] = G[par].T @ G[n]
            elif n.startswith("upper_arm") and ch.get(f"hand_ik.{side}", (0, 0, 0, 0))[3] > 0:
                self._arm(side, ch[f"hand_ik.{side}"], G, P, R)
            elif n.startswith("forearm") and ch.get(f"hand_ik.{side}", (0, 0, 0, 0))[3] > 0:
                G[n] = self._fore
                R[n] = G[par].T @ G[n]
        return R, G, P

    def _chain(self, a, b_, end, joint0, target, pole, G, P, extra=0.0):
        B = self.b
        h1, h2, h3 = B[a][1], B[b_][1], B[end][1]
        mid, tip = two_bone_ik(P[a], target, np.linalg.norm(h2 - h1), np.linalg.norm(h3 - h2) + extra, pole)  # extra: the palm, not the wrist, meets the target
        return mid, tip, h1, h2, h3

    def _leg(self, s, t, G, P, R, knees=None, root=None):
        a, k, f = f"thigh.{s}", f"shin.{s}", f"foot.{s}"
        pole = rot(rz=t[4]) @ np.array([0.0, -1.0, 0.05])
        if knees is not None and knees[3] > 0:  # (outward, forward, up, weight): knees fall open when squatting or sitting on the floor
            pole = pole * (1 - knees[3]) + root @ np.array([knees[0] * (1 if s == "L" else -1), -knees[1], knees[2]]) * knees[3]
        v = np.array(t[:3], float) - P[a]  # ease into full stretch: a leg that reaches it abruptly snaps its knee
        d, full = np.linalg.norm(v), np.linalg.norm(self.b[k][1] - self.b[a][1]) + np.linalg.norm(self.b[f][1] - self.b[k][1])
        soft = 0.02 * full
        if d > full - soft:
            v *= (full - soft * np.exp(-(d - full + soft) / soft)) / d
        mid, tip, h1, h2, h3 = self._chain(a, k, f, None, P[a] + v, pole, G, P)
        rest = np.array([0.0, -1.0, 0.0])
        G[a] = _frame(mid - P[a], pole) @ _frame(h2 - h1, rest).T
        R[a] = G["hips"].T @ G[a]
        self._shin = _frame(tip - mid, pole) @ _frame(h3 - h2, rest).T

    def _arm(self, s, t, G, P, R):
        a, k, f = f"upper_arm.{s}", f"forearm.{s}", f"hand.{s}"
        m = 1 if s == "L" else -1
        body = G["chest"]
        pole = body @ np.array([m * 0.55, 0.35, -0.75])
        w = float(np.clip(t[3], 0, 1))
        fk = G[a]
        fk_fore = fk @ R.get(k, np.eye(3))
        mid, tip, h1, h2, h3 = self._chain(a, k, f, None, np.array(t[:3], float), pole, G, P, t[4] if len(t) > 4 else 0.0)
        # An elbow only bends forward. Tying the twist to that direction keeps the arm continuous for any target.
        flex = np.array([0.0, -1.0, 0.0])
        ik = _frame(mid - P[a], tip - mid) @ _frame(h2 - h1, flex).T
        ikf = _frame(tip - mid, P[a] - mid) @ _frame(h3 - h2, flex).T
        G[a] = slerp(fk, ik, w)
        R[a] = G[f"shoulder.{s}"].T @ G[a]
        self._fore = slerp(fk_fore, ikf, w)


def slerp(A, B, t):
    """Geodesic interpolation between rotation matrices."""
    D = A.T @ B
    ang = np.arccos(np.clip((np.trace(D) - 1) / 2, -1, 1))
    if ang < 1e-6:
        return B if t > 0.5 else A
    if ang > np.pi - 1e-3:
        return A if t < 0.5 else B
    K = (D - D.T) / (2 * np.sin(ang))
    return A @ (np.eye(3) + np.sin(ang * t) * K + (1 - np.cos(ang * t)) * (K @ K))


def to_quat(M):
    w = np.sqrt(max(0, 1 + M[0, 0] + M[1, 1] + M[2, 2])) / 2
    x = np.sqrt(max(0, 1 + M[0, 0] - M[1, 1] - M[2, 2])) / 2
    y = np.sqrt(max(0, 1 - M[0, 0] + M[1, 1] - M[2, 2])) / 2
    z = np.sqrt(max(0, 1 - M[0, 0] - M[1, 1] + M[2, 2])) / 2
    return np.array([w, np.copysign(x, M[2, 1] - M[1, 2]), np.copysign(y, M[0, 2] - M[2, 0]), np.copysign(z, M[1, 0] - M[0, 1])])
