import importlib.util
import json
import pathlib
import subprocess
import tempfile
import unittest


SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "detect-video-shot-boundaries.py"
SPEC = importlib.util.spec_from_file_location("shot_boundaries", SCRIPT)
boundaries = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(boundaries)


class ShotBoundaryTests(unittest.TestCase):
    def test_color_distribution_change_flags_hard_cut_but_not_identical_frame(self):
        stable = {"histograms": [[1.0] + [0.0] * 15] * 3, "mean_luminance": .2}
        changed = {"histograms": [[0.0] * 15 + [1.0], [1.0] + [0.0] * 15, [0.0] * 15 + [1.0]], "mean_luminance": .6}
        self.assertEqual(0.0, boundaries.transition_metrics(stable, stable)["histogram_distance"])
        self.assertGreater(boundaries.transition_metrics(stable, changed)["histogram_distance"], .5)

    def test_cli_writes_actionable_boundary_report(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            frames = root / "frames"; frames.mkdir()
            Image.new("RGB", (8, 8), (20, 20, 20)).save(frames / "0000.png")
            Image.new("RGB", (8, 8), (20, 20, 20)).save(frames / "0001.png")
            Image.new("RGB", (8, 8), (240, 20, 20)).save(frames / "0002.png")
            output = root / "boundaries.json"
            subprocess.run(["python3", str(SCRIPT), str(frames), str(output), "--minimum-histogram-distance", ".3"], check=True, capture_output=True, text=True)
            report = json.loads(output.read_text(encoding="utf-8"))
        self.assertEqual(1, len(report["boundaries"]))
        self.assertEqual(1, report["boundaries"][0]["from_frame"])
        self.assertEqual("SHOT_BOUNDARY_DETECTED", report["recommendations"][0]["code"])


if __name__ == "__main__":
    unittest.main()
