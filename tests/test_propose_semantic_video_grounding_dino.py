import importlib.util
import pathlib
import unittest


SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "propose-semantic-video-grounding-dino.py"
SPEC = importlib.util.spec_from_file_location("grounding_video", SCRIPT)
video = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(video)


class GroundingVideoProposalTests(unittest.TestCase):
    def test_trace_evidence_contract_is_reproducible_from_profile_configuration(self):
        contract = video.detector_evidence({"detector_review": {"expected_classes": ["vehicle"], "minimum_score": .35, "query_mode": "combined", "query_aliases": {}, "duplicate_box_iou": .85}}, [])
        self.assertEqual("combined", contract["query_mode"])
        self.assertEqual({}, contract["query_aliases"])

    def test_box_iou_and_transition_measure_coherent_object_motion(self):
        before = [{"name": "vehicle", "box": [0, 0, 2, 2]}]
        after = [{"name": "vehicle", "box": [1, 0, 3, 2]}]
        row = video.transition_metrics(before, after, ["vehicle"], 5, 3)[0]
        self.assertAlmostEqual(1 / 3, row["box_iou"])
        self.assertAlmostEqual(1 / (20 ** .5), row["centroid_step"])
        self.assertEqual(1.0, row["area_ratio"])

    def test_transition_marks_class_disappearance_without_fake_motion(self):
        row = video.transition_metrics([{"name": "product", "box": [0, 0, 2, 2]}], [], ["product"], 3, 3)[0]
        self.assertTrue(row["detected_before"])
        self.assertFalse(row["detected_after"])
        self.assertIsNone(row["centroid_step"])

    def test_evidence_dropout_runs_group_only_consecutive_weak_expected_classes(self):
        frames = [
            {"frame": 0, "detector_review": {"evidence": [{"name": "product", "meets_minimum_score": True}, {"name": "support", "meets_minimum_score": False}]}},
            {"frame": 1, "detector_review": {"evidence": [{"name": "product", "meets_minimum_score": False}, {"name": "support", "meets_minimum_score": False}]}},
            {"frame": 2, "detector_review": {"evidence": [{"name": "product", "meets_minimum_score": True}, {"name": "support", "meets_minimum_score": False}]}},
        ]
        self.assertEqual([
            {"class": "support", "from_frame": 0, "to_frame": 2, "frame_count": 3},
            {"class": "product", "from_frame": 1, "to_frame": 1, "frame_count": 1},
        ], video.evidence_dropout_runs(frames, ["product", "support"]))


if __name__ == "__main__":
    unittest.main()
