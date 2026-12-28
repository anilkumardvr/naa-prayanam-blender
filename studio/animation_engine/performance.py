"""Turn an actor's storyboard entry into channels at time t (seconds within the shot)."""
from __future__ import annotations

import math
import zlib

import numpy as np

from . import clips as C


class Performance:
    def __init__(self, actor, duration, seed=0, speech=None, motion=None):
        self.a, self.dur = actor, duration
        self.seed = (seed + zlib.crc32(f"{actor['character']}{actor['at']}".encode())) % 100000
        self.speech = speech or []
        self.motion = C.motion({"phase": (self.seed % 97) / 97, **(motion or {})})
        self.yaw = math.radians(actor.get("facing", 0))
        self.walks = []
        pos = list(actor["at"])
        for k in actor.get("actions", []):
            if k["clip"] in ("walk", "run"):
                gait = C.Run if k["clip"] == "run" else C.Walk
                self.walks.append(gait(pos, k["to"], k.get("start", 0), k.get("end", duration), k.get("stride", 1.3 if k["clip"] == "run" else 0.60), self.motion))
                pos = list(k["to"])
        self.blinks = C.auto_blinks(duration, self.seed)
        self.emotions = [(e["at"], e["name"], e.get("weight", 1.0), e.get("blend", 0.4)) for e in sorted(actor.get("emotions", []), key=lambda e: e["at"])] or [(0, "neutral", 1, 0.3)]

    def position(self, t):
        c = self._move(t)["root"]
        return np.array(c[:3], float)

    def _move(self, t):
        if not self.walks:
            return C.plant(self.a["at"], self.yaw)
        w = next((w for w in reversed(self.walks) if t >= w.t0), self.walks[0])
        return w.at(t)

    def _pose(self, t):
        ch = C.stand()
        C.add(ch, self._move(t))
        C.add(ch, C.breathe(t, self.seed, self.motion["idle"]))
        for k in self.a.get("actions", []):
            s, e, m = k.get("start", 0), k.get("end", self.dur), k.get("amount", 1.0)
            if k["clip"] == "look":
                C.add(ch, C.look(t, s, 0.5, math.radians(k.get("yaw", 0)), math.radians(k.get("pitch", 0)), k.get("end")))
            elif k["clip"] == "wave":
                C.add(ch, C.wave(t, s, e, k.get("side", "R")), m)
                C.add(ch, {f"open.{k.get('side', 'R')}": C.ease(t, s, s + 0.6) * (1 - C.ease(t, e - 0.5, e))})
            elif k["clip"] in ("laugh", "cry"):
                C.add(ch, getattr(C, k["clip"])(t, s, e, m))
            elif k["clip"] == "sit":
                C.add(ch, C.sit(t, s, k.get("seat", 0.36)))
            elif k["clip"] == "anticipate":
                C.add(ch, C.anticipate(t, s, m))
            elif k["clip"] == "nod":
                x = C.pulse(t, s, 0.12, max(e - s - 0.4, 0), 0.28)
                C.add(ch, {"head": (0.20 * m * x * math.sin(C.TAU * 1.9 * (t - s)), 0, 0), "neck": (0.07 * m * x * math.sin(C.TAU * 1.9 * (t - s) - 0.5), 0, 0)})
            elif k["clip"] == "think":
                x = C.ease(t, s, s + 0.6) * (1 - C.ease(t, e - 0.5, e))
                r = ch["root"]
                c, q = math.cos(r[3]), math.sin(r[3])
                lx, ly, lz = -0.045, -0.150, 0.862 + 0.006 * C.drift(t, self.seed + 40, 0.3)  # wrist just below the chin
                ch["hand_ik.R"] = np.array([r[0] + lx * c - ly * q, r[1] + lx * q + ly * c, r[2] + lz, x])
                C.add(ch, {"hand.R": (-0.55 * x, 0.35 * x, 0), "fingers.R": (0, -0.75 * x, 0), "head": (0.04 * x, -0.07 * x, 0), "spine": (0.02 * x, 0.02 * x, 0)})
        C.add(ch, C.emotion_track(t, self.emotions))
        C.add(ch, C.blink(t, self.blinks))
        if self.speech:
            C.add(ch, C.talk(t, self.speech))
        # eye darts: small fixations that make a held look feel alive
        r = np.random.default_rng([self.seed, int(t / 0.9)])
        C.add(ch, {"gaze": tuple(r.uniform(-1, 1, 2) * (0.035, 0.02))})
        return C.normalise_face(ch)

    def at(self, t):
        """The pose, plus everything that trails behind it: hair, shirt hem and finger joints."""
        ch, past = self._pose(t), self._pose(t - 0.085)

        def turn(c, axis):
            return sum(float(c[b][axis]) for b in ("hips", "spine", "chest", "neck", "head") if b in c) + (float(c["root"][3]) if axis == 2 else 0.0)

        def up(c):
            return float(c["hips_loc"][2])

        g = self.motion["lag"]
        bounce = up(ch) - up(past)
        lim = lambda x, a: float(np.clip(x, -a, a))
        ch["hair"] = np.array([lim(-0.40 * (turn(ch, 0) - turn(past, 0)) * g + 1.6 * bounce * g, 0.06), lim(-0.40 * (turn(ch, 1) - turn(past, 1)) * g, 0.05), lim(-0.35 * (turn(ch, 2) - turn(past, 2)) * g, 0.06)])
        hy = float(ch["hips"][2]) - float(past["hips"][2])
        ch["hem"] = np.array([lim(1.8 * bounce * g + 0.03 * C.drift(t, self.seed + 9, 0.4), 0.09), lim(-1.0 * (float(ch["hips"][1]) - float(past["hips"][1])) * g, 0.08), lim(-1.3 * hy * g, 0.14)])
        for side, m in (("L", 1), ("R", -1)):  # second joints: relaxed, each finger a little different
            curl = abs(float(ch[f"fingers.{side}"][1]))
            open_hand = float(ch.pop(f"open.{side}", 0.0))
            for i, n in enumerate(("index", "middle", "ring", "pinky")):
                ch[f"{n}.{side}"] = np.array([(0.10 - 0.065 * i) * open_hand, m * ((0.20 + 0.07 * i) * (1 - open_hand) + 0.85 * curl * (1 - open_hand)), 0.0])
        return ch
