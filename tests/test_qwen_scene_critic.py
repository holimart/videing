import importlib.util
import json
import pathlib
import tempfile
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("qwen_validator", ROOT / "scripts" / "validate-qwen-scene-critic.py")
VALIDATOR = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(VALIDATOR)


def raw_response(finding):
    document = {
        "packet_id": "example",
        "allowed_frame_ids": [0, 19],
        "coverage": {"reviewed_dimensions": ["geometry"], "unobservable_dimensions": []},
        "findings": [finding],
        "no_finding_checks": [],
        "overall_assessment": "reviewed",
    }
    return {"packet": {"allowed_frame_ids": [0, 19], "frames": []}, "raw_response": json.dumps(document)}


class QwenSceneCriticValidatorTests(unittest.TestCase):
    def test_accepts_grounded_geometry_finding(self):
        result = VALIDATOR.validate(raw_response({
            "id": "chair_wall_overlap", "dimension": "geometry", "status": "observed", "severity": "major",
            "frame_ids": [0], "evidence": "chair leg visibly enters wall", "evidence_regions_norm_xyxy": [[.1, .2, .4, .8]],
            "confidence": .7, "impact": "breaks spatial plausibility", "testable_hypothesis": "inspect bounds", "next_evidence": "semantic_overlay",
        }))
        self.assertEqual("valid", result["status"])

    def test_rejects_hallucinated_frame_id(self):
        with self.assertRaisesRegex(ValueError, "frame IDs"):
            VALIDATOR.validate(raw_response({
                "id": "wrong_id", "dimension": "geometry", "status": "observed", "severity": "major",
                "frame_ids": [5], "evidence": "visible", "evidence_regions_norm_xyxy": [[.1, .2, .4, .8]],
                "confidence": .7, "impact": "bad", "testable_hypothesis": "inspect", "next_evidence": "single_crop",
            }))

    def test_rejects_single_frame_motion_claim(self):
        with self.assertRaisesRegex(ValueError, "temporal"):
            VALIDATOR.validate(raw_response({
                "id": "slide", "dimension": "subject_motion", "status": "observed", "severity": "major",
                "frame_ids": [0], "evidence": "visible", "evidence_regions_norm_xyxy": [[.1, .2, .4, .8]],
                "confidence": .7, "impact": "bad", "testable_hypothesis": "inspect", "next_evidence": "two_frame_pair",
            }))

    def test_rejects_illustrative_placeholder_id(self):
        with self.assertRaisesRegex(ValueError, "placeholder"):
            VALIDATOR.validate(raw_response({
                "id": "actual_issue_slug", "dimension": "geometry", "status": "observed", "severity": "minor",
                "frame_ids": [0], "evidence": "visible", "evidence_regions_norm_xyxy": [[.1, .2, .4, .8]],
                "confidence": .7, "impact": "bad", "testable_hypothesis": "inspect", "next_evidence": "single_crop",
            }))


if __name__ == "__main__":
    unittest.main()
