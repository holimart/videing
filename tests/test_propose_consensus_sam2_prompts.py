import importlib.util
import pathlib
import unittest


SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "propose-consensus-sam2-prompts.py"
SPEC = importlib.util.spec_from_file_location("consensus_prompts", SCRIPT)
prompts = importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(prompts)


class ConsensusPromptTests(unittest.TestCase):
    def test_accepts_overlapping_class_with_midpoint_box_and_conservative_score(self):
        first = {"classes": [{"name": "vehicle", "box": [0, 0, 10, 10], "detector_score": .9, "detector_query": "car"}]}
        second = {"classes": [{"name": "vehicle", "box": [2, 0, 12, 10], "detector_score": .7, "detector_query": "vehicle"}]}
        candidates, rejected = prompts.consensus_candidates(first, second, .5)
        self.assertEqual([], rejected)
        self.assertEqual([1.0, 0.0, 11.0, 10.0], candidates[0]["box"])
        self.assertEqual(.7, candidates[0]["score"])
        self.assertEqual(.666667, candidates[0]["consensus"]["box_iou"])

    def test_rejects_nonoverlapping_or_single_detector_classes(self):
        first = {"classes": [{"name": "vehicle", "box": [0, 0, 10, 10]}, {"name": "road", "box": [0, 0, 10, 10]}]}
        second = {"classes": [{"name": "vehicle", "box": [20, 0, 30, 10]}]}
        candidates, rejected = prompts.consensus_candidates(first, second, .5)
        self.assertEqual([], candidates)
        self.assertEqual(["missing_from_one_detector", "box_iou_below_threshold"], [item["reason"] for item in rejected])

    def test_review_action_never_authorizes_renderer_change(self):
        self.assertIn("does not create a canonical mask", "Consensus boxes are annotation accelerators only. Review each fused box before SAM2; agreement does not create a canonical mask or authorize a renderer change.")
