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


def test_a_tucked_sleeper_keeps_both_hands_down():
    from studio.animation_engine.performance import Performance
    from studio.character_engine.skeleton import Pose

    def hands(**more):
        p = Performance({"character": "anil_home", "at": [0, 0], "actions": [{"clip": "lie", "start": -2, "seat": 0.45, **more}]}, 4, 4)
        _, _, P = Pose().solve(p.at(2.0))
        return [P[f"hand.{s}"][2] - P["chest"][2] for s in "LR"]

    assert max(hands()) > 0.1  # the usual sleeper lifts one hand
    assert max(hands(tucked=True)) < 0.05
