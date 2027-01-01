"""The animals of the house: an Indian village dog and a small ginger cat. Sculpted once, moved by one small shared skeleton.

The cat is built at the size of the dog and shrunk at the end, so both share gaits and postures.

Numpy only for the performance; the mesh is skinned here and handed to Blender each frame. It faces -Y, like people do.
"""
from __future__ import annotations

import math

import numpy as np

from ..animation_engine.clips import auto_blinks, blink, drift, ease
from . import sdf as S
from .body import capsule_weights
from .skeleton import two_bone_ik

DOG = {k: np.array(v, float) for k, v in {
    "pelvis": (0, .19, .385), "chest": (0, -.11, .395), "neck": (0, -.175, .455), "head": (0, -.255, .575), "nose": (0, -.44, .560),
    "tail0": (0, .265, .425), "tail1": (0, .345, .500), "tail2": (0, .345, .590), "tail3": (0, .270, .625),
}.items()}
LEG = {"F": [(.066, -.125, .345), (.068, -.100, .205), (.068, -.125, .070), (.068, -.160, .022)], "H": [(.066, .185, .360), (.074, .120, .225), (.074, .225, .105), (.074, .190, .022)]}
for _e, _p in LEG.items():
    for _s, _m in (("L", 1), ("R", -1)):
        for _i, _q in enumerate(_p):
            DOG[f"{_e}{_s}{_i}"] = np.array(_q, float) * (_m, 1, 1)
CAT = {**DOG, **{k: np.array(v, float) for k, v in {"head": (0, -.250, .520), "nose": (0, -.36, .505), "tail1": (0, .375, .490), "tail2": (0, .420, .640), "tail3": (0, .375, .790)}.items()}}
RAT = {**DOG, **{k: np.array(v, float) for k, v in {"head": (0, -.250, .440), "nose": (0, -.44, .400), "neck": (0, -.175, .400), "tail0": (0, .270, .330), "tail1": (0, .430, .250), "tail2": (0, .640, .190), "tail3": (0, .900, .200)}.items()}}
JOINTS = {"dog": DOG, "cat": CAT, "rat": RAT}
SIZE = {"dog": 1.0, "cat": .56, "rat": .27}
YOUNG = {"dog": (.56, 1.50), "cat": (.62, 1.34), "rat": (.7, 1.2)}  # how much smaller a baby is, and how much bigger its head
END = {"pelvis": "chest", "chest": "neck", "neck": "head", "head": "nose", "tail0": "tail1", "tail1": "tail2", "tail2": "tail3"}
LEGS = [e + s for e in "FH" for s in "LR"]


def _bone_table(J):
    t = {b: (None, J[b], J[END[b]]) for b in END}
    for g in LEGS:
        for i in range(3):
            t[f"{g}{i}"] = (None, J[f"{g}{i}"], J[f"{g}{i + 1}"])
    return t


def coat_dog(p):
    """The whole animal as one soft surface."""
    J = DOG
    d = S.ellipsoid(p, (0, -.085, .385), (.088, .125, .108))
    d = S.smin(d, S.ellipsoid(p, (0, .055, .392), (.070, .130, .078)), .05)
    d = S.smin(d, S.ellipsoid(p, (0, .185, .385), (.076, .090, .088)), .05)
    d = S.smin(d, S.path(p, [(0, -.150, .430), (0, -.205, .500), (0, -.245, .560)], [.066, .056, .056]), .04)
    d = S.smin(d, S.ellipsoid(p, (0, -.272, .602), (.080, .084, .074)), .03)
    d = S.smin(d, S.capsule(p, (0, -.330, .578), (0, -.425, .566), .043, .029), .03)
    for m in (1, -1):
        d = S.smin(d, S.ellipsoid(p, (m * .034, -.318, .566), (.030, .034, .026)), .02)
        ear = S.path(p, [(m * .050, -.248, .650), (m * .074, -.245, .710), (m * .090, -.285, .712), (m * .096, -.312, .680)], [.026, .024, .018, .006])
        d = S.smin(d, S.smax(ear, np.abs((p[..., 0] - m * .072) * .8 + (p[..., 1] + .25) * m * .35) - .016, .010), .012)
        d = S.smin(d, S.path(p, [np.array(q) * (m, 1, 1) for q in LEG["F"][:3]], [.047, .029, .021]), .022)
        d = S.smin(d, S.path(p, [np.array(q) * (m, 1, 1) for q in LEG["H"][:3]], [.066, .038, .020]), .022)
        for e in "FH":
            a = np.array(LEG[e][2]) * (m, 1, 1)
            b = np.array(LEG[e][3]) * (m, 1, 1)
            d = S.smin(d, S.capsule(p, a, b + (0, .012, .012), .020, .024), .010)
            d = S.smin(d, S.ellipsoid(p, b + (0, -.006, .000), (.026, .034, .020)), .010)
    d = S.smin(d, S.path(p, [J["tail0"] - (0, .02, .01), J["tail1"], J["tail2"], J["tail3"]], [.026, .026, .023, .010]), .018)
    return S.smax(d, .002 - p[..., 2], .004) + .0016 * S.value_noise(p, 60, 3)


