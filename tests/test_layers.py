"""Layered drawing, sharing work between machines, and endings."""
import copy

import numpy as np
import pytest

from studio.character_engine import body
from studio.paths import REPO
from studio.quality_engine import checks as Q
from studio.render_engine import layers as L
from studio.storyboard_engine.loader import load
from studio.subtitle_engine import ass


def _frames():
    a = np.full((384, 216, 3), 90, np.uint8)
    b = a.copy()
    b[40:70, 20:50] = 200
    b[300:340, 150:190] = 10
    return a, b


def test_boxes_cover_everything_that_moved():
    a, b = _frames()
    m = L.changed(a, b)
    B = L.boxes([m])
    seen = np.zeros(m.shape, bool)
    for x0, y0, x1, y1 in B:
        seen[round(y0 * 384):round(y1 * 384), round(x0 * 216):round(x1 * 216)] = True
    assert len(B) == 2 and not (m.astype(bool) & ~seen).any()
    assert sum((q[2] - q[0]) * (q[3] - q[1]) for q in B) < 0.15


def test_nothing_moved_needs_no_drawing():
    a, _ = _frames()
    assert L.boxes([L.changed(a, a)]) == []


def test_paste_changes_only_its_area_and_has_no_hard_edge():
    a, b = _frames()
    out = L.paste(a, b[30:80, 10:60], (10 / 216, 30 / 384, 60 / 216, 80 / 384))
    assert (out[41:69, 21:49] == 200).all() and (out[100:] == a[100:]).all()
    flat = L.paste(a, np.full((60, 60, 3), 94, np.uint8), (0.3, 0.3, 0.3 + 60 / 216, 0.3 + 60 / 384))
    assert np.abs(np.diff(flat[..., 0].astype(int), axis=1)).max() <= 3


def test_camera_move_is_smooth_and_never_shows_the_edge():
    rng = np.random.default_rng(0)
    img = np.repeat(np.repeat(rng.integers(40, 220, (48, 27, 3), np.uint8), 8, 0), 8, 1)
    prev = None
    for i in range(48):
        f = L.move(img, "environment", i / 24, 2.0, seed=3)
        assert f.shape == img.shape
        if prev is not None:
            assert not np.array_equal(f, prev)  # a held drawing must not look frozen
        prev = f


def test_drawings_are_held_for_two_frames():
    assert [L.drawing_of(i, 5) for i in range(5)] == [0, 0, 2, 2, 4]


@pytest.mark.parametrize("n", [1, 3, 16])
def test_shares_cover_every_frame_once(n):
    costs = [1.0] * 50 + [0.3] * 120 + [1.0] * 7
    got = [i for a, b in L.even_split(costs, n) for i in range(a, b)]
    assert got == list(range(177))


def test_sculpted_parts_are_reused_exactly(tmp_path, monkeypatch):
    monkeypatch.setenv("NP_PRIVATE_DIR", str(tmp_path))
    spec = {"wardrobe": {"hair": {"style": "cropped", "seed": 3}}}
    small = {"head": body.make_tilak(), "pocket": body.make_pocket()}
    calls = []
    monkeypatch.setattr(body, "sculpt_parts", lambda s: calls.append(1) or small)
    a, b = body.build_parts(spec), body.build_parts(spec)
    assert len(calls) == 1 and a.keys() == b.keys()
    assert np.array_equal(a["pocket"]["verts"], b["pocket"]["verts"]) and b["head"]["rigid"] == "head"
    assert [tuple(x) for x in b["pocket"]["bones"]] == a["pocket"]["bones"] and np.array_equal(a["pocket"]["uv"][0], b["pocket"]["uv"][0])


def _real():
    ep = copy.deepcopy(load(REPO / "examples/episodes/demo_kite.yaml", public=True))
    ep["source"] = {"kind": "personal_memory", "memory_ref": "x", "facts_confirmed": True}
    return ep


def test_a_real_episode_must_end_on_a_question():
    ep = _real()
    bad = {c["check"] for c in Q.ending_checks(ep) if c["status"] == "fail"}
    assert bad == {"cliffhanger", "end_screen"}
    ep["cliffhanger"] = {"question": {"te": "తర్వాత?"}, "leads_to": "next"}
    ep["shots"][-1]["end_card"] = {"question": "తర్వాత?", "youtube": "సబ్‌స్క్రైబ్", "instagram": "ఫాలో"}
    assert all(c["status"] == "pass" for c in Q.ending_checks(ep))
    ep["id"] = "ep05"
    assert all(c["status"] == "pass" for c in Q.ending_checks(ep, {"ep06": {**ep, "id": "ep06"}}))  # a later episode asks nothing of this one
    late = Q.ending_checks(ep, {"ep04": {**ep, "id": "ep04"}})
    assert [c["check"] for c in late if c["status"] == "fail"] == ["answers_last_question"]


def test_each_platform_gets_its_own_last_line(tmp_path):
    ep = _real()
    ep["shots"][-1]["end_card"] = {"question": "తర్వాత?", "youtube": "సబ్‌స్క్రైబ్", "instagram": "ఫాలో"}
    for p, yes, no in (("youtube", "సబ్‌స్క్రైబ్", "ఫాలో"), ("instagram", "ఫాలో", "సబ్‌స్క్రైబ్")):
        ass.write(None, tmp_path / "x.ass", (), ass.end_cards(ep, p))
        t = (tmp_path / "x.ass").read_text("utf-8")
        assert yes in t and no not in t
