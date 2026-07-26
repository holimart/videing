import csv
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "compare-semantic-videos.py"


def write_ppm(path, width, height, pixels):
    """Write a portable RGB fixture; ffmpeg detects it by content despite .png name."""
    path.write_bytes(f"P6\n{width} {height}\n255\n".encode("ascii") + bytes(channel for pixel in pixels for channel in pixel))


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "ffmpeg/ffprobe are required by the semantic comparison CLI")
class SemanticVideoCliIntegrationTests(unittest.TestCase):
    def test_video_comparison_writes_metrics_and_repair_plan_from_real_masks(self):
        palette = {"background": (0, 0, 0), "subject": (255, 0, 0)}
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            reference = root / "reference"
            generated = root / "generated"
            output = root / "output"
            reference.mkdir()
            generated.mkdir()
            # Two 5x5 masks: the generated focus moves right of reference.  Use
            # a 2x2 focus so the fixture clears the standard profile's
            # minimum-component-pixel floor instead of accidentally becoming
            # semantic background during canonicalization.
            for index, subject_x in enumerate((0, 1)):
                pixels = [palette["subject"] if subject_x <= pixel % 5 < subject_x + 2 and 1 <= pixel // 5 < 3 else palette["background"] for pixel in range(25)]
                write_ppm(reference / f"semantic_{index:04d}.png", 5, 5, pixels)
            for index, subject_x in enumerate((1, 2)):
                pixels = [palette["subject"] if subject_x <= pixel % 5 < subject_x + 2 and 1 <= pixel // 5 < 3 else palette["background"] for pixel in range(25)]
                write_ppm(generated / f"semantic_{index:04d}.png", 5, 5, pixels)
            completed = subprocess.run([sys.executable, str(SCRIPT), str(reference), str(generated), str(output), "--analysis-width", "5"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=False)
            self.assertEqual(0, completed.returncode, completed.stderr)
            with (output / "reference-semantic-video-comparison.csv").open(newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(2, len(rows))
            self.assertIn("focus_boundary_f1", rows[0])
            self.assertIn("normalized_time_offset", rows[0])
            self.assertIn("focus_motion_step_error", rows[0])
            plan = json.loads((output / "reference-semantic-video-repair-plan.json").read_text(encoding="utf-8"))
            self.assertEqual("semantic_dtw", plan["alignment"])
            self.assertEqual({"width": 5, "height": 5}, plan["analysis_dimensions"])
            self.assertTrue(any(item["code"] == "FOCUS_CENTROID_DRIFT_HIGH" for item in plan["recommendations"]))
            self.assertTrue((output / "reference-semantic-video-comparison.md").is_file())

    def test_product_profile_drives_real_comparison_and_product_targeted_repair(self):
        """Profiles change both decoded class columns and critic repair targets."""
        palette = {
            "background": (0, 0, 0),
            "product": (255, 0, 0),
            "support": (0, 255, 255),
            "label": (0, 255, 0),
        }

        def product_scene(product_left):
            pixels = []
            for y in range(8):
                for x in range(8):
                    if 2 <= y < 6 and product_left <= x < product_left + 4:
                        pixels.append(palette["product"])
                    elif y == 6:
                        pixels.append(palette["support"])
                    elif y == 1 and 3 <= x < 5:
                        pixels.append(palette["label"])
                    else:
                        pixels.append(palette["background"])
            return pixels

        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            reference = root / "reference"
            generated = root / "generated"
            output = root / "output"
            reference.mkdir()
            generated.mkdir()
            write_ppm(reference / "semantic_0000.png", 8, 8, product_scene(1))
            write_ppm(generated / "semantic_0000.png", 8, 8, product_scene(3))
            profile = ROOT / "configs" / "semantic-profiles" / "product-composition.example.json"
            completed = subprocess.run([
                sys.executable, str(SCRIPT), str(reference), str(generated), str(output), "--profile", str(profile),
            ], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=False)
            self.assertEqual(0, completed.returncode, completed.stderr)
            with (output / "reference-semantic-video-comparison.csv").open(newline="", encoding="utf-8") as handle:
                row = next(csv.DictReader(handle))
            self.assertIn("class_product_iou", row)
            self.assertIn("relation_product_to_label_drift", row)
            self.assertLess(float(row["class_product_iou"]), 1.0)
            plan = json.loads((output / "reference-semantic-video-repair-plan.json").read_text(encoding="utf-8"))
            self.assertEqual("product-composition-example", plan["profile"])
            self.assertTrue(any(item["target"] == "product" for item in plan["recommendations"]))


if __name__ == "__main__":
    unittest.main()