def coat_cat(p):
    J = CAT
    d = S.ellipsoid(p, (0, -.075, .372), (.086, .125, .092))
    d = S.smin(d, S.ellipsoid(p, (0, .060, .370), (.084, .135, .086)), .05)
    d = S.smin(d, S.ellipsoid(p, (0, .180, .370), (.086, .095, .092)), .05)
    d = S.smin(d, S.path(p, [(0, -.150, .415), (0, -.200, .465), (0, -.235, .510)], [.066, .062, .062]), .04)
    d = S.smin(d, S.ellipsoid(p, (0, -.268, .545), (.112, .092, .094)), .025)
    for m in (1, -1):
        d = S.smin(d, S.ellipsoid(p, (m * .026, -.345, .515), (.036, .028, .025)), .018)
        d = S.smin(d, S.ellipsoid(p, (m * .070, -.300, .520), (.040, .045, .036)), .03)
        ear = S.path(p, [(m * .062, -.255, .610), (m * .074, -.255, .660), (m * .084, -.262, .715)], [.040, .026, .006])
        d = S.smin(d, S.smax(ear, np.abs(p[..., 1] + .257) - .016, .012), .014)
        d = S.smin(d, S.path(p, [np.array(q) * (m, 1, 1) for q in LEG["F"][:3]], [.044, .031, .025]), .022)
        d = S.smin(d, S.path(p, [np.array(q) * (m, 1, 1) for q in LEG["H"][:3]], [.066, .040, .024]), .022)
        for e in "FH":
            a, b = np.array(LEG[e][2]) * (m, 1, 1), np.array(LEG[e][3]) * (m, 1, 1)
            d = S.smin(d, S.capsule(p, a, b + (0, .012, .012), .024, .027), .010)
            d = S.smin(d, S.ellipsoid(p, b + (0, -.004, .002), (.030, .036, .023)), .010)
    d = S.smin(d, S.path(p, [J["tail0"] - (0, .02, .01), J["tail1"], (0, .418, .565), J["tail2"], (0, .408, .725), J["tail3"]], [.026, .026, .026, .026, .025, .020]), .018)
    return S.smax(d, .002 - p[..., 2], .004) + .0020 * S.value_noise(p, 60, 3)


def coat_rat(p):
    J = RAT
    d = S.ellipsoid(p, (0, -.070, .325), (.100, .130, .105))
    d = S.smin(d, S.ellipsoid(p, (0, .100, .330), (.128, .190, .130)), .06)
    d = S.smin(d, S.path(p, [(0, -.150, .385), (0, -.215, .425)], [.080, .074]), .05)
    d = S.smin(d, S.ellipsoid(p, (0, -.275, .450), (.088, .095, .078)), .03)
    d = S.smin(d, S.capsule(p, (0, -.340, .430), (0, -.445, .402), .050, .018), .035)
    for m in (1, -1):
        ear = S.ellipsoid(p, (m * .088, -.235, .545), (.062, .016, .066))
        d = S.smin(d, S.smax(ear, .018 - S.ellipsoid(p, (m * .090, -.262, .548), (.050, .018, .052)) - .018, .008), .012)
        d = S.smin(d, S.path(p, [np.array(q) * (m, 1, 1) for q in LEG["F"][:3]], [.044, .026, .018]), .022)
        d = S.smin(d, S.path(p, [np.array(q) * (m, 1, 1) for q in LEG["H"][:3]], [.076, .036, .019]), .022)
        for e in "FH":
            a, b = np.array(LEG[e][2]) * (m, 1, 1), np.array(LEG[e][3]) * (m, 1, 1)
            d = S.smin(d, S.capsule(p, a, b + (0, -.012, .006), .019, .022), .010)
    d = S.smin(d, S.path(p, [J["tail0"] - (0, .03, 0), J["tail1"], J["tail2"], J["tail3"]], [.026, .018, .014, .007]), .02)
    return S.smax(d, .002 - p[..., 2], .004) + .0022 * S.value_noise(p, 60, 3)


