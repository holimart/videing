import importlib.util
import pathlib
import unittest


SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "validate-semantic-video-review.py"
SPEC = importlib.util.spec_from_file_location("semantic_video_review_validator", SCRIPT)
validator = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(validator)
image_validator = validator.load_image_review_validator()
critic = image_validator.load_critic()


class SemanticVideoReviewValidationTests(unittest.TestCase):
    def manifest(self, profile, focus_coverages):
        frames = []
        for frame_index, focus_coverage in enumerate(focus_coverages):
            classes = []
            for name in profile["names"]:
                coverage = focus_coverage if name == "subject" else 0.0
                if name == "background":
                    coverage = 1.0 - focus_coverage
                classes.append({"name": name, "pixels": int(coverage * 100), "coverage": coverage})
            frames.append({"profile": profile["name"], "dimensions": {"width": 10, "height": 10}, "classes": classes, "frame": frame_index})
        return {"profile": profile["name"], "source_frame_count": len(frames), "frames": frames}

    def test_allows_late_focus_prompt_and_clean_continuity(self):
        profile = critic.load_profile(critic.DEFAULT_PROFILE)
        result = validator.validate_video_manifest(self.manifest(profile, [0.0, 0.2, 0.3, 0.0]), profile, 0)
        self.assertEqual(1, result["first_visible_frame"])
        self.assertEqual(2, result["last_visible_frame"])
        self.assertEqual(0, result["interior_focus_dropouts"])

    def test_rejects_focus_dropout_between_visible_frames(self):
        profile = critic.load_profile(critic.DEFAULT_PROFILE)
        manifest = self.manifest(profile, [0.2, 0.0, 0.2])
        with self.assertRaisesRegex(ValueError, "propagation dropout"):
            validator.validate_video_manifest(manifest, profile, 0)
        self.assertEqual(1, validator.validate_video_manifest(manifest, profile, 1)["interior_focus_dropouts"])

    def test_rejects_inconsistent_frame_count(self):
        profile = critic.load_profile(critic.DEFAULT_PROFILE)
        manifest = self.manifest(profile, [0.2])
        manifest["source_frame_count"] = 2
        with self.assertRaisesRegex(ValueError, "source_frame_count"):
            validator.validate_video_manifest(manifest, profile, 0)

    def test_accepts_shot_local_prompt_provenance_and_counts_shots(self):
        profile = critic.load_profile(critic.DEFAULT_PROFILE)
        manifest = self.manifest(profile, [.2, .2, .2, .2])
        manifest["shot_boundaries"] = [{"from_frame": 1, "to_frame": 2}]
        for index, frame in enumerate(manifest["frames"]):
            subject = next(entry for entry in frame["classes"] if entry["name"] == "subject")
            prompt_frame = 1 if index < 2 else 3
            subject.update({"prompted": True, "prompt_frame": prompt_frame, "prompt_frames": [prompt_frame], "all_prompt_frames": [1, 3]})
        result = validator.validate_video_manifest(manifest, profile, 0)
        self.assertEqual(2, result["shots"])
        self.assertEqual(1, result["shot_boundaries"])

    def test_rejects_prompt_provenance_crossing_declared_shot_boundary(self):
        profile = critic.load_profile(critic.DEFAULT_PROFILE)
        manifest = self.manifest(profile, [.2, .2, .2, .2])
        manifest["shot_boundaries"] = [{"from_frame": 1, "to_frame": 2}]
        for frame in manifest["frames"]:
            subject = next(entry for entry in frame["classes"] if entry["name"] == "subject")
            subject.update({"prompted": True, "prompt_frame": 1, "prompt_frames": [1], "all_prompt_frames": [1, 3]})
        with self.assertRaisesRegex(ValueError, "outside its declared shot"):
            validator.validate_video_manifest(manifest, profile, 0)


if __name__ == "__main__":
    unittest.main()
