import importlib.util
import pathlib
import unittest


SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "compare-detector-segmentation-video.py"
SPEC = importlib.util.spec_from_file_location("detector_segmentation", SCRIPT)
critic = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(critic)


class DetectorSegmentationAgreementTests(unittest.TestCase):
    def test_agreement_csv_keeps_detector_query_provenance(self):
        self.assertIn("detector_query", critic.CSV_FIELDS)

    def test_mask_box_and_agreement_measure_matching_and_shifted_evidence(self):
        labels = bytearray([0, 1, 1, 0, 0, 1, 1, 0])
        box = critic.mask_box(labels, 4, 1)
        self.assertEqual([1, 0, 3, 2], box)
        self.assertEqual(1.0, critic.agreement(box, box, 4, 2)["box_iou"])
        shifted = critic.agreement([0, 0, 2, 2], box, 4, 2)
        self.assertLess(shifted["box_iou"], 1.0)
        self.assertGreater(shifted["centroid_distance"], 0)

    def test_disagreement_becomes_review_only_recommendation(self):
        rows = [{"frame": "0001", "class": "product", "box_iou": .2, "centroid_distance": .3}]
        result = critic.recommendations(rows, .5, .15)[0]
        self.assertEqual("DETECTOR_SEGMENTATION_BOX_DISAGREEMENT", result["code"])
        self.assertEqual("product", result["target"])

    def test_visibility_disagreement_is_reported_even_without_two_boxes(self):
        row = {"frame": "0001", "class": "support", "detected": True, "segmented": False, "box_iou": None, "centroid_distance": None}
        result = critic.recommendations([row], .5, .15)[0]
        self.assertEqual("DETECTOR_SEGMENTATION_VISIBILITY_DISAGREEMENT", result["code"])
        self.assertEqual("support", result["target"])

    def test_sustained_visibility_disagreement_collapses_consecutive_frames(self):
        rows = [
            {"frame": "0000", "class": "support", "detected": False, "segmented": True},
            {"frame": "0001", "class": "support", "detected": False, "segmented": True},
            {"frame": "0002", "class": "support", "detected": False, "segmented": True},
            {"frame": "0004", "class": "support", "detected": False, "segmented": True},
        ]
        result = critic.sustained_visibility_recommendations(rows)
        self.assertEqual(1, len(result))
        self.assertEqual("DETECTOR_SEGMENTATION_SUSTAINED_VISIBILITY_DISAGREEMENT", result[0]["code"])
        self.assertEqual({"detected": False, "segmented": True, "from_frame": "0000", "to_frame": "0002", "frame_count": 3}, result[0]["observed"])


if __name__ == "__main__":
    unittest.main()
