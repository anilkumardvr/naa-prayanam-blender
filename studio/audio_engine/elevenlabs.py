"""ElevenLabs client: cached, budgeted, retried. The key is read from the environment only."""
from __future__ import annotations

import base64
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from ..net import ApiError, request

API = "https://api.elevenlabs.io/v1"


class BudgetExceeded(RuntimeError):
    pass


class ElevenLabs:
    def __init__(self, cache, cfg, send=None, sleep=None, key=None):
        self.cache = Path(cache)
        self.cache.mkdir(parents=True, exist_ok=True)
        self.cfg, self.send = cfg, send
        self.kw = {"send": send} | ({"sleep": sleep} if sleep else {})
        self._key = key
        self.ledger = self.cache / "credits.jsonl"

    def _headers(self):
        k = self._key or os.environ.get("ELEVENLABS_API_KEY")
        if not k:
            raise RuntimeError("ELEVENLABS_API_KEY is not set (see docs/credentials.md)")
        return {"xi-api-key": k}

    # -- credits -------------------------------------------------------------------------------
    def spent(self, episode=None):
        if not self.ledger.exists():
            return 0
        rows = [json.loads(x) for x in self.ledger.read_text().splitlines()]
        return sum(r["estimated_credits"] for r in rows if episode in (None, r["episode"]))

    def _charge(self, episode, kind, credits):
        cap = self.cfg["max_credits_per_episode"]
        if self.spent(episode) + credits > cap:
            raise BudgetExceeded(f"{kind} would take episode '{episode}' past its {cap}-credit limit (config/audio.yaml)")

    def _log(self, episode, kind, credits):
        with self.ledger.open("a") as f:
            f.write(json.dumps({"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "episode": episode, "kind": kind, "estimated_credits": credits}) + "\n")

    def subscription(self):
        """Live balance from the account: the authoritative number."""
        _, _, d = request("GET", f"{API}/user/subscription", self._headers(), where="ElevenLabs subscription", **self.kw)
        d = json.loads(d)
        return {"tier": d.get("tier"), "used": d.get("character_count"), "limit": d.get("character_limit")}

    def _path(self, payload, ext):
        return self.cache / (hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:24] + ext)

    # -- generation ----------------------------------------------------------------------------
    def speech(self, episode, voice, text, delivery=None):
        """Returns (mp3 path, alignment dict). Same words + voice + settings never cost twice."""
        vid = voice.get("voice_id") or os.environ.get(voice.get("voice_id_env", ""), "")
        if not vid:
            raise RuntimeError(f"voice '{voice['name']}' has no voice_id yet (config/voices.yaml)")
        if voice.get("cloned") and voice.get("consent") != "granted":
            raise RuntimeError(f"voice '{voice['name']}' is cloned but its owner's consent is not recorded")
        said = f"[{delivery}] {text}" if delivery else text
        body = {"text": said, "model_id": voice.get("model", self.cfg["speech_model"]), "language_code": self.cfg["language"], "seed": voice.get("seed", 11)}
        if voice.get("settings"):
            body["voice_settings"] = voice["settings"]
        mp3 = self._path([vid, body], ".mp3")
        if voice.get("cloned"):  # a real person's voice: kept apart, and never stored in public unencrypted
            mp3 = mp3.parent / "private" / mp3.name
            mp3.parent.mkdir(exist_ok=True)
        al = mp3.with_suffix(".json")
        if not (mp3.exists() and al.exists()):
            cost = round(len(said) * self.cfg["credits_per_character"])
            self._charge(episode, "speech", cost)
            url = f"{API}/text-to-speech/{vid}/with-timestamps?output_format=mp3_44100_128"
            try:
                _, _, d = request("POST", url, self._headers(), body, where="ElevenLabs speech", **self.kw)
            except ApiError as e:
                old = self.cfg.get("fallback_speech_model")
                if e.status not in (400, 403, 422) or not old or body["model_id"] == old:
                    raise
                _, _, d = request("POST", url, self._headers(), {**body, "model_id": old}, where="ElevenLabs speech", **self.kw)
            d = json.loads(d)
            a = d.get("alignment") or d.get("normalized_alignment")
            if not a:
                raise RuntimeError("ElevenLabs returned no timings; lip sync and subtitles need them")
            mp3.write_bytes(base64.b64decode(d["audio_base64"]))
            al.write_text(json.dumps(a, ensure_ascii=False))
            self._log(episode, "speech", cost)
        return mp3, json.loads(al.read_text())

    def _binary(self, episode, kind, url, body, cost):
        out = self._path([kind, body], ".mp3")
        if not out.exists():
            self._charge(episode, kind, cost)
            _, _, d = request("POST", url, self._headers(), body, where=f"ElevenLabs {kind}", **self.kw)
            out.write_bytes(d)
            self._log(episode, kind, cost)
        return out

    def sound(self, episode, prompt, seconds):
        s = round(min(max(seconds, 0.5), 22), 1)
        return self._binary(episode, "sound", f"{API}/sound-generation", {"text": prompt, "duration_seconds": s}, round(s * self.cfg["credits_per_sound_second"]))

    def music(self, episode, prompt, seconds):
        ms = int(min(max(seconds, 10), 300) * 1000)
        return self._binary(episode, "music", f"{API}/music", {"prompt": prompt, "music_length_ms": ms, "force_instrumental": True}, round(ms / 1000 * self.cfg["credits_per_music_second"]))


def estimate(ep, cfg):
    """Credits an episode would use before anything is generated."""
    out = {"speech": 0, "sound": 0, "music": 0}
    heard = set()
    for s in ep["shots"]:
        for ln in s.get("lines", []):
            out["speech"] += len(ln["text"]) + (len(ln["delivery"]) + 3 if ln.get("delivery") else 0)
        for x in s.get("sounds", []):
            k = (x["prompt"], min(x.get("duration", 4), 22))
            if k not in heard:
                heard.add(k)
                out["sound"] += k[1] * cfg["credits_per_sound_second"]
    out["speech"] *= cfg["credits_per_character"]
    if ep.get("music"):
        cues = ep["music"] if isinstance(ep["music"], list) else [ep["music"]]
        once = {(m["prompt"], max(m.get("duration") or sum(s["duration"] for s in ep["shots"]), 10)) for m in cues}  # a cue used twice is paid once
        out["music"] = sum(d for _, d in once) * cfg["credits_per_music_second"]
    return {k: round(v) for k, v in out.items()} | {"total": round(sum(out.values()))}
