"""The guarding dog and the frightened cat: posture, barks, ears, sprint."""
import numpy as np

from studio.character_engine.pets import CAT, DOG, PetPerformance, bark_burst, ear_shape
from studio.paths import REPO
from studio.scene_engine.lighting import PRESETS
from studio.storyboard_engine.loader import load


def pet(kind, *actions, dur=4):
    return PetPerformance({"kind": kind, "at": [0, 0], "actions": list(actions)}, dur, 3)


def test_barks_are_separate_and_never_snap():
    x = np.array([bark_burst(t) for t in np.arange(0, 3.2, 1 / 24)])
    assert x.max() > 0.8 and (x < 0.02).mean() > 0.4  # the mouth really closes between barks
    fine = np.array([bark_burst(t) for t in np.arange(0, 3.24, 0.002)])
    assert np.abs(np.diff(fine)).max() < 0.08


def test_dog_on_guard_is_still_and_paws_stay_down():
    calm, guard = pet("dog"), pet("dog", {"clip": "alert", "start": -1}, {"clip": "growl", "start": -1})
    swing = lambda p: np.ptp([p.solve(t)[0]["tail2"][1][0] for t in np.arange(0, 4, 1 / 24)])
    assert swing(guard) < 0.5 * swing(calm)
    for g in ("FL2", "HR2"):
        w = np.array([guard.solve(t)[0][g][1] for t in np.arange(0, 4, 1 / 24)])
        assert np.ptp(w, axis=0).max() < 0.004


def test_frightened_cat_sinks_with_flat_ears_and_wide_eyes():
    p = pet("cat", {"clip": "fear", "start": 1})
    a, fa = p.solve(0.5)
    b, fb = p.solve(2.0)
    assert b["chest"][1][2] < 0.75 * a["chest"][1][2] and b["head"][1][2] > 0.02
    assert fb["wide"] > 0.99 and fb["ears"][0] > 0.99 and fa["wide"] == 0


def test_sprint_covers_the_ground_without_jumps():
    p = pet("cat", {"clip": "fear", "start": 0}, {"clip": "dash", "start": 1, "end": 2, "to": [2, 1]}, dur=2)
    h = np.array([p.solve(t)[0]["chest"][1] for t in np.arange(0, 2, 1 / 24)])
    assert np.linalg.norm(h[-1, :2] - (2, 1)) < 0.4 and np.linalg.norm(np.diff(h, axis=0), axis=1).max() < 0.16


def test_only_ears_belong_to_the_ears():
    for kind, J, tip in (("dog", DOG, (.074, -.245, .710)), ("cat", CAT, (.084, -.262, .715))):
        w, _ = ear_shape(kind, np.array([tip, J["nose"], J["chest"], J["head"]]))
        assert w[0] > 0.95 and w[1:].max() == 0


def test_revision_uses_midnight_and_leaves_the_first_cut_alone():
    ep = load(REPO / "episodes/ep02b.yaml")
    assert ep["id"] == "ep02b" and "midnight" in PRESETS and {s["lighting"] for s in ep["shots"]} >= {"midnight", "sunset"}


def test_a_sentence_does_not_leave_its_last_word_alone():
    from studio.subtitle_engine.ass import chunks

    ws = [(w, i * 0.4, i * 0.4 + 0.35) for i, w in enumerate("నా దగ్గర ఖరీదైన బొమ్మలు లేవు.".split())]
    got = [t for t, *_ in chunks(ws)]
    assert " ".join(got) == " ".join(w for w, *_ in ws) and min(len(t.split()) for t in got) >= 2
