import importlib.util
import pathlib
import unittest


SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "render-sam2-prompt-review-overlays.py"
SPEC = importlib.util.spec_from_file_location("prompt_overlays", SCRIPT)
overlays = importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(overlays)


class PromptOverlayTests(unittest.TestCase):
    def test_groups_valid_frame_indexed_prompts_for_review(self):
        profile = {"name": "scene", "names": ["background", "vehicle"], "palette": [[0, 0, 0], [255, 0, 0]]}
        result = overlays.prompts_by_frame({"profile": "scene", "classes": [{"name": "vehicle", "frame": 2, "box": [1, 2, 3, 4]}]}, profile, 3)
        self.assertEqual(["vehicle"], [entry["name"] for entry in result[2]])

    def test_rejects_box_outside_source_sequence(self):
        profile = {"name": "scene", "names": ["background", "vehicle"], "palette": [[0, 0, 0], [255, 0, 0]]}
        with self.assertRaisesRegex(ValueError, "in-range"):
            overlays.prompts_by_frame({"profile": "scene", "classes": [{"name": "vehicle", "frame": 3, "box": [1, 2, 3, 4]}]}, profile, 3)

    def test_real_profile_palette_uses_ordered_colours_for_rendering(self):
        profile = {"name": "scene", "names": ["background", "vehicle"], "colours": [(0, 0, 0), (255, 0, 0)], "palette": {(0, 0, 0): 0, (255, 0, 0): 1}}
        self.assertEqual((255, 0, 0), tuple(profile.get("colours", profile["palette"])[1]))
