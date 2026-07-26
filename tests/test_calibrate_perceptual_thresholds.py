import csv
import importlib.util
import pathlib
import tempfile
import unittest


SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "calibrate-perceptual-thresholds.py"
SPEC = importlib.util.spec_from_file_location("perceptual_calibration", SCRIPT)
calibration = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(calibration)


class PerceptualCalibrationTests(unittest.TestCase):
    def test_nearest_rank_quantile_and_safety_margin_are_deterministic(self):
        self.assertEqual(.3, calibration.empirical_quantile([.1, .2, .3], .95))
        self.assertAlmostEqual(.36, calibration.suggested_threshold([.1, .2, .3], .95, 1.2, .01))

    def test_calibration_keeps_optional_temporal_threshold_unset_without_transitions(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = pathlib.Path(temporary) / "approved.csv"
            with path.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=["feature_distance", "adjacent_feature_distance", "patch_feature_distance_max"])
                writer.writeheader(); writer.writerow({"feature_distance": ".1", "adjacent_feature_distance": "", "patch_feature_distance_max": ".2"})
            result = calibration.calibrate([path], .95, 1.2, .01)
        self.assertAlmostEqual(.12, result["suggested"]["maximum_feature_distance"])
        self.assertIsNone(result["suggested"]["maximum_adjacent_feature_distance"])
        self.assertAlmostEqual(.24, result["suggested"]["maximum_patch_feature_distance"])

    def test_bad_or_missing_calibration_values_are_rejected(self):
        with self.assertRaises(ValueError):
            calibration.empirical_quantile([float("nan")], .95)
        self.assertEqual(0.0, calibration.parsed_distance("-2e-16"))
        self.assertEqual(-.1, calibration.parsed_distance("-.1"))

    def test_calibration_derives_optional_class_patch_threshold(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            global_path = root / "approved.csv"
            class_path = root / "approved-classes.csv"
            with global_path.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=["feature_distance", "adjacent_feature_distance", "patch_feature_distance_max"])
                writer.writeheader(); writer.writerow({"feature_distance": ".1", "adjacent_feature_distance": "", "patch_feature_distance_max": ".2"})
            with class_path.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=["frame", "class", "matched_patches", "class_patch_feature_distance", "class_adjacent_feature_distance", "class_anchor_feature_distance"])
                writer.writeheader(); writer.writerow({"frame": "0000", "class": "product", "matched_patches": "3", "class_patch_feature_distance": ".1", "class_adjacent_feature_distance": "", "class_anchor_feature_distance": ""}); writer.writerow({"frame": "0001", "class": "product", "matched_patches": "3", "class_patch_feature_distance": ".2", "class_adjacent_feature_distance": ".15", "class_anchor_feature_distance": ".18"})
            result = calibration.calibrate([global_path], .95, 1.2, .01, [class_path])
        self.assertAlmostEqual(.24, result["suggested"]["maximum_class_patch_feature_distance"])
        self.assertEqual(2, result["sample_counts"]["maximum_class_patch_feature_distance"])
        self.assertAlmostEqual(.18, result["suggested"]["maximum_class_adjacent_feature_distance"])
        self.assertAlmostEqual(.216, result["suggested"]["maximum_class_anchor_feature_distance"])


if __name__ == "__main__":
    unittest.main()
