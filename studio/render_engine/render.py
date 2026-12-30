"""Frame renderer: resumable, shardable, engine-selectable."""
from __future__ import annotations

import hashlib
import json
import os
import time
import zlib
from pathlib import Path

import yaml

from ..paths import REPO
from .layers import LOW, boxes, changed, drawing_of, enlarge, even_split, move, paste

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
        c.denoising_prefilter, c.denoising_input_passes = m.get("prefilter", "ACCURATE"), "RGB_ALBEDO_NORMAL"  # ACCURATE keeps out-of-focus leaves free of grain
        c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces, c.transparent_max_bounces = 3, m.get("diffuse_bounces", 1), 1, 2, 6
        c.use_light_tree = False  # only a sun and one soft fill: the light tree cost 40% more time for the same picture
        c.denoising_quality = m.get("denoise", "BALANCED")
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
    for p in sorted([*REPO.glob("studio/scene_engine/**/*.py"), *REPO.glob("studio/character_engine/*.py"), *REPO.glob("studio/animation_engine/*.py"), Path(__file__), Path(__file__).with_name("layers.py")]):
        h.update(p.read_bytes())
    for c in ep["characters"]:
        from ..storyboard_engine.loader import character_path

        h.update(character_path(c).read_bytes())
    return h.hexdigest()[:16]


UNSEEN = ("lines", "sounds", "title_card", "end_card", "description", "transition")  # these never change a rendered picture
PART_SECONDS = 420  # aim: one part is about seven minutes on a free GitHub runner


def _sources(shot):
    """Only the code that draws this shot: a change to one place or one animal leaves all other shots valid."""
    import re

    st = REPO / "studio"
    env, todo, seen = st / "scene_engine/environments", [shot["environment"], "__init__", "common"], set()
    while todo:
        n = todo.pop()
        f = env / f"{n}.py"
        if n not in seen and f.exists():
            seen.add(n)
            if n != "__init__":
                todo += re.findall(r"^from \.(\w+) import", f.read_text("utf-8"), re.M)
    files = [env / f"{n}.py" for n in seen] + [*st.glob("scene_engine/*.py"), *st.glob("animation_engine/*.py"), Path(__file__), Path(__file__).with_name("layers.py")]
    return sorted(files + [f for f in st.glob("character_engine/*.py") if f.name != "pets.py" or shot.get("animals")])


def shot_key(ep, shot, mode, speech=None):
    """The same key means the same pictures, wherever the shot stands in the episode."""
    from ..storyboard_engine.loader import character_path

    seen = {k: v for k, v in shot.items() if k not in UNSEEN}
    cues = [[c, v] for (sid, c), v in sorted((speech or {}).items()) if sid == shot["id"]]
    h = hashlib.sha256(json.dumps([seen, cues, ep["video"], MODES[mode]], sort_keys=True, default=str).encode())
    for p in [*_sources(shot), *(character_path(c) for c in sorted({a["character"] for a in shot.get("actors", [])}))]:
        h.update(p.read_bytes())
    return h.hexdigest()[:20]


def parts(ep, mode, speech=None):
    """The episode as independent pieces of work, the longest first, for a queue of runners."""
    from ..storyboard_engine.loader import timeline

    out = []
    for s, _, n in timeline(ep):
        full = s.get("technique", "full3d") == "full3d" or not MODES[mode].get("layered")
        cost = n * (11.0 if full else 4.5)
        k = max(1, round(cost / PART_SECONDS))
        key = shot_key(ep, s, mode, speech)
        out += [{"shot": s["id"], "part": f"{i}/{k}", "key": f"{key}-{i}of{k}", "cost": round(cost / k)} for i in range(k)]
    return sorted(out, key=lambda x: -x["cost"])


def render_part(ep, mode, out, shot, part, speech=None, log=print):
    """Render one piece into out/parts/<shot>, numbered from the start of the shot."""
    from ..scene_engine.stage import Stage, set_key
    from ..storyboard_engine.loader import timeline

    m = MODES[mode]
    s, a, n = next(x for x in timeline(ep) if x[0]["id"] == shot)
    i, k = map(int, part.split("/"))
    fd = Path(out) / "parts" / shot
    fd.mkdir(parents=True, exist_ok=True)
    ext = m.get("frames", "png")
    edge = [round(n * j / k / 2) * 2 if j < k else n for j in range(k + 1)]  # even: a drawing is held for two frames
    todo = [f for f in range(edge[i], edge[i + 1]) if not (fd / f"{f:05d}.{ext}").exists()]
    stats = {"rendered": 0, "reused": edge[i + 1] - edge[i] - len(todo), "seconds": 0.0, "build_seconds": 0.0}
    if todo:
        t0 = time.time()
        stage = Stage(ep, set_key(s), speech, only={shot})
        configure(stage.scene, mode)
        stats["build_seconds"] = time.time() - t0
        tech = s.get("technique", "full3d") if m.get("layered") else "full3d"
        (_full if tech == "full3d" else _layered)(stage, m, s, a, n, [a + f for f in todo], fd, tech, stats, log, len(todo), a)
    return stats


def collect(ep, out):
    """Put the finished parts in their places in the episode."""
    from ..storyboard_engine.loader import timeline

    src, fd = Path(out) / "parts", Path(out) / "frames"
    if not src.exists():
        return
    fd.mkdir(exist_ok=True)
    for s, a, n in timeline(ep):
        for f in (src / s["id"]).glob("[0-9]*.*"):
            if int(f.stem) < n:
                t = fd / f"{a + int(f.stem):05d}{f.suffix}"
                t.unlink(missing_ok=True)
                os.link(f, t)


