"""Hand-painted look: broken-up colour, toon-weighted diffuse, warm rim, distance haze."""
from __future__ import annotations

import bpy

HAZE_GROUP = "NP_Haze"


def srgb(hexstr):
    h = hexstr.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def rgba(c):
    c = srgb(c) if isinstance(c, str) else c
    return (*c[:3], 1.0)


def haze_group():
    g = bpy.data.node_groups.get(HAZE_GROUP)
    if g:
        return g
    g = bpy.data.node_groups.new(HAZE_GROUP, "ShaderNodeTree")
    g.interface.new_socket("Shader", in_out="INPUT", socket_type="NodeSocketShader")
    g.interface.new_socket("Shader", in_out="OUTPUT", socket_type="NodeSocketShader")
    n, l = g.nodes, g.links
    i, o = n.new("NodeGroupInput"), n.new("NodeGroupOutput")
    cam, rng, mix, em, lp, mul = (n.new(t) for t in ("ShaderNodeCameraData", "ShaderNodeMapRange", "ShaderNodeMixShader",
                                                     "ShaderNodeEmission", "ShaderNodeLightPath", "ShaderNodeMath"))
    rng.name, em.name, mul.operation = "range", "haze", "MULTIPLY"
    rng.interpolation_type = "SMOOTHSTEP"
    rng.inputs["From Min"].default_value, rng.inputs["From Max"].default_value = 4, 60
    rng.inputs["To Max"].default_value = 0.75
    l.new(cam.outputs["View Distance"], rng.inputs["Value"])
    l.new(rng.outputs["Result"], mul.inputs[0])
    l.new(lp.outputs["Is Camera Ray"], mul.inputs[1])
    l.new(mul.outputs[0], mix.inputs[0])
    l.new(i.outputs[0], mix.inputs[1])
    l.new(em.outputs[0], mix.inputs[2])
    l.new(mix.outputs[0], o.inputs[0])
    return g


def set_haze(color, near, far, amount):
    n = haze_group().nodes
    n["haze"].inputs[0].default_value = rgba(color)
    r = n["range"].inputs
    r["From Min"].default_value, r["From Max"].default_value, r["To Max"].default_value = near, far, amount


def _math(nt, op, a, b):
    m = nt.nodes.new("ShaderNodeMath")
    m.operation = op
    for i, x in enumerate((a, b)):
        if isinstance(x, (int, float)):
            m.inputs[i].default_value = x
        else:
            nt.links.new(x, m.inputs[i])
    return m.outputs[0]


def _mix(nt, fac, a, b, mode="MIX"):
    m = nt.nodes.new("ShaderNodeMix")
    m.data_type, m.blend_type = "RGBA", mode
    for s, x in ((m.inputs["Factor"], fac), (m.inputs[6], a), (m.inputs[7], b)):
        if hasattr(x, "links") or isinstance(x, bpy.types.NodeSocket):
            nt.links.new(x, s)
        else:
            s.default_value = x
    return m.outputs[2]


def _ramp(nt, fac, stops, mode="CONSTANT"):
    r = nt.nodes.new("ShaderNodeValToRGB")
    r.color_ramp.interpolation = mode
    e = r.color_ramp.elements
    while len(e) < len(stops):
        e.new(0.5)
    for x, (pos, c) in zip(e, sorted(stops, key=lambda q: q[0])):
        x.position, x.color = pos, rgba(c)
    nt.links.new(fac, r.inputs[0])
    return r.outputs[0]


