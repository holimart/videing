import importlib.util
import pathlib
import unittest


SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "aggregate-scene-repair-directives.py"
SPEC = importlib.util.spec_from_file_location("scene_repair_aggregator", SCRIPT)
aggregator = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(aggregator)


class SceneRepairAggregationTests(unittest.TestCase):
    def test_weighted_median_prefers_high_priority_screen_correction(self):
        document = {"profile": "traffic", "directives": [
            {"control": "focus.screen_position", "operation": "add_normalized_screen_offset", "target": "vehicle", "value": {"x": -0.1, "y": 0.0}, "priority": 30, "frame": "0000"},
            {"control": "focus.screen_position", "operation": "add_normalized_screen_offset", "target": "vehicle", "value": {"x": 0.4, "y": 0.2}, "priority": 100, "frame": "0001"},
            {"control": "focus.screen_position", "operation": "add_normalized_screen_offset", "target": "vehicle", "value": {"x": 0.5, "y": 0.3}, "priority": 30, "frame": "0002"},
        ]}
        candidate = aggregator.aggregate(document)["candidates"][0]
        self.assertEqual({"x": 0.4, "y": 0.2}, candidate["value"])
        self.assertEqual(3, candidate["support"])
        self.assertEqual(["0000", "0001", "0002"], candidate["source_frames"])

    def test_numeric_scale_and_non_numeric_controls_are_retained(self):
        document = {"directives": [
            {"control": "focus.visible_scale", "operation": "multiply", "target": "product", "value": 0.8, "priority": 70, "frame": "0000"},
            {"control": "focus.visible_scale", "operation": "multiply", "target": "product", "value": 0.6, "priority": 70, "frame": "0001"},
            {"control": "class.label.visibility", "operation": "increase_match", "target": "label", "value": None, "priority": 60, "frame": "0000"},
        ]}
        candidates = aggregator.aggregate(document)["candidates"]
        self.assertEqual(0.6, candidates[0]["value"])
        self.assertIsNone(candidates[1]["value"])

    def test_rgb_correction_vectors_are_aggregated_without_screen_axis_assumptions(self):
        document = {"directives": [
            {"control": "scene.color_balance", "operation": "add_relative_rgb", "target": "scene_color_balance", "value": {"r": -0.2, "g": 0.1, "b": 0.0}, "priority": 45, "frame": "0000"},
            {"control": "scene.color_balance", "operation": "add_relative_rgb", "target": "scene_color_balance", "value": {"r": -0.1, "g": 0.2, "b": 0.1}, "priority": 45, "frame": "0001"},
        ]}
        candidate = aggregator.aggregate(document)["candidates"][0]
        self.assertEqual({"b": 0.0, "g": 0.1, "r": -0.2}, candidate["value"])


if __name__ == "__main__":
    unittest.main()
