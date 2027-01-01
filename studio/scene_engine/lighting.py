"""Lighting presets: sun + painted sky + haze. Colours are art-directed, not physically sampled."""
from __future__ import annotations

import math

import bpy

from .materials import _math, _mix, rgba, set_haze

# sun: colour, energy, azimuth (deg from +Y toward +X), elevation | sky: zenith, middle, horizon, cloud lit/shade
PRESETS = {
    "afternoon": dict(sun="#ffe6bd", e=5.0, az=60, el=40, size=0.9, zen="#4a8fd0", mid="#a6d0e6", hor="#f3ead0", cloud="#fffaf0", shade="#c3ccd8", amb=0.95,
                      fill="#ffeeda", fill_e=20, haze="#e9ddc4", near=12, far=110, dens=0.62, glow=0.3),
    "cloudy": dict(sun="#e8ecf2", e=1.5, az=40, el=55, size=14.0, zen="#8f9eae", mid="#b4bfc8", hor="#d6dad8", cloud="#d9dee2", shade="#8b97a4", amb=1.25,
                   fill="#eef2f6", fill_e=20, haze="#c4ccd0", near=6, far=75, dens=0.80, glow=0.0),
    "rain": dict(sun="#cfd8e4", e=0.8, az=40, el=60, size=20.0, zen="#66727f", mid="#87929d", hor="#a5adb0", cloud="#97a2ac", shade="#5f6a76", amb=1.05,
                 fill="#e2e8f0", fill_e=22, haze="#98a3a9", near=4, far=48, dens=0.88, glow=0.0),
    "sunset": dict(sun="#ffb066", e=5.6, az=11, el=25, size=1.6, zen="#5f7fae", mid="#e9a878", hor="#ffd58c", cloud="#ffe0b0", shade="#c98a8c", amb=0.95,
                   fill="#ffdcbf", fill_e=62, haze="#f6bd86", near=9, far=95, dens=0.80, glow=1.5),
    "sunrise": dict(sun="#ffc890", e=4.4, az=-48, el=14, size=2.0, zen="#7fa6cf", mid="#f0c4a8", hor="#ffe6bd", cloud="#fff0d8", shade="#d8a9a8", amb=0.95,
                    fill="#e8e0ff", fill_e=26, haze="#f7d9bd", near=6, far=70, dens=0.86, glow=1.1),
    "daylight": dict(sun="#fff0d8", e=4.6, az=150, el=52, size=0.8, zen="#4f93d2", mid="#9ccbea", hor="#dff0f2", cloud="#ffffff", shade="#bccbdc", amb=0.95,
                     fill="#dcecff", fill_e=14, haze="#cfe3ea", near=14, far=120, dens=0.62, glow=0.2),
    "night": dict(sun="#9db8ff", e=0.85, az=-140, el=48, size=1.2, zen="#0b1430", mid="#182a55", hor="#30406e", cloud="#33456f", shade="#141d3c", amb=0.55,
                  fill="#8ea6e6", fill_e=5, haze="#1b2a52", near=8, far=70, dens=0.72, glow=0.0),
    # the hour when nobody is awake: a cold moon from behind draws the edges, the face fill keeps expressions readable
    "midnight": dict(sun="#a9c4ff", e=1.9, az=8, el=52, size=1.0, zen="#050a1c", mid="#0c1736", hor="#1d2f5a", cloud="#22335f", shade="#0a1330", amb=0.42,
                     fill="#b4c6f7", fill_e=24, haze="#142248", near=5, far=42, dens=0.90, glow=0.0),
    # the last light, when a child should already be home
    "dusk": dict(sun="#ff9a62", e=1.5, az=16, el=7, size=3.0, zen="#1c2547", mid="#54496f", hor="#c9745a", cloud="#8a5a6e", shade="#2c2c50", amb=0.55,
                 fill="#c8c0ee", fill_e=22, haze="#5b4a66", near=6, far=55, dens=0.86, glow=0.7),
    "nostalgic": dict(sun="#ffc37a", e=4.6, az=52, el=24, size=2.6, zen="#9aa7a8", mid="#ecc79a", hor="#ffe3ae", cloud="#fff0cf", shade="#d9b08f", amb=1.05,
                      fill="#ffe2bd", fill_e=30, haze="#f8d6a2", near=5, far=70, dens=0.85, glow=1.2),
    "indoor": dict(sun="#ffdba8", e=3.0, az=120, el=30, size=3.0, zen="#8a8078", mid="#a89a8a", hor="#c9b8a0", cloud="#c9b8a0", shade="#a89a8a", amb=0.55,
                   fill="#ffe6c8", fill_e=26, haze="#e8d2b0", near=30, far=200, dens=0.2, glow=0.0),
    # rooms: the set brings its own lamps, these only add the light that spills in around the camera
    "home_morning": dict(sun="#ffdba8", e=0.0, az=120, el=30, size=3.0, zen="#a8a090", mid="#c4b8a4", hor="#dccbb0", cloud="#dccbb0", shade="#c4b8a4", amb=0.62,
                         fill="#ffecd2", fill_e=16, haze="#e8d2b0", near=30, far=200, dens=0.2, glow=0.0),
    "home_evening": dict(sun="#ffb066", e=0.0, az=120, el=30, size=3.0, zen="#4a3a34", mid="#5c463a", hor="#6e5242", cloud="#6e5242", shade="#5c463a", amb=0.55,
                         fill="#ffd9ae", fill_e=11, haze="#6e5242", near=30, far=200, dens=0.2, glow=0.0),
    # the same room after sunset with a stronger bulb: faces stay readable on a phone
    "home_lamp": dict(sun="#ffb066", e=0.0, az=120, el=30, size=3.0, zen="#6a584e", mid="#7e6656", hor="#927462", cloud="#927462", shade="#7e6656", amb=0.80,
                      fill="#ffe2c2", fill_e=21, haze="#6e5242", near=30, far=200, dens=0.2, glow=0.0),
    "home_night": dict(sun="#9db8ff", e=0.0, az=120, el=30, size=3.0, zen="#141c38", mid="#1c2648", hor="#263158", cloud="#263158", shade="#1c2648", amb=0.60,
                       fill="#b8c4ea", fill_e=7, haze="#1b2a52", near=30, far=200, dens=0.2, glow=0.0),
    "tv_night": dict(sun="#9db8ff", e=0.55, az=-150, el=42, size=1.5, zen="#0b1430", mid="#182a55", hor="#30406e", cloud="#33456f", shade="#141d3c", amb=0.85,
                     fill="#b9c8f0", fill_e=9, haze="#1b2a52", near=8, far=70, dens=0.72, glow=0.0),
}


