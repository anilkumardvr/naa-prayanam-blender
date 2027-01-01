"""A small Andhra home, early 2000s: one room with a cement floor, lime-washed walls, tiled roof on wooden beams,
a cooking corner, a rope cot and a door to the lane. Open towards -Y, where the camera stands.

x -1.9..1.9, back wall y = 2.3. Kitchen on +X, cot on -X, door in the left wall, window in the back wall.
"""
from __future__ import annotations

import math

import bpy
import numpy as np

from .. import geo as G
from ..materials import flat, painted
from .common import BINDE, CURRY_POT, POT, TUMBLER, block, cot, lamp, metals, panel, steam, vessel


def walls(coll, w=1.9, back=2.3, h=2.45, wash="#a9cbbb", front=-2.4, window=True):
    lime = painted("NP_RoomWash", wash, light="#d3e6d8", scale=1.0, amount=0.60, toon=0.0, rim=0.03, bump=(9, 0.45, 0.010))
    band = painted("NP_RoomBand", "#8f4a35", scale=1.8, amount=0.6, toon=0.0, rim=0.03, bump=(11, 0.4, 0.008))
    floor = painted("NP_Cement", "#9c948a", dark="#7c746b", light="#b9b2a6", scale=1.4, amount=0.65, toon=0.0, rim=0.02, gloss=0.06, rough=0.35, bump=(14, 0.35, 0.005))
    wood = painted("NP_Wood", "#6e4427", dark="#4a2b18", light="#94653d", scale=6, stretch=(1, 1, 0.15), amount=0.8, toon=0.2, rim=0.15)
    clay = painted("NP_TileUnder", "#8a4a30", dark="#5f3020", light="#a9623f", scale=3, stretch=(1, 4, 1), amount=0.7, toon=0, rim=0)
    blue = painted("NP_DoorBlue", "#3f8a94", dark="#2a6470", light="#6fb3b2", scale=5, stretch=(1, 1, 0.2), amount=0.7, toon=0.2, rim=0.1)
    ym, hy = (front + back) / 2, (back - front) / 2
    block(coll, "floor", (0, ym, -0.05), (w + 0.2, hy + 0.2, 0.05), floor, 0.0, 0, 4)
    if window:  # back wall in four pieces around a window
        x0, x1, z0, z1 = window if isinstance(window, tuple) else (-0.42, 0.42, 1.10, 1.95)
        for c, q in ((((-w + x0) / 2, h / 2), ((x0 + w) / 2, h / 2)), (((x1 + w) / 2, h / 2), ((w - x1) / 2, h / 2)), (((x0 + x1) / 2, z0 / 2), ((x1 - x0) / 2, z0 / 2)), (((x0 + x1) / 2, (z1 + h) / 2), ((x1 - x0) / 2, (h - z1) / 2))):
            block(coll, "back_wall", (c[0], back + 0.10, c[1]), (q[0] + 0.002, 0.10, q[1] + 0.002), lime, 0.0, 1, 5)
        for g in np.linspace(x0 + 0.08, x1 - 0.08, 6):
            G.mesh("bar", *G.tube([(g, back + 0.06, z0), (g, back + 0.06, z1)], 0.013, 6), wood, coll)
        for c, q in ((((x0 + x1) / 2, z0 - 0.02), ((x1 - x0) / 2 + 0.06, 0.035)), (((x0 + x1) / 2, z1 + 0.02), ((x1 - x0) / 2 + 0.06, 0.035)), ((x0 - 0.02, (z0 + z1) / 2), (0.035, (z1 - z0) / 2)), ((x1 + 0.02, (z0 + z1) / 2), (0.035, (z1 - z0) / 2))):
            block(coll, "window_frame", (c[0], back - 0.01, c[1]), (q[0], 0.035, q[1]), blue, 0.002)
    else:
        block(coll, "back_wall", (0, back + 0.10, h / 2), (w, 0.10, h / 2), lime, 0.0, 1, 8)
    block(coll, "back_band", (0, back - 0.004, 0.30), (w, 0.006, 0.30), band, 0.0, 2, 6)
    for s in (-1, 1):
        block(coll, "side_wall", (s * (w + 0.10), ym, h / 2 + 0.2), (0.10, hy + 0.2, h / 2 + 0.2), lime, 0.0, 3 + s, 8)
        block(coll, "side_band", (s * (w - 0.004), ym, 0.30), (0.006, hy + 0.2, 0.30), band, 0.0, 6, 6)
    for y in np.linspace(front, back, 6):
        G.mesh("beam", *G.tube([(-w - 0.1, y, h + 0.02), (w + 0.1, y, h + 0.02)], 0.050, 8), wood, coll)
    for x in np.linspace(-w, w, 9):
        G.mesh("rafter", *G.tube([(x, front - 0.2, h + 0.10), (x, back + 0.2, h + 0.10)], 0.026, 6), wood, coll)
    block(coll, "ceiling", (0, ym, h + 0.16), (w + 0.2, hy + 0.3, 0.02), clay, 0.004, 4, 8)
    return lime, band, wood, blue


