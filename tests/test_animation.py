"""The performance is pure maths, so believable motion is tested without rendering."""
import numpy as np
import pytest

from studio.animation_engine import clips as C
from studio.animation_engine.performance import Performance
from studio.character_engine.skeleton import Pose, to_quat, two_bone_ik
from studio.storyboard_engine.loader import load
from studio.paths import REPO

FPS = 24


def test_planted_feet_do_not_slide():
    """Whenever a foot is on the ground during the walk it must not move."""
    w = C.Walk((0.35, 3.2), (0.1, 0.05), 0, 5.6, 0.62)
    worst = 0
    for side in "LR":
        prev = None
        for i in range(int(5.6 * FPS)):
            a = np.array(w.at(i / FPS)[f"ankle.{side}"], float)
            lift = a[2] - 0.075 - max(a[3], 0) * 0.075
            if prev is not None and lift < 1e-6 and prev[1] < 1e-6:
                worst = max(worst, np.linalg.norm(a[:2] - prev[0][:2]))
            prev = (a, lift)
    assert worst < 0.004  # metres per frame


def test_walk_steps_alternate_and_finish_together():
    w = C.Walk((0, 3), (0, 0), 0, 5, 0.6)
    both_up = sum(all(w.at(t)[f"ankle.{s}"][2] > 0.085 and w.at(t)[f"ankle.{s}"][3] <= 0 for s in "LR") for t in np.linspace(0.5, 4.5, 120))
    assert both_up < 12
    e = w.at(5.5)
    assert abs(e["ankle.L"][1] - e["ankle.R"][1]) < 0.02


def test_body_stays_over_feet():
    w = C.Walk((0, 3), (0, 0), 0, 5, 0.6)
    for t in np.linspace(0, 5, 100):
        c = w.at(t)
        mid = (c["ankle.L"][1] + c["ankle.R"][1]) / 2
        assert abs(mid - c["root"][1]) < 0.24


def test_ik_reaches_and_keeps_lengths():
    hip, tgt = np.array([0, 0, 0.5]), np.array([0.05, -0.1, 0.1])
    mid, tip = two_bone_ik(hip, tgt, 0.25, 0.24, np.array([0, -1.0, 0]))
    assert np.allclose(tip, tgt, atol=1e-6)
    assert np.isclose(np.linalg.norm(mid - hip), 0.25) and np.isclose(np.linalg.norm(tip - mid), 0.24)


def test_solved_rotations_are_valid_and_smooth():
    ep = load(REPO / "examples/episodes/demo_kite.yaml", public=True)
    pose = Pose()
    for s in ep["shots"]:
        p = Performance(s["actors"][0], s["duration"], 4)
        prev = None
        for i in range(int(s["duration"] * FPS)):
            R, G, P = pose.solve(p.at(i / FPS))
            for n, M in G.items():
                assert np.allclose(M @ M.T, np.eye(3), atol=1e-6), n
                assert np.isclose(np.linalg.norm(to_quat(M)), 1, atol=1e-5)
            if prev is not None:  # no pops: joints never jump further than a fast, natural gesture
                for n in P:
                    limit = {"foot": 0.105, "fing": 0.100, "thum": 0.090, "hand": 0.080, "fore": 0.055, "shin": 0.065}.get(n[:4], 0.035)
                    assert np.linalg.norm(P[n] - prev[n]) < limit, (s["id"], n, i)
            prev = P


def test_blink_closes_and_reopens():
    v = [C.normalise_face(C.blink(t, [1.0]))["face:lid:blink"] for t in np.linspace(0.9, 1.3, 80)]
    assert max(v) > 0.95 and v[0] == 0 and v[-1] == 0


def test_speech_overrides_smile():
    ch = C.normalise_face({"face:mouth:smile": 1.0, "face:mouth:vis_aa": 1.0})
    assert ch["face:mouth:vis_aa"] > ch["face:mouth:smile"]


@pytest.mark.parametrize("name", C.EMOTIONS)
def test_emotions_only_use_known_face_keys(name):
    from studio.character_engine import face

    known = {f"face:mouth:{k}" for k in face.MOUTHS} | {f"face:lid:{k}" for k in face.UPPER} | {f"face:brow:{k}" for k in face.BROWS}
    assert {k for k in C.EMOTIONS[name] if k.startswith("face:")} <= known


def test_holds_are_not_loops():
    """Idle motion must not repeat exactly."""
    p = Performance({"character": "demo_boy", "at": [0, 0]}, 20, 1)
    a = [p.at(t)["head"] for t in np.linspace(0, 3.1, 30)]
    b = [p.at(t + 3.1)["head"] for t in np.linspace(0, 3.1, 30)]
    assert np.abs(np.array(a) - np.array(b)).max() > 0.01


def test_thinking_hand_reaches_the_chin():
    p = Performance({"character": "demo_boy", "at": [1, 2], "facing": 40, "actions": [{"clip": "think", "start": 0, "end": 3}]}, 3, 0)
    _, G, P = Pose().solve(p.at(1.5))
    chin = P["head"] + G["head"] @ np.array([0, -0.115, 0.01])
    assert np.linalg.norm(P["fingers.R"] - chin) < 0.10
