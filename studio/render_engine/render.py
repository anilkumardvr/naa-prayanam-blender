"""Frame renderer: resumable, shardable, engine-selectable."""
from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path

import yaml

from ..paths import REPO

MODES = yaml.safe_load((REPO / "config/render.yaml").read_text("utf-8"))["modes"]


def configure(scene, mode):
    import bpy

    m = MODES[mode]
    r = scene.render
    r.engine = {"cycles": "CYCLES", "eevee": "BLENDER_EEVEE"}[m["engine"]]
    r.resolution_x, r.resolution_y, r.resolution_percentage = m["width"], m["height"], 100
    r.image_settings.file_format, r.image_settings.color_mode = "PNG", "RGB"
    r.image_settings.compression = 15
    r.use_persistent_data = True
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    if m["engine"] == "cycles":
        c = scene.cycles
        c.samples, c.use_adaptive_sampling, c.adaptive_threshold = m["samples"], True, m.get("noise_threshold", 0.05)
        c.adaptive_min_samples = m.get("min_samples", 6)
        c.use_denoising, c.denoiser = True, "OPENIMAGEDENOISE"
        c.denoising_prefilter, c.denoising_input_passes = "ACCURATE", "RGB_ALBEDO_NORMAL"  # keeps blurred leaves free of grain
        c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces, c.transparent_max_bounces = 3, m.get("diffuse_bounces", 1), 1, 2, 6
        c.use_light_tree = False  # only a sun and one soft fill: the light tree cost 40% more time for the same picture
        c.denoising_quality = "BALANCED"
        c.caustics_reflective = c.caustics_refractive = False
        c.sample_clamp_indirect = 3
        c.seed = 7
        c.device = "CPU"
        if m.get("gpu"):
            p = bpy.context.preferences.addons["cycles"].preferences
            for kind in ("OPTIX", "CUDA", "METAL", "HIP", "ONEAPI"):
                try:
                    p.compute_device_type = kind
                    p.get_devices()
                except TypeError:
                    continue
                gpus = [d for d in p.devices if d.type == kind]
                if gpus:
                    for d in p.devices:
                        d.use = d.type == kind
                    c.device = "GPU"
                    break
    else:
        scene.eevee.taa_render_samples = m["samples"]
    return m


def fingerprint(ep, mode, extra=None):
    """Changes whenever anything that affects pixels changes, so stale frames are never reused."""
    h = hashlib.sha256(json.dumps([ep, MODES[mode], extra], sort_keys=True, default=str).encode())
    for p in sorted([*REPO.glob("studio/scene_engine/**/*.py"), *REPO.glob("studio/character_engine/*.py"), *REPO.glob("studio/animation_engine/*.py"), Path(__file__)]):
        h.update(p.read_bytes())
    for c in ep["characters"]:
        from ..storyboard_engine.loader import character_path

        h.update(character_path(c).read_bytes())
    return h.hexdigest()[:16]


def render_frames(ep, mode, out, frames=None, shard=(0, 1), speech=None, log=print, speech_key=None):
    """Render missing frames into out/frames. Interrupted runs continue where they stopped."""
    import bpy

    from ..scene_engine.stage import Stage, set_key
    from ..storyboard_engine.loader import timeline

    out = Path(out)
    fd = out / "frames"
    fd.mkdir(parents=True, exist_ok=True)
    fp, mark = fingerprint(ep, mode, speech_key), out / "fingerprint.txt"
    if mark.exists() and mark.read_text() != fp:
        log("inputs changed: discarding old frames")
        for f in fd.glob("*.png"):
            f.unlink()
    mark.write_text(fp)
    tl = timeline(ep)
    want = sorted(frames) if frames is not None else list(range(1, tl[-1][1] + tl[-1][2]))
    want = [f for i, f in enumerate(want) if i % shard[1] == shard[0]]
    keys = []
    for s, *_ in tl:
        if set_key(s) not in keys:
            keys.append(set_key(s))
    stats = {"rendered": 0, "reused": 0, "seconds": 0.0}
    for key in keys:
        mine = [f for s, a, n in tl if set_key(s) == key for f in range(a, a + n) if f in set(want)]
        todo = [f for f in mine if not (fd / f"{f:05d}.png").exists()]
        stats["reused"] += len(mine) - len(todo)
        if not todo:
            continue
        stage = Stage(ep, key, speech)
        configure(stage.scene, mode)
        for f in todo:
            t0 = time.time()
            stage.set_frame(f)
            tmp = fd / f"tmp_{os.getpid()}.png"
            stage.scene.render.filepath = str(tmp)
            bpy.ops.render.render(write_still=True)
            tmp.replace(fd / f"{f:05d}.png")  # atomic: a killed job never leaves half a frame
            dt = time.time() - t0
            stats["rendered"] += 1
            stats["seconds"] += dt
            log(f"frame {f} {dt:.1f}s ({stats['rendered']}/{len(todo)})")
    return stats
