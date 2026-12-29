"""Pieces shared by several sets: flat ground, painted signs, lamps, vessels, cots."""
from __future__ import annotations

import math

import bpy
import numpy as np

from .. import geo as G
from ..materials import painted, rgba


def block(coll, name, centre, half, mat, wobble=0.004, seed=0, n=6):
    return G.mesh(name, *G.box(centre, half, wobble, seed, n), mat, coll)


def dusty_ground(coll, rng, half=(16, 26), centre=(0, 6), grass=None, color="#c39a68"):
    """Level, trodden earth: characters walk on z = 0 anywhere."""
    xs, ys = np.linspace(-half[0], half[0], 240) + centre[0], np.linspace(-half[1], half[1], 330) + centre[1]
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    Z = 0.006 * np.sin(X * 1.9 + 1.3 * np.sin(Y * 0.7)) * np.sin(Y * 1.6) + rng.normal(0, 0.0018, X.shape) - 0.004
    i, j = np.meshgrid(np.arange(239), np.arange(329), indexing="ij")
    q = (i * 330 + j).ravel()
    k = np.zeros(X.shape) if grass is None else np.clip(grass(X, Y), 0, 1)
    c = 1 + (np.array([0.45, 0.72, 0.40]) - 1) * k[..., None]
    G.mesh("ground", np.stack([X, Y, Z], -1).reshape(-1, 3), np.stack([q, q + 330, q + 331, q + 1], -1),
           painted("NP_Yard", color, dark="#9a7248", light="#ddb888", scale=1.1, amount=0.42, toon=0.0, rim=0.0, use_attr=True, bump=(26, 0.55, 0.010)), coll, c.reshape(-1, 3))
    pv, pf = G.lathe([(0.0, 0.6), (0.6, 0.45), (1.0, 0.0), (0.7, -0.3)], 7)
    n = 1100
    p = np.stack([rng.uniform(-6, 6, n) + centre[0], rng.uniform(-5, 9, n), np.zeros(n)], -1)
    v, f, c = G.scatter(pv, pf, p, rng.uniform(0.004, 0.014, (n, 1)) * rng.uniform(0.7, 1.3, (n, 3)) * np.array([1, 1, 0.7]), rng.uniform(0, 6, n), col=G.tone(rng, n))
    G.mesh("pebbles", v, f, painted("NP_Pebble", "#b08c6a", scale=8, toon=0.2, rim=0, use_attr=True), coll, c)


