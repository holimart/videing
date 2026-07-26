import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "analyze-semantic-video.py"


def write_ppm(path, width, height, pixels):
    """Portable RGB fixture; ffmpeg/ffprobe identify it by content despite .png suffix."""
    path.write_bytes(f"P6\n{width} {height}\n255\n".encode("ascii") + bytes(channel for pixel in pixels for channel in pixel))


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "ffmpeg/ffprobe are required by the semantic temporal CLI")
class SemanticTemporalCliIntegrationTests(unittest.TestCase):
    def test_cli_reports_sequence_level_focus_absence_from_real_mask_files(self):
        palette = {"background": (0, 0, 0), "subject": (255, 0, 0), "context": (0, 255, 0)}
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            masks = root / "masks"; output = root / "output"
            masks.mkdir()
            # The subject appears only in the first of three frames: this must
            # trip the profile's 10% sequence-level absence allowance.
            write_ppm(masks / "semantic_0000.png", 3, 1, [palette["subject"], palette["context"], palette["background"]])
            write_ppm(masks / "semantic_0001.png", 3, 1, [palette["background"], palette["context"], palette["background"]])
            write_ppm(masks / "semantic_0002.png", 3, 1, [palette["background"], palette["context"], palette["background"]])
            completed = subprocess.run([sys.executable, str(SCRIPT), str(masks), str(output)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=False)
            self.assertEqual(0, completed.returncode, completed.stderr)
            report = (output / "semantic-temporal-quality.md").read_text(encoding="utf-8")
            self.assertIn("FOCUS_ABSENT_FRACTION_HIGH", report)
            self.assertIn("Focus absent fraction: 66.67%", report)

    def test_cli_reports_context_class_diversity_from_real_mask_files(self):
        palette = {"background": (0, 0, 0), "subject": (255, 0, 0), "wall": (255, 255, 0)}
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            masks = root / "masks"; output = root / "output"
            masks.mkdir()
            # Each frame has ample context area, but only one non-focus class;
            # it must fail the standard two-class environment contract.
            pixels = [palette["subject"], palette["wall"], palette["wall"], palette["background"]]
            write_ppm(masks / "semantic_0000.png", 4, 1, pixels)
            write_ppm(masks / "semantic_0001.png", 4, 1, pixels)
            completed = subprocess.run([sys.executable, str(SCRIPT), str(masks), str(output)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=False)
            self.assertEqual(0, completed.returncode, completed.stderr)
            report = (output / "semantic-temporal-quality.md").read_text(encoding="utf-8")
            self.assertIn("FOCUS_CONTEXT_CLASS_DIVERSITY_LOW", report)
            self.assertIn("Context class-count range: 1–1", report)

    def test_cli_reports_focus_speed_pop_from_real_mask_files(self):
        palette = {"background": (0, 0, 0), "subject": (255, 0, 0), "wall": (255, 255, 0), "table": (0, 255, 0)}

        def frame(subject_left):
            pixels = []
            for y in range(3):
                for x in range(8):
                    if subject_left <= x < subject_left + 2 and y in (1, 2):
                        pixels.append(palette["subject"])
                    elif y == 0 and x < 4:
                        pixels.append(palette["wall"])
                    elif y == 0:
                        pixels.append(palette["table"])
                    else:
                        pixels.append(palette["background"])
            return pixels

        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            masks = root / "masks"; output = root / "output"
            masks.mkdir()
            # The first movement is small; the second is a much larger jump.
            # Every individual step remains under the standard 30% diagonal
            # limit, but their 27% speed difference must trip the 20% change
            # limit.
            for index, left in enumerate((1, 2, 5)):
                write_ppm(masks / f"semantic_{index:04d}.png", 8, 3, frame(left))
            completed = subprocess.run([sys.executable, str(SCRIPT), str(masks), str(output)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=False)
            self.assertEqual(0, completed.returncode, completed.stderr)
            report = (output / "semantic-temporal-quality.md").read_text(encoding="utf-8")
            self.assertIn("FOCUS_TEMPORAL_SPEED_CHANGE_HIGH", report)
            self.assertIn("Focus speed-change range:", report)
            plan = json.loads((output / "semantic-temporal-repair-plan.json").read_text(encoding="utf-8"))
            self.assertTrue(any(item["code"] == "FOCUS_TEMPORAL_SPEED_CHANGE_HIGH" for item in plan["recommendations"]))

    def test_cli_reports_declared_focus_travel_missing_from_real_mask_files(self):
        palette = {"background": (0, 0, 0), "subject": (255, 0, 0), "wall": (255, 255, 0), "table": (0, 255, 0)}

        def static_frame():
            return [palette["subject"] if 2 <= x < 4 and y in (1, 2) else palette["wall"] if y == 0 and x < 4 else palette["table"] if y == 0 else palette["background"] for y in range(3) for x in range(8)]

        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            masks = root / "masks"; output = root / "output"
            masks.mkdir()
            for index in range(3):
                write_ppm(masks / f"semantic_{index:04d}.png", 8, 3, static_frame())
            profile = json.loads((ROOT / "configs" / "semantic-profiles" / "scene-composition.json").read_text(encoding="utf-8"))
            profile["name"] = "moving-fixture"
            profile["temporal"]["min_focus_screen_path_length"] = .10
            profile_path = root / "moving-profile.json"
            profile_path.write_text(json.dumps(profile), encoding="utf-8")
            completed = subprocess.run([sys.executable, str(SCRIPT), str(masks), str(output), "--profile", str(profile_path)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=False)
            self.assertEqual(0, completed.returncode, completed.stderr)
            report = (output / "semantic-temporal-quality.md").read_text(encoding="utf-8")
            self.assertIn("FOCUS_SCREEN_PATH_LENGTH_LOW", report)
            self.assertIn("Focus screen path length: 0.00%", report)
            plan = json.loads((output / "semantic-temporal-repair-plan.json").read_text(encoding="utf-8"))
            self.assertTrue(any(item["code"] == "FOCUS_SCREEN_PATH_LENGTH_LOW" and item["frame"] == "sequence" for item in plan["recommendations"]))

    def test_cli_static_profile_does_not_invent_a_focus_travel_requirement(self):
        palette = {"background": (0, 0, 0), "subject": (255, 0, 0), "wall": (255, 255, 0), "table": (0, 255, 0)}
        pixels = [palette["subject"] if 2 <= x < 4 and y in (1, 2) else palette["wall"] if y == 0 and x < 4 else palette["table"] if y == 0 else palette["background"] for y in range(3) for x in range(8)]
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            masks = root / "masks"; output = root / "output"
            masks.mkdir()
            for index in range(3):
                write_ppm(masks / f"semantic_{index:04d}.png", 8, 3, pixels)
            completed = subprocess.run([sys.executable, str(SCRIPT), str(masks), str(output)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=False)
            self.assertEqual(0, completed.returncode, completed.stderr)
            report = (output / "semantic-temporal-quality.md").read_text(encoding="utf-8")
            self.assertNotIn("FOCUS_SCREEN_PATH_LENGTH_LOW", report)


if __name__ == "__main__":
    unittest.main()
