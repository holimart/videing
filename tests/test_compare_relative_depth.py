import importlib.util
import pathlib
import unittest


SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "compare-relative-depth.py"
SPEC = importlib.util.spec_from_file_location("relative_depth", SCRIPT)
depth = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(depth)


class RelativeDepthTests(unittest.TestCase):
    def test_rank_metrics_accept_inverted_monocular_depth_polarity(self):
        result = depth.metrics([1, 3, 2, 4], [40, 20, 30, 10])
        self.assertEqual("inverted", result["polarity"])
        self.assertAlmostEqual(1.0, result["relative_depth_rank_correlation"])
        self.assertAlmostEqual(0.0, result["normalized_depth_mae"])
        self.assertEqual([], depth.recommendations(result, .75))

    def test_rank_metrics_detect_wrong_relative_depth_order(self):
        result = depth.metrics([1, 2, 3, 4], [1, 4, 2, 3])
        self.assertLess(result["relative_depth_rank_correlation"], .75)
        repair = depth.recommendations(result, .75)[0]
        self.assertEqual("DEPTH_ORDER_CORRELATION_LOW", repair["code"])
        self.assertEqual("scene_depth", repair["target"])

    def test_depth_edge_score_catches_shifted_occlusion_boundary(self):
        reference = [0, 0, 10, 10, 0, 0, 10, 10]
        shifted = [0, 0, 0, 10, 0, 0, 0, 10]
        self.assertEqual(1.0, depth.depth_edge_f1(reference, reference, 4, 2))
        self.assertLess(depth.depth_edge_f1(reference, shifted, 4, 2), .75)
        row = depth.metrics(reference, shifted, width=4, height=2)
        repair = depth.recommendations(row, .0, .75)[0]
        self.assertEqual("DEPTH_DISCONTINUITY_EDGE_F1_LOW", repair["code"])

    def test_flat_depth_map_is_advisory_unavailable_not_a_fake_match(self):
        result = depth.metrics([2, 2, 2], [1, 2, 3])
        self.assertIsNone(result["relative_depth_rank_correlation"])
        self.assertEqual("DEPTH_COMPARISON_UNAVAILABLE", depth.recommendations(result, .75)[0]["code"])

    def test_insufficient_semantic_support_is_unavailable_not_a_false_repair(self):
        result = depth.metrics([1, 2], [2, 1], minimum_pixels=3)
        self.assertIsNone(result["relative_depth_rank_correlation"])
        self.assertEqual("DEPTH_COMPARISON_UNAVAILABLE", depth.recommendations(result, .75)[0]["code"])

    def test_selected_depth_uses_only_overlapping_semantic_class_pixels(self):
        reference, generated = depth.selected_depth([1, 2, 3, 4], [40, 30, 20, 10], bytearray([0, 1, 1, 0]), bytearray([0, 1, 0, 0]), 1)
        self.assertEqual([2], reference)
        self.assertEqual([30], generated)
        with self.assertRaisesRegex(ValueError, "no overlapping"):
            depth.selected_depth([1, 2], [2, 1], bytearray([1, 0]), bytearray([0, 1]), 1)

    def test_class_depth_order_uses_class_medians_without_pixel_overlap(self):
        result = depth.class_depth_order(
            [10, 10, 90, 90], [10, 10, 90, 90],
            bytearray([0, 0, 1, 1]), bytearray([1, 1, 0, 0]),
            ["near", "far"], minimum_pixels=2, minimum_separation=.01)
        self.assertEqual(1, result["class_depth_pair_count"])
        self.assertEqual("inverted", result["class_depth_polarity"])
        self.assertEqual(1.0, result["class_depth_order_agreement"])

    def test_class_depth_order_emits_front_back_repair_for_wrong_pair(self):
        result = depth.class_depth_order(
            [10, 10, 50, 50, 90, 90], [10, 10, 90, 90, 50, 50],
            bytearray([0, 0, 1, 1, 2, 2]), bytearray([0, 0, 1, 1, 2, 2]),
            ["near", "middle", "far"], minimum_pixels=2, minimum_separation=.01)
        repairs = depth.class_depth_recommendations(result, 1.0)
        self.assertEqual("CLASS_DEPTH_ORDER_MISMATCH", repairs[0]["code"])
        self.assertEqual("class_depth_order.middle_before_far", repairs[0]["target"])


if __name__ == "__main__":
    unittest.main()
