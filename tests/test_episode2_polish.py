"""Regression coverage for reusable shot polish; no network or Blender required."""
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np

from studio.animation_engine import clips as C
from studio.animation_engine.performance import Performance
from studio.character_engine.pets import Pet, PetPerformance
from studio.scene_engine.cameras import camera_at
from studio.subtitle_engine import ass, paint


class EpisodePolishTests(unittest.TestCase):
    def test_fixation_is_continuous_and_deterministic(self):
        for t in (0.9, 1.8, 2.7):
            self.assertLess(np.linalg.norm(C.fixation(t - 1e-5, 7) - C.fixation(t + 1e-5, 7)), 1e-5)
        np.testing.assert_array_equal(C.fixation(1.04, 7), C.fixation(1.04, 7))
        self.assertFalse(np.allclose(C.fixation(1.2, 7), C.fixation(1.2, 8)))

    def test_emotional_hold_is_bounded_and_varies(self):
        p = Performance({"character": "demo_boy", "at": [0, 0],
                         "emotions": [{"at": 0, "name": "sad"}]}, 6, 4)
        values = [p.at(t)["face:brow:sad"] for t in np.linspace(0, 6, 60)]
        self.assertGreater(min(values), .80)
        self.assertLessEqual(max(values), 1)
        self.assertGreater(np.ptp(values), .02)

    def test_pet_tail_and_pant_transition_are_continuous(self):
        p = PetPerformance({"kind": "dog", "young": True, "at": [0, 0],
                            "actions": [{"clip": "wag", "start": 2, "end": 5},
                                        {"clip": "pant", "start": 2, "end": 5}]}, 12, 3)
        for t in (2, 2.3, 4.7, 5):
            a, face_a = p.solve(t - 1e-5)
            b, face_b = p.solve(t + 1e-5)
            self.assertLess(np.linalg.norm(a["tail2"][1] - b["tail2"][1]), .001)
            self.assertLess(abs(face_a["mouth"] - face_b["mouth"]), .001)
        self.assertTrue(any(t > 5 for t in p.blinks))
        self.assertTrue(all(0 <= p.solve(t)[1]["blink"] <= 1 for t in np.arange(0, 12, .1)))

    def test_glint_disappears_before_eye_closes_and_returns(self):
        # Run the real pose transform with lightweight stand-ins for Blender objects.
        pet = Pet.__new__(Pet)
        pet.v = np.empty((0, 3))
        pet.names = []
        pet._ears = lambda _: pet.v
        pet.coat = Mock()
        pet.J = {"head": np.zeros(3)}
        pet.perf = Mock(k=1.0, head=1.0)
        eye, glint, lid = (SimpleNamespace() for _ in range(3))
        size = np.array([.005, .0034, .0056])
        pet.parts = [(obj, "head", np.zeros(3), size, role, np.eye(3))
                     for obj, role in ((eye, "eye"), (glint, "glint"), (lid, "lid"))]
        bones = {"head": (np.eye(3), np.zeros(3))}
        with patch.dict(sys.modules, {"mathutils": SimpleNamespace(Matrix=np.array)}):
            for blink, expected in ((0.0, 1.0), (.2, .5), (.4, .001), (1.0, .001), (0.0, 1.0)):
                pet.perf.solve.return_value = (bones, {"blink": blink, "wide": 0.0, "fierce": 0.0, "ears": 0.0})
                pet.pose(0)
                np.testing.assert_allclose(np.diag(glint.matrix_world)[:3], size * expected)
                np.testing.assert_allclose(np.diag(eye.matrix_world)[:3], size * (1, 1, max(1 - blink, .001)))
                np.testing.assert_allclose(np.diag(lid.matrix_world)[:3], size * max(blink, .001))

    def test_tracking_speed_is_constant_through_cuts(self):
        def subject(t):
            return np.array([1.3 * t, -.8 * t, 0.0])

        # Turn off intentional framing movement so only the follow filter is measured.
        for template in ("tracking", "side_tracking"):
            spec = {"template": template, "orbit": 0, "crane": 0, "handheld": 0}
            for dur in (2.0, .08):
                start_pos, start_look, _ = camera_at(spec, 0, dur, subject)
                for t in np.linspace(0, dur, 101):
                    pos, look, _ = camera_at(spec, t, dur, subject)
                    np.testing.assert_allclose(pos - start_pos, subject(t), atol=1e-10)
                    np.testing.assert_allclose(look - start_look, subject(t), atol=1e-10)

    def test_tracking_samples_stay_inside_shot_and_are_repeatable(self):
        def subject(t):
            self.assertTrue(0 <= t <= 2)
            return [t, -t, 0]
        spec = {"template": "tracking"}
        for t in (-.1, 0, 1, 2, 2.1):
            a = camera_at(spec, t, 2, subject)
            b = camera_at(spec, t, 2, subject)
            np.testing.assert_array_equal(a[0], b[0])
            self.assertTrue(np.isfinite(a[0]).all())
        np.testing.assert_array_equal(camera_at(spec, -1, 2, subject)[0], camera_at(spec, 0, 2, subject)[0])

    def test_long_single_word_card_never_raises(self):
        word = "అక్షరమాల" * 10
        self.assertEqual(ass.wrap_card(word), word)

    def test_caption_within_mobile_safe_area(self):
        state = paint.state(1.0, [("అమ్మ మాటల్లో నాకు ఎంతో ప్రేమ ఉంది", 0, 2)], [], [])
        self.assertEqual(state[0][2], .72)
        if not paint.ready():
            self.skipTest("Pillow RAQM unavailable")
        im = paint.paint(state)
        box = im.getchannel("A").getbbox()
        self.assertIsNotNone(box)
        self.assertGreaterEqual(box[0], 75)
        self.assertLessEqual(box[2], 1005)
        self.assertLess(box[3], 1550)


if __name__ == "__main__":
    unittest.main()
