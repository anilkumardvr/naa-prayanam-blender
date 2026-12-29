"""Regression coverage for reusable shot polish; no network or Blender required."""
import unittest

import numpy as np

from studio.animation_engine import clips as C
from studio.animation_engine.performance import Performance
from studio.character_engine.pets import PetPerformance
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
