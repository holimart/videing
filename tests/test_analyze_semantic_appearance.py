import importlib.util
import pathlib
import tempfile
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("semantic_appearance", ROOT / "scripts" / "analyze-semantic-appearance.py")
appearance = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(appearance)
critic = appearance.load_critic()


class SemanticAppearanceTests(unittest.TestCase):
    def test_metrics_detects_luminance_separation(self):
        profile = critic.load_profile(critic.DEFAULT_PROFILE)
        # Background, black subject, white chair/context.
        labels = bytearray([0, 1, 2])
        rgb = bytes([0, 0, 0, 0, 0, 0, 255, 255, 255])
        result = appearance.metrics(labels, rgb, profile)
        self.assertEqual(1, result["subject_pixels"])
        self.assertAlmostEqual(1.0, result["luminance_delta"])
        self.assertGreater(result["mean_color_distance"], profile["temporal"]["min_focus_context_color_distance"])

    def test_metrics_reports_unavailable_without_subject_or_context(self):
        profile = critic.load_profile(critic.DEFAULT_PROFILE)
        missing_subject = appearance.metrics(bytearray([0, 2]), bytes([0, 0, 0, 255, 255, 255]), profile)
        missing_context = appearance.metrics(bytearray([0, 1]), bytes([0, 0, 0, 0, 0, 0]), profile)
        self.assertIsNone(missing_subject["luminance_delta"])
        self.assertIsNone(missing_context["mean_color_distance"])

    def test_low_focus_context_separation_becomes_a_generic_repair(self):
        profile = critic.load_profile(critic.DEFAULT_PROFILE)
        # Focus and visible context have identical flat appearance.
        row = {"frame": "0003", **appearance.metrics(bytearray([1, 2]), bytes([80, 80, 80, 80, 80, 80]), profile)}
        repair = appearance.recommendations([row], profile)[0]
        self.assertEqual("FOCUS_CONTEXT_SEPARATION_LOW", repair["code"])
        self.assertEqual("subject", repair["target"])
        self.assertEqual(0.0, repair["observed"]["luminance_delta"])

    def test_separated_focus_context_needs_no_repair(self):
        profile = critic.load_profile(critic.DEFAULT_PROFILE)
        row = {"frame": "0003", **appearance.metrics(bytearray([1, 2]), bytes([0, 0, 0, 255, 255, 255]), profile)}
        self.assertEqual([], appearance.recommendations([row], profile))

    def test_appearance_steps_marks_only_successive_available_samples(self):
        rows = [{"luminance_delta": 0.1, "mean_color_distance": 0.2}, {"luminance_delta": 0.16, "mean_color_distance": 0.24}, {"luminance_delta": None, "mean_color_distance": None}, {"luminance_delta": 0.3, "mean_color_distance": 0.4}]
        appearance.appearance_steps(rows)
        self.assertIsNone(rows[0]["luminance_delta_step"])
        self.assertAlmostEqual(0.06, rows[1]["luminance_delta_step"])
        self.assertAlmostEqual(0.04, rows[1]["mean_color_distance_step"])
        self.assertIsNone(rows[2]["luminance_delta_step"])
        self.assertIsNone(rows[3]["mean_color_distance_step"])

    def test_material_contrast_flicker_is_distinct_from_focus_context_separation(self):
        profile = critic.load_profile(critic.DEFAULT_PROFILE)
        rows = [{"frame": "0000", "luminance_delta": .5, "mean_color_distance": .5, "subject_luminance_stddev": .0}, {"frame": "0001", "luminance_delta": .5, "mean_color_distance": .5, "subject_luminance_stddev": .2}]
        appearance.appearance_steps(rows)
        repairs = appearance.recommendations(rows, profile)
        self.assertEqual("FOCUS_MATERIAL_CONTRAST_FLICKER", repairs[0]["code"])

    def test_appearance_steps_reset_at_reviewed_shot_boundary(self):
        rows = [{"frame": "0000", "luminance_delta": .5, "mean_color_distance": .5, "subject_luminance_stddev": .0}, {"frame": "0001", "luminance_delta": .5, "mean_color_distance": .5, "subject_luminance_stddev": .2}]
        appearance.appearance_steps(rows, {1})
        self.assertIsNone(rows[1]["subject_luminance_stddev_step"])

    def test_frame_pairing_infers_generic_render_prefix(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            masks = root / "masks"
            frames = root / "frames"
            masks.mkdir()
            frames.mkdir()
            mask = masks / "semantic_0007.png"
            frame = frames / "product_spin_0007.png"
            mask.touch()
            frame.touch()
            self.assertEqual(frame, appearance.frame_for_mask(frames, mask))

    def test_frame_pairing_uses_explicit_template_for_nonstandard_name(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            mask = root / "semantic_0007.png"
            frame = root / "take-0007-final.png"
            mask.touch()
            frame.touch()
            self.assertEqual(frame, appearance.frame_for_mask(root, mask, "take-{frame}-final.png"))

    def test_frame_pairing_rejects_ambiguous_suffix(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            mask = root / "semantic_0007.png"
            mask.touch()
            (root / "first_0007.png").touch()
            (root / "second_0007.png").touch()
            with self.assertRaisesRegex(ValueError, "ambiguous"):
                appearance.frame_for_mask(root, mask)


if __name__ == "__main__":
    unittest.main()
