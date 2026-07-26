import csv
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "compare-image-structure-reference.py"


def write_ppm(path, pixels):
    path.write_bytes(b"P6\n4 4\n255\n" + bytes(channel for pixel in pixels for channel in pixel))


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "ffmpeg and ffprobe are required by the structure comparison CLI")
class StructureCliIntegrationTests(unittest.TestCase):
    def test_cli_writes_structure_metrics_and_repairs(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary); frames = root / "frames"; output = root / "output"; frames.mkdir()
            reference = [(0, 0, 0)] * 8 + [(255, 255, 255)] * 8
            generated = [(255, 255, 255)] * 8 + [(0, 0, 0)] * 8
            write_ppm(root / "reference.png", reference)
            write_ppm(frames / "product_view_0000.png", generated)
            completed = subprocess.run([sys.executable, str(SCRIPT), str(root / "reference.png"), str(frames), str(output)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=False)
            self.assertEqual(0, completed.returncode, completed.stderr)
            with (output / "reference-structure-comparison.csv").open(newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual("product_view_0000", rows[0]["frame"])
            self.assertLess(float(rows[0]["luminance_correlation"]), 0.0)
            self.assertTrue((output / "reference-structure-repair-plan.json").is_file())


if __name__ == "__main__":
    unittest.main()