def _coat_colours(kind, v, J):
    q = lambda c, r: np.exp(-(((v - np.array(c)) / r) ** 2).sum(-1))
    if kind == "rat":  # grey-brown, pale belly, pink ears, feet and tail
        base, white, dark = np.array([.85, 1.50, 5.0]), np.array([1.2, 2.8, 12.0]), np.array([1.75, 1.95, 8.5])
        w = np.clip(1.4 * q((0, -.10, .23), (.07, .16, .05)) + 1.3 * q((0, -.37, .385), (.04, .06, .022)), 0, 1)
        k = np.clip((v[:, 1] > .315) + (v[:, 2] < .060) + sum(1.5 * q((m * .092, -.262, .548), (.036, .018, .040)) for m in (1, -1)) + 1.5 * q((0, -.455, .402), (.02, .02, .02)), 0, 1)
    elif kind == "cat":  # ginger with darker stripes, white bib, muzzle and paws
        base, white, dark = np.array([2.10, 2.30, 2.2]), np.array([2.2, 5.6, 22.0]), np.array([1.35, .95, .60])
        w = np.clip(1.6 * q((0, -.350, .500), (.05, .05, .032)) + 1.5 * q((0, -.19, .39), (.055, .060, .10)) + (v[:, 2] < .075) + 1.2 * q((0, 0, .28), (.06, .2, .03)), 0, 1)
        along = np.where(v[:, 2] > .46, np.where(v[:, 1] > .3, v[:, 2] * 1.0, v[:, 0] * 1.3), v[:, 1] + .12 * v[:, 2])
        k = np.clip((np.sin(along * 95) - .35) * 1.8, 0, 1) * np.clip((v[:, 2] - .30) / .06, 0, 1) * np.where((v[:, 1] < -.31) & (v[:, 2] < .58), 0, 1)
    else:
        base, white, dark = np.array([1.0, 1, 1]), np.array([2.15, 5.0, 18.0]), np.array([.52, .46, .44])
        w = np.clip(1.6 * q((0, -.40, .545), (.05, .10, .035)) + 1.5 * q((0, -.20, .36), (.060, .060, .13)) + 1.3 * q((0, 0, .305), (.06, .22, .035)) + (v[:, 2] < .085) + 1.6 * q((0, -.275, .625), (.013, .09, .06)) * (v[:, 1] < -.25)
                    + 1.4 * q(J["tail3"], .055), 0, 1)
        k = np.clip(.8 * q((0, .10, .47), (.055, .20, .035)) + sum(1.0 * q((m * .09, -.285, .695), (.03, .05, .04)) for m in (1, -1)) + .5 * q((0, -.10, .50), (.05, .10, .03)), 0, 1)
    col = base * (1 - k[:, None]) + dark * k[:, None]
    return col * (1 - w[:, None]) + white * w[:, None]


def sculpt(kind="dog", res=.0052):
    J = JOINTS[kind]
    v, f = S.polygonise({"dog": coat_dog, "cat": coat_cat, "rat": coat_rat}[kind], (-.17, -.48, 0), (.17, .95 if kind == "rat" else .47, .83), res, 2)
    col = _coat_colours(kind, v, J)
    names = [(b, r) for b, r in zip(END, (.075, .09, .055, .06, .022, .022, .018))] + [(f"{g}{i}", r) for g in LEGS for i, r in enumerate((.045 if g[0] == "F" else .06, .027, .020))]
    W = capsule_weights(v, names, _bone_table(J), .020)
    for g in LEGS:  # a leg never pulls the other side's skin
        far = v[:, 0] * (1 if g[1] == "L" else -1) < -.004
        for i in range(3):
            W[f"{g}{i}"] = np.where(far, 0, W[f"{g}{i}"])
    tot = sum(W.values()) + 1e-9
    return v, f, col, {n: x / tot for n, x in W.items()}


def _between(a0, b0, a1, b1, hint0, hint1):
    """Rotation that carries bone a0-b0 onto a1-b1."""
    def frame(d, h):
        d = d / np.linalg.norm(d)
        n = h - d * (h @ d)
        n = n / (np.linalg.norm(n) + 1e-9)
        return np.stack([d, n, np.cross(d, n)], 1)

    return frame(b1 - a1, hint1) @ frame(b0 - a0, hint0).T


# one full cycle in body lengths, share of it with the paw on the ground, height of the step
GAITS = {"walk": (.46, .56, .055), "trot": (.62, .56, .055), "dash": (1.50, .30, .085), "carry": (1.0, .56, 0.0)}  # carry: in somebody's arms, legs still


def bark_burst(x):
    """Jaw 0..1: two or three sharp barks, a breath, again. Opens fast, closes slower."""
    if x < 0:
        return 0.0
    x = x % 1.62
    for a, size in ((.04, 1.0), (.40, .85), (.74, 1.0)):
        if a <= x < a + .27:
            u = (x - a) / .27
            return size * (ease(u, 0, .22) * (1 - ease(u, .35, 1.0)))
    return 0.0


def ear_shape(kind, v):
    """Which part of the coat is an ear: weight per vertex, and the hinge of the left one."""
    z0, hinge = (.612, (.066, -.255, .612)) if kind == "cat" else (.660, (.060, -.247, .660))
    if kind == "rat":
        return None, None
    s = lambda x: np.clip(x, 0, 1) ** 2 * (3 - 2 * np.clip(x, 0, 1))
    return s((v[:, 2] - z0) / .028) * s((np.abs(v[:, 0]) - .032) / .018), np.array(hinge)