def fill_energy(base, preset, template, actors):
    """A restrained face lift for emotional close-ups, preserving night and warm room colours."""
    group = 1 + 0.45 * max(actors - 1, 0)
    interior = preset in ("indoor", "home_morning", "home_evening", "home_lamp", "home_night", "tv_night")
    close = template in ("close_up", "extreme_close_up", "reaction", "medium", "push_in")
    return base * group * (1.25 if interior and close else 1.0)


def apply(scene, coll, name, seed=0):
    p = PRESETS[name]
    set_haze(p["haze"], p["near"], p["far"], p["dens"])
    d = bpy.data.lights.new("key_sun", "SUN")
    d.energy, d.color, d.angle = p["e"], rgba(p["sun"])[:3], math.radians(p["size"])
    sun = bpy.data.objects.new("key_sun", d)
    sun.rotation_euler = (math.radians(90 - p["el"]), 0, math.radians(180 - p["az"]))
    coll.objects.link(sun)
    f = bpy.data.lights.new("face_fill", "AREA")
    f.energy, f.color, f.size = p["fill_e"], rgba(p["fill"])[:3], 2.6
    fill = bpy.data.objects.new("face_fill", f)
    coll.objects.link(fill)
    _sky(scene, p, seed)
    return {"sun": sun, "fill": fill}


def _sky(scene, p, seed):
    w = bpy.data.worlds.new("sky")
    scene.world = w
    if not w.node_tree:
        w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    N, L = nt.nodes.new, nt.links.new
    tc, sep = N("ShaderNodeTexCoord"), N("ShaderNodeSeparateXYZ")
    L(tc.outputs["Generated"], sep.inputs[0])
    z = sep.outputs[2]

    def rng(v, a, b):
        m = N("ShaderNodeMapRange")
        m.interpolation_type = "SMOOTHSTEP"
        m.inputs["From Min"].default_value, m.inputs["From Max"].default_value = a, b
        L(v, m.inputs["Value"])
        return m.outputs["Result"]

    c = _mix(nt, rng(z, 0.02, 0.26), rgba(p["hor"]), rgba(p["mid"]))
    c = _mix(nt, rng(z, 0.18, 0.72), c, rgba(p["zen"]))
    # brush-stroke clouds: stretched, distorted noise with a lit lower edge
    mp = N("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (2.0, 2.0, 7.5)
    mp.inputs["Location"].default_value = (seed * 1.7 + 0.4, 0.3, 0.12)
    L(tc.outputs["Generated"], mp.inputs[0])
    n = N("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value, n.inputs["Detail"].default_value, n.inputs["Roughness"].default_value, n.inputs["Distortion"].default_value = 1.55, 5, 0.52, 0.5
    L(mp.outputs[0], n.inputs["Vector"])
    v = n.outputs[0]
    band = _math(nt, "MULTIPLY", rng(z, 0.05, 0.16), _math(nt, "SUBTRACT", 1.0, rng(z, 0.60, 0.95)))
    c = _mix(nt, _math(nt, "MULTIPLY", rng(v, 0.50, 0.60), _math(nt, "MULTIPLY", band, 0.85)), c, rgba(p["shade"]))
    c = _mix(nt, _math(nt, "MULTIPLY", rng(v, 0.55, 0.68), _math(nt, "MULTIPLY", band, 0.95)), c, rgba(p["cloud"]))
    az, el = math.radians(p["az"]), math.radians(max(p["el"] * 0.62, 4))
    dot = N("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    dot.inputs[1].default_value = (math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el))
    L(tc.outputs["Generated"], dot.inputs[0])
    if p["glow"]:
        g = _math(nt, "ADD", _math(nt, "MULTIPLY", rng(dot.outputs["Value"], 0.70, 1.0), 0.30 * p["glow"]), _math(nt, "MULTIPLY", rng(dot.outputs["Value"], 0.94, 1.0), 0.45 * p["glow"]))
        c = _mix(nt, g, c, rgba(p["sun"]), "ADD")
    lp, bg, out = N("ShaderNodeLightPath"), N("ShaderNodeBackground"), N("ShaderNodeOutputWorld")
    L(c, bg.inputs[0])
    m = N("ShaderNodeMix")
    m.data_type = "FLOAT"
    L(lp.outputs["Is Camera Ray"], m.inputs[0])
    m.inputs[2].default_value, m.inputs[3].default_value = p["amb"], 1.0
    L(m.outputs[0], bg.inputs[1])
    L(bg.outputs[0], out.inputs[0])
    w.cycles.sampling_method = "MANUAL"
    w.cycles.sample_map_resolution = 256
