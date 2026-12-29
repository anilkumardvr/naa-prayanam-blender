"""Load and validate episode definitions. Data only: nothing in an episode is ever executed."""
from __future__ import annotations

import json
from pathlib import Path

import yaml

from ..paths import REPO, inside, private_root

MAX_BYTES = 400_000


class EpisodeError(ValueError):
    pass


def schema():
    return json.loads((REPO / "schemas/episode.schema.json").read_text("utf-8"))


def character_path(cid):
    for root in (REPO / "config/characters", private_root() / "characters"):
        p = root / f"{cid}.yaml"
        if p.exists():
            return p
    raise EpisodeError(f"character '{cid}' not found")


def load_character(cid):
    return yaml.safe_load(character_path(cid).read_text("utf-8"))


def validate(ep, *, public=False):
    """Returns a list of problems (empty = valid)."""
    import jsonschema

    from ..scene_engine.environments import REGISTRY

    out = [f"{'/'.join(map(str, e.absolute_path)) or '(root)'}: {e.message}"[:300] for e in jsonschema.Draft202012Validator(schema()).iter_errors(ep)]
    if out:
        return out
    src = ep["source"]
    if public and src["kind"] != "fictional_demo" and not src.get("public_release"):
        out.append("source: a real story needs public_release: true before it can be stored or rendered in the public repository")
    if src["kind"] == "personal_memory":
        if not src.get("memory_ref"):
            out.append("source: personal_memory needs memory_ref, the private file holding your own words")
        if not src.get("facts_confirmed"):
            out.append("source: facts_confirmed must be true before rendering a real story")
        out += [f"source: open question must be answered first: {q}" for q in src.get("open_questions", [])]
    out += [f"consent: '{c['person']}' is still pending" for c in ep.get("consent", []) if c["status"] == "pending"]
    ids = [s["id"] for s in ep["shots"]]
    out += [f"shots: duplicate id '{i}'" for i in sorted({i for i in ids if ids.count(i) > 1})]
    cast = set(ep["characters"])
    for c in sorted(cast):
        try:
            load_character(c)
        except EpisodeError as e:
            out.append(f"characters: {e}")
    m = ep.get("music")
    names = [(q, "music", c.get(q)) for c in (m if isinstance(m, list) else []) for q in ("from", "to")] + [("until", f"shot {s['id']} sound", x.get("until")) for s in ep["shots"] for x in s.get("sounds", [])]
    out += [f"{w}: '{q}' names no shot: {v}" for q, w, v in names if v and v not in ids]
    for i, s in enumerate(ep["shots"]):
        if s.get("transition") == "fade_in" and i or s.get("transition") == "fade_out" and i != len(ep["shots"]) - 1:
            out.append(f"shot {s['id']}: fades are only supported at the very start and end; use 'cut'")
        w = f"shot {s['id']}"
        if s["environment"] not in REGISTRY:
            out.append(f"{w}: environment '{s['environment']}' is not built yet (available: {', '.join(sorted(REGISTRY))})")
        on = {a["character"] for a in s.get("actors", [])}
        out += [f"{w}: '{c}' is not in the episode's characters" for c in sorted(on - cast)]
        sub = s["camera"].get("subject")
        if sub and sub not in on:
            out.append(f"{w}: camera subject '{sub}' is not in the shot")
        for a in s.get("actors", []):
            for k in a.get("actions", []):
                if k["clip"] in ("walk", "run") and ("to" not in k or k.get("end", s["duration"]) <= k.get("start", 0)):
                    out.append(f"{w}: walk and run need 'to' and end > start")
        for k in s.get("props", []):
            h = k.get("hold")
            if h and h["character"] not in on:
                out.append(f"{w}: '{k['kind']}' is held by '{h['character']}', who is not in the shot")
            if h and "until" in h and "path" not in k:
                out.append(f"{w}: '{k['kind']}' is let go at {h['until']} s but has no path to follow afterwards")
        for ln in s.get("lines", []):
            if ln.get("character") and ln["character"] not in on:
                out.append(f"{w}: speaking character '{ln['character']}' is not on screen")
    return out


def load(path, *, public=False):
    p = inside(path, REPO, private_root())
    if p.suffix not in (".yaml", ".yml", ".json") or p.stat().st_size > MAX_BYTES:
        raise EpisodeError("episode must be a .yaml/.json file under 400 KB")
    ep = yaml.safe_load(Path(p).read_text("utf-8"))
    problems = validate(ep, public=public)
    if problems:
        raise EpisodeError("invalid episode:\n  - " + "\n  - ".join(problems))
    return ep


def timeline(ep):
    """[(shot, first_frame, n_frames)]; frames are numbered from 1 across the episode."""
    fps, f, out = ep["video"]["fps"], 1, []
    for s in ep["shots"]:
        n = round(s["duration"] * fps)
        out.append((s, f, n))
        f += n
    return out
