"""Voices, timing and music across a whole episode."""
import copy
import json
import subprocess

import numpy as np
import pytest

from studio.audio_engine import mix as M
from studio.paths import REPO
from studio.storyboard_engine.loader import load


@pytest.fixture
def ep():
    e = copy.deepcopy(load(REPO / "examples/episodes/demo_kite.yaml", public=True))
    e.pop("music", None)
    for s in e["shots"]:
        s.pop("sounds", None)
        s["lines"] = []
    return e


def test_a_character_never_speaks_after_the_cut(ep):
    s = ep["shots"][0]
    s["lines"] = [{"voice": "child", "character": "demo_boy", "text": "x", "at": 0.5}]
    M.fit(ep, lambda ln: 6.0)
    assert s["duration"] >= 6.6


def test_lines_do_not_overlap_unless_they_should(ep):
    a, b = ep["shots"][0], ep["shots"][1]
    a["lines"] = [{"voice": "narrator", "text": "x"}, {"voice": "child", "text": "y", "together": True}]
    b["lines"] = [{"voice": "narrator", "text": "z", "at": 0}]
    L = {"x": 4.4, "y": 1.0, "z": 1.0}
    M.fit(ep, lambda ln: L[ln["text"]])
    t = {ln["text"]: at for _, ln, at, _ in M.schedule(ep, lambda ln: L[ln["text"]])}
    assert t["x"] == t["y"] and t["z"] >= t["x"] + 4.4


def test_fit_only_ever_lengthens_and_respects_the_limit(ep):
    before = [s["duration"] for s in ep["shots"]]
    for s in ep["shots"]:
        s["lines"] = [{"voice": "narrator", "text": "x"}]
    M.fit(copy.deepcopy(ep), lambda ln: 1.0)
    e = copy.deepcopy(ep)
    M.fit(e, lambda ln: 9.0)
    assert all(b >= a for a, b in zip(before, [s["duration"] for s in e["shots"]]))
    with pytest.raises(ValueError):
        M.fit(copy.deepcopy(ep), lambda ln: 9.0, limit=20)


def _tone(path, f, d):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine={f}:d={d}:r=48000", path], check=True)


def test_raised_voice_keeps_its_timings(tmp_path):
    src = tmp_path / "a.wav"
    _tone(src, 200, 2)
    al = {"characters": ["a"], "character_start_times_seconds": [1.0], "character_end_times_seconds": [2.0]}
    out, al2 = M.tuned(src, al, {"pitch": 1.2, "tempo": 0.8})
    assert abs(M.duration(out) - 2.5) < 0.06 and al2["character_start_times_seconds"] == [1.25]
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(out), "-f", "f32le", "-ac", "1", "-ar", "8000", "-"], capture_output=True).stdout
    x = np.frombuffer(raw, "<f4")[4000:12000]
    assert abs(np.abs(np.fft.rfft(x)).argmax() - 240) < 6


def test_music_and_room_sound_stay_inside_their_scenes(tmp_path):
    a = tmp_path / "m.wav"
    _tone(a, 300, 2)
    plan = {"lines": [], "sounds": [{"file": str(a), "start": 1.0, "gain_db": -6, "length": 3.0}], "music": [{"file": str(a), "gain_db": -6, "start": 6.0, "end": 9.0, "fade": 0.4}]}
    out = M.mix(plan, 10.0, tmp_path / "o.wav")
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(out), "-f", "f32le", "-ac", "1", "-ar", "8000", "-"], capture_output=True).stdout
    x = np.abs(np.frombuffer(raw, "<f4"))
    level = lambda p, q: x[int(p * 8000):int(q * 8000)].mean()
    assert level(2, 3.5) > 0.02 and level(7, 8) > 0.02 and max(level(0, 0.9), level(4.3, 5.8), level(9.2, 10)) < 0.001


def test_plan_can_be_saved(ep, tmp_path, monkeypatch):
    f = tmp_path / "v.wav"
    _tone(f, 220, 1)

    class Fake:
        def speech(self, *a):
            return f, {"characters": ["a"], "character_start_times_seconds": [0.0], "character_end_times_seconds": [1.0]}

        def sound(self, *a):
            return f

        music = sound

    ep["shots"][0]["lines"] = [{"voice": "narrator", "text": "a"}]
    ids = [s["id"] for s in ep["shots"]]
    ep["shots"][0]["sounds"] = [{"prompt": "wind", "duration": 1, "until": ids[1]}]
    ep["music"] = [{"prompt": "flute", "duration": 10, "from": ids[0], "to": ids[1]}]
    p = M.generate(ep, Fake())
    assert json.loads(json.dumps(p))["sounds"][0]["length"] == pytest.approx(sum(s["duration"] for s in ep["shots"][:2]), abs=0.05)


def test_the_owner_can_choose_the_time_of_one_episode():
    from datetime import datetime, timezone

    import pytest

    from studio.publishing_engine.guard import Blocked, chosen_time

    p = {"privacy": "public", "schedule": {"time": "19:30", "timezone": "Asia/Kolkata", "notice_minutes": 60}}
    now = datetime(2027, 1, 1, 4, 0, tzinfo=timezone.utc)
    assert chosen_time({"publish_at": "2027-01-01 19:21"}, p, now) == "2027-01-01T13:51:00Z"
    assert chosen_time({}, p, now) is None
    with pytest.raises(Blocked):
        chosen_time({"publish_at": "2026-12-31 19:21"}, p, now)