class PetPerformance:
    """actor: {kind, at, facing, actions: [{clip: trot|walk|dash|sit|lie|look|wag|pant|bark (the cat mews)|alert|growl|fear, start, end, to, yaw, pitch, amount}]}

    alert: a dog on guard, braced and rigid, whose barks come in separate bursts. fear: a cat pressed to the ground, ears flat, eyes wide."""

    def __init__(self, actor, duration, seed=0):
        self.a, self.dur, self.seed = actor, duration, seed
        kind = actor.get("kind", "dog")
        small, self.head = YOUNG[kind] if actor.get("young") else (1.0, 1.0)
        self.J, self.k = JOINTS[kind], SIZE[kind] * small * actor.get("scale", 1.0)
        self.blinks = auto_blinks(max(duration, 0), seed, first=1.7 + .3 * (seed % 5))
        self.moves, pos, yaw = [], np.array(actor["at"], float), math.radians(actor.get("facing", 0))
        for k in actor.get("actions", []):
            if k["clip"] in GAITS:
                to = np.array(k["to"], float)
                d = to - pos
                y = yaw if k["clip"] == "carry" else math.atan2(d[0], -d[1])
                self.moves.append((k.get("start", 0), k.get("end", duration), pos, to, yaw, y, k["clip"]))
                pos, yaw = to, y

    def _where(self, t):
        """position, heading, distance covered, share of full speed"""
        if not self.moves:
            return np.array(self.a["at"], float), math.radians(self.a.get("facing", 0)), 0.0, 0.0, "walk"
        done = 0.0
        for i, (a, b, p, q, y0, y1, kind) in enumerate(self.moves):
            L = float(np.linalg.norm(q - p))
            if t < b or i == len(self.moves) - 1:
                x = min(max((t - a) / (b - a), 0), 1)
                r = .16 if kind == "carry" else .12  # the same rhythm as the person who carries it
                s = x * x / (2 * r) if x < r else 1 - r - (1 - x) ** 2 / (2 * r) if x > 1 - r else x - r / 2
                s /= 1 - r
                sp = min(x / r, (1 - x) / r, 1.0)
                turn = ease(t, a - .14, a + .10) if kind == "dash" else ease(t, a - .45, a + .15) if i or abs(y1 - y0) > 1e-3 else 1.0
                d = (y1 - y0 + math.pi) % (2 * math.pi) - math.pi
                return p + (q - p) * s, y0 + d * (turn if i or kind == "dash" else 1.0), done + L * s, 0.0 if kind == "carry" else max(sp, 0.0), kind
            done += L
        raise AssertionError

    def _amount(self, clip, t, blend=.55):
        out, last = 0.0, {}
        for k in self.a.get("actions", []):
            if k["clip"] == clip:
                x = ease(t, k.get("start", 0), k.get("start", 0) + blend) * (1 - ease(t, k["end"] - blend, k["end"]) if "end" in k else 1.0)
                if x > out:
                    out, last = x, k
        return out, last

    def _twitch(self, t):
        """(left, right): an ear flicks now and then, never both together."""
        out = []
        for i, every in enumerate((3.1, 4.3)):
            x = (t + self.seed * .7 + 1.3 * i) % every
            out.append(math.sin(math.pi * x / .22) if x < .22 else 0.0)
        return out

    def solve(self, t):
        """World joints and rotations: {bone: (rotation, new head position)}, plus face values."""
        J, cat = self.J, self.a.get("kind") == "cat"
        pos, yaw, dist, speed, kind = self._where(t)
        dist = dist / self.k
        sit, _ = self._amount("sit", t)
        lie, _ = self._amount("lie", t, .8)
        wag, wk = self._amount("wag", t, .3)
        pant, _ = self._amount("pant", t, .3)
        bark, bk = self._amount("bark", t, .06)
        lk, look = self._amount("look", t, .35)
        alert, _ = self._amount("alert", t, .25)
        growl, _ = self._amount("growl", t, .3)
        fear, _ = self._amount("fear", t, .16)
        cyc, st, high = GAITS[kind]
        dash = speed if kind == "dash" else 0.0
        jaw = bark * abs(math.sin(9 * (t - bk.get("start", 0))))
        if alert > 0:  # separate barks thrown forward by the whole body, not a flapping jaw
            jaw = jaw * (1 - alert) + alert * bark * bark_burst(t - bk.get("start", 0))
        still = 1 - .8 * alert  # a dog on guard does not let its head wander
        ph = dist / cyc
        # Crossfade fixed-frequency breathing and panting instead of abruptly changing phase.
        br = (1 - pant) * math.sin(2 * math.pi * t * .42 + self.seed) + pant * math.sin(2 * math.pi * t * 2.6 + self.seed)
        bob = .010 * math.sin(4 * math.pi * ph + .6) * speed
        P = {k: v.copy() for k, v in J.items()}
        up = np.array([0, 0, 1.0])
        # trunk
        pel = J["pelvis"] + (0.006 * math.sin(2 * math.pi * ph) * speed, 0, bob)
        che = J["chest"] + (-.004 * math.sin(2 * math.pi * ph) * speed, 0, -bob * .6 + .0025 * br)
        if alert or fear or dash:
            shiver = .0016 * math.sin(2 * math.pi * 11 * t) * fear * (1 - dash)
            flex = math.sin(2 * math.pi * ph) * dash  # a sprinting cat folds and stretches its back
            pel = pel + np.array([0, .018, -.022]) * alert + np.array([shiver, .02, -.085 * (1 - dash)]) * fear + np.array([0, -.030 * flex, .030 * flex])
            che = che + np.array([0, -.020 - .024 * jaw, .012 + .012 * jaw]) * alert + np.array([shiver, .02, -.110 * (1 - dash)]) * fear + np.array([0, .018 * flex, -.020 * flex])
            che = che + np.array([0, -.010, -.030]) * growl
        pel = pel * (1 - sit) + np.array([0, .150, .120]) * sit
        che = che * (1 - sit) + np.array([0, -.060, .352 + .002 * br]) * sit
        pel = pel * (1 - lie) + np.array([.010, .165, .112]) * lie
        che = che * (1 - lie) + np.array([0, -.110, .122 + .004 * br]) * lie
        ln = np.linalg.norm(J["chest"] - J["pelvis"])
        che = pel + (che - pel) / np.linalg.norm(che - pel) * ln
        R = {"pelvis": _between(J["pelvis"], J["chest"], pel, che, up, up)}
        P["pelvis"], P["chest"] = pel, che
        # neck and head: level gaze whatever the body does
        ry, rp = math.radians(look.get("yaw", 0)) * lk + .10 * still * drift(t, self.seed + 5, .35), math.radians(look.get("pitch", 0)) * lk + .05 * still * drift(t, self.seed + 6, .4) + (.30 - .26 * alert) * jaw - .10 * alert - .16 * growl + .10 * fear
        R["chest"] = R["pelvis"] @ S.rot(rx=-.25 * sit)
        P["neck"] = che + R["chest"] @ (J["neck"] - J["chest"])
        nd = J["head"] - J["neck"]
        nk = S.rot(rx=.10 * speed + .35 * lie * (1.9 if self.a.get("asleep") else 1.0) - .10 * sit - .35 * rp + .22 * alert + .30 * growl + .35 * fear, rz=.45 * ry)
        R["neck"] = nk
        P["head"] = P["neck"] + nk @ nd
        R["head"] = S.rot(rx=(.35 if self.a.get("asleep") else 0) * lie - .75 * rp + .02 * math.sin(4 * math.pi * ph) * speed, ry=.16 * lk * math.sin(ry) + .05 * drift(t, self.seed + 7, .3), rz=ry)
        # tail
        phase = self.seed * .37
        idle_rate, excited_rate = (.35, .8) if cat else (1.2, 3.8)
        idle = .12 * math.sin(2 * math.pi * idle_rate * t + phase)
        excited = (.12 + .75 * wk.get("amount", 1.0)) * math.sin(2 * math.pi * excited_rate * t + phase)
        swing = ((1 - wag) * idle + wag * excited) * (1 - lie * .95) * (1 - .85 * alert) + .10 * math.sin(2 * math.pi * ph) * speed
        # A relaxed puppy's tail has a little more follow-through without changing paw contact.
        if self.a.get("kind", "dog") == "dog" and self.a.get("young"):
            swing *= 1.10
        droop = (1.30 * lie + .95 * sit) if cat else 0 if self.a.get("kind") == "rat" else (1.05 * lie + .25 * sit)
        droop += 1.25 * fear * (1 - .55 * dash) - .30 * alert  # tucked in fear, stiff and high on guard
        base, rot = P["pelvis"] + R["pelvis"] @ (J["tail0"] - J["pelvis"]), R["pelvis"]
        for i in range(3):
            rot = rot @ S.rot(rx=-droop * (1.0 if i == 0 else .15), rz=swing * (.55 + .30 * i))
            R[f"tail{i}"], P[f"tail{i}"] = rot, base
            base = base + rot @ (J[f"tail{i + 1}"] - J[f"tail{i}"])
        # legs
        off = {"FL": 0.0, "FR": .10, "HL": .50, "HR": .58} if kind == "dash" else {"FL": 0.0, "HR": .04, "FR": .5, "HL": .54}
        for g in LEGS:
            m = 1 if g[1] == "L" else -1
            body = "chest" if g[0] == "F" else "pelvis"
            top = P[body] + (R["pelvis"] if body == "pelvis" else R["pelvis"]) @ (J[f"{g}0"] - J[body])
            c = (ph + off[g]) % 1.0
            fwd = cyc * st * (.5 - c / st) if c < st else cyc * st * (-.5 + ease((c - st) / (1 - st)))
            lift = 0.0 if c < st else high * math.sin(math.pi * (c - st) / (1 - st))
            tgt = J[f"{g}2"] + (0, -fwd * speed, lift * speed)
            tgt = tgt + np.array([m * .020, -.030 if g[0] == "F" else .040, 0]) * alert * (1 - speed)  # braced: feet apart and planted
            tgt = tgt + np.array([m * .012, -.055 if g[0] == "F" else .010, 0]) * fear * (1 - speed)  # paws in front, elbows folded back
            curl = (.9 * math.sin(math.pi * (c - st) / (1 - st)) if c >= st else 0.0) * speed
            sitp = np.array([m * .066, -.140, .070]) if g[0] == "F" else np.array([m * .098, .110, .062])
            liep = np.array([m * .060, -.300, .030]) if g[0] == "F" else np.array([m * .120, .130, .030])
            tgt = (tgt * (1 - sit) + sitp * sit) * (1 - lie) + liep * lie
            pole = np.array([m * (.10 + .5 * lie), 1.0, .1]) if g[0] == "F" else np.array([m * (.10 + .9 * sit + .5 * lie), -1.0, .25 + .5 * sit + .5 * lie])
            l1, l2 = np.linalg.norm(J[f"{g}1"] - J[f"{g}0"]), np.linalg.norm(J[f"{g}2"] - J[f"{g}1"])
            mid, tip = two_bone_ik(top, tgt, l1, l2, pole)
            h0 = np.array([0, 1.0, 0]) if g[0] == "F" else np.array([0, -1.0, 0])
            P[f"{g}0"], P[f"{g}1"], P[f"{g}2"] = top, mid, tip
            R[f"{g}0"] = _between(J[f"{g}0"], J[f"{g}1"], top, mid, h0, pole)
            R[f"{g}1"] = _between(J[f"{g}1"], J[f"{g}2"], mid, tip, h0, pole)
            R[f"{g}2"] = S.rot(rx=curl + (-1.0 if g[0] == "F" else -.75) * lie + (-.55 * sit if g[0] == "H" else 0))
        turn, org = S.rot(rz=yaw), np.array([pos[0], pos[1], self.a.get("height", 0.0)])
        bl = 1.0 if self.a.get("asleep") else 0.0
        bl = max(bl, blink(t, self.blinks)["face:lid:blink"])
        return {b: (turn @ R[b], org + turn @ P[b] * self.k) for b in R}, {"blink": bl, "mouth": max(.55 * pant * (.75 + .25 * br), jaw, growl * (.24 + .05 * math.sin(2 * math.pi * 13 * t))), "tongue": pant,
            "wide": fear, "fierce": max(.70 * alert, growl), "ears": (fear + .55 * growl * (1 - fear), alert, self._twitch(t))}


