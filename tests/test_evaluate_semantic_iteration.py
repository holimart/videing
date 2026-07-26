import importlib.util
import pathlib
import unittest


SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "evaluate-semantic-iteration.py"
SPEC = importlib.util.spec_from_file_location("semantic_iteration_evaluator", SCRIPT)
evaluator = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(evaluator)


class SemanticIterationEvaluationTests(unittest.TestCase):
    def summary(self, macro, focus, boundary=0.5):
        return evaluator.summarize([{"macro_iou": str(macro), "focus_iou": str(focus), "focus_boundary_f1": str(boundary)}])

    def test_accepts_measurable_improvement(self):
        result = evaluator.decide(self.summary(0.5, 0.5), self.summary(0.6, 0.6), 0.005, 0.01)
        self.assertEqual("accept", result["decision"])
        self.assertEqual("score_improved", result["reason"])

    def test_rejects_focus_regression_even_when_other_metrics_improve(self):
        result = evaluator.decide(self.summary(0.5, 0.8, 0.5), self.summary(0.9, 0.6, 0.9), 0.005, 0.01)
        self.assertEqual("reject", result["decision"])
        self.assertEqual("focus_regression", result["reason"])

    def test_marks_tiny_change_inconclusive(self):
        result = evaluator.decide(self.summary(0.5, 0.5), self.summary(0.501, 0.501), 0.005, 0.01)
        self.assertEqual("inconclusive", result["decision"])

    def test_summary_requires_comparable_core_metrics(self):
        with self.assertRaisesRegex(ValueError, "macro_iou"):
            evaluator.summarize([{"focus_iou": "0.5"}])

    def test_accepts_appearance_improvement_when_semantics_are_stable(self):
        semantic = self.summary(0.5, 0.5)
        previous_appearance = evaluator.summarize_appearance([{"mean_absolute_rgb_error": "0.5"}])
        candidate_appearance = evaluator.summarize_appearance([{"mean_absolute_rgb_error": "0.1"}])
        result = evaluator.decide(semantic, semantic, 0.005, 0.01, previous_appearance, candidate_appearance)
        self.assertEqual("accept", result["decision"])
        self.assertEqual(0.2, result["appearance_weight"])

    def test_rejects_mismatched_appearance_summary_pair(self):
        with self.assertRaisesRegex(ValueError, "provided together"):
            evaluator.decide(self.summary(0.5, 0.5), self.summary(0.5, 0.5), 0.005, 0.01, {"score": 0.5})

    def test_accepts_class_conditioned_appearance_improvement_when_semantics_are_stable(self):
        semantic = self.summary(0.5, 0.5)
        previous_class_appearance = evaluator.summarize_appearance([{"mean_absolute_rgb_error": "0.5"}, {"mean_absolute_rgb_error": "0.3"}])
        candidate_class_appearance = evaluator.summarize_appearance([{"mean_absolute_rgb_error": "0.1"}, {"mean_absolute_rgb_error": "0.1"}])
        result = evaluator.decide(semantic, semantic, 0.005, 0.01, previous_semantic_appearance=previous_class_appearance, candidate_semantic_appearance=candidate_class_appearance)
        self.assertEqual("accept", result["decision"])
        self.assertEqual(0.2, result["semantic_appearance_weight"])

    def test_class_appearance_score_includes_material_detail_contrast_when_available(self):
        semantic = self.summary(0.5, 0.5)
        previous = evaluator.summarize_appearance([{"mean_absolute_rgb_error": "0.1", "luminance_stddev_delta": "-0.6"}])
        candidate = evaluator.summarize_appearance([{"mean_absolute_rgb_error": "0.1", "luminance_stddev_delta": "-0.1"}])
        self.assertEqual(.65, previous["score"])
        self.assertEqual(.9, candidate["score"])
        self.assertEqual("accept", evaluator.decide(semantic, semantic, .005, .01, previous_semantic_appearance=previous, candidate_semantic_appearance=candidate)["decision"])

    def test_splits_visual_weight_between_global_and_class_conditioned_evidence(self):
        semantic = self.summary(0.5, 0.5)
        appearance = evaluator.summarize_appearance([{"mean_absolute_rgb_error": "0.2"}])
        result = evaluator.decide(semantic, semantic, 0.005, 0.01, appearance, appearance, appearance, appearance)
        self.assertEqual(0.1, result["appearance_weight"])
        self.assertEqual(0.1, result["semantic_appearance_weight"])

    def test_accepts_relative_depth_improvement_when_semantics_are_stable(self):
        semantic = self.summary(0.5, 0.5)
        previous_depth = evaluator.summarize_depth([{"relative_depth_rank_correlation": "0.2"}])
        candidate_depth = evaluator.summarize_depth([{"relative_depth_rank_correlation": "0.9"}])
        result = evaluator.decide(semantic, semantic, 0.005, 0.01, previous_depth=previous_depth, candidate_depth=candidate_depth)
        self.assertEqual("accept", result["decision"])
        self.assertEqual(0.2, result["depth_weight"])

    def test_depth_summary_rejects_unavailable_rank_correlation(self):
        with self.assertRaisesRegex(ValueError, "relative_depth_rank_correlation"):
            evaluator.summarize_depth([{"relative_depth_rank_correlation": ""}])

    def test_video_depth_summary_includes_boundary_and_polarity_stability(self):
        summary = evaluator.summarize_depth([
            {"relative_depth_rank_correlation": ".9", "relative_depth_edge_f1": ".8", "depth_polarity_flip": "false"},
            {"relative_depth_rank_correlation": ".9", "relative_depth_edge_f1": ".4", "depth_polarity_flip": "true"},
        ])
        self.assertAlmostEqual(.6, summary["average_relative_depth_edge_f1"])
        self.assertAlmostEqual(.5, summary["depth_polarity_stability"])
        self.assertAlmostEqual((.9 + .6 + .5) / 3, summary["score"])

    def test_depth_candidate_with_better_rank_but_worse_edges_can_be_rejected(self):
        semantic = self.summary(.5, .5)
        previous = evaluator.summarize_depth([{"relative_depth_rank_correlation": ".7", "relative_depth_edge_f1": ".9"}])
        candidate = evaluator.summarize_depth([{"relative_depth_rank_correlation": ".8", "relative_depth_edge_f1": ".1"}])
        result = evaluator.decide(semantic, semantic, .005, .01, previous_depth=previous, candidate_depth=candidate)
        self.assertEqual("reject", result["decision"])

    def test_model_review_trust_requires_matching_source_and_no_warnings(self):
        self.assertTrue(evaluator.trusted_depth_model_review({"recommendations": [], "source_compatibility": {"status": "match"}}))
        self.assertFalse(evaluator.trusted_depth_model_review({"recommendations": [], "source_compatibility": {"status": "unavailable"}}))
        self.assertFalse(evaluator.trusted_depth_model_review({"recommendations": [{"code": "DEPTH_MODEL_DISAGREEMENT"}], "source_compatibility": {"status": "match"}}))

    def test_accepts_structural_improvement_when_semantics_are_stable(self):
        semantic = self.summary(0.5, 0.5)
        previous_structure = evaluator.summarize_structure([{"luminance_correlation": "-0.5", "gradient_correlation": "0", "edge_f1": "0.2"}])
        candidate_structure = evaluator.summarize_structure([{"luminance_correlation": "0.8", "gradient_correlation": "0.8", "edge_f1": "0.8"}])
        result = evaluator.decide(semantic, semantic, 0.005, 0.01, previous_structure=previous_structure, candidate_structure=candidate_structure)
        self.assertEqual("accept", result["decision"])
        self.assertEqual(0.2, result["structure_weight"])


if __name__ == "__main__":
    unittest.main()
