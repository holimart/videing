import importlib.util
import json
import pathlib
import tempfile
import unittest


SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "segment-reference-with-sam2.py"
SPEC = importlib.util.spec_from_file_location("sam2_adapter", SCRIPT)
adapter = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(adapter)
critic = adapter.load_critic()


class Sam2AdapterTests(unittest.TestCase):
    def test_prompt_names_must_belong_to_profile(self):
        profile = critic.load_profile(critic.DEFAULT_PROFILE)
        with tempfile.TemporaryDirectory() as temporary:
            path = pathlib.Path(temporary) / "prompts.json"
            path.write_text(json.dumps({"classes": [{"name": "not_a_profile_class", "points": [[1, 2, 1]]}]}), encoding="utf-8")
            with self.assertRaises(ValueError):
                adapter.load_prompts(path, profile)

    def test_composition_uses_profile_palette_and_z_order(self):
        profile = critic.load_profile(critic.DEFAULT_PROFILE)
        output = adapter.compose_mask_bytes(2, 1, [
            {"class_index": profile["names"].index("subject"), "z_order": 0, "mask": [[True, True]]},
            {"class_index": profile["names"].index("chair"), "z_order": 1, "mask": [[False, True]]},
        ], profile)
        self.assertEqual(bytes(profile["colours"][profile["names"].index("subject")]), output[:3])
        self.assertEqual(bytes(profile["colours"][profile["names"].index("chair")]), output[3:])

    def test_review_manifest_reports_visible_composed_coverage_and_score(self):
        profile = critic.load_profile(critic.DEFAULT_PROFILE)
        subject = profile["names"].index("subject")
        chair = profile["names"].index("chair")
        predictions = [
            {"class_index": subject, "z_order": 0, "mask": [[True, True]], "score": 0.9},
            {"class_index": chair, "z_order": 1, "mask": [[False, True]]},
        ]
        prompts = [
            {"class_index": subject, "points": [[0, 0, 1]], "box": None, "frame": 0, "z_order": 0},
            {"class_index": chair, "points": [], "box": [1, 0, 1, 0], "frame": 0, "z_order": 1},
        ]
        manifest = adapter.review_manifest(2, 1, adapter.compose_mask_bytes(2, 1, predictions, profile), predictions, prompts, profile)
        entries = {entry["name"]: entry for entry in manifest["classes"]}
        self.assertEqual(1, entries["subject"]["pixels"])
        self.assertEqual(1, entries["chair"]["pixels"])
        self.assertAlmostEqual(0.5, entries["subject"]["coverage"])
        self.assertAlmostEqual(0.9, entries["subject"]["sam2_score"])
        self.assertTrue(entries["chair"]["has_box"])

    def test_review_manifest_attributes_repeated_class_to_nearest_video_prompt(self):
        profile = critic.load_profile(critic.DEFAULT_PROFILE)
        subject = profile["names"].index("subject")
        prompts = [
            {"class_index": subject, "points": [[0, 0, 1]], "box": None, "frame": 1, "z_order": 0},
            {"class_index": subject, "points": [[1, 0, 1]], "box": None, "frame": 5, "z_order": 0},
        ]
        predictions = [{"class_index": subject, "z_order": 0, "mask": [[True]]}]
        manifest = adapter.review_manifest(1, 1, adapter.compose_mask_bytes(1, 1, predictions, profile), predictions, prompts, profile, frame_index=4, eligible_prompt_frames={5})
        subject_entry = next(entry for entry in manifest["classes"] if entry["name"] == "subject")
        self.assertEqual(5, subject_entry["prompt_frame"])
        self.assertEqual([5], subject_entry["prompt_frames"])
        self.assertEqual([1, 5], subject_entry["all_prompt_frames"])


if __name__ == "__main__":
    unittest.main()
