import importlib.util
import pathlib
import unittest


SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "finalize-sam2-prompt-review.py"
SPEC = importlib.util.spec_from_file_location("prompt_review", SCRIPT)
review = importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(review)


class PromptReviewFinalizationTests(unittest.TestCase):
    def refinement(self):
        return {"profile": "product", "classes": [{"name": "product", "frame": 0}, {"name": "support", "frame": 1}, {"name": "label", "frame": 2}], "added_review_candidates": [{"name": "support", "frame": 1}, {"name": "label", "frame": 2}]}

    def test_explicit_decisions_keep_base_and_only_accepted_candidates(self):
        result = review.finalize(self.refinement(), {("support", 1)}, {("label", 2)})
        self.assertEqual([("product", 0), ("support", 1)], [(item["name"], item["frame"]) for item in result["classes"]])
        self.assertEqual([{"name": "label", "frame": 2}], result["review"]["rejected_candidates"])

    def test_every_candidate_requires_exactly_one_decision(self):
        with self.assertRaisesRegex(ValueError, "every added"):
            review.finalize(self.refinement(), {("support", 1)}, set())

    def test_decision_parser_rejects_ambiguous_syntax(self):
        with self.assertRaisesRegex(ValueError, "class@frame"):
            review.key("plant")
