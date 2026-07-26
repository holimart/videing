import importlib.util
import pathlib
import unittest


SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "audit-model-segmentation-video-evidence.py"
SPEC = importlib.util.spec_from_file_location("video_audit", SCRIPT)
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)


PROFILE = {"name": "video", "focus": 1, "names": ["background", "product", "vase"], "detector_review": {"expected_classes": ["product", "vase"]}}


class ModelSegmentationVideoEvidenceAuditTests(unittest.TestCase):
    def test_audit_summarizes_coverage_and_carries_detector_mask_disagreements(self):
        trace = {"profile": "video", "frames": [{"frame": 0, "classes": [{"name": "product", "detector_score": .9}, {"name": "vase", "detector_score": .8}], "detector_review": {"duplicate_box_pairs": [{"classes": ["product", "vase"], "box_iou": .9, "detector_queries": ["bottle", "vase"]}]}}, {"frame": 1, "classes": [{"name": "product", "detector_score": .7}], "detector_review": {"duplicate_box_pairs": [{"classes": ["vase", "product"], "box_iou": .8, "detector_queries": ["vase", "bottle"]}]}}]}
        review = {"profile": "video", "frames": [{"classes": [{"name": "product", "coverage": .2}, {"name": "vase", "coverage": 0}]}, {"classes": [{"name": "product", "coverage": .05}, {"name": "vase", "coverage": 0}]}]}
        agreement = {"profile": "video", "recommendations": [{"code": "DETECTOR_SEGMENTATION_BOX_DISAGREEMENT", "priority": 42, "target": "vase", "frame": "0001"}]}
        result = audit.audit(trace, review, agreement, {"automatic_proposals_used": True, "source": "frames"}, PROFILE, .1)
        product = next(item for item in result["classes"] if item["class"] == "product")
        self.assertEqual(2, product["detected_frames"])
        self.assertEqual(2, product["segmented_frames"])
        self.assertEqual(["EXPLORATORY_PROPOSALS_USED", "EXPECTED_CLASS_NEVER_SEGMENTED", "FOCUS_VIDEO_COVERAGE_LOW", "DETECTOR_CROSS_CLASS_DUPLICATE_BOXES", "DETECTOR_SEGMENTATION_BOX_DISAGREEMENT"], [item["code"] for item in result["recommendations"]])
        self.assertEqual("product/vase", result["recommendations"][-2]["target"])
        self.assertEqual(2, result["duplicate_box_pairs"][0]["occurrences"])
        self.assertEqual("detector_segmentation_agreement", result["recommendations"][-1]["source"])

    def test_profile_mismatch_and_bad_threshold_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "profiles"):
            audit.audit({"profile": "other"}, {"profile": "video"}, {"profile": "video"}, {}, PROFILE)
        with self.assertRaisesRegex(ValueError, "coverage"):
            audit.audit({"profile": "video"}, {"profile": "video"}, {"profile": "video"}, {}, PROFILE, 2)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            audit.audit({"profile": "video"}, {"profile": "video"}, {"profile": "video"}, {}, PROFILE, .1, 0)


if __name__ == "__main__":
    unittest.main()
