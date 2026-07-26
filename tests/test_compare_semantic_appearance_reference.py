import importlib.util
import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "compare-semantic-appearance-reference.py"
SPEC = importlib.util.spec_from_file_location("semantic_appearance_reference", SCRIPT)
critic = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(critic)
semantic = critic.load_module("semantic_critic_for_test", "compare-semantic-reference.py")


class SemanticAppearanceReferenceTests(unittest.TestCase):
    def test_metrics_keep_focus_material_drift_separate_from_background(self):
        profile = semantic.load_profile(semantic.DEFAULT_PROFILE)
        labels = bytearray([0, 1])
        reference = bytes([20, 20, 20, 40, 40, 40])
        generated = bytes([20, 20, 20, 140, 60, 40])
        rows = {row["class"]: row for row in critic.metrics(labels, reference, labels, generated, profile)}
        self.assertAlmostEqual(0.0, rows["background"]["mean_absolute_rgb_error"])
        self.assertGreater(rows["subject"]["mean_absolute_rgb_error"], 0.1)

    def test_class_conditioned_repairs_target_only_the_drifting_class(self):
        profile = semantic.load_profile(semantic.DEFAULT_PROFILE)
        rows = [{"frame": "0000", "class": "subject", "reference_pixels": 4, "generated_pixels": 4, "mean_absolute_rgb_error": .2, "mean_red_delta": .2, "mean_green_delta": 0.0, "mean_blue_delta": -.1, "mean_luminance_delta": .12}]
        repairs = critic.recommendations(rows, profile, .08, .08)
        self.assertEqual({"CLASS_APPEARANCE_LUMINANCE_DRIFT", "CLASS_APPEARANCE_COLOR_DRIFT"}, {item["code"] for item in repairs})
        self.assertEqual({"subject"}, {item["target"] for item in repairs})

    def test_texture_contrast_detects_flattened_material_with_matching_mean(self):
        profile = semantic.load_profile(semantic.DEFAULT_PROFILE)
        labels = bytearray([1, 1])
        reference = bytes([0, 0, 0, 200, 200, 200])
        generated = bytes([100, 100, 100, 100, 100, 100])
        row = critic.metrics(labels, reference, labels, generated, profile)[0]
        self.assertAlmostEqual(0.0, row["mean_luminance_delta"])
        self.assertLess(row["luminance_stddev_delta"], -.3)
        repairs = critic.recommendations([{**row, "frame": "0000"}], profile, .08, .08, .08)
        self.assertEqual("CLASS_APPEARANCE_TEXTURE_CONTRAST_DRIFT", repairs[0]["code"])


if __name__ == "__main__":
    unittest.main()
