import json
import shutil
import subprocess

import pytest

from studio.paths import REPO
from studio.quality_engine import checks as Q
from studio.storyboard_engine.loader import load
from studio.story_engine import memory
from studio.story_engine.providers import Drafter, NotApproved, config

MEM = {k: "answer" for k in memory.QUESTIONS}


def test_paid_api_is_off_by_default(tmp_path):
    c = config()
    assert c["provider"] == "manual" and c["paid_api_approved"] is False
    with pytest.raises(NotApproved):
        Drafter(tmp_path).draft(MEM, "x.yaml")


def test_missing_facts_are_asked_not_invented(tmp_path):
    with pytest.raises(ValueError, match="Where did it happen"):
        Drafter(tmp_path).draft(MEM | {"where": " "}, "x.yaml")


def test_draft_is_validated_repaired_cached_and_unconfirmed(tmp_path):
    good = load(REPO / "examples/episodes/demo_kite.yaml")
    replies = ["not json", json.dumps(good)]
    calls = []

    def call(cfg, system, user, **k):
        calls.append(user)
        return replies.pop(0), 1000, 500

    cfg = config() | {"provider": "anthropic", "paid_api_approved": True, "monthly_budget_usd": 5, "usd_per_million_input": 3, "usd_per_million_output": 15}
    d = Drafter(tmp_path, cfg, call)
    ep = d.draft(MEM, "m.yaml")
    assert ep["source"]["facts_confirmed"] is False and len(calls) == 2 and d.spent_this_month() > 0
    d.draft(MEM, "m.yaml")
    assert len(calls) == 2


def test_monthly_budget_blocks(tmp_path):
    cfg = config() | {"provider": "openai", "paid_api_approved": True, "monthly_budget_usd": 0.0001, "usd_per_million_input": 3, "usd_per_million_output": 15}
    with pytest.raises(NotApproved, match="monthly limit"):
        Drafter(tmp_path, cfg, lambda *a, **k: pytest.fail("must not call")).draft(MEM, "m.yaml")


def test_repository_is_clean():
    assert Q.secret_scan()["status"] == "pass", Q.secret_scan()
    assert Q.licence_checks()["status"] == "pass", Q.licence_checks()


def test_secret_scanner_finds_keys_without_printing_them(tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    fake = "sk_" + "ab12" * 12
    (tmp_path / "a.txt").write_text(f"key={fake}")
    r = Q.secret_scan(tmp_path)
    assert r["status"] == "fail" and fake not in r["detail"]


def test_duplicate_story_detected():
    a = load(REPO / "examples/episodes/demo_kite.yaml")
    assert Q.duplicate_story(a | {"id": "copy"}, {"demo_kite": a})["status"] == "fail"


def test_demo_motion_and_variety():
    ep = load(REPO / "examples/episodes/demo_kite.yaml")
    assert not [c for c in Q.motion_checks(ep) + Q.shot_variety(ep) if c["status"] == "fail"]


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
def test_video_faults_are_caught(tmp_path):
    bad = tmp_path / "bad.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=black:s=640x480:r=24:d=4", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(bad)], check=True)
    r = {c["check"]: c["status"] for c in Q.video_checks(bad)}
    assert r["aspect_ratio"] == r["black_frames"] == r["frozen_picture"] == r["audio_present"] == "fail"
    good = tmp_path / "good.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=270x480:r=24:d=4", "-f", "lavfi", "-i", "sine=400:d=4", "-af", "loudnorm=I=-14:TP=-2", "-ar", "48000", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-shortest", str(good)], check=True)
    assert not [c for c in Q.video_checks(good) if c["status"] == "fail"], Q.video_checks(good)


def test_pop_check_tells_a_jump_from_a_brisk_stride():
    import numpy as np

    def pops(path):
        v = np.diff(np.array(path))
        return any(Q.is_pop({"a": np.array([b, 0, 0])}, {"a": np.array([a, 0, 0])}, 24) for a, b in zip(v, v[1:]))

    stride = np.cumsum([0, 0.05, 0.11, 0.15, 0.18, 0.15, 0.11, 0.05, 0])
    assert not pops(stride)  # fast, but it builds up and dies away
    jump = np.zeros(9)
    jump[4:] = 0.12  # one frame, and slower than the stride above
    assert pops(jump)
