import importlib.util
import pathlib
import unittest


SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "audit-model-segmentation-evidence.py"
SPEC = importlib.util.spec_from_file_location("segmentation_audit", SCRIPT)
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)


PROFILE = {"name": "interior", "detector_review": {"expected_classes": ["chair", "plant"]}}


class ModelSegmentationEvidenceAuditTests(unittest.TestCase):
    def test_audit_keeps_detector_absence_and_exploratory_prompts_as_review_tasks(self):
        proposal = {"profile": "interior", "detector_review": {"evidence": [{"name": "chair", "detected": True, "detector_score": .9, "meets_minimum_score": True}, {"name": "plant", "detected": False, "detector_score": None, "meets_minimum_score": False}]}}
        review = {"profile": "interior", "classes": [{"name": "chair", "prompted": True, "pixels": 20, "coverage": .2, "sam2_score": .9}, {"name": "plant", "prompted": False, "pixels": 0, "coverage": 0}]}
        result = audit.audit(proposal, review, {"automatic_proposals_used": True, "source": "fixture.jpg"}, PROFILE)
        self.assertEqual(["EXPLORATORY_PROPOSALS_USED", "DETECTOR_EVIDENCE_WEAK_OR_MISSING"], [item["code"] for item in result["recommendations"]])
        self.assertEqual("plant", result["recommendations"][1]["target"])

    def test_audit_flags_prompted_empty_or_low_confidence_masks_without_mutating_prompts(self):
        proposal = {"profile": "interior", "detector_review": {"evidence": [{"name": "chair", "detected": True, "detector_score": .9, "meets_minimum_score": True}, {"name": "plant", "detected": True, "detector_score": .8, "meets_minimum_score": True}]}}
        review = {"profile": "interior", "classes": [{"name": "chair", "prompted": True, "pixels": 20, "coverage": .2, "sam2_score": .5}, {"name": "plant", "prompted": True, "pixels": 0, "coverage": 0, "sam2_score": .9}]}
        result = audit.audit(proposal, review, {"automatic_proposals_used": False}, PROFILE, .7)
        self.assertEqual(["PROMPTED_CLASS_EMPTY_MASK", "SAM2_MASK_SCORE_LOW"], [item["code"] for item in result["recommendations"]])

    def test_profile_mismatch_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "profiles"):
            audit.audit({"profile": "other"}, {"profile": "interior"}, {}, PROFILE)


if __name__ == "__main__":
    unittest.main()
