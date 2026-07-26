import importlib.util
import pathlib
import unittest


SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "compare-open-vocabulary-detector-traces.py"
SPEC = importlib.util.spec_from_file_location("detector_consensus", SCRIPT)
critic = importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(critic)


def trace(classes, frame=0):
    return {"profile": "traffic", "dimensions": {"width": 100, "height": 50}, "frames": [{"frame": frame, "classes": classes}]}


class DetectorConsensusTests(unittest.TestCase):
    def test_matching_boxes_produce_agreement_row(self):
        rows = critic.compare(trace([{"name": "vehicle", "box": [0, 0, 20, 20], "detector_score": .8}]), trace([{"name": "vehicle", "box": [0, 0, 20, 20], "detector_score": .7}]))
        self.assertEqual(1.0, rows[0]["box_iou"])
        self.assertEqual([], critic.recommendations(rows, .5, .15))

    def test_visibility_conflict_becomes_review_only_recommendation(self):
        rows = critic.compare(trace([{"name": "vehicle", "box": [0, 0, 20, 20], "detector_score": .8}]), trace([]))
        recommendation = critic.recommendations(rows, .5, .15)[0]
        self.assertEqual("OPEN_VOCABULARY_DETECTOR_VISIBILITY_DISAGREEMENT", recommendation["code"])
        self.assertIn("not proof", recommendation["action"])

    def test_shifted_boxes_become_box_review_signal(self):
        rows = critic.compare(trace([{"name": "vehicle", "box": [0, 0, 20, 20]}]), trace([{"name": "vehicle", "box": [70, 0, 90, 20]}]))
        self.assertEqual("OPEN_VOCABULARY_DETECTOR_BOX_DISAGREEMENT", critic.recommendations(rows, .5, .15)[0]["code"])

    def test_different_frame_sets_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "frame indexes"):
            critic.compare(trace([], 0), trace([], 1))

    def test_sustained_conflicts_are_collapsed_across_consecutive_frames(self):
        rows = [
            {"frame": "0000", "class": "vehicle", "first_detected": True, "second_detected": False, "box_iou": None, "centroid_distance": None},
            {"frame": "0001", "class": "vehicle", "first_detected": True, "second_detected": False, "box_iou": None, "centroid_distance": None},
            {"frame": "0003", "class": "vehicle", "first_detected": True, "second_detected": False, "box_iou": None, "centroid_distance": None},
        ]
        result = critic.sustained_recommendations(rows, .5, .15)
        self.assertEqual(1, len(result))
        self.assertEqual("OPEN_VOCABULARY_DETECTOR_SUSTAINED_VISIBILITY_DISAGREEMENT", result[0]["code"])
        self.assertEqual({"from_frame": "0000", "to_frame": "0001", "frame_count": 2, "kind": "visibility"}, result[0]["observed"])

    def test_sustained_disagreement_rejects_one_frame_threshold(self):
        with self.assertRaisesRegex(ValueError, "at least two"):
            critic.sustained_recommendations([], .5, .15, 1)

    def test_sustained_disagreement_does_not_bridge_a_reviewed_shot_cut(self):
        rows = [
            {"frame": "0000", "class": "vehicle", "first_detected": True, "second_detected": False, "box_iou": None, "centroid_distance": None},
            {"frame": "0001", "class": "vehicle", "first_detected": True, "second_detected": False, "box_iou": None, "centroid_distance": None},
            {"frame": "0002", "class": "vehicle", "first_detected": True, "second_detected": False, "box_iou": None, "centroid_distance": None},
        ]
        result = critic.sustained_recommendations(rows, .5, .15, 2, {2})
        self.assertEqual(1, len(result))
        self.assertEqual({"from_frame": "0000", "to_frame": "0001", "frame_count": 2, "kind": "visibility"}, result[0]["observed"])
