import importlib.util
import pathlib
import unittest


SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "validate-semantic-review.py"
SPEC = importlib.util.spec_from_file_location("semantic_review_validator", SCRIPT)
validator = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(validator)
critic = validator.load_critic()


class SemanticReviewValidationTests(unittest.TestCase):
    def manifest(self, profile, focus_coverage=0.2, subject_score=0.8):
        entries = []
        for name in profile["names"]:
            coverage = focus_coverage if name == "subject" else 0.0
            if name == "background":
                coverage = 1.0 - focus_coverage
            entry = {"name": name, "pixels": int(coverage * 100), "coverage": coverage}
            if name == "subject":
                entry["sam2_score"] = subject_score
            entries.append(entry)
        return {"profile": profile["name"], "dimensions": {"width": 10, "height": 10}, "classes": entries}

    def test_valid_manifest_returns_focus_summary(self):
        profile = critic.load_profile(critic.DEFAULT_PROFILE)
        result = validator.validate_manifest(self.manifest(profile), profile, 0.01, 0.5)
        self.assertEqual("subject", result["focus"])
        self.assertAlmostEqual(0.2, result["focus_coverage"])
        self.assertEqual(1, result["scored_classes"])

    def test_rejects_unusable_focus_or_low_sam_score(self):
        profile = critic.load_profile(critic.DEFAULT_PROFILE)
        with self.assertRaisesRegex(ValueError, "focus class"):
            validator.validate_manifest(self.manifest(profile, focus_coverage=0.0), profile, 0.01, 0.0)
        with self.assertRaisesRegex(ValueError, "SAM 2 score"):
            validator.validate_manifest(self.manifest(profile, subject_score=0.2), profile, 0.01, 0.5)

    def test_rejects_coverage_that_is_not_a_canonical_partition(self):
        profile = critic.load_profile(critic.DEFAULT_PROFILE)
        manifest = self.manifest(profile)
        manifest["classes"][0]["coverage"] = 0.9
        with self.assertRaisesRegex(ValueError, "sum to one"):
            validator.validate_manifest(manifest, profile, 0.01, 0.0)


if __name__ == "__main__":
    unittest.main()
