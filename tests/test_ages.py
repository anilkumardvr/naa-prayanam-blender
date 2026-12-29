"""Every life stage must keep a sound skeleton, planted feet and working reach."""
import numpy as np
import pytest

from studio.animation_engine.performance import Performance
from studio.character_engine.proportions import Proportions
from studio.character_engine.skeleton import Pose

AGES = {"small": dict(leg=0.9, torso=0.93, neck=0.8, arm=0.92, head=1.03, foot=0.95), "teen": dict(leg=1.22, torso=1.14, arm=1.22, foot=1.14, shoulders=1.06), "adult": dict(leg=1.5, torso=1.36, arm=1.5, hand=1.36, foot=1.34, shoulders=1.32, limb=1.2, head=1.02)}


def test_child_is_unchanged():
    v = np.random.default_rng(0).uniform((-0.2, -0.1, 0), (0.2, 0.1, 1.2), (500, 3))
    p = Proportions()
    for name in ("shirt", "head", "leg_L", "hair"):
        assert np.allclose(p.part(name, v), v, atol=1e-9)


@pytest.mark.parametrize("age", AGES)
def test_walk_and_think_at_every_age(age):
    pr = Proportions(AGES[age])
    pose = Pose(pr.skeleton())
    p = Performance({"character": "demo_boy", "at": [0, 3], "actions": [{"clip": "walk", "start": 0, "end": 4, "to": [0, 0], "stride": 0.62 * pr.leg_k}]}, 4, 1)
    last, ground = {}, 0.075 * pr.p["foot"]
    for i in range(96):
        _, _, P = pose.solve(pr.retarget(p.at(i / 24)))
        for s in "LR":
            f = P[f"foot.{s}"]
            assert f[2] > ground - 0.004
            if s in last and f[2] < ground + 1e-4 and last[s][2] < ground + 1e-4:
                assert np.linalg.norm(f[:2] - last[s][:2]) < 0.006
            last[s] = f
    t = Performance({"character": "demo_boy", "at": [1, 2], "facing": 40, "actions": [{"clip": "think", "start": 0, "end": 3}]}, 3, 0)
    _, G, P = pose.solve(pr.retarget(t.at(1.5)))
    chin = P["head"] + G["head"] @ (np.array([0, -0.115, 0.01]) * pr.hs)
    assert np.linalg.norm(P["fingers.R"] - chin) < 0.13


def test_shirt_side_is_not_mistaken_for_a_sleeve():
    from studio.character_engine.body import cloth_uv

    side, sleeve = cloth_uv(np.array([[0.121, 0.0, 0.55], [0.18, 0.0, 0.77]]))[0][:, 2]
    assert side < 0 < sleeve


def test_unknown_proportion_is_refused():
    with pytest.raises(ValueError):
        Proportions({"legs": 2})
