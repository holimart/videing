import importlib.util
import json
import pathlib
import tempfile
import unittest


SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "compare-semantic-reference.py"
SPEC = importlib.util.spec_from_file_location("semantic_critic", SCRIPT)
critic = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(critic)


class SemanticProfileTests(unittest.TestCase):
    def test_default_profile_has_named_focus_and_background(self):
        profile = critic.load_profile(critic.DEFAULT_PROFILE)
        self.assertEqual("scene-composition", profile["name"])
        self.assertEqual("subject", profile["names"][profile["focus"]])
        self.assertEqual("background", profile["names"][profile["background"]])

    def test_product_profile_template_is_loadable_and_non_scene_specific(self):
        root = SCRIPT.parents[1]
        path = root / "configs" / "semantic-profiles" / "product-composition.example.json"
        profile = critic.load_profile(path)
        self.assertEqual("product", profile["names"][profile["focus"]])
        self.assertIn("product_to_label", [relation["name"] for relation in profile["relations"]])
        self.assertEqual(["plate", "pedestal", "box"], profile["detector_review"]["query_aliases"]["support"])
        self.assertEqual("combined", profile["detector_review"]["query_mode"])
        fixture = root / "docs" / "reference-fixtures" / "product-composition-v1"
        self.assertTrue(fixture.with_suffix(".sam2-semantic-mask.png").is_file())
        self.assertTrue(fixture.with_suffix(".grounding-dino-proposals.json").is_file())

    def test_detector_review_contract_defaults_to_focus_and_validates_declared_classes(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = pathlib.Path(temporary) / "traffic.json"
            path.write_text(json.dumps({"focus_class": "vehicle", "classes": [
                {"name": "void", "rgb": [0, 0, 0], "background": True},
                {"name": "vehicle", "rgb": [255, 0, 0]},
                {"name": "road", "rgb": [0, 255, 0]},
            ]}), encoding="utf-8")
            profile = critic.load_profile(path)
            self.assertEqual({"expected_classes": ["vehicle"], "minimum_score": .35, "query_aliases": {}, "query_mode": "combined", "duplicate_box_iou": .85}, profile["detector_review"])
            path.write_text(json.dumps({"detector_review": {"expected_classes": ["void"]}, "classes": [
                {"name": "void", "rgb": [0, 0, 0], "background": True},
                {"name": "vehicle", "rgb": [255, 0, 0]},
            ]}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "expected_classes"):
                critic.load_profile(path)
            path.write_text(json.dumps({"focus_class": "vehicle", "detector_review": {"query_aliases": {"road": ["vehicle"]}}, "classes": [
                {"name": "void", "rgb": [0, 0, 0], "background": True},
                {"name": "vehicle", "rgb": [255, 0, 0]},
                {"name": "road", "rgb": [0, 255, 0]},
            ]}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "maps to more than one"):
                critic.load_profile(path)

    def test_observatory_profile_template_supports_a_second_architectural_scene(self):
        root = SCRIPT.parents[1]
        profile = critic.load_profile(root / "configs" / "semantic-profiles" / "observatory-exterior.example.json")
        self.assertEqual("tower", profile["names"][profile["focus"]])
        self.assertIn("tower_to_dome", [relation["name"] for relation in profile["relations"]])
        self.assertEqual(["tower", "dome", "entrance", "sign", "platform"], profile["detector_review"]["expected_classes"])
        self.assertTrue((root / "docs" / "reference-fixtures" / "observatory-exterior-v1.png").is_file())
        self.assertTrue((root / "docs" / "reference-fixtures" / "observatory-exterior-v1.grounding-dino-proposals.json").is_file())
        self.assertTrue((root / "docs" / "reference-fixtures" / "observatory-exterior-v1.sam2-semantic-mask.png").is_file())
        self.assertTrue((root / "docs" / "reference-fixtures" / "model-first-feast-keyframe-v1.png").is_file())

    def test_reading_nook_profile_template_covers_an_interior_scene(self):
        root = SCRIPT.parents[1]
        profile = critic.load_profile(root / "configs" / "semantic-profiles" / "reading-nook-interior.example.json")
        self.assertEqual("chair", profile["names"][profile["focus"]])

        self.assertEqual("per_class", profile["detector_review"]["query_mode"])
        self.assertEqual(["lamp"], profile["detector_review"]["query_aliases"]["floor_lamp"])
        self.assertTrue((root / "docs" / "reference-fixtures" / "unsplash-reading-nook-4Z_FFwTb2Sg.grounding-dino-proposals.json").is_file())
        pipeline = json.loads((root / "docs" / "reference-fixtures" / "unsplash-reading-nook-4Z_FFwTb2Sg.exploratory-semantic.pipeline.json").read_text(encoding="utf-8"))
        review = json.loads((root / "docs" / "reference-fixtures" / "unsplash-reading-nook-4Z_FFwTb2Sg.exploratory-semantic.review.json").read_text(encoding="utf-8"))
        evidence_audit = json.loads((root / "docs" / "reference-fixtures" / "unsplash-reading-nook-4Z_FFwTb2Sg.exploratory-semantic.evidence-audit.json").read_text(encoding="utf-8"))
        self.assertTrue(pipeline["automatic_proposals_used"])
        self.assertTrue(pipeline["evidence_audit"].endswith(".evidence-audit.json"))
        self.assertEqual(0, next(item["pixels"] for item in review["classes"] if item["name"] == "plant"))
        self.assertEqual(["EXPLORATORY_PROPOSALS_USED", "DETECTOR_EVIDENCE_WEAK_OR_MISSING"], [item["code"] for item in evidence_audit["recommendations"]])

    def test_dining_tabletop_profile_covers_dense_small_prop_categories(self):
        profile = critic.load_profile(SCRIPT.parents[1] / "configs" / "semantic-profiles" / "dining-tabletop-rich-props.example.json")
        self.assertEqual("food", profile["names"][profile["focus"]])
        self.assertEqual(["table", "food", "drink", "plate", "cutlery"], profile["detector_review"]["expected_classes"])
        self.assertIn("food_on_table", [relation["name"] for relation in profile["relations"]])

    def test_external_office_fixture_preserves_negative_detector_evidence(self):
        root = SCRIPT.parents[1]
        fixture = json.loads((root / "docs" / "reference-fixtures" / "wikimedia-office-desk-window.exploratory-owlv2.json").read_text(encoding="utf-8"))
        self.assertEqual("CC BY-SA 3.0", fixture["provenance"]["license"])
        self.assertEqual(64, len(fixture["provenance"]["sha256"]))
        self.assertEqual(["laptop", "chair", "plant"], fixture["detector_review"]["missing_or_weak_classes"])
        evidence = {item["name"]: item for item in fixture["detector_review"]["evidence"]}
        self.assertTrue(evidence["desk"]["meets_minimum_score"])
        self.assertTrue(evidence["window"]["meets_minimum_score"])
        self.assertFalse(evidence["plant"]["detected"])
        self.assertEqual(64, len(fixture["depth_probe"]["map_sha256"]))
        self.assertIn("relative-depth", fixture["depth_probe"]["review_state"])
        self.assertIn("exploratory", fixture["review_state"])

    def test_product_still_life_video_profile_covers_real_motion_context(self):
        root = SCRIPT.parents[1]
        profile = critic.load_profile(root / "configs" / "semantic-profiles" / "product-still-life-video.example.json")
        self.assertEqual("product", profile["names"][profile["focus"]])
        self.assertEqual(["product", "table", "vase", "flower"], profile["detector_review"]["expected_classes"])
        self.assertIn("flower_in_vase", [relation["name"] for relation in profile["relations"]])

    def test_custom_profile_metrics_are_not_scene_specific(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = pathlib.Path(temporary) / "traffic.json"
            path.write_text(json.dumps({
                "name": "traffic",
                "focus_class": "vehicle",
                "classes": [
                    {"name": "void", "rgb": [0, 0, 0], "background": True},
                    {"name": "vehicle", "rgb": [255, 128, 0]},
                    {"name": "pedestrian", "rgb": [0, 255, 255]},
                ],
            }), encoding="utf-8")
            profile = critic.load_profile(path)
        result = critic.metrics(bytearray([0, 1, 2, 1]), bytearray([0, 1, 1, 1]), 2, 2, profile)
        self.assertAlmostEqual(0.75, result["pixel_agreement"])
        self.assertAlmostEqual(1 / 3, result["macro_iou"])
        self.assertAlmostEqual(2 / 3, result["focus_iou"])
        self.assertAlmostEqual(0.75, result["focus_coverage"])
        self.assertAlmostEqual(1.5, result["focus_area_ratio"])
        self.assertAlmostEqual((10 ** 0.5) / 12, result["focus_centroid_distance"])
        self.assertAlmostEqual(-1 / 3, result["focus_centroid_offset_x"])
        self.assertAlmostEqual(1 / 6, result["focus_centroid_offset_y"])
        self.assertAlmostEqual(0.5, result["focus_bbox_iou"])
        self.assertAlmostEqual(2 / 3, result["ious"][1])
        self.assertEqual(0.0, result["ious"][2])
        self.assertAlmostEqual(0.5, result["reference_class_coverage"][1])
        self.assertAlmostEqual(0.75, result["generated_class_coverage"][1])
        result["frame"] = "0000"
        flattened = critic.csv_row(result, profile)
        self.assertIn("class_vehicle_iou", flattened)
        self.assertAlmostEqual(2 / 3, flattened["class_vehicle_iou"])

    def test_missing_focus_has_no_spatial_measurement(self):
        profile = critic.load_profile(critic.DEFAULT_PROFILE)
        result = critic.metrics(bytearray([0, 1, 0, 0]), bytearray([0, 0, 0, 0]), 2, 2, profile)
        self.assertIsNone(result["focus_centroid_distance"])
        self.assertEqual(0.0, result["focus_area_ratio"])

    def test_component_delta_detects_merged_focus_objects(self):
        profile = critic.load_profile(critic.DEFAULT_PROFILE)
        profile["minimum_component_pixels"] = 1
        result = critic.metrics(bytearray([1, 0, 1, 0, 0, 0]), bytearray([1, 1, 1, 0, 0, 0]), 3, 2, profile)
        self.assertEqual(2, result["reference_focus_components"])
        self.assertEqual(1, result["generated_focus_components"])
        self.assertEqual(-1, result["focus_component_delta"])

    def test_one_pass_component_counts_match_per_class_contract(self):
        image = bytearray([0, 1, 1, 0, 2, 0, 2, 2, 0, 1, 0, 2])
        expected = [critic.component_count(image, 4, 3, category, 2) for category in range(3)]
        self.assertEqual(expected, critic.component_counts(image, 4, 3, 3, 2))

    def test_secondary_class_component_delta_detects_fragmented_instances(self):
        profile = critic.load_profile(critic.DEFAULT_PROFILE)
        profile["minimum_component_pixels"] = 1
        # Chair (class 2) changes from two visible objects to four; this is
        # topology evidence even when the scene focus is absent.
        reference = bytearray([0, 2, 0, 2, 0, 0, 0, 0, 0, 0, 0, 0])
        generated = bytearray([2, 0, 2, 0, 0, 0, 0, 0, 2, 0, 2, 0])
        result = critic.metrics(reference, generated, 4, 3, profile)
        self.assertEqual(2, result["reference_class_components"][2])
        self.assertEqual(4, result["generated_class_components"][2])
        self.assertEqual(2, result["class_component_deltas"][2])
        result["frame"] = "0000"
        repair = next(item for item in critic.build_recommendations([result], profile) if item["code"] == "CLASS_COMPONENT_COUNT_MISMATCH")
        self.assertEqual("chair", repair["target"])
        self.assertEqual(2, repair["observed"])
        flattened = critic.csv_row(result, profile)
        self.assertEqual(2, flattened["reference_chair_components"])
        self.assertEqual(2, flattened["class_chair_component_delta"])

    def test_secondary_class_centroid_drift_provides_signed_correction(self):
        profile = critic.load_profile(critic.DEFAULT_PROFILE)
        # Chair moves right by the full screen width while the focus is absent.
        result = critic.metrics(bytearray([2, 0, 0]), bytearray([0, 0, 2]), 3, 1, profile)
        self.assertAlmostEqual(1.0, result["class_centroid_distances"][2])
        self.assertAlmostEqual(1.0, result["class_centroid_offset_x"][2])
        self.assertEqual(0.0, result["class_centroid_offset_y"][2])
        result["frame"] = "0000"
        repair = next(item for item in critic.build_recommendations([result], profile) if item["code"] == "CLASS_CENTROID_DRIFT_HIGH")
        self.assertEqual("chair", repair["target"])
        self.assertEqual({"x": -1.0, "y": -0.0}, repair["suggested_screen_correction"])
        self.assertAlmostEqual(1.0, critic.csv_row(result, profile)["class_chair_centroid_distance"])

    def test_focus_bounding_box_iou_drives_extent_repair(self):
        profile = critic.load_profile(critic.DEFAULT_PROFILE)
        result = critic.metrics(bytearray([0, 1, 1, 0, 0]), bytearray([0, 0, 1, 1, 0]), 5, 1, profile)
        self.assertAlmostEqual(1 / 3, result["focus_bbox_iou"])
        result["frame"] = "0000"
        recommendations = critic.build_recommendations([result], profile)
        repair = next(item for item in recommendations if item["code"] == "FOCUS_BOUNDING_BOX_IOU_LOW")
        self.assertEqual("subject", repair["target"])
        self.assertAlmostEqual(1 / 3, repair["observed"])

    def test_centroid_repair_contains_signed_screen_correction(self):
        profile = critic.load_profile(critic.DEFAULT_PROFILE)
        result = critic.metrics(bytearray([0, 1, 0, 0, 0]), bytearray([0, 0, 1, 0, 0]), 5, 1, profile)
        self.assertAlmostEqual(0.25, result["focus_centroid_offset_x"])
        self.assertEqual(0.0, result["focus_centroid_offset_y"])
        result["frame"] = "0000"
        repair = next(item for item in critic.build_recommendations([result], profile) if item["code"] == "FOCUS_CENTROID_DRIFT_HIGH")
        self.assertEqual({"x": 0.25, "y": 0.0}, repair["generated_minus_reference_screen_offset"])
        self.assertEqual({"x": -0.25, "y": -0.0}, repair["suggested_screen_correction"])

    def test_focus_bounding_box_is_unavailable_when_focus_is_missing(self):
        profile = critic.load_profile(critic.DEFAULT_PROFILE)
        result = critic.metrics(bytearray([0, 1, 0]), bytearray([0, 0, 0]), 3, 1, profile)
        self.assertIsNone(result["focus_bbox_iou"])

    def test_focus_boundary_f1_detects_wrong_silhouette(self):
        profile = critic.load_profile(critic.DEFAULT_PROFILE)
        reference = bytearray([1] * 49)
        generated = bytearray([1 if 2 <= index % 7 <= 4 and 2 <= index // 7 <= 4 else 0 for index in range(49)])
        result = critic.metrics(reference, generated, 7, 7, profile)
        self.assertEqual(0.0, result["focus_boundary_f1"])
        result["frame"] = "0000"
        self.assertTrue(any(item["code"] == "FOCUS_BOUNDARY_F1_LOW" for item in critic.build_recommendations([result], profile)))

    def test_compact_boundary_maps_preserve_the_set_based_one_pixel_tolerance(self):
        reference = bytearray([0, 1, 1, 0, 0, 0, 0, 0])
        generated = bytearray([0, 0, 1, 1, 0, 0, 0, 0])
        expected = critic.boundary_pixels(reference, 4, 2, 1)
        actual = critic.boundary_pixels(generated, 4, 2, 1)
        old_precision = len(actual & critic.dilate_pixels(expected, 4, 2)) / len(actual)
        old_recall = len(expected & critic.dilate_pixels(actual, 4, 2)) / len(expected)
        self.assertAlmostEqual(2 * old_precision * old_recall / (old_precision + old_recall), critic.boundary_f1(reference, generated, 4, 2, 1))

    def test_focus_safe_area_violation_produces_framing_repair(self):
        profile = critic.load_profile(critic.DEFAULT_PROFILE)
        result = critic.metrics(bytearray([0] * 25), bytearray([1] + [0] * 24), 5, 5, profile)
        self.assertTrue(result["focus_safe_area_violation"])
        result["frame"] = "0000"
        self.assertTrue(any(item["code"] == "FOCUS_ACTION_SAFE_AREA_VIOLATION" for item in critic.build_recommendations([result], profile)))

    def test_relation_drift_detects_wrong_relative_composition(self):
        profile = critic.load_profile(critic.DEFAULT_PROFILE)
        result = critic.metrics(bytearray([1, 0, 2]), bytearray([1, 2, 0]), 3, 1, profile)
        self.assertAlmostEqual(0.5, result["relation_drifts"]["subject_to_chair"])
        self.assertIsNone(result["relation_drifts"]["subject_to_architecture"])
        result["frame"] = "0000"
        self.assertAlmostEqual(0.5, critic.csv_row(result, profile)["relation_subject_to_chair_drift"])

    def test_repair_plan_prioritizes_missing_focus_before_secondary_class(self):
        profile = critic.load_profile(critic.DEFAULT_PROFILE)
        row = critic.metrics(bytearray([1, 0, 2]), bytearray([0, 2, 0]), 3, 1, profile)
        row["frame"] = "0000"
        recommendations = critic.build_recommendations([row], profile)
        self.assertEqual("FOCUS_IOU_LOW", recommendations[0]["code"])
        self.assertTrue(any(item["code"] == "CLASS_IOU_LOW" and item["target"] == "chair" for item in recommendations))

    def test_profile_reference_thresholds_override_repair_gate(self):
        profile = critic.load_profile(critic.DEFAULT_PROFILE)
        profile["reference_thresholds"]["min_focus_iou"] = 0.9
        row = critic.metrics(bytearray([0, 1, 1]), bytearray([0, 1, 0]), 3, 1, profile)
        row["frame"] = "0000"
        repair = next(item for item in critic.build_recommendations([row], profile) if item["code"] == "FOCUS_IOU_LOW")
        self.assertEqual(0.9, repair["threshold"])

    def test_profile_rejects_duplicate_palette_colour(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = pathlib.Path(temporary) / "invalid.json"
            path.write_text(json.dumps({"classes": [
                {"name": "void", "rgb": [0, 0, 0], "background": True},
                {"name": "also_void", "rgb": [0, 0, 0]},
            ]}), encoding="utf-8")
            with self.assertRaises(ValueError):
                critic.load_profile(path)

    def test_profile_rejects_invalid_reference_threshold_range(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = pathlib.Path(temporary) / "invalid-threshold.json"
            path.write_text(json.dumps({"reference_thresholds": {"min_focus_area_ratio": 2, "max_focus_area_ratio": 1}, "classes": [
                {"name": "void", "rgb": [0, 0, 0], "background": True},
                {"name": "focus", "rgb": [255, 0, 0]},
            ]}), encoding="utf-8")
            with self.assertRaises(ValueError):
                critic.load_profile(path)


if __name__ == "__main__":
    unittest.main()
