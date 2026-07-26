import importlib.util
import pathlib
import unittest


SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "propose-sam2-prompt-refinements.py"
SPEC = importlib.util.spec_from_file_location("prompt_refinement", SCRIPT)
refinement = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(refinement)


class Sam2PromptRefinementTests(unittest.TestCase):
    def test_detector_only_visible_class_becomes_later_frame_review_candidate(self):
        profile = {"name": "product", "names": ["background", "product", "support"], "background": 0}
        base = {"classes": [{"name": "product", "box": [1, 1, 2, 2], "frame": 0, "z_order": 1}]}
        trace = {"profile": "product", "frames": [{"frame": 1, "classes": [{"name": "support", "box": [2, 3, 9, 10], "detector_score": .7}]}]}
        plan = {"profile": "product", "proposal_trace": "trace.json", "recommendations": [{"code": "DETECTOR_SEGMENTATION_VISIBILITY_DISAGREEMENT", "frame": "0001", "target": "support", "observed": {"detected": True, "segmented": False}}]}
        result = refinement.refine(base, trace, plan, profile)
        candidate = result["added_review_candidates"][0]
        self.assertEqual("support", candidate["name"])
        self.assertEqual(1, candidate["frame"])
        self.assertEqual([2, 3, 9, 10], candidate["box"])

    def test_reviewed_existing_class_frame_is_never_overwritten(self):
        profile = {"name": "product", "names": ["background", "product"], "background": 0}
        base = {"classes": [{"name": "product", "box": [1, 1, 2, 2], "frame": 0, "z_order": 1}]}
        trace = {"profile": "product", "frames": [{"frame": 0, "classes": [{"name": "product", "box": [8, 8, 9, 9]}]}]}
        plan = {"profile": "product", "recommendations": [{"code": "DETECTOR_SEGMENTATION_VISIBILITY_DISAGREEMENT", "frame": "0000", "target": "product", "observed": {"detected": True, "segmented": False}}]}
        self.assertEqual([], refinement.refine(base, trace, plan, profile)["added_review_candidates"])

    def test_refinement_attributes_the_detector_that_supplied_the_trace(self):
        profile = {"name": "product", "names": ["background", "product"], "background": 0}
        base = {"classes": []}
        trace = {"profile": "product", "provenance": {"detector": "OWLv2"}, "frames": [{"frame": 0, "classes": [{"name": "product", "box": [1, 1, 2, 2], "detector_score": .8}]}]}
        plan = {"profile": "product", "recommendations": [{"code": "DETECTOR_SEGMENTATION_VISIBILITY_DISAGREEMENT", "frame": "0000", "target": "product", "observed": {"detected": True, "segmented": False}}]}
        candidate = refinement.refine(base, trace, plan, profile)["added_review_candidates"][0]
        self.assertTrue(candidate["review_reason"].startswith("OWLv2 detected"))

    def test_same_class_can_receive_distinct_later_frame_recovery_prompts(self):
        profile = {"name": "product", "names": ["background", "product"], "background": 0}
        base = {"classes": [{"name": "product", "box": [1, 1, 2, 2], "frame": 0, "z_order": 1}]}
        trace = {"profile": "product", "frames": [{"frame": 2, "classes": [{"name": "product", "box": [3, 3, 5, 5], "detector_score": .7}]}, {"frame": 5, "classes": [{"name": "product", "box": [6, 6, 8, 8], "detector_score": .8}]}]}
        plan = {"profile": "product", "recommendations": [{"code": "DETECTOR_SEGMENTATION_VISIBILITY_DISAGREEMENT", "frame": "0002", "target": "product", "observed": {"detected": True, "segmented": False}}, {"code": "DETECTOR_SEGMENTATION_VISIBILITY_DISAGREEMENT", "frame": "0005", "target": "product", "observed": {"detected": True, "segmented": False}}]}
        candidates = refinement.refine(base, trace, plan, profile)["added_review_candidates"]
        self.assertEqual([2, 5], [candidate["frame"] for candidate in candidates])
        self.assertEqual(["product", "product"], [candidate["name"] for candidate in candidates])

    def test_sustained_disagreement_selects_only_the_strongest_unreviewed_box(self):
        profile = {"name": "product", "names": ["background", "product"], "background": 0}
        base = {"classes": [{"name": "product", "box": [1, 1, 2, 2], "frame": 0, "z_order": 1}]}
        trace = {"profile": "product", "frames": [{"frame": 2, "classes": [{"name": "product", "box": [2, 2, 4, 4], "detector_score": .4}]}, {"frame": 3, "classes": [{"name": "product", "box": [3, 3, 5, 5], "detector_score": .8}]}, {"frame": 4, "classes": [{"name": "product", "box": [4, 4, 6, 6], "detector_score": .7}]}]}
        plan = {"profile": "product", "recommendations": [{"code": "DETECTOR_SEGMENTATION_VISIBILITY_DISAGREEMENT", "frame": "0002", "target": "product", "observed": {"detected": True, "segmented": False}}, {"code": "DETECTOR_SEGMENTATION_VISIBILITY_DISAGREEMENT", "frame": "0003", "target": "product", "observed": {"detected": True, "segmented": False}}, {"code": "DETECTOR_SEGMENTATION_VISIBILITY_DISAGREEMENT", "frame": "0004", "target": "product", "observed": {"detected": True, "segmented": False}}, {"code": "DETECTOR_SEGMENTATION_SUSTAINED_VISIBILITY_DISAGREEMENT", "frame": "0002", "target": "product", "observed": {"detected": True, "segmented": False, "from_frame": "0002", "to_frame": "0004", "frame_count": 3}}]}
        result = refinement.refine(base, trace, plan, profile)
        self.assertEqual([3], [candidate["frame"] for candidate in result["added_review_candidates"]])
        self.assertEqual([{"class": "product", "from_frame": 2, "to_frame": 4}], result["evidence"]["sustained_disagreement_runs"])

    def test_sustained_disagreement_prefers_temporally_consistent_box_over_transient_score_peak(self):
        profile = {"name": "product", "names": ["background", "product"], "background": 0}
        base = {"classes": []}
        trace = {"profile": "product", "frames": [{"frame": 1, "classes": [{"name": "product", "box": [10, 10, 30, 30], "detector_score": .70}]}, {"frame": 2, "classes": [{"name": "product", "box": [11, 10, 31, 30], "detector_score": .72}]}, {"frame": 3, "classes": [{"name": "product", "box": [70, 70, 90, 90], "detector_score": .95}]}]}
        plan = {"profile": "product", "recommendations": [{"code": "DETECTOR_SEGMENTATION_SUSTAINED_VISIBILITY_DISAGREEMENT", "frame": "0001", "target": "product", "observed": {"detected": True, "segmented": False, "from_frame": "0001", "to_frame": "0003", "frame_count": 3}}]}
        candidate = refinement.refine(base, trace, plan, profile)["added_review_candidates"][0]
        self.assertEqual(2, candidate["frame"])
        self.assertGreater(candidate["detector_temporal_box_consistency"], .4)


if __name__ == "__main__":
    unittest.main()
