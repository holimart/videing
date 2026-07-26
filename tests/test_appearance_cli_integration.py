import csv
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "compare-appearance-reference.py"


def write_ppm(path, pixels):
    path.write_bytes(b"P6\n2 1\n255\n" + bytes(channel for pixel in pixels for channel in pixel))


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "ffmpeg/ffprobe are required by the appearance comparison CLI")
class AppearanceCliIntegrationTests(unittest.TestCase):
    def test_cli_writes_rgb_metrics_and_lighting_repair_plan(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            reference = root / "reference.png"
            frames = root / "frames"
            output = root / "output"
            frames.mkdir()
            write_ppm(reference, [(20, 20, 20), (20, 20, 20)])
            write_ppm(frames / "generic_shot_0000.png", [(100, 100, 100), (100, 100, 100)])
            completed = subprocess.run([sys.executable, str(SCRIPT), str(reference), str(frames), str(output)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=False)
            self.assertEqual(0, completed.returncode, completed.stderr)
            with (output / "reference-appearance-comparison.csv").open(newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(1, len(rows))
            self.assertEqual("generic_shot_0000", rows[0]["frame"])
            self.assertGreater(float(rows[0]["mean_luminance_delta"]), 0.08)
            plan = json.loads((output / "reference-appearance-repair-plan.json").read_text(encoding="utf-8"))
            self.assertTrue(any(item["code"] == "APPEARANCE_LUMINANCE_DRIFT" for item in plan["recommendations"]))
            self.assertTrue((output / "reference-appearance-comparison.md").is_file())


if __name__ == "__main__":
    unittest.main()