class Pet:
    """The Blender side: one skinned coat with an ink line, and small parts that ride on the head."""

    def __init__(self, coll, actor, duration, seed=0):
        import bpy

        from ..scene_engine import geo as G
        from ..scene_engine import materials as M
        from .character import INK, _mesh

        kind = name = actor.get("kind", "dog")
        cat, rat = kind == "cat", kind == "rat"
        self.J = JOINTS[kind]
        self.perf = PetPerformance(actor, duration, seed)
        self.v, f, col, W = sculpt_cached(kind)
        self.names = list(W)
        self.W = np.stack([W[n] for n in self.names], 1).astype(np.float32)
        self.coat = _mesh(f"{name}_coat", self.v, f, coll, col, rest=self.v)
        self.v = self.v.astype(float)
        self.ear, self.hinge = ear_shape(kind, self.v)
        fur = M.painted("NP_DogCoat", "#a5672f", dark="#7c4720", light="#c88a4a", scale=26, stretch=(1, .35, 1), amount=.45, toon=.15, rim=.28, rim_color="#ffc48a", use_attr=True, haze=False, coords="Rest", bump=(210, .45, .0016))
        self.coat.data.materials.append(fur)
        ink = bpy.data.objects.new(f"{name}_ink", self.coat.data)
        coll.objects.link(ink)
        m = ink.modifiers.new("inflate", "DISPLACE")
        m.strength, m.mid_level = INK * {"dog": .8, "cat": .55, "rat": .35}[kind] * (.8 if actor.get("young") else 1), 0
        ink.material_slots[0].link = "OBJECT"
        ink.material_slots[0].material = M.ink()
        for k in ("diffuse", "glossy", "shadow", "transmission", "volume_scatter"):
            setattr(ink, f"visible_{k}", False)
        self.objs = [self.coat, ink]
        ball = G.lathe([(math.sin(a), math.cos(a)) for a in np.linspace(0, math.pi, 15)], 20)
        black, white = M.painted("NP_DogNose", "#1a1412", scale=60, amount=.2, gloss=.18, rim=.25, haze=False), M.flat("NP_Glint", "#ffffff", 1.6)
        brown, pink, red = M.painted("NP_DogEye", "#241109", amount=.1, scale=30, gloss=.10, rim=.2, haze=False), M.painted("NP_DogTongue", "#d4626a", scale=30, amount=.2, rim=.1, haze=False), M.painted("NP_DogCollar", "#b3261c", scale=30, amount=.3, rim=.2, haze=False)
        lid = M.painted("NP_DogLid", "#8a5226", scale=30, amount=.2, rim=.1, haze=False)
        self.parts = []

        def part(n, bone, at, size, mat, role=None, rot=None):
            o = G.mesh(f"{name}_{n}", ball[0], ball[1], mat, coll)
            self.parts.append((o, bone, np.array(at, float), np.array(size, float), role, S.rot(*(rot or (0, 0, 0)))))
            self.objs.append(o)

        for m in (1, -1) if cat else ():
            part(f"eye{m}", "head", (m * .050, -.3400, .565), (.0260, .0150, .0290), M.painted("NP_CatEye", "#c9a21c", scale=30, amount=.3, gloss=.10, rim=.2, haze=False), "eye", (0, 0, m * .32))
            part(f"pupil{m}", "head", (m * .0485, -.3515, .565), (.0145, .0065, .0225), brown, "pupil", (0, 0, m * .32))
            part(f"glint{m}", "head", (m * .050 - .006, -.3580, .576), (.0050, .0034, .0056), white, "glint")
            part(f"lid{m}", "head", (m * .050, -.3400, .565), (.0276, .0166, .0306), M.painted("NP_CatLid", "#c87a34", scale=30, amount=.2, rim=.1, haze=False), "lid", (0, 0, m * .32))
            for i in range(3):
                w = G.mesh(f"{name}_whisker{m}{i}", *G.tube([(m * .040, -.362, .512 - .006 * i), (m * .150, -.350 + .012 * i, .520 - .020 * i)], .0011, 5), M.flat("NP_Whisker", "#f4ece0", .8), coll)
                self.parts.append((w, "head", np.zeros(3), np.ones(3), "raw", np.eye(3)))
                self.objs.append(w)
        if rat:
            for m in (1, -1):
                part(f"eye{m}", "head", (m * .062, -.335, .478), (.0260, .0170, .0300), black, "eye", (0, 0, m * .55))
                part(f"glint{m}", "head", (m * .064 - .007, -.3530, .4910), (.0070, .0050, .0080), white, "glint")
                part(f"lid{m}", "head", (m * .062, -.335, .478), (.0275, .0185, .0315), M.painted("NP_RatLid", "#6a5646", scale=30, amount=.2, rim=.1, haze=False), "lid", (0, 0, m * .55))
                part(f"tooth{m}", "head", (m * .0085, -.425, .376), (.0075, .0050, .0150), white)
                for i in range(3):
                    w = G.mesh(f"{name}_whisker{m}{i}", *G.tube([(m * .025, -.415, .405 - .006 * i), (m * .150, -.390 + .014 * i, .425 - .024 * i)], .0022, 5), M.flat("NP_Whisker", "#f4ece0", .8), coll)
                    self.parts.append((w, "head", np.zeros(3), np.ones(3), "raw", np.eye(3)))
                    self.objs.append(w)
            part("nose", "head", (0, -.462, .404), (.0180, .0130, .0140), M.painted("NP_CatNose", "#b8544e", scale=60, amount=.2, gloss=.2, rim=.2, haze=False))
            part("mouth", "head", (0, -.405, .376), (.018, .022, .014), M.flat("NP_MouthDark", "#3a0d0d"), "mouth")
            return
        part("nose", "head", *(((0, -.373, .525), (.0125, .0075, .0085), M.painted("NP_CatNose", "#b8544e", scale=60, amount=.2, gloss=.2, rim=.2, haze=False)) if cat else ((0, -.452, .580), (.018, .014, .014), black)))
        for m in () if cat else (1, -1):
            part(f"eye{m}", "head", (m * .0365, -.340, .619), (.0180, .0110, .0205), brown, "eye", (0, 0, m * .35))
            part(f"glint{m}", "head", (m * .0365 - .005, -.3500, .6270), (.0036, .0026, .0042), white, "glint")
            part(f"lid{m}", "head", (m * .0365, -.340, .619), (.0196, .0122, .0222), lid, "lid", (0, 0, m * .35))
        for m in () if cat else (1, -1):  # seen only when it threatens
            part(f"brow{m}", "head", (m * .0385, -.3440, .6395), (.0250, .0130, .0090), lid, "brow", (0, -m * .50, m * .35))
            part(f"fang{m}", "head", (m * .0190, -.4400, .5450), (.0042, .0050, .0120), M.painted("NP_DogTooth", "#cfc4a8", scale=40, amount=.15, gloss=.15, rim=.05, haze=False), "teeth")
            part(f"tooth{m}", "head", (m * .0065, -.4520, .5480), (.0050, .0040, .0068), M.painted("NP_DogTooth", "#cfc4a8", scale=40, amount=.15, gloss=.15, rim=.05, haze=False), "teeth")
        part("mouth", "head", (0, -.358, .494) if cat else (0, -.398, .540), (.017, .016, .013) if cat else (.019, .040, .012), M.flat("NP_MouthDark", "#3a0d0d"), "mouth")
        if cat:
            return
        part("tongue", "head", (0, -.420, .528), (.013, .032, .0055), pink, "tongue", (.45, 0, 0))
        if actor.get("young"):  # not anybody's dog yet
            return
        v, f = G.lathe([(.064, -.009), (.068, 0), (.064, .009)], 26)
        c = G.mesh(f"{name}_collar", v, f, red, coll)
        self.parts.append((c, "neck", np.array([0, -.200, .492]), np.ones(3), None, S.rot(rx=.72)))
        self.objs.append(c)

    def hide(self, x):
        for o in self.objs:
            o.hide_render = x

    def _ears(self, state):
        """Flat back in fear, pricked on guard, a flick when nothing happens."""
        back, up, twitch = state
        if self.ear is None or (back < 1e-3 and up < 1e-3 and max(twitch) < 1e-3):
            return self.v
        v = self.v.copy()
        for m, f in ((1, twitch[0]), (-1, twitch[1])):
            k = (self.ear > 1e-3) & (v[:, 0] * m > 0)
            h = self.hinge * (m, 1, 1)
            R = S.rot(rx=-1.15 * back - .30 * up * (1 - back) - .22 * f, ry=m * (.50 * back - .12 * up * (1 - back) + .10 * f))
            v[k] += self.ear[k, None] * ((v[k] - h) @ R.T + h - v[k])
        return v

    def pose(self, t):
        from mathutils import Matrix

        B, face = self.perf.solve(t)
        rest = self._ears(face["ears"])
        out = np.zeros_like(self.v)
        for i, n in enumerate(self.names):
            w = self.W[:, i]
            k = w > 1e-3
            R, p = B[n]
            out[k] += w[k, None] * ((rest[k] - self.J[n]) * self.perf.k * (self.perf.head if n == "head" else 1) @ R.T + p)
        self.coat.data.vertices.foreach_set("co", out.astype(np.float32).ravel())
        self.coat.data.update()
        for o, bone, at, size, role, r in self.parts:
            R, p = B[bone]
            s = size.copy()
            if role in ("eye", "pupil", "glint"):
                w = face["wide"]
                s = s * ((1 + .50 * w, 1 + .2 * w, 1 + .20 * w) if role == "pupil" else (1 + .10 * w, 1 + .04 * w, 1 + .14 * w))
                s = s * (1, 1, 1 - .34 * face["fierce"])
                # the sparkle goes out before the lid covers the eye
                s = s * (max(1 - 2.5 * face["blink"], 1e-3) if role == "glint" else (1, 1, max(1 - face["blink"], 1e-3)))
            elif role == "brow":
                s = s * max(face["fierce"], 1e-3)
            elif role == "teeth":
                s = s * max(face["fierce"] * min(face["mouth"] * 4, 1), 1e-3)
            elif role == "lid":
                s = s * max(face["blink"], 1e-3)
            elif role == "mouth":
                s = s * (1, 1, max(face["mouth"], 1e-3) * 1.5)
            elif role == "tongue":
                s = s * max(face["tongue"], 1e-3)
            M4 = np.eye(4)
            k = self.perf.k * (self.perf.head if bone == "head" else 1)
            M4[:3, :3] = R @ r @ np.diag(s) * k
            M4[:3, 3] = R @ (at - self.J[bone]) * k + p
            o.matrix_world = Matrix(M4.tolist())


def sculpt_cached(kind="dog"):
    import hashlib
    from pathlib import Path

    from ..paths import private_root

    h = hashlib.sha256(Path(__file__).read_bytes() + Path(__file__).with_name("sdf.py").read_bytes()).hexdigest()[:20]
    p = private_root() / "asset_cache" / f"{kind}_{h}.npz"
    if p.exists():
        with np.load(p, allow_pickle=False) as z:
            return z["v"], z["f"], z["c"], {str(n): z["w"][:, i] for i, n in enumerate(z["n"])}
    v, f, c, w = sculpt(kind)
    p.parent.mkdir(parents=True, exist_ok=True)
    np.savez(p, v=v, f=f, c=c, w=np.stack(list(w.values()), 1), n=np.array(list(w)))
    return v, f, c, w
