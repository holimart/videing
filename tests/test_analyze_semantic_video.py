import importlib.util
import pathlib
import unittest


SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "analyze-semantic-video.py"
SPEC = importlib.util.spec_from_file_location("temporal_analyzer", SCRIPT)
analyzer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(analyzer)
critic = analyzer.load_critic()


class SemanticTemporalTests(unittest.TestCase):
    def test_transition_measures_focus_motion_and_shape_overlap(self):
        profile = critic.load_profile(critic.DEFAULT_PROFILE)
        before = bytearray([1, 1, 0, 0])
        after = bytearray([0, 1, 1, 0])
        metrics = analyzer.transition_metrics(before, after, 4, 1, profile)
        self.assertAlmostEqual(1 / 3, metrics["focus_temporal_iou"])
        self.assertAlmostEqual(1 / 3, metrics["focus_centroid_step"])
        self.assertAlmostEqual(1.0, metrics["focus_area_ratio"])

    def test_transition_marks_focus_absence_without_fake_motion(self):
        profile = critic.load_profile(critic.DEFAULT_PROFILE)
        metrics = analyzer.transition_metrics(bytearray([0, 0]), bytearray([0, 0]), 2, 1, profile)
        self.assertIsNone(metrics["focus_temporal_iou"])
        self.assertIsNone(metrics["focus_centroid_step"])
        self.assertIsNone(metrics["focus_area_ratio"])

    def test_transition_measures_declared_relation_drift_independently_of_global_motion(self):
        profile = critic.load_profile(pathlib.Path(__file__).resolve().parents[1] / "configs" / "semantic-profiles" / "product-still-life-video.example.json")
        before = bytearray([1, 2, 0, 0])
        after = bytearray([0, 1, 2, 0])
        metrics = analyzer.transition_metrics(before, after, 4, 1, profile)
        self.assertAlmostEqual(0.0, next(item["drift"] for item in metrics["relation_temporal_drifts"] if item["name"] == "product_on_table"))
        after = bytearray([1, 0, 2, 0])
        metrics = analyzer.transition_metrics(before, after, 4, 1, profile)
        self.assertGreater(next(item["drift"] for item in metrics["relation_temporal_drifts"] if item["name"] == "product_on_table"), profile["reference_thresholds"]["max_relation_drift"])

    def test_focus_safe_area_uses_profile_inset_and_ignores_absence(self):
        profile = critic.load_profile(critic.DEFAULT_PROFILE)
        edge = bytearray(25); edge[2 * 5] = 1
        center = bytearray(25); center[2 * 5 + 2] = 1
        self.assertTrue(analyzer.safe_area_violation(edge, 5, 5, profile))
        self.assertFalse(analyzer.safe_area_violation(center, 5, 5, profile))
        self.assertIsNone(analyzer.safe_area_violation(bytearray(25), 5, 5, profile))

    def test_area_ratio_exposes_scale_pumping_for_profile_evaluation(self):
        profile = critic.load_profile(critic.DEFAULT_PROFILE)
        before = bytearray([1, 0, 0, 0, 0, 0])
        after = bytearray([1, 1, 1, 1, 0, 0])
        metrics = analyzer.transition_metrics(before, after, 6, 1, profile)
        self.assertEqual(4.0, metrics["focus_area_ratio"])
        self.assertGreater(metrics["focus_area_ratio"], profile["temporal"]["max_focus_area_ratio"])

    def test_focus_coverage_reports_actual_visible_fraction(self):
        profile = critic.load_profile(critic.DEFAULT_PROFILE)
        image = bytearray([1, 1, 1, 0, 0])
        self.assertAlmostEqual(.60, analyzer.focus_coverage(image, profile))
        self.assertLess(analyzer.focus_coverage(image, profile), profile["temporal"]["max_focus_coverage"])

    def test_context_coverage_excludes_focus_and_background(self):
        profile = critic.load_profile(critic.DEFAULT_PROFILE)
        image = bytearray([1, 1, 0, 2, 3])
        self.assertAlmostEqual(.40, analyzer.context_coverage(image, profile))
        self.assertGreater(analyzer.context_coverage(image, profile), profile["temporal"]["min_context_coverage"])
        self.assertEqual(2, analyzer.context_class_count(image, profile))

    def test_focus_absent_fraction_tracks_sequence_level_disappearance(self):
        self.assertAlmostEqual(.50, analyzer.focus_absent_fraction([.1, 0, .2, 0]))
        self.assertEqual(0, analyzer.focus_absent_fraction([.1, .2]))

    def test_screen_direction_reversal_ignores_small_jitter_and_absent_breaks(self):
        profile = critic.load_profile(critic.DEFAULT_PROFILE)
        # Focus centroids move right, then left: one intentional/reviewable reversal.
        images = [bytearray([1, 0, 0, 0, 0]), bytearray([0, 1, 0, 0, 0]), bytearray([1, 0, 0, 0, 0])]
        self.assertEqual(1, analyzer.screen_direction_reversals(images, 5, 1, profile))
        # Absence breaks continuity rather than creating a fake reversal.
        self.assertEqual(0, analyzer.screen_direction_reversals([images[0], bytearray(5), images[2]], 5, 1, profile))

    def test_shot_boundary_resets_direction_and_screen_path(self):
        profile = critic.load_profile(critic.DEFAULT_PROFILE)
        images = [bytearray([1, 0, 0, 0, 0]), bytearray([0, 0, 0, 0, 1])]
        self.assertAlmostEqual(1.0, analyzer.focus_screen_path_length(images, 5, 1, profile))
        self.assertEqual(0.0, analyzer.focus_screen_path_length(images, 5, 1, profile, {(0, 1)}))

    def test_shot_boundary_json_requires_adjacent_integer_transitions(self):
        import json
        import tempfile
        with tempfile.TemporaryDirectory() as temporary:
            path = pathlib.Path(temporary) / "boundaries.json"
            path.write_text(json.dumps({"boundaries": [{"from_frame": 1, "to_frame": 2}]}), encoding="utf-8")
            self.assertEqual({(1, 2)}, analyzer.shot_boundary_pairs(path))
            path.write_text(json.dumps({"boundaries": [{"from_frame": 1, "to_frame": 3}]}), encoding="utf-8")
            with self.assertRaises(ValueError): analyzer.shot_boundary_pairs(path)

    def test_centroid_step_change_detects_a_speed_pop_and_resets_on_absence(self):
        self.assertAlmostEqual(.30, analyzer.centroid_step_change(.10, .40))
        self.assertEqual(0, analyzer.centroid_step_change(.20, .20))
        self.assertIsNone(analyzer.centroid_step_change(None, .40))

    def test_focus_screen_path_length_measures_motion_and_breaks_at_absence(self):
        profile = critic.load_profile(critic.DEFAULT_PROFILE)
        images = [bytearray([1, 0, 0, 0, 0]), bytearray([0, 1, 0, 0, 0]), bytearray([0, 0, 0, 1, 0])]
        self.assertAlmostEqual(.75, analyzer.focus_screen_path_length(images, 5, 1, profile))
        self.assertAlmostEqual(0.0, analyzer.focus_screen_path_length([images[0], bytearray(5), images[2]], 5, 1, profile))
        profile["temporal"]["min_focus_screen_path_length"] = .5
        self.assertEqual("FOCUS_SCREEN_PATH_LENGTH_LOW", analyzer.sequence_recommendations(.25, profile)[0]["code"])

    def test_focus_component_count_ignores_speckle_but_detects_real_fragmentation(self):
        profile = critic.load_profile(critic.DEFAULT_PROFILE)
        # Three 2x2 subject islands and one one-pixel speckle; the profile minimum is 4.
        image = bytearray(8 * 4)
        for start in (0, 3, 6):
            image[start] = image[start + 1] = image[start + 8] = image[start + 9] = 1
        image[31] = 1
        self.assertEqual(3, analyzer.focus_component_count(image, 8, 4, profile, critic))

    def test_csv_row_excludes_internal_class_array(self):
        profile = critic.load_profile(critic.DEFAULT_PROFILE)
        metrics = analyzer.transition_metrics(bytearray([1, 0]), bytearray([0, 1]), 2, 1, profile)
        row = {"from_frame": "0000", "to_frame": "0001", **metrics}
        for category, name in enumerate(profile["names"]):
            row[f"class_{name}_temporal_iou"] = metrics["class_temporal_iou"][category]
        row["from_focus_safe_area_violation"] = False
        row["to_focus_safe_area_violation"] = True
        row.update({"from_focus_components": 1, "to_focus_components": 3, "focus_component_delta": 2})
        fields = ["from_frame", "to_frame", "focus_temporal_iou", "from_focus_components", "to_focus_components", "focus_component_delta", "from_focus_safe_area_violation", "to_focus_safe_area_violation"] + [f"class_{name}_temporal_iou" for name in profile["names"]]
        flattened = analyzer.csv_transition_row(row, fields)
        self.assertNotIn("class_temporal_iou", flattened)
        self.assertEqual(set(fields), set(flattened))

    def test_recommendations_turn_motion_and_area_pumping_into_actionable_findings(self):
        profile = critic.load_profile(critic.DEFAULT_PROFILE)
        row = {"from_frame": "0000", "to_frame": "0001", "focus_temporal_iou": 0.0,
               "focus_centroid_step": profile["temporal"]["max_focus_centroid_step"] + .01,
               "focus_centroid_step_change": profile["temporal"]["max_focus_centroid_step_change"] + .01,
               "focus_area_ratio": profile["temporal"]["max_focus_area_ratio"] + .01,
               "to_focus_components": 1, "focus_component_delta": 0,
               "to_focus_safe_area_violation": False}
        codes = [item["code"] for item in analyzer.build_recommendations([row], profile)]
        self.assertIn("FOCUS_TEMPORAL_IOU_LOW", codes)
        self.assertIn("FOCUS_TEMPORAL_CENTROID_STEP_HIGH", codes)
        self.assertIn("FOCUS_TEMPORAL_SPEED_CHANGE_HIGH", codes)
        self.assertIn("FOCUS_AREA_PUMPING", codes)

    def test_recommendations_emit_relation_temporal_drift_for_declared_pairs(self):
        profile = critic.load_profile(pathlib.Path(__file__).resolve().parents[1] / "configs" / "semantic-profiles" / "product-still-life-video.example.json")
        row = {"from_frame": "0000", "to_frame": "0001", "focus_temporal_iou": 1.0, "focus_centroid_step": 0, "focus_centroid_step_change": None, "focus_area_ratio": 1.0, "to_focus_components": 1, "focus_component_delta": 0, "to_focus_safe_area_violation": False, "relation_temporal_drifts": [{"name": "product_on_table", "drift": profile["reference_thresholds"]["max_relation_drift"] + .01}]}
        recommendation = next(item for item in analyzer.build_recommendations([row], profile) if item["code"] == "RELATION_TEMPORAL_DRIFT_HIGH")
        self.assertEqual("product_on_table", recommendation["target"])

    def test_absent_focus_is_prioritized_above_secondary_continuity_repairs(self):
        profile = critic.load_profile(critic.DEFAULT_PROFILE)
        row = {"from_frame": "0000", "to_frame": "0001", "focus_temporal_iou": None,
               "focus_centroid_step": None, "focus_area_ratio": None, "to_focus_components": 0,
               "focus_component_delta": -1, "to_focus_safe_area_violation": False}
        recommendation = analyzer.build_recommendations([row], profile)[0]
        self.assertEqual("FOCUS_TEMPORAL_ABSENT", recommendation["code"])
        self.assertEqual(profile["names"][profile["focus"]], recommendation["target"])

    def test_shot_boundary_suppresses_continuity_repair_but_keeps_framing_gate(self):
        profile = critic.load_profile(critic.DEFAULT_PROFILE)
        row = {"from_frame": "0000", "to_frame": "0001", "shot_boundary": True,
               "focus_temporal_iou": 0.0, "focus_centroid_step": 1.0,
               "focus_centroid_step_change": .5, "focus_area_ratio": 4.0,
               "to_focus_components": 1, "focus_component_delta": 0,
               "to_focus_safe_area_violation": True, "relation_temporal_drifts": []}
        codes = [item["code"] for item in analyzer.build_recommendations([row], profile)]
        self.assertNotIn("FOCUS_TEMPORAL_IOU_LOW", codes)
        self.assertNotIn("FOCUS_TEMPORAL_CENTROID_STEP_HIGH", codes)
        self.assertIn("FOCUS_ACTION_SAFE_AREA_VIOLATION", codes)

    def test_cli_suppresses_cut_continuity_repair_and_records_boundary_provenance(self):
        import json
        import subprocess
        import tempfile
        from PIL import Image
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            masks = root / "masks"; masks.mkdir()
            source = root / "source"; source.mkdir()
            first = Image.new("RGB", (8, 8), (0, 0, 0)); first.putpixel((1, 4), (255, 0, 0)); first.save(masks / "semantic_0000.png")
            second = Image.new("RGB", (8, 8), (0, 0, 0)); second.putpixel((6, 4), (255, 0, 0)); second.save(masks / "semantic_0001.png")
            Image.new("RGB", (8, 8), (10, 10, 10)).save(source / "0000.png")
            Image.new("RGB", (8, 8), (240, 30, 30)).save(source / "0001.png")
            boundaries = root / "boundaries.json"
            subprocess.run(["python3", str(SCRIPT.parent / "detect-video-shot-boundaries.py"), str(source), str(boundaries)], check=True, capture_output=True, text=True)
            output = root / "output"
            subprocess.run(["python3", str(SCRIPT), str(masks), str(output), "--shot-boundaries", str(boundaries)], check=True, capture_output=True, text=True)
            plan = json.loads((output / "semantic-temporal-repair-plan.json").read_text(encoding="utf-8"))
            report = (output / "semantic-temporal-quality.md").read_text(encoding="utf-8")
        self.assertEqual([{"from_frame": 0, "to_frame": 1}], plan["shot_boundaries"])
        self.assertFalse(any(item["code"] == "FOCUS_TEMPORAL_CENTROID_STEP_HIGH" for item in plan["recommendations"]))
        self.assertIn("INFO SHOT_BOUNDARY 0000→0001", report)


if __name__ == "__main__":
    unittest.main()
