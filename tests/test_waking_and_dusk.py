"""New pieces of the horror revision: a hard red question mark, waking in bed, the railway at dusk."""
from studio.subtitle_engine.paint import STYLE, state


def test_a_lone_question_mark_is_painted_as_the_red_mark():
    kinds = [k[0] for k in state(0.5, (), (("?", None, 0.0, 2.0, 0.42, None),), ())]
    assert kinds == ["mark"] and STYLE["mark"]["fill"] == "#d3121b"


def test_an_ordinary_title_is_still_a_title():
    assert [k[0] for k in state(0.5, (), (("నా ప్రయాణం", None, 0.0, 2.0, 0.2, None),), ())] == ["title"]


def test_the_railway_and_its_light_can_be_used():
    from studio.scene_engine.environments import REGISTRY
    from studio.scene_engine.lighting import PRESETS
    assert "railway_banyan" in REGISTRY and "dusk" in PRESETS


def test_a_tucked_sleeper_keeps_the_arm_down_and_the_old_pose_is_unchanged():
    import numpy as np

    from studio.animation_engine import clips as C

    def pose(**k):
        ch = {n: np.zeros(3) for n in ("hips", "hips_loc", "spine", "chest", "neck", "head")}
        C.lie(ch, 1.0, 0.5, **k)
        return ch

    assert np.allclose(pose()["forearm.R"], [-1.35, 0, 0.55]) and abs(pose(tuck=True)["forearm.R"][0]) < 0.2
