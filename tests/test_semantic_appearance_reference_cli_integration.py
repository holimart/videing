import csv
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "compare-semantic-appearance-reference.py"


def write_ppm(path, pixels):
    path.write_bytes(b"P6\n2 1\n255\n" + bytes(channel for pixel in pixels for channel in pixel))


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "ffmpeg/ffprobe are required by the semantic appearance CLI")
class SemanticAppearanceReferenceCliTests(unittest.TestCase):
    def test_cli_writes_class_scoped_reference_repairs(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            frames, masks, output = root / "frames", root / "masks", root / "output"
            frames.mkdir(); masks.mkdir()
            reference_image, reference_mask = root / "reference.png", root / "reference-semantic.png"
            # Background remains exact; only the profile focus is too bright/red.
            write_ppm(reference_image, [(20, 20, 20), (40, 40, 40)])
            write_ppm(reference_mask, [(0, 0, 0), (255, 0, 0)])
            write_ppm(frames / "product_shot_0000.png", [(20, 20, 20), (140, 60, 40)])
            write_ppm(masks / "semantic_0000.png", [(0, 0, 0), (255, 0, 0)])
            completed = subprocess.run([sys.executable, str(SCRIPT), str(reference_image), str(reference_mask), str(frames), str(masks), str(output)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=False)
            self.assertEqual(0, completed.returncode, completed.stderr)
            with (output / "semantic-reference-appearance-comparison.csv").open(newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
            subject = next(row for row in rows if row["class"] == "subject")
            self.assertGreater(float(subject["mean_luminance_delta"]), .08)
            plan = json.loads((output / "semantic-reference-appearance-repair-plan.json").read_text(encoding="utf-8"))
            self.assertTrue(any(item["code"] == "CLASS_APPEARANCE_LUMINANCE_DRIFT" and item["target"] == "subject" for item in plan["recommendations"]))


if __name__ == "__main__":
    unittest.main()