def door(coll, x, y, s, blue, wood, open_=True):
    dark = painted("NP_Inside", "#2a1c18", amount=0.2, toon=0, rim=0)
    block(coll, "door_void", (x - s * 0.004, y, 0.98), (0.008, 0.42, 0.98), flat("NP_OutsideGlow", "#ffe9b8", 1.15) if open_ else dark, 0)
    for q in (-0.46, 0.46):
        block(coll, "door_post", (x - s * 0.03, y + q, 1.0), (0.045, 0.045, 1.02), wood, 0.003)
    block(coll, "lintel", (x - s * 0.03, y, 2.02), (0.05, 0.56, 0.05), wood, 0.003)
    block(coll, "door_leaf", (x - s * 0.24, y + 0.50, 0.97), (0.21, 0.020, 0.95), blue, 0.003)


def build(coll, params):
    rng = np.random.default_rng(params.get("seed", 11))
    light, L = params.get("lighting", "home_morning"), params.get("lights", coll)
    _, _, wood, blue = walls(coll)
    steel, brass, alu, clay = metals()
    door(coll, -1.9, 1.25, -1, blue, wood, light == "home_morning")
    # cooking corner: raised hearth with two fires, vessels, a shelf of steel
    mud = painted("NP_Hearth", "#a86a48", dark="#6f412c", light="#c98d66", scale=3, amount=0.7, toon=0, rim=0.05, bump=(12, 0.6, 0.012))
    soot = painted("NP_Soot", "#2c211d", scale=6, amount=0.4, toon=0, rim=0)
    hx, hy = 1.22, 1.72
    block(coll, "hearth", (hx, hy, 0.13), (0.52, 0.34, 0.13), mud, 0.010, 2, 8)
    for q in (-0.24, 0.24):
        for a in (0.5, 2.6, 4.7):
            block(coll, "hearth_lug", (hx + q + 0.13 * math.cos(a), hy + 0.13 * math.sin(a), 0.30), (0.035, 0.035, 0.05), mud, 0.006, int(a * 3), 4)
        block(coll, "fire_mouth", (hx + q, hy - 0.342, 0.14), (0.085, 0.004, 0.075), soot, 0)
    vessel(coll, "curry_pot", CURRY_POT, (hx - 0.24, hy, 0.345), 1.0, alu)
    v, f = G.lathe([(0.0, 0.0), (0.143, 0.0)], 30)
    G.mesh("curry", v + (hx - 0.24, hy, 0.345 + 0.140), f, painted("NP_Curry", "#a8391a", dark="#7c2410", light="#d9622a", scale=30, gloss=0.25, rim=0.05), coll)
    bv, bf = G.lathe([(0, 0.016), (0.013, 0.010), (0.016, 0), (0.010, -0.010), (0, -0.012)], 8)
    p = np.stack([hx - 0.24 + rng.uniform(-0.09, 0.09, 13), hy + rng.uniform(-0.09, 0.09, 13), np.full(13, 0.345 + 0.143)], -1)
    G.mesh("curry_pieces", *G.scatter(bv, bf, p, rng.uniform(1.2, 2.0, (13, 3)), rng.uniform(0, 6, 13))[:2], painted("NP_Chicken", "#b5552a", dark="#84341a", light="#dd8a48", scale=40, gloss=0.18, rim=0.05), coll)
    vessel(coll, "rice_pot", BINDE, (hx + 0.24, hy, 0.345), 0.78, alu)
    fire = [G.mesh("flame", *G.lathe([(0, 0), (0.030, 0.02), (0.026, 0.06), (0.010, 0.11), (0, 0.13)], 10), flat("NP_Flame", "#ff9a3a", 3.5), coll) for _ in range(4)]
    for i, o in enumerate(fire):
        o.location = (hx - 0.24 + 0.24 * 2 * (i // 2) + (0.035 if i % 2 else -0.03), hy - 0.05, 0.25)
    for px, py, pz, s, pr, m in ((1.62, 1.05, 0, 1.0, BINDE, brass), (1.60, 0.62, 0, 0.92, POT, clay), (0.52, 2.02, 0, 0.85, POT, clay)):
        vessel(coll, "vessel", pr, (px, py, pz), s, m)
    for z in (1.42, 1.80):
        block(coll, "shelf", (1.22, 2.18, z), (0.58, 0.12, 0.014), wood, 0.002)
        for q in np.linspace(0.74, 1.70, 6):
            pr, k = ((TUMBLER, 1.15), (CURRY_POT, 0.50), (BINDE, 0.45))[int(q * 7) % 3]
            vessel(coll, "steel", pr, (q, 2.17, z + 0.015), k, steel)
    for i in range(4):  # plates leaning on the shelf wall
        v, f = G.lathe([(0, 0.0), (0.10, 0.0), (0.115, 0.018)], 26)
        G.mesh("plate_up", np.stack([v[:, 0], -v[:, 2] * 1.0, v[:, 1]], -1) + (0.78 + 0.25 * i, 2.27, 2.10), f, steel, coll)
    # grinding stone, winnowing tray, firewood
    stone = painted("NP_Stone", "#6f6c69", dark="#4e4b49", light="#928e89", scale=14, amount=0.6, rim=0.08, bump=(60, 0.5, 0.004))
    vessel(coll, "grinder", [(0, 0), (0.19, 0), (0.20, 0.12), (0.17, 0.14), (0.09, 0.10), (0, 0.06)], (1.62, 0.15, 0), 0.85, stone)
    G.mesh("firewood", *G.join([G.tube([(1.02 + 0.05 * (i % 4), 1.30 + 0.02 * i, 0.03 + 0.045 * (i // 4)), (1.60 + 0.04 * (i % 3), 1.18 + 0.03 * i, 0.035 + 0.045 * (i // 4))], 0.021, 6) for i in range(9)]), painted("NP_Bark", "#7a5a42"), coll)
    cot(coll, -1.25, 1.30, 0.0, 1.80, 0.86)
    cloth = painted("NP_Pillow", "#c9b98f", dark="#a5905f", light="#e6dcb8", scale=9, amount=0.5, rim=0.06)
    v, f = G.box((0, 0, 0), (0.26, 0.15, 0.055), 0, 0, 10)
    v = v * (1 - 0.35 * (np.abs(v[:, 0:1]) / 0.26) ** 4 * np.array([0, 0.3, 1.0]))
    G.mesh("pillow", v + (-1.25, 1.98, 0.475), f, cloth, coll)
    # wall: framed deity-free calendar with a plain picture, a mirror, clothes on pegs
    block(coll, "calendar", (-0.95, 2.285, 1.62), (0.15, 0.006, 0.21), painted("NP_Paper", "#efe6cf", scale=5, amount=0.2, rim=0), 0)
    block(coll, "calendar_top", (-0.95, 2.276, 1.71), (0.135, 0.004, 0.105), painted("NP_Picture", "#d98a52", dark="#4f7f86", light="#f2d59a", scale=7, amount=0.95, rim=0, toon=0), 0)
    for i, c in enumerate(("#7a2f4f", "#c9d3da", "#c4742f")):
        x = -1.62 + 0.20 * i
        n, m = 9, 12
        U, W = np.meshgrid(np.linspace(-1, 1, n), np.linspace(0, 1, m), indexing="ij")
        P = np.stack([x + U * (0.03 + 0.055 * W), 2.27 - 0.035 * np.cos(U * 7 + i) * (0.3 + W) * 0.6 - 0.02, 1.86 - 0.62 * W], -1).reshape(-1, 3)
        G.mesh("clothes", P, np.array([[a * m + b, (a + 1) * m + b, (a + 1) * m + b + 1, a * m + b + 1] for a in range(n - 1) for b in range(m - 1)]), painted(f"NP_Cloth{i}", c, scale=9, amount=0.4, toon=0, rim=0.05), coll)
    moving = [steam(coll, (hx - 0.24, hy, 0.52))]
    fires = []
    if light == "home_morning":
        block(coll, "outside", (0, 2.75, 1.5), (0.9, 0.01, 0.8), flat("NP_WindowSky", "#fff0c4", 1.6), 0)
        panel(L, "door_sun", (-1.75, 1.25, 1.15), (0.6, 0.2, 0.5), "#ffd79a", 62, (0.75, 1.8))
        panel(L, "window_sun", (0, 2.1, 1.55), (0.3, -0.6, 0.2), "#ffe2ae", 34, (0.8, 0.8))
        fires.append((lamp(L, "hearth_light", (hx, hy - 0.42, 0.28), "#ff8a3a", 2.2, 0.08), 2.2))
    else:
        block(coll, "outside", (0, 2.75, 1.5), (0.9, 0.01, 0.8), flat("NP_WindowNightfall", "#54568c", 0.45) if light == "home_lamp" else flat("NP_WindowDusk", "#33456f" if light == "home_night" else "#e08a5a", 0.35 if light == "home_night" else 0.8), 0)
        cord = painted("NP_Inside", "#2a1c18")
        G.mesh("bulb_cord", *G.tube([(0.05, 0.75, 2.46), (0.05, 0.75, 2.06)], 0.006, 5), cord, coll)
        night = light == "home_night"
        v, f = G.lathe([(0, -0.045), (0.028, -0.03), (0.034, 0), (0.018, 0.035), (0.016, 0.055), (0, 0.055)], 14)
        G.mesh("bulb", v + (0.05, 0.75, 2.02), f, flat("NP_BulbOff" if night else "NP_Bulb", "#8a7a62" if night else "#ffd28a", 0.4 if night else 6.0), coll)
        if not night:
            lamp(L, "bulb_light", (0.05, 0.75, 1.93), "#ffbe70", 62 if light == "home_lamp" else 40, 0.09)
            fires.append((lamp(L, "hearth_light", (hx, hy - 0.42, 0.30), "#ff8a3a", 7, 0.08), 7))
        else:  # one lantern on the floor and moonlight through the window
            vessel(coll, "lantern_base", [(0, 0), (0.07, 0), (0.075, 0.05), (0.045, 0.07), (0, 0.07)], (0.42, 1.30, 0), 1.0, brass)
            vessel(coll, "lantern_glass", [(0.03, 0.07), (0.055, 0.12), (0.045, 0.20), (0.03, 0.22), (0, 0.22)], (0.42, 1.30, 0), 1.0, flat("NP_LampGlow", "#ffc56a", 3.2))
            vessel(coll, "lantern_top", [(0.045, 0.22), (0.02, 0.27), (0, 0.28)], (0.42, 1.30, 0), 1.0, brass)
            fires.append((lamp(L, "lantern", (0.36, 1.05, 0.34), "#ffac58", 15, 0.06), 15))
            panel(L, "moon", (0, 2.15, 1.75), (-1.1, 0.8, 0.4), "#8fb0ff", 16, (0.8, 0.8))

    def flicker(t):
        from ...animation_engine.clips import drift

        for i, (o, e) in enumerate(fires):
            o.data.energy = e * (1 + 0.16 * drift(t, 300 + i, 3.0) + 0.07 * drift(t, 320 + i, 8.0))
        for i, o in enumerate(fire):
            o.scale = (1, 1, 1 + 0.35 * drift(t, 340 + i, 4.5))
            o.hide_render = light == "home_night"

    moving.append(flicker)
    if light == "home_night":
        for o in bpy.data.objects:
            if o.name.startswith("steam"):
                o.hide_render = True
    return {"animate": moving, "indoors": True}
