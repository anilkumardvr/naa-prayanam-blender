"""The neighbour's house at night. Outside (y < 0) a lane; the front wall stands at y = 0 with a doorway at x = 0 and a
low half-door; inside (0 < y < 3.6) a room with a picture-tube television against the back wall, facing the door.

The screen shows only changing light, never a picture. `set: {door: open|closed}` swings the half-door.
"""
from __future__ import annotations

import math

import bpy
import numpy as np

from .. import geo as G
from ..materials import flat, painted, rgba
from .common import block, dusty_ground, lamp, metals, panel, vessel, BINDE, POT
from .village_lane import _far, _palms


def _television(coll, x, y, z):
    """A 21-inch picture-tube set in a dark cabinet with knobs, on a wooden stand, wires to the aerial."""
    shell, trim = painted("NP_TVShell", "#2e2a2b", dark="#1c191a", light="#4a4445", scale=8, amount=0.4, rim=0.25, gloss=0.10), painted("NP_TVTrim", "#8f8a84", scale=20, amount=0.3, rim=0.3, gloss=0.2)
    wood = painted("NP_Wood", "#6e4427")
    block(coll, "tv_stand", (x, y + 0.05, z - 0.03), (0.44, 0.27, 0.025), wood, 0.002)
    for a in (-1, 1):
        for b in (-1, 1):
            block(coll, "tv_leg", (x + a * 0.39, y + 0.05 + b * 0.22, (z - 0.05) / 2), (0.025, 0.025, (z - 0.05) / 2), wood, 0.002)
    block(coll, "tv_shell", (x, y, z + 0.235), (0.330, 0.060, 0.235), shell, 0.0, 0, 6)
    v, f = G.box((0, 0, 0), (0.30, 0.19, 0.215), 0, 0, 8)
    k = np.interp(v[:, 1], [-0.19, 0.19], [1.0, 0.55])[:, None]
    G.mesh("tv_back", v * np.concatenate([k, np.ones_like(k), k], 1) + (x, y + 0.24, z + 0.235), f, shell, coll)
    g = 22
    U, W = np.meshgrid(np.linspace(-1, 1, g), np.linspace(-1, 1, g), indexing="ij")
    X, Z = U * np.sqrt(1 - 0.10 * W ** 2) * 0.232, W * np.sqrt(1 - 0.12 * U ** 2) * 0.182
    P = np.stack([x - 0.052 + X, y - 0.060 - 0.030 * (1 - 0.5 * U ** 2 - 0.5 * W ** 2), z + 0.245 + Z], -1).reshape(-1, 3)
    m = bpy.data.materials.new("NP_Screen")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    N, L = nt.nodes.new, nt.links.new
    tc, mp, tx, rp, em, out = (N(f"ShaderNode{n}") for n in ("TexCoord", "Mapping", "TexNoise", "ValToRGB", "Emission", "OutputMaterial"))
    tx.inputs["Scale"].default_value, tx.inputs["Detail"].default_value = 3.2, 0.0
    e = rp.color_ramp.elements
    e[0].position, e[0].color, e[1].position, e[1].color = 0.36, rgba("#5f8fd8"), 0.64, rgba("#fff2d8")
    q = e.new(0.5)
    q.color = rgba("#a9cdf0")
    L(tc.outputs["Object"], mp.inputs[0]); L(mp.outputs[0], tx.inputs["Vector"]); L(tx.outputs[0], rp.inputs[0]); L(rp.outputs[0], em.inputs[0]); L(em.outputs[0], out.inputs[0])
    G.mesh("tv_screen", P, np.array([[i * g + j, (i + 1) * g + j, (i + 1) * g + j + 1, i * g + j + 1] for i in range(g - 1) for j in range(g - 1)]), m, coll)
    for i in range(4):
        v, f = G.lathe([(0, 0.022), (0.014, 0.020), (0.017, 0)], 14)
        G.mesh("tv_knob", np.stack([v[:, 0], -v[:, 2], v[:, 1]], -1) * (1.4 if i < 2 else 0.8) + (x + 0.255, y - 0.060, z + 0.37 - 0.085 * i), f, trim, coll)
    for i in range(7):
        block(coll, "tv_grille", (x + 0.255, y - 0.0605, z + 0.075 + 0.010 * i), (0.040, 0.002, 0.002), trim, 0, 0, 1)
    vessel(coll, "tv_vase", POT, (x + 0.16, y + 0.12, z + 0.47), 0.32, metals()[1])
    return mp, em