def render_frames(ep, mode, out, frames=None, shard=(0, 1), speech=None, log=print, speech_key=None):
    """Render missing frames into out/frames. Interrupted runs continue where they stopped."""
    from ..scene_engine.stage import Stage, set_key
    from ..storyboard_engine.loader import timeline

    m, out = MODES[mode], Path(out)
    ext = m.get("frames", "png")
    fd = out / "frames"
    fd.mkdir(parents=True, exist_ok=True)
    fp, mark = fingerprint(ep, mode, speech_key), fd / "fingerprint.txt"
    if mark.exists() and mark.read_text() != fp:
        log("inputs changed: discarding old frames")
        for f in [*fd.glob("*.png"), *fd.glob("*.jpg")]:
            f.unlink()
    mark.write_text(fp)
    tl = timeline(ep)
    want = sorted(frames) if frames is not None else list(range(1, tl[-1][1] + tl[-1][2]))
    tech = {s["id"]: s.get("technique", "full3d") if m.get("layered") else "full3d" for s, *_ in tl}
    if shard[1] > 1:  # neighbours stay together: each worker builds fewer sets and draws no background twice
        weight = {f: 1.0 if tech[s["id"]] == "full3d" else 0.3 for s, a, n in tl for f in range(a, a + n)}
        lo, hi = even_split([weight[f] for f in want], shard[1])[shard[0]]
        want = want[lo:hi]
    todo_all = {f for f in want if not (fd / f"{f:05d}.{ext}").exists()}
    stats = {"rendered": 0, "reused": len(want) - len(todo_all), "seconds": 0.0, "build_seconds": 0.0}
    for key in dict.fromkeys(set_key(s) for s, *_ in tl):
        mine = [(s, a, n, [f for f in range(a, a + n) if f in todo_all]) for s, a, n in tl if set_key(s) == key]
        mine = [x for x in mine if x[3]]
        if not mine:
            continue
        t0 = time.time()
        only = {x[0]["id"] for x in mine}
        stage = Stage(ep, key, speech, only=only)
        configure(stage.scene, mode)
        stats["build_seconds"] += time.time() - t0
        for s, a, n, todo in mine:
            draw = _full if tech[s["id"]] == "full3d" else _layered
            draw(stage, m, s, a, n, todo, fd, tech[s["id"]], stats, log, len(todo_all))
    return stats


def _picture(stage, path):
    import bpy
    import cv2

    stage.scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    picture = cv2.imread(str(path))
    if picture is None:
        raise RuntimeError(f"Blender did not write a readable picture: {path}")
    return picture


def _save(fd, f, img, ext="png"):
    import cv2

    tmp = fd / f"tmp_{os.getpid()}.{ext}"
    how = [cv2.IMWRITE_PNG_COMPRESSION, 1] if ext == "png" else [cv2.IMWRITE_JPEG_QUALITY, 98, cv2.IMWRITE_JPEG_SAMPLING_FACTOR, cv2.IMWRITE_JPEG_SAMPLING_FACTOR_444]
    if not cv2.imwrite(str(tmp), img, how):
        raise RuntimeError(f"Could not write frame {f}: {tmp}")
    tmp.replace(fd / f"{f:05d}.{ext}")  # atomic: a killed job never leaves half a frame


def _full(stage, m, s, a, n, todo, fd, tech, stats, log, total, zero=0):
    r = stage.scene.render
    r.use_border = r.use_crop_to_border = False
    r.resolution_percentage = m.get("full_scale", 100)
    for f in todo:
        t0 = time.time()
        stage.set_frame(f)
        img = _picture(stage, fd / f"tmp_{os.getpid()}.png")
        _save(fd, f - zero, enlarge(img, m["width"], m["height"]), m.get("frames", "png"))
        _tick(stats, log, f, time.time() - t0, total)


def _layered(stage, m, s, a, n, todo, fd, tech, stats, log, total, zero=0):
    """One full drawing, then only the area that differs from it."""
    r, tmp = stage.scene.render, fd / f"tmp_{os.getpid()}.png"
    t0 = time.time()

    def shoot(f, box=None, scale=100):
        r.resolution_percentage = scale
        r.use_border = r.use_crop_to_border = box is not None
        if box is not None:
            r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = box[0], box[2], 1 - box[3], 1 - box[1]
        stage.set_frame(f)
        return _picture(stage, tmp)

    need = sorted({drawing_of(f - a, n) for f in todo})
    plate, scout = shoot(a), shoot(a, scale=round(100 * LOW))  # always the first drawing, so that resumed and parallel runs match
    step = 8
    spots = sorted({min(k, n - 1) for d in need for k in (d // step * step, d // step * step + step)})
    where = {k: changed(scout, shoot(a + k, scale=round(100 * LOW))) for k in spots}
    setup, last = time.time() - t0, (None, None)
    seed = zlib.crc32(s["id"].encode()) % 97
    for f in todo:
        t0 = time.time()
        d = drawing_of(f - a, n)
        if last[0] != d:
            k = d // step * step
            pic, area = plate, boxes([where[k], where[min(k + step, n - 1)]]) if d else []
            if sum((b[2] - b[0]) * (b[3] - b[1]) for b in area) > 0.9:
                pic = shoot(a + d)
            else:
                for b in area:
                    pic = paste(pic, shoot(a + d, b), b)
            last = (d, pic)
        _save(fd, f - zero, move(last[1], tech, (f - a) / stage.fps, n / stage.fps, seed), m.get("frames", "png"))
        _tick(stats, log, f, time.time() - t0 + setup, total)
        setup = 0.0


def _tick(stats, log, f, dt, total):
    stats["rendered"] += 1
    stats["seconds"] += dt
    log(f"frame {f} {dt:.1f}s ({stats['rendered']}/{total})")
