import copy

import pytest

from studio.paths import REPO, inside
from studio.storyboard_engine import loader

DEMO = REPO / "examples/episodes/demo_kite.yaml"


@pytest.fixture
def ep():
    return loader.load(DEMO, public=True)


def test_demo_is_valid_and_frames_are_contiguous(ep):
    tl = loader.timeline(ep)
    assert tl[0][1] == 1
    assert all(a[1] + a[2] == b[1] for a, b in zip(tl, tl[1:]))


def test_all_examples_are_fictional():
    for f in (REPO / "examples/episodes").glob("*.yaml"):
        assert loader.load(f, public=True)["source"]["kind"] == "fictional_demo"


@pytest.mark.parametrize("change,needle", [
    (lambda e: e["shots"][0].update(environment="airport"), "not built yet"),
    (lambda e: e["shots"][0].update(script="import os"), "Additional properties"),
    (lambda e: e["shots"][1].update(id=e["shots"][0]["id"]), "duplicate id"),
    (lambda e: e["shots"][0]["actors"][0].update(character="../../etc/passwd"), "does not match"),
    (lambda e: e["shots"][0]["camera"].update(subject="stranger"), "not in the shot"),
    (lambda e: e["video"].update(width=1920), "1080 was expected"),
    (lambda e: e["shots"][1].update(transition="fade_in"), "start and end"),
])
def test_bad_input_is_rejected(ep, change, needle):
    e = copy.deepcopy(ep)
    change(e)
    assert any(needle in p for p in loader.validate(e)), loader.validate(e)


def test_real_stories_need_confirmed_facts_consent_and_privacy(ep):
    ep["source"] = {"kind": "personal_memory", "open_questions": ["Which year?"]}
    ep["consent"] = [{"person": "Friend", "relationship": "friend", "status": "pending"}]
    p = "\n".join(loader.validate(ep, public=True))
    for needle in ("public_release", "memory_ref", "facts_confirmed", "Which year?", "still pending"):
        assert needle in p


def test_paths_cannot_escape(tmp_path):
    with pytest.raises(ValueError):
        inside("/etc/passwd", REPO)
    with pytest.raises(ValueError):
        inside(REPO / "examples/../../../etc/passwd", REPO)


def test_private_folder_must_be_outside_repo(monkeypatch):
    from studio.paths import private_root

    monkeypatch.setenv("NP_PRIVATE_DIR", str(REPO / "stories"))
    with pytest.raises(ValueError):
        private_root()


def test_owner_can_choose_to_make_a_story_public(ep):
    ep["source"] = {"kind": "personal_memory", "memory_ref": "m", "facts_confirmed": True, "public_release": True}
    assert loader.validate(ep, public=True) == []