def _pattern(nt, p):
    """Woven or printed cloth in garment coordinates (metres).
    stripes: period + bands [[start 0-1, colour]]; plaid: dark, light, period; dots: base, colours (2), period, radius."""
    a, a2, sep, sep0, pick = (nt.nodes.new(f"ShaderNode{t}") for t in ("Attribute", "Attribute", "SeparateXYZ", "SeparateXYZ", "Mix"))
    a.attribute_name, a2.attribute_name, pick.data_type = "puv", "puv2", "VECTOR"
    nt.links.new(a.outputs["Vector"], sep0.inputs[0])
    nt.links.new(_math(nt, "GREATER_THAN", sep0.outputs[2], 0.0), pick.inputs[0])
    nt.links.new(a.outputs["Vector"], pick.inputs[4])
    nt.links.new(a2.outputs["Vector"], pick.inputs[5])
    nt.links.new(pick.outputs[1], sep.inputs[0])
    per = p["period"]
    u, v = (_math(nt, "ADD", _math(nt, "DIVIDE", sep.outputs[i], per), 100.0) for i in (0, 1))
    if p["kind"] == "stripes":
        return _ramp(nt, _math(nt, "FRACT", u, 0), [tuple(x) for x in p["bands"]])
    if p["kind"] == "plaid":
        lum = ((0, 0.0), (.06, .30), (.26, .36), (.32, .04), (.44, 0.0), (.50, 0.0), (.52, 1.0), (.545, 1.0), (.565, .08), (.60, .08), (.62, 1.0), (.645, 1.0), (.665, .08), (.70, .08), (.72, 1.0), (.745, 1.0), (.77, 0.0), (1.0, 0.0))
        g = [_ramp(nt, _math(nt, "FRACT", x, 0), [(q, (y, y, y)) for q, y in lum], "LINEAR") for x in (u, v)]
        bw = [nt.nodes.new("ShaderNodeRGBToBW") for _ in g]
        for n, x in zip(bw, g):
            nt.links.new(x, n.inputs[0])
        k = _math(nt, "MULTIPLY", _math(nt, "ADD", bw[0].outputs[0], bw[1].outputs[0]), 0.5)
        return _mix(nt, k, rgba(p["dark"]), rgba(p["light"]))
    if p["kind"] == "dots":
        row = _math(nt, "FLOOR", v, 0)
        u = _math(nt, "ADD", u, _math(nt, "MULTIPLY", _math(nt, "MODULO", row, 2.0), 0.5))
        dx, dy = (_math(nt, "SUBTRACT", _math(nt, "FRACT", x, 0), 0.5) for x in (u, v))
        r = _math(nt, "SQRT", _math(nt, "ADD", _math(nt, "MULTIPLY", dx, dx), _math(nt, "MULTIPLY", dy, dy)), 0)
        odd = _math(nt, "MODULO", _math(nt, "ADD", _math(nt, "FLOOR", u, 0), row), 2.0)
        return _mix(nt, _math(nt, "LESS_THAN", r, p["radius"] / per), rgba(p["base"]), _mix(nt, odd, rgba(p["colours"][0]), rgba(p["colours"][1])))
    raise ValueError(f"unknown pattern {p['kind']}")


