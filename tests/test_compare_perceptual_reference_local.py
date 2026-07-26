import importlib.util
import json
import pathlib
import tempfile
import unittest


SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "compare-perceptual-reference-local.py"
SPEC = importlib.util.spec_from_file_location("perceptual_critic", SCRIPT)
critic = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(critic)


class LocalPerceptualComparisonTests(unittest.TestCase):
    def test_cosine_similarity_is_scale_invariant_and_rejects_bad_vectors(self):
        self.assertAlmostEqual(1.0, critic.cosine_similarity([1, 2], [3, 6]))
        self.assertAlmostEqual(0.0, critic.cosine_similarity([1, 0], [0, 1]))
        with self.assertRaises(ValueError):
            critic.cosine_similarity([1], [])

    def test_distance_threshold_emits_generic_scene_repair(self):
        repairs = critic.recommendations([{"frame": "0003", "feature_distance": .4}], .25)
        self.assertEqual("PERCEPTUAL_FEATURE_DISTANCE_HIGH", repairs[0]["code"])
        self.assertEqual("scene_perceptual_similarity", repairs[0]["target"])

    def test_adjacent_feature_distance_emits_temporal_repair_only_when_enabled(self):
        row = {"frame": "0003", "feature_distance": .0, "adjacent_feature_distance": .4}
        self.assertEqual([], critic.recommendations([row], .25))
        repair = critic.recommendations([row], .25, .2)[0]
        self.assertEqual("PERCEPTUAL_TEMPORAL_DISCONTINUITY_HIGH", repair["code"])
        self.assertEqual("scene_perceptual_continuity", repair["target"])

    def test_patch_summary_localizes_the_largest_square_grid_disagreement(self):
        reference = [[1, 0], [1, 0], [1, 0], [1, 0]]
        generated = [[1, 0], [1, 0], [0, 1], [1, 0]]
        result = critic.patch_summary(reference, generated)
        self.assertAlmostEqual(1.0, result["patch_feature_distance_max"])
        self.assertEqual({"x": 0.0, "y": 1.0}, {"x": result["worst_patch_screen_x"], "y": result["worst_patch_screen_y"]})

    def test_patch_threshold_emits_localized_repair(self):
        row = {"frame": "0003", "feature_distance": 0, "adjacent_feature_distance": None, "patch_feature_distance_max": .5, "worst_patch_screen_x": .25, "worst_patch_screen_y": .75}
        repair = critic.recommendations([row], .25, maximum_patch_feature_distance=.2)[0]
        self.assertEqual("PERCEPTUAL_PATCH_DISTANCE_HIGH", repair["code"])
        self.assertEqual({"x": .25, "y": .75}, repair["suggested_screen_position"])

    def test_patch_alignment_summary_recovers_coherent_shift(self):
        reference = [[1 if index == component else 0 for component in range(9)] for index in range(9)]
        # Every row shifts right by one token except the wrapped final token.
        generated = [reference[index] for index in (2, 0, 1, 5, 3, 4, 8, 6, 7)]
        result = critic.patch_alignment_summary(reference, generated)
        self.assertAlmostEqual(1.0, result["patch_alignment_match_similarity"])
        self.assertAlmostEqual(.5, result["patch_alignment_offset_x"])
        self.assertAlmostEqual(0.0, result["patch_alignment_offset_y"])
        self.assertAlmostEqual(.5, result["patch_alignment_displacement"])

    def test_class_patch_distance_is_conditioned_on_matching_semantic_class(self):
        rows = critic.class_patch_distances([[1, 0], [1, 0], [0, 1]], [[1, 0], [0, 1], [0, 1]], [1, 1, 2], [1, 2, 2], ["background", "product", "support"])
        self.assertEqual([{"class": "product", "reference_patches": 2, "generated_patches": 1, "matched_patches": 1, "class_semantic_patch_iou": .5, "class_patch_feature_distance": 0.0}, {"class": "support", "reference_patches": 1, "generated_patches": 2, "matched_patches": 1, "class_semantic_patch_iou": .5, "class_patch_feature_distance": 0.0}], rows)
        repair = critic.class_patch_recommendations([{"frame": "0001", "class": "product", "class_patch_feature_distance": .4, "class_semantic_patch_iou": .6}], .2)[0]
        self.assertEqual("CLASS_PERCEPTUAL_FEATURE_DISTANCE_HIGH", repair["code"])
        self.assertEqual([], critic.class_patch_recommendations([{"frame": "0001", "class": "product", "class_patch_feature_distance": .4, "class_semantic_patch_iou": .4}], .2))
        self.assertEqual([], critic.class_patch_recommendations([{"frame": "0001", "class": "background", "class_patch_feature_distance": .4, "class_semantic_patch_iou": 1.0}], .2, "background"))

    def test_class_temporal_feature_signal_is_pooled_and_semantically_scoped(self):
        previous = critic.class_pooled_features([[1, 0], [1, 0], [0, 1]], [1, 1, 2], ["background", "product", "support"])
        current = critic.class_pooled_features([[0, 1], [0, 1], [0, 1]], [1, 1, 2], ["background", "product", "support"])
        distances = critic.class_temporal_distances(previous, current)
        self.assertAlmostEqual(1.0, distances["product"])
        self.assertAlmostEqual(0.0, distances["support"])
        iou = critic.class_temporal_patch_iou([1, 1, 2], [1, 2, 2], ["background", "product", "support"])
        self.assertAlmostEqual(.5, iou["product"])
        self.assertAlmostEqual(.5, iou["support"])
        rows = [{"frame": "0001", "class": "product", "class_adjacent_feature_distance": .4, "class_temporal_patch_iou": .6}, {"frame": "0001", "class": "support", "class_adjacent_feature_distance": .4, "class_temporal_patch_iou": .4}, {"frame": "0001", "class": "background", "class_adjacent_feature_distance": .4, "class_temporal_patch_iou": .9}]
        repair = critic.class_temporal_recommendations(rows, .2, "background")
        self.assertEqual(["CLASS_PERCEPTUAL_TEMPORAL_DISCONTINUITY_HIGH"], [item["code"] for item in repair])

    def test_class_anchor_drift_detects_gradual_change_that_adjacent_gate_can_miss(self):
        anchor = {"product": [1, 0]}
        middle = {"product": [.995, .1]}
        later = {"product": [.98, .2]}
        self.assertLess(critic.class_temporal_distances(middle, later)["product"], .01)
        self.assertGreater(critic.class_temporal_distances(anchor, later)["product"], .01)
        rows = [{"frame": "0002", "class": "product", "class_anchor_feature_distance": .02, "class_anchor_patch_iou": .7}, {"frame": "0002", "class": "support", "class_anchor_feature_distance": .02, "class_anchor_patch_iou": .4}]
        repair = critic.class_anchor_recommendations(rows, .01)
        self.assertEqual(["product"], [item["target"] for item in repair])

    def test_confident_alignment_drift_emits_signed_correction(self):
        row = {"frame": "0003", "feature_distance": 0, "adjacent_feature_distance": None, "patch_feature_distance_max": 0, "patch_alignment_displacement": .5, "patch_alignment_match_similarity": .9, "patch_alignment_offset_x": .25, "patch_alignment_offset_y": -.5}
        repair = critic.recommendations([row], .25, maximum_patch_alignment_displacement=.2)[0]
        self.assertEqual("PERCEPTUAL_PATCH_ALIGNMENT_DRIFT_HIGH", repair["code"])
        self.assertEqual({"x": -.25, "y": .5}, repair["suggested_screen_correction"])

    def test_model_directory_requires_local_config_before_importing_model_runtime(self):
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(ValueError, "config.json"):
                critic.local_model_directory(pathlib.Path(temporary))

    def test_versioned_calibration_loads_optional_thresholds_and_rejects_bad_global_value(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = pathlib.Path(temporary) / "calibration.json"
            path.write_text(json.dumps({"version": 1, "suggested": {"maximum_feature_distance": .2, "maximum_adjacent_feature_distance": None, "maximum_patch_feature_distance": .3, "maximum_class_patch_feature_distance": .04, "maximum_class_adjacent_feature_distance": .05, "maximum_class_anchor_feature_distance": .06}}), encoding="utf-8")
            self.assertEqual({"maximum_feature_distance": .2, "maximum_adjacent_feature_distance": None, "maximum_patch_feature_distance": .3, "maximum_class_patch_feature_distance": .04, "maximum_class_adjacent_feature_distance": .05, "maximum_class_anchor_feature_distance": .06}, critic.load_threshold_calibration(path))
            path.write_text(json.dumps({"version": 1, "suggested": {"maximum_feature_distance": None}}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "maximum_feature_distance"):
                critic.load_threshold_calibration(path)


if __name__ == "__main__":
    unittest.main()
