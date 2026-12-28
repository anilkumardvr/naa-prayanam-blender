"""Assemble the rigged Blender character from sculpted parts and a YAML design."""
from __future__ import annotations

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from ..scene_engine import materials as M
from . import body, face
from .skeleton import bones

INK = 0.0021


def _mesh(name, v, f, coll, col=None, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata(np.asarray(v).tolist(), [], np.asarray(f).tolist() if isinstance(f, np.ndarray) else f)
    if smooth:
        me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
    if col is not None:
        a = me.color_attributes.new("col", "FLOAT_COLOR", "POINT")
        a.data.foreach_set("color", np.concatenate([col, np.ones((len(col), 1))], 1).astype(np.float32).ravel())
    me.update()
    o = bpy.data.objects.new(name, me)
    coll.objects.link(o)
    return o


def _armature(name, table, coll):
    arm = bpy.data.armatures.new(name)
    o = bpy.data.objects.new(name, arm)
    coll.objects.link(o)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.mode_set(mode="EDIT")
    for n, (p, h, t) in table.items():
        b = arm.edit_bones.new(n)
        b.head, b.tail = Vector(h), Vector(t)
        if p:
            b.parent = arm.edit_bones[p]
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in o.pose.bones:
        pb.rotation_mode = "QUATERNION"
    return o


def _bind(o, arm, weights):
    for n, w in weights.items():
        g = o.vertex_groups.new(name=n)
        q = np.round(np.asarray(w) * 100).astype(int)
        for lvl in np.unique(q[q > 0]):
            g.add(np.nonzero(q == lvl)[0].tolist(), lvl / 100, "REPLACE")
    o.parent = arm
    m = o.modifiers.new("rig", "ARMATURE")
    m.object = arm


def _outline(o, arm, coll, width=INK):
    """Ink line: shares mesh + shape keys, so it always follows the performance."""
    h = bpy.data.objects.new(o.name + "_ink", o.data)
    coll.objects.link(h)
    h.parent = arm
    a = h.modifiers.new("rig", "ARMATURE")
    a.object = arm
    d = h.modifiers.new("inflate", "DISPLACE")
    d.strength, d.mid_level = width, 0
    h.material_slots[0].link = "OBJECT"
    h.material_slots[0].material = M.ink()
    for k in ("diffuse", "glossy", "shadow", "transmission", "volume_scatter"):
        setattr(h, f"visible_{k}", False)
    return h


def _keys(o, basis, shapes):
    o.shape_key_add(name="Basis", from_mix=False)
    for n, v in shapes.items():
        k = o.shape_key_add(name=n, from_mix=False)
        k.value = 0.0
        k.slider_min, k.slider_max = -1, 2
        k.data.foreach_set("co", np.asarray(v, np.float32).ravel())


class Character:
    """Handle to the built objects. `key_targets` maps a face channel to (shape-key owner, key)."""

    def __init__(self, spec, coll):
        self.spec, self.coll = spec, coll
        self.name = spec["id"]
        self.key_targets = {}
        self.eyes = []
        self._build()

    def _own(self, o, prefix):
        for k in o.data.shape_keys.key_blocks[1:]:
            self.key_targets.setdefault(f"{prefix}:{k.name}", []).append(k)

    def _build(self):
        n, pal, coll = self.name, self.spec["palette"], self.coll
        table = bones()
        self.arm = arm = _armature(f"{n}_rig", table, coll)
        skin = M.painted(f"{n}_skin", pal["skin"], scale=9, amount=0.22, toon=0.45, rim=0.40, rim_color="#ffb070", use_attr=True, haze=False, glow=0.045)
        mats = dict(
            head=skin, arm_L=skin, arm_R=skin, leg_L=skin, leg_R=skin,
            hair=M.painted(f"{n}_hair", pal["hair"], light=pal.get("hair_light"), scale=22, stretch=(1, 1, 0.25), amount=0.7, toon=0.3, rim=0.28, rim_color="#ff9a50",
                           use_attr=True, haze=False, gloss=0.018),
            shirt=M.painted(f"{n}_shirt", pal["shirt"], scale=12, stretch=(1, 1, 0.5), amount=0.30, toon=0.4, rim=0.25, use_attr=True, haze=False),
            trim=M.painted(f"{n}_trim", pal["trim"], scale=10, amount=0.15, toon=0.4, rim=0.25, use_attr=True, haze=False),
            shorts=M.painted(f"{n}_shorts", pal["shorts"], scale=14, amount=0.4, toon=0.4, rim=0.2, use_attr=True, haze=False),
            bag=M.painted(f"{n}_bag", pal["bag"], scale=10, amount=0.5, toon=0.35, rim=0.3, use_attr=True, haze=False),
            straps=M.painted(f"{n}_bag", pal["bag"]),
            sandal_L=M.painted(f"{n}_sandal", pal["sandal"], scale=16, amount=0.4, rim=0.15, use_attr=True, haze=False),
        )
        mats["sandal_R"] = mats["sandal_L"]
        objs = {}
        for part, d in body.build_parts(self.spec.get("wardrobe", {})).items():
            o = _mesh(f"{n}_{part}", d["verts"], d["faces"], coll, d["col"])
            o.data.materials.append(mats[part])
            if "rigid" in d:
                w = {d["rigid"]: np.ones(len(d["verts"]))}
            else:
                w = d.get("weights") or body.capsule_weights(d["verts"], d["bones"], table, d["sigma"])
            _bind(o, arm, w)
            objs[part] = o
            if part == "head":
                v = d["verts"]
                self.bvh = BVHTree.FromPolygons([Vector(x) for x in v], d["faces"].tolist())
                _keys(o, v, {k: v + face.head_offsets(v, k) for k in face.MOUTHS if k != "neutral"})
                self._own(o, "mouth")
            _outline(o, arm, coll, INK * (0.75 if part in ("trim", "arm_L", "arm_R", "straps", "sandal_L", "sandal_R") else 1))
        self.objs = objs
        self._eyes(skin, pal)
        self._mouth()
        self._brows(pal)

    # -- face ----------------------------------------------------------------
    def _surface(self, x, z, lift=0.0):
        hit, nor, _, _ = self.bvh.ray_cast(Vector((x, -0.5, z)), Vector((0, 1, 0)))
        if hit is None:
            hit, nor, _, _ = self.bvh.find_nearest(Vector((x, -0.12, z)))
        return hit + nor * lift

    def _headbind(self, o):
        _bind(o, self.arm, {"head": np.ones(len(o.data.vertices))})

    def _eyes(self, skin, pal):
        n, coll = self.name, self.coll
        S = face.eye_scale()
        eye_m = M.eye(f"{n}_eye", pal["iris"])
        lash = M.flat(f"{n}_lash", "#1c0d09")
        glint = M.flat("NP_Glint", "#ffffff", 1.6)
        lidm = skin
        for m, s in ((1, "L"), (-1, "R")):
            c = np.array([m * face.EYE["x"], face.EYE["y"], face.EYE["z"]])
            hold = bpy.data.objects.new(f"{n}_eyesocket_{s}", None)
            coll.objects.link(hold)
            hold.parent, hold.parent_type, hold.parent_bone = self.arm, "BONE", "head"
            hold.matrix_world = __import__("mathutils").Matrix.LocRotScale(Vector(c), None, Vector(S))
            bpy.ops.mesh.primitive_uv_sphere_add(segments=40, ring_count=24, radius=1)
            e = bpy.context.object
            e.name = f"{n}_eyeball_{s}"
            for cc in e.users_collection:
                cc.objects.unlink(e)
            coll.objects.link(e)
            e.parent = hold
            e.data.polygons.foreach_set("use_smooth", np.ones(len(e.data.polygons), bool))
            e.data.materials.append(eye_m)
            e.rotation_mode = "XYZ"
            self.eyes.append(e)
            for gx, gz, gr in ((-0.25, 0.30, 0.155), (0.22, -0.26, 0.075)):  # painted catch-lights
                bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10, radius=1)
                g = bpy.context.object
                g.name = f"{n}_glint_{s}"
                for cc in g.users_collection:
                    cc.objects.unlink(g)
                coll.objects.link(g)
                g.parent = hold
                y = -np.sqrt(1 - gx * gx - gz * gz) * 1.005
                g.location, g.scale = (gx, y, gz), (gr, 0.03, gr)
                g.data.materials.append(glint)
                g.visible_shadow = False
            for table, up in ((face.UPPER, True), (face.LOWER, False)):
                P = {k: face.lid_points(a, up, slant=(0.05 if k != "sad" else -0.12), side=m).reshape(-1, 3) * S + c for k, a in table.items()}
                nel, naz = 10, 28
                F = [(i * naz + j, i * naz + j + 1, (i + 1) * naz + j + 1, (i + 1) * naz + j) for i in range(nel - 1) for j in range(naz - 1)]
                if not up:
                    F = [q[::-1] for q in F]
                o = _mesh(f"{n}_lid{'U' if up else 'L'}_{s}", P["open"], F, coll, np.ones((len(P["open"]), 3)) * np.array([0.97, 0.93, 0.92]))
                o.data.materials.append(lidm)
                sol = o.modifiers.new("thick", "SOLIDIFY")
                sol.thickness, sol.offset = 0.0022, 1
                _keys(o, P["open"], {k: v for k, v in P.items() if k != "open"})
                self._own(o, "lid")
                self._headbind(o)
                # lash line follows the lid edge: heavier on top
                th = 0.0052 if up else 0.0009
                E = {}
                for k, a in table.items():
                    ed = face.lid_points(a, up, slant=(0.05 if k != "sad" else -0.12), side=m, grow=1.125 if up else 1.10)[0]
                    keep = ed[3:-3]
                    t = np.linspace(-1, 1, len(keep))
                    w = th * (1 - np.abs(t) ** 3) + 0.0006
                    wing = np.clip(t * m, 0, 1) ** 5 * (0.10 if up else 0)
                    a_ = keep * S + c
                    a_[:, 0] += m * wing * 0.05
                    a_[:, 2] += wing * 0.03
                    b_ = a_ + np.stack([0 * w, -0.0012 + 0 * w, w if up else -w], -1)
                    E[k] = np.concatenate([a_, b_])
                q = len(keep)
                lo = _mesh(f"{n}_lash{'U' if up else 'L'}_{s}", E["open"], [(j, j + 1, q + j + 1, q + j) for j in range(q - 1)], coll)
                lo.data.materials.append(lash)
                _keys(lo, E["open"], {k: v for k, v in E.items() if k != "open"})
                self._own(lo, "lid")
                self._headbind(lo)

    def _mouth(self):
        n, coll = self.name, self.coll

        def place(spec, name):
            r = face.mouth_grid(spec)
            v = np.array([[self._surface(x, face.MOUTH_Z + z, 0.0016) for x, z in row] for row in r]).reshape(-1, 3)
            # follow the cheeks/chin as the head's own shape key moves them
            d = face.head_offsets(v, name) if name != "neutral" else np.zeros_like(v)
            return v + d * np.array([0.6, 1, 0.35]) + np.array([0, -0.0010, 0])

        P = {k: place(s, k) for k, s in face.MOUTHS.items()}
        F, mi = face.mouth_faces()
        o = _mesh(f"{n}_mouth", P["neutral"], F, coll)
        for m in (M.flat(f"{n}_lip", "#4a1c16"), M.flat("NP_MouthDark", "#3a0d0d"), M.flat("NP_Teeth", "#f4ead8", 0.85), M.flat("NP_Tongue", "#b8483f", 0.8)):
            o.data.materials.append(m)
        o.data.polygons.foreach_set("material_index", mi)
        _keys(o, P["neutral"], {k: v for k, v in P.items() if k != "neutral"})
        self._own(o, "mouth")
        self._headbind(o)

    def _brows(self, pal):
        n, coll = self.name, self.coll
        m_ = M.flat(f"{n}_brow", pal["hair"])
        for side, s in ((1, "L"), (-1, "R")):
            def place(spec):
                q = face.brow_points(spec, side)
                return np.array([[self._surface(x, z, th + 0.0008) for x, z, th in row] for row in q]).reshape(-1, 3)

            P = {k: place(sp) for k, sp in face.BROWS.items()}
            a, b = 16, 6
            F = [(i * b + j, (i + 1) * b + j, (i + 1) * b + (j + 1) % b, i * b + (j + 1) % b) for i in range(a - 1) for j in range(b)]
            o = _mesh(f"{n}_brow_{s}", P["neutral"], F, coll)
            o.data.materials.append(m_)
            _keys(o, P["neutral"], {k: v for k, v in P.items() if k != "neutral"})
            self._own(o, "brow")
            self._headbind(o)
