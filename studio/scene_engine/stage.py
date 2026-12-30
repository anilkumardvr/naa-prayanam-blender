"""Build one set (environment + lighting) and pose everything for any frame of its shots."""
from __future__ import annotations

import zlib

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

from ..animation_engine.performance import Performance
from ..character_engine.character import Character
from ..character_engine.pets import Pet, PetPerformance
from ..character_engine.skeleton import Pose, to_quat
from ..storyboard_engine.loader import load_character, timeline
from . import cameras, environments, lighting, props


def set_key(shot):
    return shot["environment"], shot["lighting"]


class Stage:
    def __init__(self, ep, key, speech=None, only=None):
        """speech: {(shot_id, character): viseme cues} from the audio engine. only: shot ids to prepare (the rest is not built)."""
        bpy.ops.wm.read_factory_settings(use_empty=True)
        self.ep, self.key = ep, key
        self.scene = sc = bpy.context.scene
        self.fps = sc.render.fps = ep["video"]["fps"]
        seed = ep["video"].get("seed", 0)
        colls = {}
        for n in ("ENV", "CAST", "PROPS", "LIGHTS"):
            colls[n] = bpy.data.collections.new(n)
            sc.collection.children.link(colls[n])
        self.handles = environments.build(key[0], colls["ENV"], {"seed": 11, "lighting": key[1], "lights": colls["LIGHTS"]})
        self.lights = lighting.apply(sc, colls["LIGHTS"], key[1], seed)
        self.fill_energy = self.lights["fill"].data.energy
        self.shots = [x for x in timeline(ep) if set_key(x[0]) == key and (only is None or x[0]["id"] in only)]
        self.cast, self.hands = {}, {}
        for s, _, _ in self.shots:
            for a in s.get("actors", []):
                if a["character"] not in self.cast:
                    self.cast[a["character"]] = c = Character(load_character(a["character"]), colls["CAST"])
                    c.solver = Pose(c.skeleton)
        speech = speech or {}
        self.perf = {(s["id"], a["character"]): Performance(a, s["duration"], seed, speech.get((s["id"], a["character"])), self.cast[a["character"]].spec.get("motion")) for s, _, _ in self.shots for a in s.get("actors", [])}
        self.kites = {(s["id"], i): (props.Kite(colls["PROPS"], p, f"{s['id']}_{i}") if p["kind"] == "kite" else props.Prop(colls["PROPS"], p, i, f"{s['id']}_")) for s, _, _ in self.shots for i, p in enumerate(s.get("props", []))}
        self.pet_perf = {}  # (shot, (kind, young, number)): several of a kind may share a shot
        for s, _, _ in self.shots:
            n = {}
            for a in s.get("animals", []):
                k = (a["kind"], bool(a.get("young")))
                n[k] = n.get(k, 0) + 1
                self.pet_perf[(s["id"], (*k, n[k]))] = PetPerformance(a, s["duration"], seed + zlib.crc32(s["id"].encode()) % 7 + 3 * (n[k] - 1))
        self.pets = {k: Pet(colls["CAST"], {"kind": k[0], "young": k[1], "at": (0, 0)}, 0) for k in sorted({k for _, k in self.pet_perf})}
        self.dark = key[1] in ("night", "midnight", "dusk")  # no birds and no golden dust in the moonlight
        self.air = props.Atmosphere(colls["PROPS"], seed, birds=0 if self.dark else 9)
        self.rain = props.Rain(colls["PROPS"], seed) if key[1] == "rain" else None
        cam = bpy.data.cameras.new("camera")
        self.cam = sc.camera = bpy.data.objects.new("camera", cam)
        cam.clip_end = 400
        self.cam.rotation_mode = "QUATERNION"
        sc.collection.objects.link(self.cam)

    def frame_info(self, frame):
        for s, f0, n in self.shots:
            if f0 <= frame < f0 + n:
                return s, (frame - f0) / self.fps
        raise ValueError(f"frame {frame} is not in this set")

    def set_frame(self, frame, bake=False):
        s, t = self.frame_info(frame)
        on = {a["character"] for a in s.get("actors", [])}
        for cid, ch in self.cast.items():
            for o in self._members(ch):
                if o.hide_render == (cid in on):
                    o.hide_render = cid not in on
            if cid in on:
                self.apply_pose(ch, self.perf[(s["id"], cid)].at(t), frame if bake else None)
        for (sid, _), k in self.kites.items():
            k.hide(sid != s["id"])
            if sid == s["id"]:
                k.pose(t, s["duration"], *([] if isinstance(k, props.Kite) else [self.hands]))
        for kind, pet in self.pets.items():
            perf = self.pet_perf.get((s["id"], kind))
            pet.hide(perf is None)
            if perf:
                pet.perf = perf
                pet.pose(t)
        for f in self.handles.get("state", []):  # doors and other things a shot can set
            f(s.get("set", {}), t)
        g = self.wind_start(s) + t  # never the place in the episode: a finished shot stays valid when others change
        still = s.get("technique", "full3d") != "full3d"  # background stands still here, so that it needs drawing only once
        self.air.pose(g)
        self.air.hide(still, self.handles.get("indoors", False))
        self.air.dust.hide_render = still or self.dark
        props.sway(self.handles.get("sway", []), self.wind_start(s) if still else g)
        for f in self.handles.get("animate", []):
            f(g)
        if self.rain:
            self.rain.pose(g)
        self._camera(s, s["duration"] / 2 if still else t)
        return s, t

    @staticmethod
    def wind_start(s):
        return zlib.crc32(s["id"].encode()) % 600 / 10

    @staticmethod
    def _members(ch):
        if not hasattr(ch, "members"):
            ch.members = [o for o in bpy.data.objects if o.name.startswith(ch.name + "_") and o.type == "MESH"]
        return ch.members

    def apply_pose(self, ch, c, key=None):
        R, G, P = ch.solver.solve(ch.prop.retarget(c))
        self.hands[ch.name] = {q: P[f"fingers.{q}"] * 0.65 + (P[f"middle.{q}"]) * 0.35 for q in "LR"}
        for n, (par, h, _) in ch.solver.b.items():
            pb = ch.arm.pose.bones[n]
            B = np.array(pb.bone.matrix_local.to_3x3())
            M = G[n] if par is None else R[n]
            pb.rotation_quaternion = Quaternion(to_quat(B.T @ M @ B))
            if par is None:
                pb.location = Vector(B.T @ (P[n] - h))
            if key:
                pb.keyframe_insert("rotation_quaternion", frame=key)
                if par is None:
                    pb.keyframe_insert("location", frame=key)
        for k, blocks in ch.key_targets.items():
            v = float(c.get("face:" + k, 0.0))
            for b in blocks:
                if key or abs(b.value - v) > 1e-5:
                    b.value = v
                if key:
                    b.keyframe_insert("value", frame=key)
        yaw, pitch = np.clip(c.get("gaze", (0, 0)), (-0.55, -0.42), (0.55, 0.42))
        for e in ch.eyes:
            e.rotation_euler = (-pitch, 0, yaw)
            if key:
                e.keyframe_insert("rotation_euler", frame=key)

    def _camera(self, s, t):
        spec = s["camera"]
        who = spec.get("subject") or (s["actors"][0]["character"] if s.get("actors") else None)
        subj = self.perf[(s["id"], who)].position if who else (lambda _t: np.zeros(3))
        k = self.cast[who].prop.eye_height / 1.083 if who else 1.0  # frame a taller subject the same way
        pos, look, lens = cameras.camera_at(spec, t, s["duration"], subj, k)
        q = (Vector(look) - Vector(pos)).to_track_quat("-Z", "Y")
        self.cam.location, self.cam.rotation_quaternion, self.cam.data.lens = pos, q, lens
        d = self.cam.data.dof
        stop = spec.get("fstop", cameras.FSTOP.get(spec["template"], 0))
        d.use_dof = stop > 0
        if stop:
            aim = np.asarray(subj(t)) + (0, 0, 1.02 * k)
            d.aperture_fstop, d.focus_distance = stop, max(float(np.linalg.norm(np.asarray(pos) - aim)) - 0.08 + spec.get("focus_shift", 0.0), 0.2)
        # soft key fill rides near camera so that faces read even against a bright sky
        head = np.asarray(subj(t)) + (0, 0, 1.05 * k if who else spec.get("look", 1.0))  # animals alone are lit at their own height
        d = np.asarray(pos) - head
        d = d / max(np.linalg.norm(d), 1e-6)
        fp = head + d * 2.1 + np.cross((0, 0, 1.0), d) * -1.3 + (0, 0, 0.9)
        self.lights["fill"].data.energy = lighting.fill_energy(self.fill_energy, self.key[1], spec["template"], len(s.get("actors", [])))
        self.lights["fill"].matrix_world = Matrix.Translation(Vector(fp)) @ (Vector(head) - Vector(fp)).to_track_quat("-Z", "Y").to_matrix().to_4x4()

    def save_blend(self, path):
        """Editable .blend with the performance baked to actions, for hand polish in Blender."""
        for _, f0, n in self.shots:
            for f in range(f0, f0 + n):
                self.set_frame(f, bake=True)
                self.cam.keyframe_insert("location", frame=f)
                self.cam.keyframe_insert("rotation_quaternion", frame=f)
        self.scene.frame_start, self.scene.frame_end = self.shots[0][1], self.shots[-1][1] + self.shots[-1][2] - 1
        bpy.ops.wm.save_as_mainfile(filepath=str(path), compress=True)
