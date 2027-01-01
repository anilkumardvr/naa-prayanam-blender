import numpy as np
import pytest

pytest.importorskip("bpy")

from studio.animation_engine.clips import EMOTIONS  # noqa: E402
from studio.scene_engine.props import MEND, make, mend_height  # noqa: E402


def test_the_cloth_is_calm_where_the_tear_is():
    x = np.linspace(-MEND["tear"] * 0.5, MEND["tear"] * 0.5, 20)
    assert np.abs(mend_height(x, np.zeros(20))).max() < 0.008


def test_mending_props_have_parts():
    assert len(make("saree_mend")) == 5
    assert len(make("needle")) == 1


def test_tender_is_a_smile_without_a_frown():
    assert EMOTIONS["tender"]["face:mouth:smile"] > 0.5
    assert "face:brow:angry" not in EMOTIONS["tender"]
