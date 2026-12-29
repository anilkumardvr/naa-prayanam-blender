import numpy as np

from studio.character_engine.pets import JOINTS, LEGS, PetPerformance
from studio.paths import REPO
from studio.render_engine import render as R
from studio.storyboard_engine.loader import load

EP = REPO / "episodes/ep01.yaml"


def test_paws_do_not_slide():
    for kind in JOINTS:
        p = PetPerformance({"kind": kind, "at": [0, 0], "actions": [{"clip": "trot", "start": 0, "end": 4, "to": [0, -3]}]}, 4)
        slid = []
        for g in LEGS:
            w = np.array([p.solve(t)[0][f"{g}2"][1] for t in np.arange(1.2, 2.8, 1 / 24)])
            down = w[:, 2] < w[:, 2].min() + 0.004 * p.k
            step = np.linalg.norm(np.diff(w[:, :2], axis=0), axis=1)
            slid += list(step[down[1:] & down[:-1]])
        assert np.median(slid) < 0.012


def test_pets_never_jump_between_frames():
    for s in [s for f in sorted((REPO / "episodes").glob("ep[0-9][0-9].yaml")) for s in load(f)["shots"]]:
        for a in s.get("animals", []):
            p = PetPerformance(a, 0, 3)
            h = np.array([p.solve(t)[0]["head"][1] for t in np.arange(0, s["duration"], 1 / 24)])
            assert np.abs(np.diff(h, axis=0)).max() < (0.22 if a["kind"] == "rat" else 0.16), (s["id"], a["kind"])


def test_parts_cover_every_frame_once_and_ignore_words():
    ep = load(EP)
    before = {x["key"] for x in R.parts(ep, "final")}
    ep["shots"][0]["description"] = "changed"
    ep["shots"][0]["sounds"] = []
    assert {x["key"] for x in R.parts(ep, "final")} == before
    ep["shots"][3]["duration"] += 1
    after = {x["key"] for x in R.parts(ep, "final")}
    changed = {x["shot"] for x in R.parts(ep, "final") if x["key"] not in before}
    assert changed == {ep["shots"][3]["id"]} and len(after) >= len(before)
