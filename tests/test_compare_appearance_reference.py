import importlib.util
import pathlib
import unittest


SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "compare-appearance-reference.py"
SPEC = importlib.util.spec_from_file_location("appearance_critic", SCRIPT)
critic = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(critic)


class AppearanceComparisonTests(unittest.TestCase):
    def test_metrics_measure_luminance_and_color_drift(self):
        result = critic.metrics(bytes([100, 100, 100]), bytes([125, 75, 100]))
        self.assertAlmostEqual(50 / (3 * 255), result["mean_absolute_rgb_error"])
        self.assertAlmostEqual(25 * (0.2126 - 0.7152) / 255, result["mean_luminance_delta"], places=6)
        self.assertAlmostEqual(25 / 255, result["mean_red_delta"])
        self.assertAlmostEqual(-25 / 255, result["mean_green_delta"])

    def test_recommendations_include_lighting_and_color_corrections(self):
        rows = [{"frame": "0000", "mean_absolute_rgb_error": 0.2, "mean_red_delta": 0.2, "mean_green_delta": 0.0, "mean_blue_delta": -0.1, "mean_luminance_delta": 0.12}]
        codes = [item["code"] for item in critic.recommendations(rows)]
        self.assertIn("APPEARANCE_LUMINANCE_DRIFT", codes)
        self.assertIn("APPEARANCE_COLOR_BALANCE_DRIFT", codes)

    def test_configured_thresholds_control_repair_sensitivity(self):
        rows = [{"frame": "0000", "mean_absolute_rgb_error": 0.1, "mean_red_delta": 0.03, "mean_green_delta": 0.0, "mean_blue_delta": 0.0, "mean_luminance_delta": 0.03}]
        self.assertEqual([], critic.recommendations(rows, luminance_threshold=0.05, color_balance_threshold=0.05))
        repairs = critic.recommendations(rows, luminance_threshold=0.02, color_balance_threshold=0.02)
        self.assertEqual({"APPEARANCE_LUMINANCE_DRIFT", "APPEARANCE_COLOR_BALANCE_DRIFT"}, {item["code"] for item in repairs})


if __name__ == "__main__":
    unittest.main()