def build(coll, params):
    rng = np.random.default_rng(params.get("seed", 11))
    L = params.get("lights", coll)
    dusty_ground(coll, rng, half=(16, 22), centre=(0, -8), color="#a98a66")
    lime = painted("NP_Limewash", "#e6ddc8", dark="#c2b193", light="#f7f0df", scale=1.3, amount=0.60, toon=0.0, rim=0.05, bump=(9, 0.45, 0.012))
    ochre = painted("NP_Ochre", "#a8472c", dark="#823322", light="#c0603c", scale=2.2, amount=0.65, toon=0.0, rim=0.04, bump=(11, 0.45, 0.010))
    inside = painted("NP_TVRoomWash", "#d8b98c", light="#ecd6ac", scale=1.0, amount=0.55, toon=0, rim=0.03, bump=(9, 0.45, 0.010))
    wood = painted("NP_Wood", "#6e4427", dark="#4a2b18", light="#94653d", scale=6, stretch=(1, 1, 0.15), amount=0.8, toon=0.2, rim=0.15)
    blue = painted("NP_DoorGreen", "#4c7a58", dark="#31553c", light="#7ba884", scale=5, stretch=(1, 1, 0.2), amount=0.7, toon=0.2, rim=0.1)
    floor = painted("NP_RedOxide", "#8a3f30", dark="#6a2e24", light="#a85a46", scale=1.6, amount=0.55, toon=0, rim=0.02, gloss=0.08, rough=0.32)
    W, H, D = 2.3, 2.55, 3.7
    block(coll, "floor", (0, D / 2, -0.04), (W, D / 2 + 0.05, 0.05), floor, 0, 0, 4)
    for s in (-1, 1):  # front wall either side of the doorway
        block(coll, "front_wall", (s * (W + 1.7 + 0.52) / 2, 0, H / 2), ((W + 1.7 - 0.52) / 2, 0.085, H / 2), lime, 0.0, 1, 10)
        block(coll, "front_band", (s * (W + 1.7 + 0.52) / 2, -0.090, 0.30), ((W + 1.7 - 0.52) / 2, 0.006, 0.30), ochre, 0, 2, 6)
        block(coll, "door_post", (s * 0.52, 0, 1.03), (0.050, 0.11, 1.05), wood, 0.003)
        block(coll, "side_wall", (s * (W + 0.08), D / 2, H / 2), (0.08, D / 2, H / 2), inside, 0, 3, 8)
    block(coll, "over_door", (0, 0, (2.08 + H) / 2), (0.60, 0.085, (H - 2.08) / 2), lime, 0, 4)
    block(coll, "lintel", (0, -0.01, 2.09), (0.66, 0.11, 0.055), wood, 0.003)
    block(coll, "sill", (0, 0, 0.035), (0.50, 0.11, 0.035), wood, 0.003)
    block(coll, "back_wall", (0, D + 0.08, H / 2), (W, 0.08, H / 2), inside, 0, 5, 8)
    block(coll, "back_band", (0, D - 0.004, 0.28), (W, 0.006, 0.28), ochre, 0, 6, 6)
    block(coll, "ceiling", (0, D / 2 - 0.2, H + 0.05), (W + 0.2, D / 2 + 0.75, 0.04), painted("NP_TileUnder", "#8a4a30"), 0.004, 7, 8)
    for y in np.linspace(0.4, D - 0.3, 5):
        G.mesh("beam", *G.tube([(-W, y, H - 0.04), (W, y, H - 0.04)], 0.045, 8), wood, coll)
    leaf = bpy.data.objects.new("half_door", None)
    coll.objects.link(leaf)
    leaf.location = (-0.46, 0.02, 0)
    for c, h in (((0.44, 0, 0.47), (0.43, 0.018, 0.37)), ((0.44, -0.022, 0.75), (0.40, 0.012, 0.045)), ((0.44, -0.022, 0.20), (0.40, 0.012, 0.045))):
        block(coll, "half_door_part", c, h, blue, 0.002).parent = leaf
    tx, ty, tz = 0.55, 3.05, 0.62
    mapping, screen = _television(coll, tx, ty, tz)
    steel, brass, alu, clay = metals()
    vessel(coll, "pot", BINDE, (-1.95, 3.3, 0), 1.0, brass)
    block(coll, "shelf", (-1.35, 3.60, 1.55), (0.55, 0.10, 0.014), wood, 0.002)
    for i in range(5):
        vessel(coll, "steel", BINDE, (-1.75 + 0.2 * i, 3.59, 1.565), 0.42 + 0.06 * (i % 2), steel)
    block(coll, "wall_clock", (1.45, 3.69, 1.85), (0.13, 0.012, 0.13), painted("NP_Paper", "#efe6cf"), 0)
    glow = panel(L, "tv_light", (tx - 0.05, ty - 0.10, tz + 0.25), (tx - 0.35, 0.0, 0.95), "#a9ccff", 70, (0.5, 0.4))
    lamp(L, "room_bulb", (-1.6, 2.6, 2.15), "#ffb566", 11, 0.10)
    lamp(L, "lane_lamp", (-3.0, -2.6, 2.6), "#ffb060", 34, 0.10)
    _far(coll, rng)
    palms = _palms(coll, rng, [(-4.6, -5.6, 1.0, 1.2), (4.9, -7.4, 1.1, 0.4), (-1.9, -10.5, 1.05, 2.0)])
    hut, thatch = painted("NP_HutWall", "#cf9466"), painted("NP_Thatch", "#b99557", dark="#8a6a3a", light="#dcc07e", scale=3, stretch=(3, 3, 0.4), amount=0.8, toon=0.1, rim=0.1)
    for x, y, s in ((3.2, -8.8, 1.1), (-3.6, -8.2, 1.0)):
        for pr, m in (([(1.35, 0), (1.35, 1.35)], hut), ([(1.95, 0.98), (1.98, 1.08), (1.35, 1.75), (0.7, 2.45), (0.12, 3.0), (0, 3.05)], thatch)):
            v, f = G.lathe(pr, 36)
            G.mesh("hut", v * s + (x, y, 0), f, m, coll)
        block(coll, "hut_window", (x + (0.35 if x < 0 else -0.35), y + 1.35 * s, 0.85), (0.16, 0.03, 0.18), flat("NP_FarWindow", "#ffb45a", 2.2), 0)

    def flicker(t):
        """Light changes the way a programme's cuts do: held, then a jump, with a fast shimmer."""
        cut = int(t / 1.35 + 0.35 * math.sin(int(t / 2.7)))
        r = np.random.default_rng(900 + cut)
        e, w = r.uniform(0.72, 1.18), r.random()
        glow.data.energy = 70 * e * (1 + 0.05 * math.sin(t * 41) + 0.04 * math.sin(t * 23.7))
        glow.data.color = tuple(np.array(rgba("#8fbcff")[:3]) * (1 - w) + np.array(rgba("#ffe9c9")[:3]) * w)
        mapping.inputs["Location"].default_value = (*r.uniform(0, 9, 2), t * 0.25)
        screen.inputs[1].default_value = 2.1 * e

    def state(s, t):
        leaf.rotation_euler = (0, 0, math.radians(100 if s.get("door", "closed") == "open" else 0))

    flicker(0)
    state({}, 0)
    return {"indoors": True, "sway": palms, "animate": [flicker], "state": [state]}
