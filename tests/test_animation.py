"""The performance is pure maths, so believable motion is tested without rendering."""
import numpy as np
import pytest

from studio.animation_engine import clips as C
from studio.animation_engine.performance import Performance
from studio.character_engine.skeleton import Pose, to_quat, two_bone_ik
from studio.storyboard_engine.loader import load
from studio.paths import REPO

FPS = 24


def contact(a):
    """World position of the part of the sole that carries weight: the ball when the heel is up, the heel when the toes are up."""
    arm = C.BALL if a[3] > 0 else -C.HEEL
    c, s = np.cos(a[3]), np.sin(a[3])
    fwd, up = arm * c - C.ANKLE * s, -arm * s - C.ANKLE * c
    return np.array([*(np.asarray(a[:2]) + np.array([0, -1.0]) * fwd), a[2] + up])


@pytest.mark.parametrize("style", ["", *C.STYLES])
@pytest.mark.parametrize("gait", [C.Walk, C.Run])
def test_planted_feet_do_not_slide(style, gait):
    """Whenever the sole touches the ground, the touching point must stay where it is."""
    w = gait((0, 3.2), (0, 0.05), 0, 5.6 if gait is C.Walk else 1.6, 0.62 if gait is C.Walk else 1.2, {"style": style})
    worst, lowest = 0, 1
    for side in "LR":
        prev = None
        for i in range(int(w.t1 * FPS)):
            a = np.array(w.at(i / FPS)[f"ankle.{side}"], float)
            q = contact(a)
            lowest = min(lowest, q[2])
            same = prev is not None and (a[3] > 0) == (prev[1][3] > 0)
            if same and q[2] < 1e-4 and prev[0][2] < 1e-4:
                worst = max(worst, np.linalg.norm(q[:2] - prev[0][:2]))
            prev = q, a
    assert worst < 0.004 and lowest > -0.002


def test_each_age_moves_differently():
    W = {s: C.Walk((0, 3.2), (0, 0), 0, 5, 0.62, {"style": s}) for s in C.STYLES}
    t = np.linspace(1.5, 3.5, 60)
    bob = {s: np.ptp([w.at(x)["hips_loc"][2] for x in t]) for s, w in W.items()}
    arm = {s: np.ptp([w.at(x)["upper_arm.L"][0] for x in t]) for s, w in W.items()}
    assert bob["playful"] > bob["schoolboy"] > bob["composed"] and arm["playful"] > arm["schoolboy"] > arm["composed"]


def test_companions_are_not_in_step():
    a, b = (C.Walk((0, 3), (0, 0), 0, 5, 0.6, {"phase": p}) for p in (0.1, 0.7))
    x = [(a.at(t)["ankle.L"][1], b.at(t)["ankle.L"][1]) for t in np.linspace(1, 4, 50)]
    assert max(abs(p - q) for p, q in x) > 0.2


@pytest.mark.parametrize("clip", ["laugh", "cry", "sit"])
def test_new_clips_are_smooth(clip):
    p, pose, prev = Performance({"character": "demo_boy", "at": [0, 0], "actions": [{"clip": clip, "start": 0.3, "end": 3.5}]}, 4, 1), Pose(), None
    for i in range(96):
        _, _, P = pose.solve(p.at(i / FPS))
        if prev is not None:
            assert max(np.linalg.norm(P[n] - prev[n]) for n in P) < 0.11
        assert P["foot.L"][2] > 0.06
        prev = P


def test_crying_hands_stay_on_the_eyes():
    p = Performance({"character": "demo_boy", "at": [1, 2], "facing": 60, "actions": [{"clip": "cry", "start": 0, "end": 4}]}, 4, 1)
    for t in (1.2, 1.8, 2.6):
        _, G, P = Pose().solve(p.at(t))
        for s, g in (("L", 1), ("R", -1)):
            eye = P["head"] + G["head"] @ (np.array([g * 0.056, -0.15, 1.083]) - np.array([0, 0.005, 0.95]))
            assert np.linalg.norm(P[f"fingers.{s}"] - eye) < 0.075, (t, s, P[f"fingers.{s}"] - eye)


def test_hair_and_fingers_follow_through():
    p = Performance({"character": "demo_boy", "at": [0, 3], "actions": [{"clip": "walk", "to": [0, 0]}]}, 4, 1, motion={"style": "playful"})
    h = np.array([p.at(t)["hair"] for t in np.linspace(1, 3, 60)])
    assert np.ptp(h, axis=0).max() > 0.01 and np.abs(h).max() < 0.07
    f = p.at(2.0)
    assert abs(f["pinky.L"][1]) > abs(f["index.L"][1])


def test_walk_steps_alternate_and_finish_together():
    w = C.Walk((0, 3), (0, 0), 0, 5, 0.6)
    both_up = sum(all(w.at(t)[f"ankle.{s}"][2] > 0.085 and w.at(t)[f"ankle.{s}"][3] <= 0 for s in "LR") for t in np.linspace(0.5, 4.5, 120))
    assert both_up < 24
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
                    limit = {"foot": 0.105, "fing": 0.100, "thum": 0.090, "inde": 0.110, "midd": 0.110, "ring": 0.110, "pink": 0.110, "hand": 0.080, "fore": 0.055, "shin": 0.070}.get(n[:4], 0.045 if n == "hair" else 0.035)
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


@pytest.mark.parametrize(("style", "stride", "speed"), [("playful", 0.62, 0.85), ("schoolboy", 0.82, 1.1), ("composed", 1.05, 1.1)])
def test_knees_do_not_snap_at_toe_off(style, stride, speed):
    w, pose, prev, vel = C.Walk((0, 5), (0, 0), 0, 5 / speed, stride, {"style": style}), Pose(), None, None
    for i in range(int(5 / speed * FPS)):
        P = pose.solve(w.at(i / FPS))[2]
        k = np.array([P["shin.L"], P["shin.R"]])
        if prev is not None:
            if vel is not None:
                assert np.linalg.norm(k - prev - vel, axis=1).max() < 0.10, i / FPS
            vel = k - prev
        prev = k


def test_turning_round_between_two_walks_takes_time():
    p = Performance({"character": "demo_boy", "at": [0, 3], "actions": [{"clip": "walk", "to": [0, 1], "end": 2.0}, {"clip": "walk", "to": [0, 3], "start": 3.0, "end": 5.0}]}, 5, 1)
    y = np.unwrap([p.at(t)["root"][3] for t in np.linspace(0, 5, 121)])
    assert abs(abs(y[-1] - y[0]) - np.pi) < 0.02 and np.abs(np.diff(y)).max() < 0.42
