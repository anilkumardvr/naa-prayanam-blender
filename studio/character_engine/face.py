"""Face geometry and expression shapes (pure numpy).

The mouth is a ring-topology patch fitted to the head; lids are shells over the eye.
Each expression is a named shape key, so any mix of emotion + viseme is possible.
"""
from __future__ import annotations

import numpy as np

EYE = dict(x=0.056, y=-0.100, z=1.083, r=0.050, scale=(1.0, 0.86, 1.16))

# width, open-up, open-down, corner lift, roundness, centre shift
MOUTHS = {
    "neutral": (0.033, 0.000, 0.000, 0.004, 0.0, 0.0),
    "smile": (0.047, 0.000, 0.000, 0.016, 0.0, -0.002),
    "laugh": (0.050, 0.004, 0.034, 0.015, 0.0, -0.001),
    "sad": (0.031, 0.000, 0.000, -0.012, 0.0, 0.002),
    "worried": (0.030, 0.001, 0.003, -0.007, 0.0, 0.001),
    "surprise": (0.019, 0.012, 0.018, 0.000, 1.0, -0.002),
    "vis_aa": (0.034, 0.006, 0.028, 0.003, 0.25, 0.0),
    "vis_ee": (0.045, 0.004, 0.009, 0.007, 0.0, 0.0),
    "vis_oh": (0.023, 0.010, 0.018, 0.000, 0.8, 0.0),
    "vis_oo": (0.013, 0.006, 0.009, 0.000, 1.0, 0.0),
    "vis_mm": (0.031, 0.000, 0.000, 0.002, 0.0, 0.001),
    "vis_ff": (0.032, 0.001, 0.005, 0.002, 0.0, 0.001),
}
VISEMES = [k for k in MOUTHS if k.startswith("vis_")]
MOUTH_Z = 1.080 - 0.079
N_COL, N_ROW = 29, 9  # columns across the mouth, rows from upper to lower lip


def mouth_grid(spec, lip=0.0027):
    """(N_ROW + 2, N_COL, 2) x/z offsets. First and last rows are the outside of the drawn lip line;
    the rows between collapse onto one another when the mouth is closed, hiding teeth and tongue."""
    w, up, dn, lift, rnd, dz = spec
    s = np.linspace(-1, 1, N_COL)
    u = np.sin(s * np.pi / 2)  # denser at the corners
    x = w * u
    flat, circ = 1 - np.abs(u) ** 2.2, np.sqrt(np.clip(1 - u * u, 0, 1))
    prof = flat * (1 - rnd) + circ * rnd
    base = lift * np.abs(u) ** 1.8 - 0.25 * lift + dz
    top, bot = base + up * prof, base - dn * prof
    line = lip * (0.35 + 0.65 * circ)
    gap = top - bot
    teeth = np.minimum(gap * 0.42, 0.0075)
    rows = [top + line, top, top - teeth * 0.5, top - teeth]
    rest = N_ROW - 3
    for i in range(1, rest + 1):
        rows.append(top - teeth - (gap - teeth) * i / rest)
    rows.append(bot - line * 1.15)
    xs = np.broadcast_to(x, (len(rows), N_COL)).copy()
    xs[0] *= 1 + 0.06 * np.abs(u) ** 6
    xs[-1] *= 1 + 0.06 * np.abs(u) ** 6
    return np.stack([xs, np.array(rows)], -1)


def mouth_faces():
    """Quads and material slots: 0 lip line, 1 dark, 2 teeth, 3 tongue."""
    F, mi = [], []
    for i in range(N_ROW + 1):
        for j in range(N_COL - 1):
            F.append((i * N_COL + j, (i + 1) * N_COL + j, (i + 1) * N_COL + j + 1, i * N_COL + j + 1))
            c = abs(j - (N_COL - 2) / 2) / (N_COL / 2)
            if i in (0, N_ROW):
                mi.append(0)
            elif i <= 2:
                mi.append(2)
            else:
                mi.append(3 if i >= N_ROW - 1 - (c < 0.45) and c < 0.68 else 1)
    return F, mi


def eye_scale(size=1.0, tall=1.0):
    return np.array(EYE["scale"]) * EYE["r"] * size * np.array([1, 1, tall])


