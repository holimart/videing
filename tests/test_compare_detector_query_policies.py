import importlib.util
import pathlib
import unittest


SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "compare-detector-query-policies.py"
SPEC = importlib.util.spec_from_file_location("detector_query_policies", SCRIPT)
policies = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(policies)


class DetectorQueryPolicyTests(unittest.TestCase):
    def test_summary_rewards_visibility_and_iou_but_penalizes_duplicate_classes(self):
        combined = policies.summarize([
            {"detected": True, "segmented": True, "box_iou": .9, "duplicate_box_pairs": 0},
            {"detected": True, "segmented": True, "box_iou": .8, "duplicate_box_pairs": 0},
        ], 2)
        per_class = policies.summarize([
            {"detected": True, "segmented": True, "box_iou": .9, "duplicate_box_pairs": .5},
            {"detected": True, "segmented": True, "box_iou": .8, "duplicate_box_pairs": .5},
        ], 2)
        self.assertAlmostEqual(.925, combined["evidence_score"])
        self.assertLess(per_class["evidence_score"], combined["evidence_score"])

    def test_recommendation_selects_best_evidence_trace_but_remains_review_only(self):
        candidates = [
            {"trace": "per-class.json", "evidence_score": .6, "visibility_agreement": 1.0, "mean_box_iou_when_both_visible": .7, "duplicate_box_pairs": 3},
            {"trace": "combined.json", "evidence_score": .8, "visibility_agreement": 1.0, "mean_box_iou_when_both_visible": .8, "duplicate_box_pairs": 0},
        ]
        result = policies.recommendation(candidates)
        self.assertEqual("combined.json", result["observed"]["recommended_trace"])
        self.assertIn("never mutates a scene", result["action"])


if __name__ == "__main__":
    unittest.main()