def painted(name, base, dark=None, light=None, scale=6.0, stretch=(1, 1, 1), amount=0.55, toon=0.35, rim=0.25, rim_color="#ffd9a0",
            use_attr=False, haze=True, gloss=0.0, translucent=0.0, coords="Object", glow=0.0, random=0.0, pattern=None, bump=None, strands=False, rough=0.38):
    """Main material. `dark`/`light` are the brush tones that break up the base colour."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    N, L = nt.nodes.new, nt.links.new
    b = rgba(base)
    dk = rgba(dark) if dark else (b[0] * 0.62, b[1] * 0.58, b[2] * 0.62, 1)
    lt = rgba(light) if light else (min(b[0] * 1.3 + 0.02, 1), min(b[1] * 1.25 + 0.015, 1), min(b[2] * 1.12 + 0.01, 1), 1)
    tc, mp = N("ShaderNodeTexCoord"), N("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = [scale * s for s in stretch]
    if coords == "Rest":  # paint sticks to the character instead of swimming as it moves
        ra = N("ShaderNodeAttribute")
        ra.attribute_name = "rest"
        L(ra.outputs["Vector"], mp.inputs[0])
    else:
        L(tc.outputs[coords], mp.inputs[0])
    n1, n2 = N("ShaderNodeTexNoise"), N("ShaderNodeTexNoise")
    for n, s, d, r in ((n1, 1.0, 1.0, 0.55), (n2, 3.7, 0.0, 0.5)):
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value, n.inputs["Roughness"].default_value = s, d, r
        L(mp.outputs[0], n.inputs["Vector"])
    ramps = []
    for n, lo, hi in ((n1, 0.40, 0.60), (n2, 0.46, 0.62)):
        r = N("ShaderNodeMapRange")
        r.inputs["From Min"].default_value, r.inputs["From Max"].default_value = lo, hi
        L(n.outputs["Fac"] if "Fac" in n.outputs else n.outputs[0], r.inputs["Value"])
        ramps.append(r.outputs["Result"])
    if pattern:
        b = _pattern(nt, pattern)
        dk = _mix(nt, 1.0, b, (0.66, 0.62, 0.66, 1), "MULTIPLY")
        lt = _mix(nt, 0.10, b, (1, 1, 1, 1))
    c = _mix(nt, _math(nt, "MULTIPLY", ramps[0], amount), b, dk)
    c = _mix(nt, _math(nt, "MULTIPLY", ramps[1], amount * 0.75), c, lt)
    if random:
        oi, hs = N("ShaderNodeObjectInfo"), N("ShaderNodeHueSaturation")
        L(_math(nt, "ADD", _math(nt, "MULTIPLY", oi.outputs["Random"], random), 1 - random / 2), hs.inputs["Value"])
        L(_math(nt, "ADD", _math(nt, "MULTIPLY", oi.outputs["Random"], random * 0.08), 0.5 - random * 0.04), hs.inputs["Hue"])
        L(c, hs.inputs["Color"])
        c = hs.outputs[0]
    if use_attr:
        at = N("ShaderNodeAttribute")
        at.attribute_name = "col"
        c = _mix(nt, 1.0, c, at.outputs["Color"], "MULTIPLY")
    normal = None
    if strands:  # fine combed hairs along every lock: colour and relief, no extra geometry
        ua, um, un = N("ShaderNodeAttribute"), N("ShaderNodeMapping"), N("ShaderNodeTexNoise")
        ua.attribute_name = "puv"
        um.inputs["Scale"].default_value = (620, 16, 1)
        un.inputs["Scale"].default_value, un.inputs["Detail"].default_value = 1.0, 1.0
        L(ua.outputs["Vector"], um.inputs[0]); L(um.outputs[0], un.inputs["Vector"])
        c = _mix(nt, _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", un.outputs[0], 0.38), 2.4), _mix(nt, 1.0, c, (0.42, 0.40, 0.42, 1), "MULTIPLY"), _mix(nt, 1.0, c, (1.75, 1.60, 1.50, 1), "MULTIPLY"))
        bp = N("ShaderNodeBump")
        bp.inputs["Strength"].default_value, bp.inputs["Distance"].default_value = 0.55, 0.0016
        L(un.outputs[0], bp.inputs["Height"])
        normal = bp.outputs[0]
    elif bump:  # (scale, strength, distance): cloth weave, skin grain, rough plaster
        bm, bn, bp = N("ShaderNodeMapping"), N("ShaderNodeTexNoise"), N("ShaderNodeBump")
        bm.inputs["Scale"].default_value = (bump[0],) * 3
        L(mp.inputs[0].links[0].from_socket, bm.inputs[0])
        bn.inputs["Scale"].default_value, bn.inputs["Detail"].default_value = 1.0, 1.0
        L(bm.outputs[0], bn.inputs["Vector"]); L(bn.outputs[0], bp.inputs["Height"])
        bp.inputs["Strength"].default_value, bp.inputs["Distance"].default_value = bump[1], bump[2]
        normal = bp.outputs[0]
    diff = N("ShaderNodeBsdfDiffuse")
    L(c, diff.inputs["Color"])
    if normal:
        L(normal, diff.inputs["Normal"])
    sh = diff.outputs[0]
    if toon:
        t, mx = N("ShaderNodeBsdfToon"), N("ShaderNodeMixShader")
        t.inputs["Size"].default_value, t.inputs["Smooth"].default_value = 0.72, 0.16
        L(c, t.inputs["Color"])
        mx.inputs[0].default_value = toon
        L(sh, mx.inputs[1]); L(t.outputs[0], mx.inputs[2])
        sh = mx.outputs[0]
    if translucent:
        t, mx = N("ShaderNodeBsdfTranslucent"), N("ShaderNodeMixShader")
        L(_mix(nt, 1.0, c, (1.0, 0.95, 0.45, 1), "MULTIPLY"), t.inputs["Color"])
        mx.inputs[0].default_value = translucent
        L(sh, mx.inputs[1]); L(t.outputs[0], mx.inputs[2])
        sh = mx.outputs[0]
    if gloss:
        g, mx = N("ShaderNodeBsdfGlossy"), N("ShaderNodeMixShader")
        g.inputs["Roughness"].default_value = rough
        if normal:
            L(normal, g.inputs["Normal"])
        mx.inputs[0].default_value = gloss
        L(sh, mx.inputs[1]); L(g.outputs[0], mx.inputs[2])
        sh = mx.outputs[0]
    if rim or glow:
        lw, em, ad = N("ShaderNodeLayerWeight"), N("ShaderNodeEmission"), N("ShaderNodeAddShader")
        lw.inputs["Blend"].default_value = 0.28
        f = _math(nt, "MULTIPLY", _math(nt, "POWER", lw.outputs["Facing"], 2.2), rim)
        L(_mix(nt, 0.55, c, rgba(rim_color)), em.inputs["Color"])
        L(_math(nt, "ADD", f, glow), em.inputs["Strength"])
        L(sh, ad.inputs[0]); L(em.outputs[0], ad.inputs[1])
        sh = ad.outputs[0]
    if haze:
        g = N("ShaderNodeGroup")
        g.node_tree = haze_group()
        L(sh, g.inputs[0])
        sh = g.outputs[0]
    out = N("ShaderNodeOutputMaterial")
    L(sh, out.inputs[0])
    m.diffuse_color = rgba(base)
    return m


def flat(name, color, strength=1.0):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    e, o = nt.nodes.new("ShaderNodeEmission"), nt.nodes.new("ShaderNodeOutputMaterial")
    e.inputs[0].default_value, e.inputs[1].default_value = rgba(color), strength
    nt.links.new(e.outputs[0], o.inputs[0])
    return m


def ink(name="NP_Ink", color="#2a1410"):
    """Inverted-hull outline: only back faces of the inflated copy are drawn."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    N, L = nt.nodes.new, nt.links.new
    geo, tr, em, mx, out = N("ShaderNodeNewGeometry"), N("ShaderNodeBsdfTransparent"), N("ShaderNodeEmission"), N("ShaderNodeMixShader"), N("ShaderNodeOutputMaterial")
    em.inputs[0].default_value = rgba(color)
    L(geo.outputs["Backfacing"], mx.inputs[0]); L(tr.outputs[0], mx.inputs[1]); L(em.outputs[0], mx.inputs[2]); L(mx.outputs[0], out.inputs[0])
    m.use_backface_culling = False
    return m


