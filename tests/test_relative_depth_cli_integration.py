import csv
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "compare-relative-depth.py"


def write_pgm(path, pixels):
    path.write_bytes(b"P5\n2 2\n255\n" + bytes(pixels))


def write_ppm(path, pixels):
    path.write_bytes(b"P6\n2 2\n255\n" + bytes(channel for pixel in pixels for channel in pixel))


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "ffmpeg/ffprobe are required by the relative-depth CLI")
class RelativeDepthCliIntegrationTests(unittest.TestCase):
    def test_cli_writes_rank_metrics_and_depth_order_repair(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            reference, generated, output = root / "reference.png", root / "generated.png", root / "output"
            write_pgm(reference, [0, 85, 170, 255])
            write_pgm(generated, [0, 255, 85, 170])
            completed = subprocess.run([sys.executable, str(SCRIPT), str(reference), str(generated), str(output), "--minimum-rank-correlation", ".75"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=False)
            self.assertEqual(0, completed.returncode, completed.stderr)
            with (output / "relative-depth-comparison.csv").open(newline="", encoding="utf-8") as handle:
                row = next(csv.DictReader(handle))
            self.assertLess(float(row["relative_depth_rank_correlation"]), .75)
            plan = json.loads((output / "relative-depth-repair-plan.json").read_text(encoding="utf-8"))
            self.assertEqual("DEPTH_ORDER_CORRELATION_LOW", plan["recommendations"][0]["code"])

    def test_cli_filters_depth_to_profile_focus_mask(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            reference, generated, reference_mask, generated_mask, output = root / "reference.png", root / "generated.png", root / "reference-mask.png", root / "generated-mask.png", root / "output"
            write_pgm(reference, [10, 20, 30, 40])
            write_pgm(generated, [40, 20, 30, 10])
            # Only the red subject pixels (indexes 1 and 2) contribute.
            mask_pixels = [(0, 0, 0), (255, 0, 0), (255, 0, 0), (0, 0, 0)]
            write_ppm(reference_mask, mask_pixels)
            write_ppm(generated_mask, mask_pixels)
            completed = subprocess.run([sys.executable, str(SCRIPT), str(reference), str(generated), str(output), "--reference-semantic-mask", str(reference_mask), "--generated-semantic-mask", str(generated_mask), "--minimum-compared-pixels", "2"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=False)
            self.assertEqual(0, completed.returncode, completed.stderr)
            with (output / "relative-depth-comparison.csv").open(newline="", encoding="utf-8") as handle:
                row = next(csv.DictReader(handle))
            self.assertEqual("subject", row["compared_class"])
            self.assertEqual("2", row["compared_pixels"])
            self.assertAlmostEqual(1.0, float(row["relative_depth_rank_correlation"]))


if __name__ == "__main__":
    unittest.main()
