import importlib.util
import json
import pathlib
import tempfile
import unittest


SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "compare-semantic-reference.py"
SPEC = importlib.util.spec_from_file_location("semantic_critic", SCRIPT)
critic = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(critic)


class SemanticProfileTests(unittest.TestCase):
    def test_default_profile_has_named_focus_and_background(self):
        profile = critic.load_profile(critic.DEFAULT_PROFILE)
        self.assertEqual("scene-composition", profile["name"])
        self.assertEqual("subject", profile["names"][profile["focus"]])
        self.assertEqual("background", profile["names"][profile["background"]])

    def test_custom_profile_metrics_are_not_scene_specific(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = pathlib.Path(temporary) / "traffic.json"
            path.write_text(json.dumps({
                "name": "traffic",
                "focus_class": "vehicle",
                "classes": [
                    {"name": "void", "rgb": [0, 0, 0], "background": True},
                    {"name": "vehicle", "rgb": [255, 128, 0]},
                    {"name": "pedestrian", "rgb": [0, 255, 255]},
                ],
            }), encoding="utf-8")
            profile = critic.load_profile(path)
        result = critic.metrics(bytearray([0, 1, 2, 1]), bytearray([0, 1, 1, 1]), 2, 2, profile)
        self.assertAlmostEqual(0.75, result["pixel_agreement"])
        self.assertAlmostEqual(1 / 3, result["macro_iou"])
        self.assertAlmostEqual(2 / 3, result["focus_iou"])
        self.assertAlmostEqual(0.75, result["focus_coverage"])
        self.assertAlmostEqual(1.5, result["focus_area_ratio"])
        self.assertAlmostEqual((10 ** 0.5) / 12, result["focus_centroid_distance"])
        self.assertAlmostEqual(2 / 3, result["ious"][1])
        self.assertEqual(0.0, result["ious"][2])
        self.assertAlmostEqual(0.5, result["reference_class_coverage"][1])
        self.assertAlmostEqual(0.75, result["generated_class_coverage"][1])
        result["frame"] = "0000"
        flattened = critic.csv_row(result, profile)
        self.assertIn("class_vehicle_iou", flattened)
        self.assertAlmostEqual(2 / 3, flattened["class_vehicle_iou"])

    def test_missing_focus_has_no_spatial_measurement(self):
        profile = critic.load_profile(critic.DEFAULT_PROFILE)
        result = critic.metrics(bytearray([0, 1, 0, 0]), bytearray([0, 0, 0, 0]), 2, 2, profile)
        self.assertIsNone(result["focus_centroid_distance"])
        self.assertEqual(0.0, result["focus_area_ratio"])

    def test_component_delta_detects_merged_focus_objects(self):
        profile = critic.load_profile(critic.DEFAULT_PROFILE)
        profile["minimum_component_pixels"] = 1
        result = critic.metrics(bytearray([1, 0, 1, 0, 0, 0]), bytearray([1, 1, 1, 0, 0, 0]), 3, 2, profile)
        self.assertEqual(2, result["reference_focus_components"])
        self.assertEqual(1, result["generated_focus_components"])
        self.assertEqual(-1, result["focus_component_delta"])

    def test_profile_rejects_duplicate_palette_colour(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = pathlib.Path(temporary) / "invalid.json"
            path.write_text(json.dumps({"classes": [
                {"name": "void", "rgb": [0, 0, 0], "background": True},
                {"name": "also_void", "rgb": [0, 0, 0]},
            ]}), encoding="utf-8")
            with self.assertRaises(ValueError):
                critic.load_profile(path)


if __name__ == "__main__":
    unittest.main()
