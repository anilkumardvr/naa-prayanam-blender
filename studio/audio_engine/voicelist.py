"""Look up voices without spending credits: labels of the configured ones, and Telugu voices in the public library."""
from __future__ import annotations

import json
import os

from ..net import request
from .elevenlabs import API
from .mix import voices


def _get(path):
    try:
        _, _, d = request("GET", API + path, {"xi-api-key": os.environ["ELEVENLABS_API_KEY"]}, where="ElevenLabs voices")
        return json.loads(d)
    except Exception as e:  # listing is a convenience; a key without this permission can still speak
        return {"error": str(e)[:160]}


def show(extra=()):
    for vid in dict.fromkeys([v["voice_id"] for v in voices().values() if v.get("voice_id")] + list(extra)):
        d = _get(f"/voices/{vid}")
        print(vid, d.get("name"), json.dumps(d.get("labels") or d.get("error"), ensure_ascii=False), (d.get("description") or "")[:160].replace("\n", " "))
    for g in ("male",):
        d = _get(f"/shared-voices?page_size=40&language=te&gender={g}")
        for v in d.get("voices", []):
            print("LIB", v["voice_id"], v.get("name"), v.get("age"), v.get("use_case"), v.get("descriptive"), v.get("category"), v.get("cloned_by_count"), (v.get("description") or "")[:110].replace("\n", " "))
        if "error" in d:
            print(d["error"])
