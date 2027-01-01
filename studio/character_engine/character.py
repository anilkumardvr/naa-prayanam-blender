"""Assemble the rigged Blender character from sculpted parts and a YAML design."""
from __future__ import annotations

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from ..scene_engine import materials as M
from . import body, face
from .proportions import Proportions
from .skeleton import bones

INK = 0.0021


def _mesh(name, v, f, coll, col=None, smooth=True, rest=None, uv=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata(np.asarray(v).tolist(), [], np.asarray(f).tolist() if isinstance(f, np.ndarray) else f)
    if smooth:
        me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
    if col is not None:
        a = me.color_attributes.new("col", "FLOAT_COLOR", "POINT")
        a.data.foreach_set("color", np.concatenate([col, np.ones((len(col), 1))], 1).astype(np.float32).ravel())
    for key, val in (("rest", rest), ("puv", uv and uv[0]), ("puv2", uv and uv[1])):
        if val is not None:
            me.attributes.new(key, "FLOAT_VECTOR", "POINT").data.foreach_set("vector", np.asarray(val, np.float32).ravel())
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
        self.prop = pr = Proportions(self.spec.get("proportions"))
        self.face = self.spec.get("face", {})
        self.skeleton = table = pr.skeleton()
        self.arm = arm = _armature(f"{n}_rig", table, coll)
        kw = dict(use_attr=True, haze=False, coords="Rest")
        cloth = self.spec.get("wardrobe", {}).get("pattern")
        skin = M.painted(f"{n}_skin", pal["skin"], scale=9, amount=0.16, toon=0.18, rim=0.34, rim_color="#ff9a5c", glow=0.04, bump=(260, 0.10, 0.0006), **kw)
        shirt = M.painted(f"{n}_shirt", pal["shirt"], scale=12, stretch=(1, 1, 0.5), amount=0.30, toon=0.15, rim=0.20, pattern=cloth, bump=(520, 0.35, 0.0008), **kw)
        plain = M.painted(f"{n}_trim", pal["trim"], scale=10, amount=0.15, toon=0.4, rim=0.25, **kw)
        same = shirt if self.spec.get("wardrobe", {}).get("collar_matches", False) else plain
        foot = M.painted(f"{n}_sandal", pal["sandal"], scale=16, amount=0.4, rim=0.15, **kw)
        pants = M.painted(f"{n}_shorts", pal["shorts"], scale=14, amount=0.45, toon=0.15, rim=0.16, bump=(430, 0.40, 0.0009), **kw)
        bag = M.painted(f"{n}_bag", pal.get("bag", "#b5432a"), scale=10, amount=0.5, toon=0.35, rim=0.3, **kw)
        mats = dict(
            head=skin, arm=skin, leg=skin, shirt=shirt, shorts=pants, trousers=pants, sandal=foot, shoe=foot, bag=bag, straps=bag, pocket=shirt, collar=same,
            hair=M.painted(f"{n}_hair", pal["hair"], light=pal.get("hair_light"), scale=14, amount=0.25, toon=0.0, rim=0.16, rim_color="#ff9a50", gloss=0.030, rough=0.52, strands=True, **kw),
            placket=M.painted(f"{n}_placket", pal["placket"], scale=10, amount=0.2, toon=0.4, rim=0.2, **kw) if "placket" in pal else shirt,
            buttons=M.painted(f"{n}_button", pal.get("button", pal["trim"]), scale=30, amount=0.1, toon=0.3, rim=0.3, **kw),
            saree=(sr := M.painted(f"{n}_saree", pal.get("saree", "#7a2f4f"), scale=9, stretch=(1, 1, 0.35), amount=0.32, toon=0.12, rim=0.22, bump=(480, 0.35, 0.0008), **kw)), pallu=sr,
            cap=M.painted(f"{n}_cap", pal.get("cap", "#e9e6dc"), scale=14, amount=0.25, toon=0.2, rim=0.2, bump=(480, 0.35, 0.0008), **kw),
            bangles=M.painted(f"{n}_bangles", "#e0a83a", scale=20, amount=0.1, gloss=0.35, rim=0.3, **kw),
            tilak=M.painted(f"{n}_tilak", "#b3241c", scale=30, amount=0.1, rim=0.0, **kw),
        )
        objs = {}
        for part, d in body.build_parts(self.spec).items():
            v0 = d["verts"]
            o = _mesh(f"{n}_{part}", pr.part(part, v0), d["faces"], coll, d["col"], rest=v0, uv=d.get("uv"))
            o.data.materials.append(mats[part.split("_")[0]])
            if "rigid" in d:
                w = {d["rigid"]: np.ones(len(v0))}
            else:
                w = d.get("weights") or body.capsule_weights(v0, d["bones"], bones(), d["sigma"])
            _bind(o, arm, w)
            objs[part] = o
            if part == "head":
                self.bvh = BVHTree.FromPolygons([Vector(x) for x in v0], d["faces"].tolist())
                _keys(o, pr.part("head", v0), {k: pr.part("head", v0 + face.head_offsets(v0, k)) for k in face.MOUTHS if k != "neutral"})
                self._own(o, "mouth")
            thin = part.split("_")[0] in ("collar", "placket", "buttons", "pocket", "tilak", "arm", "straps", "sandal", "bangles", "pallu")
            _outline(o, arm, coll, INK * (0.45 if part in ("buttons", "tilak", "bangles_L", "bangles_R") else 0.75 if thin else 1))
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
        k = self.face.get("eye", 1.0)
        S = face.eye_scale(k, self.face.get("eye_tall", 1.0))
        up_t, lo_t = face.lids(*self.face.get("lids", (0.0, 0.0)))
        slant = self.face.get("slant", 0.05)
        W = self.prop.head
        eye_m = M.eye(f"{n}_eye", pal["iris"])
        lash = M.flat(f"{n}_lash", "#1c0d09")
        glint = M.flat("NP_Glint", "#ffffff", 1.6)
        lidm = skin
        for m, s in ((1, "L"), (-1, "R")):
            c = np.array([m * face.EYE["x"], face.EYE["y"] - (1 - k) * 0.034, face.EYE["z"]])
            hold = bpy.data.objects.new(f"{n}_eyesocket_{s}", None)
            coll.objects.link(hold)
            hold.parent, hold.parent_type, hold.parent_bone = self.arm, "BONE", "head"
            hold.matrix_world = __import__("mathutils").Matrix.LocRotScale(Vector(W(c)), None, Vector(S * self.prop.hs))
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
                at = Vector((gx, -np.sqrt(1 - gx * gx - gz * gz), gz))
                g.location, g.scale = at * 1.005, (gr, 0.012, gr)  # thin, and flat on the eye: a tilted one pokes through a lowered lid
                g.rotation_mode, g.rotation_quaternion = "QUATERNION", Vector((0, -1, 0)).rotation_difference(at)
                g.data.materials.append(glint)
                g.visible_shadow = False
            for table, up in ((up_t, True), (lo_t, False)):
                P = {q: face.lid_points(a, up, slant=(slant if q != "sad" else -0.12), side=m).reshape(-1, 3) * S + c for q, a in table.items()}
                nel, naz = 10, 28
                F = [(i * naz + j, i * naz + j + 1, (i + 1) * naz + j + 1, (i + 1) * naz + j) for i in range(nel - 1) for j in range(naz - 1)]
                if not up:
                    F = [q[::-1] for q in F]
                o = _mesh(f"{n}_lid{'U' if up else 'L'}_{s}", W(P["open"]), F, coll, np.ones((len(P["open"]), 3)), rest=P["open"])
                o.data.materials.append(lidm)
                sol = o.modifiers.new("thick", "SOLIDIFY")
                sol.thickness, sol.offset = 0.0022, 1
                _keys(o, W(P["open"]), {q: W(v) for q, v in P.items() if q != "open"})
                self._own(o, "lid")
                self._headbind(o)
                # lash line follows the lid edge: heavier on top
                th = 0.0052 * self.face.get("lash", 1.0) if up else 0.0009
                E = {}
                for q, a in table.items():
                    ed = face.lid_points(a, up, slant=(slant if q != "sad" else -0.12), side=m, grow=1.125 if up else 1.10)[0]
                    keep = ed[3:-3]
                    t = np.linspace(-1, 1, len(keep))
                    w = th * (1 - np.abs(t) ** 3) + 0.0006
                    wing = np.clip(t * m, 0, 1) ** 5 * (0.10 if up else 0)
                    a_ = keep * S + c
                    a_[:, 0] += m * wing * 0.05
                    a_[:, 2] += wing * 0.03
                    b_ = a_ + np.stack([0 * w, -0.0012 + 0 * w, w if up else -w], -1)
                    E[q] = W(np.concatenate([a_, b_]))
                nk = len(keep)
                lo = _mesh(f"{n}_lash{'U' if up else 'L'}_{s}", E["open"], [(j, j + 1, nk + j + 1, nk + j) for j in range(nk - 1)], coll)
                lo.data.materials.append(lash)
                _keys(lo, E["open"], {q: v for q, v in E.items() if q != "open"})
                self._own(lo, "lid")
                self._headbind(lo)

    def _mouth(self):
        n, coll = self.name, self.coll

        def place(spec, name):
            mw = self.face.get("mouth", 1.0)
            r = face.mouth_grid((spec[0] * mw, *spec[1:]), 0.0027 * self.face.get("lip_line", 1.0))
            v = np.array([[self._surface(x, face.MOUTH_Z + z, 0.0016) for x, z in row] for row in r]).reshape(-1, 3)
            # follow the cheeks/chin as the head's own shape key moves them
            d = face.head_offsets(v, name) if name != "neutral" else np.zeros_like(v)
            return self.prop.head(v + d * np.array([0.6, 1, 0.35]) + np.array([0, -0.0010, 0]))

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
                q = face.brow_points(spec, side, **self.face.get("brow", {}))
                return self.prop.head(np.array([[self._surface(x, z, th + 0.0020) for x, z, th in row] for row in q]).reshape(-1, 3))

            P = {k: place(sp) for k, sp in face.BROWS.items()}
            a, b = 16, 6
            F = [(i * b + j, (i + 1) * b + j, (i + 1) * b + (j + 1) % b, i * b + (j + 1) % b) for i in range(a - 1) for j in range(b)]
            o = _mesh(f"{n}_brow_{s}", P["neutral"], F, coll)
            o.data.materials.append(m_)
            _keys(o, P["neutral"], {k: v for k, v in P.items() if k != "neutral"})
            self._own(o, "brow")
            self._headbind(o)