def lids(upper=0.0, lower=0.0):
    """Edge tables with the resting lids lowered (almond or tired eyes). Blinks still close fully."""
    keep = ("blink", "blink_half")
    share = {"squint": 0.15, "sad": 0.5}  # already half closed: lowering these fully would look sly, not happy
    return ({k: v if k in keep else v - upper * share.get(k, 1) for k, v in UPPER.items()}, {k: v if k in keep else v + lower * share.get(k, 1) for k, v in LOWER.items()})


def lid_points(edge, upper=True, n_az=28, n_el=10, grow=1.05, slant=0.0, side=1):
    """Shell over the unit eye from its edge to the back; edge = elevation (rad) at centre."""
    az = np.linspace(-1.75, 1.75, n_az)
    arch = np.cos(az * (0.95 if abs(edge) > 0.5 else 0.62)) * 0.9 + 0.1
    e = edge * arch + slant * az * side
    far = 1.75 if upper else -1.75
    t = np.linspace(0, 1, n_el)[:, None] ** 1.3
    el = e[None] * (1 - t) + far * t
    A = np.broadcast_to(az[None], el.shape)
    p = np.stack([np.sin(A) * np.cos(el), -np.cos(A) * np.cos(el), np.sin(el)], -1) * grow
    return p  # (n_el, n_az, 3), in unit-eye space


UPPER = {"open": 0.80, "blink_half": 0.12, "blink": -0.49, "wide": 1.02, "squint": 0.42, "sad": 0.56}
LOWER = {"open": -0.80, "blink_half": -0.62, "blink": -0.45, "wide": -0.90, "squint": -0.44, "sad": -0.74}

# raise-inner, raise-outer, squeeze-inward
BROWS = {"neutral": (0, 0, 0), "up": (0.017, 0.015, 0), "sad": (0.015, -0.008, 0.004), "angry": (-0.012, 0.006, 0.007), "worried": (0.013, 0.001, 0.007)}


def brow_points(spec, side=1, n=16, m=6, thick=1.0, drop=0.0, arch=1.0, length=1.0):
    """Tapered brow stroke: (n, m, 3) offsets as x, z on the face plus radial thickness."""
    inn, out, sq = spec
    t = np.linspace(0, 1, n)
    x = 0.022 - sq + t * 0.066 * length
    z = 1.150 - drop + 0.012 * arch * np.sin(t * np.pi * 0.78) - 0.006 * t + inn * (1 - t) + out * t
    w = 0.0075 * thick * (np.sin(np.clip(t * 0.94 + 0.06, 0, 1) * np.pi) ** 0.5) * (1 - 0.45 * t)
    a = np.linspace(0, 2 * np.pi, m, endpoint=False)
    zz = z[:, None] + w[:, None] * np.sin(a)
    xx = x[:, None] + 0.25 * w[:, None] * np.cos(a)
    lift = 0.0015 + 0.45 * w[:, None] * (np.cos(a) + 1) / 2 * 1.2
    return np.stack([side * xx, zz, np.broadcast_to(lift, xx.shape)], -1)


def head_offsets(v, name):
    """Displacement of head vertices for an expression (soft gaussian brushes)."""
    def brush(cx, cy, cz, r):
        return np.exp(-(((v - np.array([cx, cy, cz])) ** 2).sum(-1)) / (r * r))[:, None]

    chin = 0.8 * brush(0, -0.09, 0.962, 0.075) + 0.35 * (brush(0.05, -0.06, 0.975, 0.06) + brush(-0.05, -0.06, 0.975, 0.06))
    cheeks = brush(0.066, -0.105, 1.028, 0.030) + brush(-0.066, -0.105, 1.028, 0.030)
    brow = brush(0.05, -0.13, 1.15, 0.032) + brush(-0.05, -0.13, 1.15, 0.032)
    side = np.sign(v[:, :1])
    z, fwd = np.array([0, 0, 1.0]), np.array([0, -1.0, 0])
    if name in ("laugh", "vis_aa"):
        d = chin * z * -0.016
        return d + (cheeks * (z * 0.008 + fwd * 0.004 + side * np.array([0.003, 0, 0])) if name == "laugh" else 0)
    if name == "surprise":
        return chin * z * -0.014 + brow * z * 0.004
    if name in ("vis_oh", "vis_oo"):
        return chin * z * (-0.009 if name == "vis_oh" else -0.003) - cheeks * side * np.array([0.003, 0, 0])
    if name in ("vis_ee", "vis_ff"):
        return chin * z * -0.004
    if name == "smile":
        return cheeks * (z * 0.008 + fwd * 0.005 + side * np.array([0.003, 0, 0]))
    return np.zeros_like(v)