def eye(name, iris="#3a1c0c"):
    """Painted iris in the eyeball's own object space, so it follows the gaze."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    N, L = nt.nodes.new, nt.links.new
    tc, sep = N("ShaderNodeTexCoord"), N("ShaderNodeSeparateXYZ")
    L(tc.outputs["Object"], sep.inputs[0])
    x, z = sep.outputs[0], sep.outputs[2]
    r = _math(nt, "SQRT", _math(nt, "ADD", _math(nt, "MULTIPLY", x, x), _math(nt, "MULTIPLY", z, z)), 0)
    front = _math(nt, "LESS_THAN", sep.outputs[1], 0.0)

    def disc(rad, soft=0.02):
        q = N("ShaderNodeMapRange")
        q.inputs["From Min"].default_value, q.inputs["From Max"].default_value = rad + soft, rad - soft
        L(r, q.inputs["Value"])
        return _math(nt, "MULTIPLY", q.outputs["Result"], front)

    i = rgba(iris)
    lower = N("ShaderNodeMapRange")
    lower.inputs["From Min"].default_value, lower.inputs["From Max"].default_value = 0.25, -0.5
    L(z, lower.inputs["Value"])
    iris_c = _mix(nt, lower.outputs["Result"], i, (min(i[0] * 5 + .10, 1), i[1] * 5 + .06, i[2] * 3.2 + .02, 1))
    c = _mix(nt, disc(0.63), (0.87, 0.84, 0.79, 1), (0.010, 0.005, 0.004, 1))
    c = _mix(nt, disc(0.565), c, iris_c)
    c = _mix(nt, disc(0.31, 0.03), c, (0.006, 0.004, 0.004, 1))
    d, e, a, out = N("ShaderNodeBsdfDiffuse"), N("ShaderNodeEmission"), N("ShaderNodeAddShader"), N("ShaderNodeOutputMaterial")
    L(c, d.inputs[0]); L(c, e.inputs[0])
    e.inputs[1].default_value = 0.28
    L(d.outputs[0], a.inputs[0]); L(e.outputs[0], a.inputs[1]); L(a.outputs[0], out.inputs[0])
    return m
