"""Manual story input: your own words, kept in private storage. Needs no paid language model."""
from __future__ import annotations

import re
from pathlib import Path

import yaml

from ..paths import inside, private_root

QUESTIONS = {
    "when": "When did this happen (year, class or your age)?",
    "where": "Where did it happen?",
    "people": "Who was there? May each person be shown, or should they be made anonymous?",
    "what_happened": "What happened, in order, in your own words?",
    "feeling": "How did you feel then, and how do you feel about it now?",
    "meaning": "What did it teach you, or why does it stay with you?",
}


def new(slug):
    if not re.fullmatch(r"[a-z][a-z0-9_]{1,40}", slug):
        raise ValueError("use a short name such as first_day (a-z, 0-9, _)")
    p = private_root() / "memories" / f"{slug}.yaml"
    if p.exists():
        raise ValueError("a memory with this name already exists")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("# Telugu or English. Leave blank what you do not remember: nothing will be invented.\nlanguage: te\n"
                 + "".join(f"# {q}\n{k}: |\n  \n" for k, q in QUESTIONS.items()) + "people_consent: []   # e.g. - {person: Friend 1, relationship: friend, status: anonymised}\n", "utf-8")
    return p


def load(path):
    m = yaml.safe_load(inside(path, private_root()).read_text("utf-8"))
    if not isinstance(m, dict):
        raise ValueError("memory file must contain the questions and your answers")
    return m


def missing(m):
    """Questions to ask you, instead of guessing."""
    return [q for k, q in QUESTIONS.items() if not str(m.get(k) or "").strip()]


def transcribe(audio, client):
    """Voice memo -> text with ElevenLabs Scribe (uses credits). You must check the text before use."""
    import json
    import uuid

    from ..audio_engine.elevenlabs import API
    from ..net import request

    p = inside(Path(audio), private_root())
    b = uuid.uuid4().hex
    body = b"".join([f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k, v in (("model_id", client.cfg.get("transcribe_model", "scribe_v2")), ("language_code", "te"))])
    body += f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="memo{p.suffix}"\r\nContent-Type: application/octet-stream\r\n\r\n'.encode() + p.read_bytes() + f"\r\n--{b}--\r\n".encode()
    _, _, d = request("POST", f"{API}/speech-to-text", client._headers() | {"Content-Type": f"multipart/form-data; boundary={b}"}, body, where="ElevenLabs transcription", **client.kw)
    return json.loads(d)["text"]
