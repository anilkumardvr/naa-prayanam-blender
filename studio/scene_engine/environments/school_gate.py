"""An unfamiliar, larger school behind a tall iron gate. Seen from the road; the gate stands at y = 2.2."""
from __future__ import annotations

import numpy as np

from .. import geo as G
from ..materials import painted
from .common import block, dusty_ground
from .school_yard import _building, roadside
from .village_lane import _far, _grass, _tree


def build(coll, params):
    rng = np.random.default_rng(params.get("seed", 11))
    dusty_ground(coll, rng, grass=lambda X, Y: np.clip((np.abs(X) - 2.4) / 0.8, 0, 1) * (Y > 2.6) * 0.8, color="#b39a7c")
    _building(coll, rng, y=12.5, x0=-7, x1=7, floors=2, wash="#dfe3dc", band="#4a5f78", name="", bays=7)
    wall, cap = painted("NP_GateWall", "#dcd6c6", dark="#b5ab98", light="#efeadc", scale=1.1, amount=0.55, toon=0, rim=0.04, bump=(9, 0.4, 0.008)), painted("NP_GateCap", "#4a5f78", scale=2, amount=0.5, rim=0.06)
    iron = painted("NP_GateIron", "#2f3b46", dark="#1f272f", light="#5d6b78", scale=9, amount=0.6, toon=0.1, rim=0.22)
    for s in (-1, 1):
        block(coll, "gate_post", (s * 1.75, 2.2, 1.35), (0.24, 0.24, 1.35), wall, 0.006, 1)
        block(coll, "post_cap", (s * 1.75, 2.2, 2.75), (0.31, 0.31, 0.06), cap, 0.004)
        for i in range(4):
            block(coll, "wall", (s * (3.2 + 2.4 * i), 2.25, 0.95), (1.22, 0.12, 0.95), wall, 0.008, i, 8)
            block(coll, "wall_cap", (s * (3.2 + 2.4 * i), 2.25, 1.94), (1.22, 0.17, 0.045), cap, 0.006, i)
        bars = [G.tube([(s * q, 2.2, 0.08), (s * q, 2.2, 2.25 + 0.16 * (1 - q / 1.5))], 0.015, 6) for q in np.linspace(0.06, 1.46, 13)]
        bars += [G.tube([(s * 0.03, 2.2, z), (s * 1.49, 2.2, z)], 0.021, 6) for z in (0.12, 0.85, 1.55, 2.12)]
        for q in np.linspace(0.06, 1.46, 13):  # spear tips
            v, f = G.lathe([(0.0, 0.0), (0.026, 0.05), (0.0, 0.16)], 6)
            bars.append((v + (s * q, 2.2, 2.24 + 0.16 * (1 - q / 1.5)), f))
        G.mesh("gate", *G.join(bars), iron, coll)
    _far(coll, rng)
    roadside(coll, rng)
    _tree(coll, rng, (-4.4, 6.6, 0), 5.6)
    n = 420
    gx, gy = rng.choice([-1, 1], n) * rng.uniform(2.1, 7, n), rng.uniform(1.7, 2.1, n)
    _grass(coll, rng, "grass_edge", np.stack([gx, gy, np.zeros(n)], -1), 0.05, 0.16)
    return {}