def sign(coll, name, text, centre, width, height, fg="#f6ecd2", bg="#2f5a4a", size=0.52, yaw=0.0):
    """A hand-painted board. The lettering is shaped by FreeType with full Telugu support and mapped as a picture."""
    import tempfile
    from pathlib import Path

    from PIL import Image, ImageDraw, ImageFilter, ImageFont, features

    from ...paths import REPO

    w, h = 1024, max(int(1024 * height / width), 32)
    im = Image.new("RGB", (w, h), bg)
    d = ImageDraw.Draw(im)
    d.rectangle((w * 0.012, w * 0.012, w * 0.988, h - w * 0.012), outline=fg, width=6)
    if text and features.check("raqm"):  # without a shaping engine Telugu would come out broken, so the board stays blank
        s = int(h * size)
        while s > 8:
            ft = ImageFont.truetype(str(REPO / "assets/fonts/Ramabhadra.ttf"), s, layout_engine=ImageFont.Layout.RAQM)
            b = d.textbbox((0, 0), text, font=ft, language="te")
            if b[2] - b[0] < w * 0.90:
                break
            s = int(s * 0.92)
        d.text(((w - (b[2] + b[0])) / 2, (h - (b[3] + b[1])) / 2), text, font=ft, fill=fg, language="te")
    im = im.filter(ImageFilter.GaussianBlur(0.8))
    p = Path(tempfile.mkdtemp()) / f"{name}.png"
    im.save(p)
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    t, b_, o = nt.nodes.new("ShaderNodeTexImage"), nt.nodes.new("ShaderNodeBsdfDiffuse"), nt.nodes.new("ShaderNodeOutputMaterial")
    t.image = bpy.data.images.load(str(p))
    t.image.pack()
    nt.links.new(t.outputs[0], b_.inputs[0])
    nt.links.new(b_.outputs[0], o.inputs[0])
    c, s_ = math.cos(yaw), math.sin(yaw)
    v = [np.array(centre) + (c * x * width / 2, s_ * x * width / 2, z * height / 2) for x, z in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    ob = G.mesh(name, np.array(v), np.array([[0, 1, 2, 3]]), m, coll, smooth=False)
    uv = ob.data.uv_layers.new(name="UVMap")
    uv.data.foreach_set("uv", [0, 0, 1, 0, 1, 1, 0, 1])
    return ob


def lamp(coll, name, at, color, energy, size=0.12):
    d = bpy.data.lights.new(name, "POINT")
    d.color, d.energy, d.shadow_soft_size = rgba(color)[:3], energy, size
    o = bpy.data.objects.new(name, d)
    o.location = at
    coll.objects.link(o)
    return o


def panel(coll, name, at, target, color, energy, size):
    from mathutils import Vector

    d = bpy.data.lights.new(name, "AREA")
    d.color, d.energy, d.shape, d.size, d.size_y = rgba(color)[:3], energy, "RECTANGLE", size[0], size[1]
    o = bpy.data.objects.new(name, d)
    o.location, o.rotation_euler = at, (Vector(target) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    coll.objects.link(o)
    return o


POT = [(0.0, 0.0), (0.09, 0.005), (0.16, 0.08), (0.175, 0.16), (0.135, 0.25), (0.072, 0.295), (0.066, 0.33), (0.098, 0.355), (0.088, 0.36), (0.055, 0.335), (0.0, 0.33)]
CURRY_POT = [(0.0, 0.0), (0.11, 0.004), (0.165, 0.055), (0.172, 0.10), (0.150, 0.150), (0.168, 0.168), (0.160, 0.170), (0.140, 0.150), (0.0, 0.128)]
TUMBLER = [(0, 0), (0.032, 0), (0.040, 0.10), (0.043, 0.102), (0.036, 0.09), (0, 0.075)]
BINDE = [(0, 0), (0.10, 0.004), (0.165, 0.09), (0.160, 0.20), (0.085, 0.27), (0.070, 0.30), (0.100, 0.33), (0.090, 0.332), (0.05, 0.30), (0, 0.30)]


def vessel(coll, name, prof, at, scale, mat):
    v, f = G.lathe(prof, 30)
    return G.mesh(name, v * scale + np.asarray(at, float), f, mat, coll)


def metals():
    return (painted("NP_Steel", "#b9bfc4", dark="#8f979e", light="#e8edf0", scale=6, amount=0.3, gloss=0.45, rim=0.3, rough=0.28),
            painted("NP_Brass", "#c99a35", light="#ffe08a", scale=5, amount=0.4, gloss=0.35, rim=0.4),
            painted("NP_Aluminium", "#9a9c9b", dark="#5c5854", light="#c9ccca", scale=8, amount=0.7, gloss=0.25, rim=0.2),
            painted("NP_ClayPot", "#b3613a", scale=6, amount=0.5, rim=0.25))


def cot(coll, x, y, yaw=0.0, L=1.75, W=0.80, h=0.40):
    """Nulaka mancham: a wooden cot strung with rope. Lies along Y before yaw."""
    wood = painted("NP_Wood", "#6e4427", dark="#4a2b18", light="#94653d", scale=6, stretch=(1, 1, 0.15), amount=0.8, toon=0.2, rim=0.15)
    rope = painted("NP_Rope", "#d9c49a", dark="#ab9060", scale=40, amount=0.6, rim=0.05)
    parts = [G.tube([(sx * W / 2, sy * L / 2, 0), (sx * W / 2, sy * L / 2, h + 0.09)], [0.030, 0.036], 10) for sx in (-1, 1) for sy in (-1, 1)]
    parts += [G.tube([(sx * W / 2, -L / 2, h), (sx * W / 2, L / 2, h)], 0.026, 8) for sx in (-1, 1)] + [G.tube([(-W / 2, sy * L / 2, h), (W / 2, sy * L / 2, h)], 0.026, 8) for sy in (-1, 1)]
    ropes = [G.tube([(-W / 2, a, h + 0.012), (0, a + 0.04, h - 0.018), (W / 2, a + 0.08, h + 0.012)], 0.0075, 5) for a in np.linspace(-L / 2 + 0.03, L / 2 - 0.11, 44)]
    ropes += [G.tube([(a, -L / 2, h + 0.008), (a, 0, h - 0.012), (a, L / 2, h + 0.008)], 0.0075, 5) for a in np.linspace(-W / 2 + 0.05, W / 2 - 0.05, 13)]
    c, s = math.cos(yaw), math.sin(yaw)
    R = np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]])
    for n, ps, m in (("cot", parts, wood), ("cot_rope", ropes, rope)):
        v, f = G.join(ps)
        G.mesh(n, v @ R + (x, y, 0), f, m, coll)


def steam(coll, at, name="steam"):
    """Soft wisps that rise and fade. Returns the animator."""
    m = bpy.data.materials.new(f"NP_{name}")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    N, L = nt.nodes.new, nt.links.new
    tr, em, mx, lw, mul, inf, out = (N(f"ShaderNode{x}") for x in ("BsdfTransparent", "Emission", "MixShader", "LayerWeight", "Math", "ObjectInfo", "OutputMaterial"))
    em.inputs[0].default_value, em.inputs[1].default_value = rgba("#fff1dc"), 0.75
    lw.inputs["Blend"].default_value = 0.35
    inv = N("ShaderNodeMath")
    inv.operation, inv.inputs[0].default_value = "SUBTRACT", 1.0
    L(lw.outputs["Facing"], inv.inputs[1])
    p = N("ShaderNodeMath")
    p.operation, p.inputs[1].default_value = "POWER", 3.0
    L(inv.outputs[0], p.inputs[0])
    mul.operation = "MULTIPLY"
    L(p.outputs[0], mul.inputs[0]); L(inf.outputs["Alpha"], mul.inputs[1])
    L(mul.outputs[0], mx.inputs[0]); L(tr.outputs[0], mx.inputs[1]); L(em.outputs[0], mx.inputs[2]); L(mx.outputs[0], out.inputs[0])
    v, f = G.lathe([(math.sin(a), math.cos(a)) for a in np.linspace(0, math.pi, 10)], 14)
    puffs = [G.mesh(f"{name}_{i}", v * 0.05, f, m, coll) for i in range(5)]
    for o in puffs:
        o.visible_shadow = o.visible_diffuse = False

    def move(t):
        for i, o in enumerate(puffs):
            u = (t * 0.30 + i / 5) % 1
            o.location = (at[0] + 0.05 * math.sin(i * 2.1 + t * 0.9 + 3 * u) * (0.4 + u), at[1] + 0.03 * math.cos(i * 1.7 + t), at[2] + 0.62 * u)
            k = 0.9 + 1.5 * u
            o.scale = (k, k, k * 1.35)
            o.color = (1, 1, 1, 0.12 * math.sin(math.pi * min(u * 1.05, 1)) ** 1.3)

    move(0)
    return move
