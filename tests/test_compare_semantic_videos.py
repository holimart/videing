import importlib.util
import pathlib
import unittest


SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "compare-semantic-videos.py"
SPEC = importlib.util.spec_from_file_location("semantic_video_comparator", SCRIPT)
comparator = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(comparator)


class SemanticVideoComparisonTests(unittest.TestCase):
    def test_normalized_time_alignment_preserves_sequence_endpoints(self):
        self.assertEqual(0, comparator.normalized_index(0, 5, 3))
        self.assertEqual(2, comparator.normalized_index(4, 5, 3))
        self.assertEqual(1, comparator.normalized_index(2, 5, 3))

    def test_single_frame_sequences_align_to_first_reference(self):
        self.assertEqual(0, comparator.normalized_index(0, 1, 12))
        self.assertEqual(0, comparator.normalized_index(7, 12, 1))

    def test_analysis_dimensions_preserve_aspect_without_upscaling(self):
        self.assertEqual((1280, 720), comparator.analysis_dimensions(1280, 720))
        self.assertEqual((320, 180), comparator.analysis_dimensions(1280, 720, 320))
        with self.assertRaises(ValueError):
            comparator.analysis_dimensions(1280, 720, 0)

    def test_label_resizing_preserves_discrete_class_ids(self):
        labels = bytearray([1, 1, 2, 2, 3, 3, 4, 4])
        self.assertEqual(bytearray([1, 2, 3, 4]), comparator.resize_labels_nearest(labels, 4, 2, 2, 2))

    def test_empty_sequence_is_rejected(self):
        with self.assertRaises(ValueError):
            comparator.normalized_index(0, 0, 1)

    def test_focus_aware_alignment_penalizes_wrong_hero_more_than_macro_only_cost(self):
        metrics = {"macro_iou": 0.9, "focus_iou": 0.0, "focus_centroid_distance": 0.5}
        self.assertAlmostEqual(0.5, comparator.focus_aware_alignment_cost(metrics))

    def test_focus_aware_alignment_falls_back_when_focus_is_absent(self):
        metrics = {"macro_iou": 0.8, "focus_iou": None, "focus_centroid_distance": None}
        self.assertAlmostEqual(0.2, comparator.focus_aware_alignment_cost(metrics))

    def test_alignment_labels_are_unambiguous(self):
        self.assertEqual("semantic dynamic time warping", comparator.alignment_label("semantic_dtw"))
        self.assertEqual("normalized time, nearest reference frame", comparator.alignment_label("normalized_time"))

    def test_semantic_dtw_prefers_content_matches_over_uniform_time(self):
        costs = [
            [0.0, 1.0, 1.0, 1.0, 1.0],
            [1.0, 1.0, 1.0, 0.0, 1.0],
            [1.0, 1.0, 1.0, 1.0, 0.0],
        ]
        self.assertEqual([0, 3, 4], comparator.semantic_dtw_mapping(costs))

    def test_semantic_dtw_rejects_non_rectangular_costs(self):
        with self.assertRaises(ValueError):
            comparator.semantic_dtw_pairs([[0.0], [0.0, 1.0]])

    def test_shot_aware_alignment_cannot_match_across_corresponding_cuts(self):
        costs = [
            [0.0, 1.0, 1.0, 1.0],
            [1.0, 0.0, 1.0, 1.0],
            [0.0, 0.0, 1.0, 0.0],
            [0.0, 0.0, 0.0, 0.0],
        ]
        # The global low-cost route could choose reference 0 for generated 2;
        # paired shot spans force the second generated shot into reference 2–3.
        mapping = comparator.shot_aware_reference_indexes(costs, [(0, 1), (2, 3)], [(0, 1), (2, 3)], "semantic_dtw")
        self.assertEqual([0, 1, 2, 3], mapping)
        self.assertTrue(all(index >= 2 for index in mapping[2:]))

    def test_shot_aware_alignment_rejects_mismatched_shot_counts(self):
        with self.assertRaisesRegex(ValueError, "same number of shots"):
            comparator.shot_aware_reference_indexes([[0.0]], [(0, 0)], [(0, 0), (1, 1)], "semantic_dtw")

    def test_shot_boundaries_require_adjacent_in_range_pairs(self):
        import json
        import tempfile
        with tempfile.TemporaryDirectory() as temporary:
            path = pathlib.Path(temporary) / "boundaries.json"
            path.write_text(json.dumps({"boundaries": [{"from_frame": 1, "to_frame": 2}]}), encoding="utf-8")
            self.assertEqual({(1, 2)}, comparator.read_shot_boundaries(path, 4))
            path.write_text(json.dumps({"boundaries": [{"from_frame": 1, "to_frame": 4}]}), encoding="utf-8")
            with self.assertRaises(ValueError): comparator.read_shot_boundaries(path, 4)

    def test_timing_repair_is_added_after_large_semantic_time_shift(self):
        rows = [{"frame": "0007", "normalized_time_offset": 0.25}]
        recommendations = comparator.video_recommendations(rows, {}, lambda _rows, _profile: [])
        self.assertEqual("SEMANTIC_TIMING_DRIFT_HIGH", recommendations[0]["code"])
        self.assertEqual("sequence_timing", recommendations[0]["target"])

    def test_shot_count_mismatch_is_a_high_priority_sequence_repair(self):
        recommendations = comparator.video_recommendations([], {}, lambda _rows, _profile: [], {"reference_shots": 2, "generated_shots": 3})
        self.assertEqual("SEMANTIC_SHOT_COUNT_MISMATCH", recommendations[0]["code"])
        self.assertEqual("shot_structure", recommendations[0]["target"])
        self.assertEqual(92, recommendations[0]["priority"])

    def test_transition_disagreement_is_zero_for_matching_focus_motion(self):
        profile = {"focus": 1}
        before = bytearray([1, 0, 0, 0])
        after = bytearray([0, 1, 0, 0])
        result = comparator.transition_disagreement(before, after, before, after, 4, 1, profile)
        self.assertEqual(0.0, result["focus_temporal_iou_error"])
        self.assertEqual(0.0, result["focus_motion_step_error"])
        self.assertEqual(0.0, result["focus_area_ratio_log_error"])

    def test_transition_disagreement_detects_wrong_focus_velocity(self):
        profile = {"focus": 1}
        reference_before = bytearray([1, 0, 0, 0, 0])
        reference_after = bytearray([0, 1, 0, 0, 0])
        generated_before = bytearray([1, 0, 0, 0, 0])
        generated_after = bytearray([0, 0, 0, 0, 1])
        result = comparator.transition_disagreement(reference_before, reference_after, generated_before, generated_after, 5, 1, profile)
        self.assertGreater(result["focus_motion_step_error"], .4)

    def test_focus_motion_vector_detects_reversed_direction_at_matching_speed(self):
        profile = {"focus": 1}
        reference_before = bytearray([0, 1, 0, 0, 0])
        reference_after = bytearray([0, 0, 1, 0, 0])
        generated_before = bytearray([0, 0, 0, 1, 0])
        generated_after = bytearray([0, 0, 1, 0, 0])
        result = comparator.transition_disagreement(reference_before, reference_after, generated_before, generated_after, 5, 1, profile)
        self.assertEqual(0.0, result["focus_motion_step_error"])
        self.assertGreater(result["focus_motion_vector_error"], .4)

    def test_reversed_focus_direction_becomes_signed_timeline_repair(self):
        rows = [{"frame": "0001", "normalized_time_offset": 0.0, "focus_motion_vector_error": .5, "reference_focus_motion_vector": {"x": .25, "y": 0}, "generated_focus_motion_vector": {"x": -.25, "y": 0}}]
        profile = {"names": ["background", "vehicle"], "focus": 1, "reference_thresholds": {"max_focus_motion_vector_error": .1}}
        recommendation = comparator.video_recommendations(rows, profile, lambda _rows, _profile: [])[0]
        self.assertEqual("REFERENCE_FOCUS_MOTION_DIRECTION_MISMATCH", recommendation["code"])
        self.assertEqual({"x": .5, "y": 0}, recommendation["suggested_motion_correction"])

    def test_focus_acceleration_disagreement_detects_different_easing(self):
        previous = {"reference_focus_motion_vector": {"x": .1, "y": 0}, "generated_focus_motion_vector": {"x": .1, "y": 0}}
        current = {"reference_focus_motion_vector": {"x": .3, "y": 0}, "generated_focus_motion_vector": {"x": .1, "y": 0}}
        result = comparator.focus_acceleration_disagreement(previous, current)
        self.assertAlmostEqual(.2, result["focus_motion_acceleration_error"])
        self.assertAlmostEqual(.2, result["suggested_focus_acceleration_correction"]["x"])
        self.assertEqual(0, result["suggested_focus_acceleration_correction"]["y"])

    def test_focus_acceleration_mismatch_becomes_easing_repair(self):
        rows = [{"frame": "0002", "normalized_time_offset": 0.0, "focus_motion_acceleration_error": .2, "reference_focus_acceleration": {"x": .2, "y": 0}, "generated_focus_acceleration": {"x": 0, "y": 0}, "suggested_focus_acceleration_correction": {"x": .2, "y": 0}}]
        profile = {"names": ["background", "vehicle"], "focus": 1, "reference_thresholds": {"max_focus_motion_acceleration_error": .1}}
        recommendation = comparator.video_recommendations(rows, profile, lambda _rows, _profile: [])[0]
        self.assertEqual("REFERENCE_FOCUS_MOTION_ACCELERATION_MISMATCH", recommendation["code"])
        self.assertEqual({"x": .2, "y": 0}, recommendation["suggested_acceleration_correction"])

    def test_class_motion_disagreement_preserves_signed_nonfocus_velocity_correction(self):
        profile = {"names": ["background", "focus", "support"], "focus": 1, "background": 0}
        reference_before = bytearray([0, 2, 0, 0, 0])
        reference_after = bytearray([0, 0, 2, 0, 0])
        generated_before = bytearray([0, 2, 0, 0, 0])
        generated_after = bytearray([2, 0, 0, 0, 0])
        motion = comparator.class_motion_disagreement(reference_before, reference_after, generated_before, generated_after, 5, 1, profile)
        self.assertEqual("support", motion[0]["name"])
        self.assertGreater(motion[0]["motion_step_error"], .4)
        self.assertGreater(motion[0]["suggested_motion_correction"]["x"], .4)

    def test_nonfocus_motion_mismatch_becomes_a_class_timeline_repair(self):
        rows = [{"frame": "0001", "normalized_time_offset": 0.0, "class_motion_errors": [{"name": "support", "motion_step_error": .25, "reference_motion_vector": {"x": .1, "y": 0}, "generated_motion_vector": {"x": -.15, "y": 0}, "suggested_motion_correction": {"x": .25, "y": 0}}]}]
        profile = {"names": ["background", "focus", "support"], "focus": 1, "reference_thresholds": {"max_class_motion_step_error": .10}}
        recommendation = comparator.video_recommendations(rows, profile, lambda _rows, _profile: [])[0]
        self.assertEqual("REFERENCE_CLASS_MOTION_STEP_MISMATCH", recommendation["code"])
        self.assertEqual("support", recommendation["target"])
        self.assertEqual(.25, recommendation["suggested_motion_correction"]["x"])

    def test_visibility_event_disagreement_detects_reference_entrance_for_any_class(self):
        profile = {"names": ["background", "focus", "support"], "focus": 1, "background": 0}
        events = comparator.class_visibility_event_disagreement(bytearray([0, 0]), bytearray([0, 2]), bytearray([0, 0]), bytearray([0, 0]), profile)
        self.assertEqual([{"name": "support", "reference_event": "enter", "generated_event": "absent"}], events)

    def test_visibility_event_mismatch_becomes_a_class_timeline_repair(self):
        rows = [{"frame": "0001", "normalized_time_offset": 0.0, "class_visibility_events": [{"name": "focus", "reference_event": "enter", "generated_event": "absent"}]}]
        profile = {"names": ["background", "focus"], "focus": 1}
        recommendation = comparator.video_recommendations(rows, profile, lambda _rows, _profile: [])[0]
        self.assertEqual("REFERENCE_CLASS_VISIBILITY_EVENT_MISMATCH", recommendation["code"])
        self.assertEqual("enter", recommendation["reference_event"])

    def test_relation_motion_disagreement_cancels_shared_motion_and_keeps_signed_correction(self):
        profile = {"relations": [{"name": "focus_to_support", "source": 1, "target": 2}]}
        reference_before = bytearray([0, 1, 2, 0, 0, 0])
        reference_after = bytearray([0, 0, 1, 2, 0, 0])
        generated_before = bytearray([0, 1, 2, 0, 0, 0])
        generated_after = bytearray([0, 1, 0, 0, 2, 0])
        self.assertEqual(0.0, comparator.relation_motion_disagreement(reference_before, reference_after, reference_before, reference_after, 6, 1, profile)[0]["motion_step_error"])
        relation = comparator.relation_motion_disagreement(reference_before, reference_after, generated_before, generated_after, 6, 1, profile)[0]
        self.assertEqual("focus_to_support", relation["name"])
        self.assertGreater(relation["motion_step_error"], .1)
        self.assertLess(relation["suggested_relative_motion_correction"]["x"], 0)

    def test_relation_motion_mismatch_becomes_a_relation_timeline_repair(self):
        rows = [{"frame": "0001", "normalized_time_offset": 0.0, "relation_motion_errors": [{"name": "vehicle_to_trailer", "motion_step_error": .25, "reference_relative_motion": {"x": 0, "y": 0}, "generated_relative_motion": {"x": .25, "y": 0}, "suggested_relative_motion_correction": {"x": -.25, "y": 0}}]}]
        recommendation = comparator.video_recommendations(rows, {"reference_thresholds": {"max_relation_motion_step_error": .1}}, lambda _rows, _profile: [])[0]
        self.assertEqual("REFERENCE_RELATION_MOTION_MISMATCH", recommendation["code"])
        self.assertEqual("vehicle_to_trailer", recommendation["target"])

    def test_cli_serializes_class_motion_evidence_and_repair(self):
        import csv
        import json
        import subprocess
        import tempfile
        from PIL import Image
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            reference, generated = root / "reference", root / "generated"
            reference.mkdir(); generated.mkdir()
            profile = root / "profile.json"
            profile.write_text(json.dumps({"name": "motion-test", "classes": [{"name": "background", "rgb": [0, 0, 0], "background": True}, {"name": "focus", "rgb": [255, 0, 0]}, {"name": "support", "rgb": [0, 255, 0]}], "focus_class": "focus", "reference_thresholds": {"max_class_motion_step_error": .1}}), encoding="utf-8")
            for directory, support_positions in ((reference, (2, 5)), (generated, (2, 0))):
                for index, position in enumerate(support_positions):
                    image = Image.new("RGB", (8, 2), (0, 0, 0))
                    image.putpixel((4, 0), (255, 0, 0)); image.putpixel((position, 1), (0, 255, 0))
                    image.save(directory / f"semantic_{index:04d}.png")
            output = root / "output"
            subprocess.run(["python3", str(SCRIPT), str(reference), str(generated), str(output), "--profile", str(profile), "--alignment", "normalized_time"], check=True, capture_output=True, text=True)
            with (output / "reference-semantic-video-comparison.csv").open(newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
            plan = json.loads((output / "reference-semantic-video-repair-plan.json").read_text(encoding="utf-8"))
        evidence = next(item for item in json.loads(rows[1]["class_motion_errors"]) if item["name"] == "support")
        self.assertGreater(evidence["suggested_motion_correction"]["x"], .1)
        self.assertTrue(any(item["code"] == "REFERENCE_CLASS_MOTION_STEP_MISMATCH" and item["target"] == "support" for item in plan["recommendations"]))

    def test_cli_serializes_reference_visibility_event_mismatch(self):
        import csv
        import json
        import subprocess
        import tempfile
        from PIL import Image
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            reference, generated = root / "reference", root / "generated"
            reference.mkdir(); generated.mkdir()
            profile = root / "profile.json"
            profile.write_text(json.dumps({"name": "visibility-test", "classes": [{"name": "background", "rgb": [0, 0, 0], "background": True}, {"name": "vehicle", "rgb": [255, 0, 0]}], "focus_class": "vehicle"}), encoding="utf-8")
            for directory, second_visible in ((reference, True), (generated, False)):
                for index in range(2):
                    image = Image.new("RGB", (4, 2), (0, 0, 0))
                    if index == 0 or second_visible:
                        image.putpixel((1, 1), (255, 0, 0))
                    image.save(directory / f"semantic_{index:04d}.png")
            output = root / "output"
            subprocess.run(["python3", str(SCRIPT), str(reference), str(generated), str(output), "--profile", str(profile), "--alignment", "normalized_time"], check=True, capture_output=True, text=True)
            with (output / "reference-semantic-video-comparison.csv").open(newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
            plan = json.loads((output / "reference-semantic-video-repair-plan.json").read_text(encoding="utf-8"))
        event = json.loads(rows[1]["class_visibility_events"])[0]
        self.assertEqual({"name": "vehicle", "reference_event": "visible", "generated_event": "exit"}, event)
        self.assertTrue(any(item["code"] == "REFERENCE_CLASS_VISIBILITY_EVENT_MISMATCH" and item["target"] == "vehicle" for item in plan["recommendations"]))

    def test_reference_motion_mismatch_becomes_a_timeline_repair(self):
        rows = [{"frame": "0001", "normalized_time_offset": 0.0, "focus_motion_step_error": .25, "focus_temporal_iou_error": None, "focus_area_ratio_log_error": None}]
        profile = {"names": ["background", "vehicle"], "focus": 1, "reference_thresholds": {"max_focus_motion_step_error": .10}}
        recommendation = comparator.video_recommendations(rows, profile, lambda _rows, _profile: [])[0]
        self.assertEqual("REFERENCE_FOCUS_MOTION_STEP_MISMATCH", recommendation["code"])
        self.assertEqual("vehicle", recommendation["target"])

    def test_cli_reports_shot_indices_and_skips_cross_cut_dynamics(self):
        import csv
        import json
        import subprocess
        import tempfile
        from PIL import Image
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            reference, generated = root / "reference", root / "generated"
            reference.mkdir(); generated.mkdir()
            for index, x in enumerate((1, 2, 5, 6)):
                for directory in (reference, generated):
                    image = Image.new("RGB", (8, 8), (0, 0, 0)); image.putpixel((x, 4), (255, 0, 0)); image.save(directory / f"semantic_{index:04d}.png")
            boundaries = root / "boundaries.json"
            boundaries.write_text(json.dumps({"boundaries": [{"from_frame": 1, "to_frame": 2}]}), encoding="utf-8")
            output = root / "output"
            subprocess.run(["python3", str(SCRIPT), str(reference), str(generated), str(output), "--reference-shot-boundaries", str(boundaries), "--generated-shot-boundaries", str(boundaries)], check=True, capture_output=True, text=True)
            with (output / "reference-semantic-video-comparison.csv").open(newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
            plan = json.loads((output / "reference-semantic-video-repair-plan.json").read_text(encoding="utf-8"))
        self.assertIn("focus_motion_acceleration_error", rows[0])
        self.assertEqual(["0", "0", "1", "1"], [row["generated_shot"] for row in rows])
        self.assertEqual("", rows[2]["focus_motion_step_error"])
        self.assertEqual([{"from_frame": 1, "to_frame": 2}], plan["generated_shot_boundaries"])

    def test_cli_emits_shot_structure_repair_when_paired_reports_disagree(self):
        import json
        import subprocess
        import tempfile
        from PIL import Image
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            reference, generated = root / "reference", root / "generated"
            reference.mkdir(); generated.mkdir()
            for index in range(4):
                for directory in (reference, generated):
                    image = Image.new("RGB", (4, 4), (0, 0, 0)); image.putpixel((index % 4, 2), (255, 0, 0)); image.save(directory / f"semantic_{index:04d}.png")
            reference_boundaries, generated_boundaries = root / "reference-boundaries.json", root / "generated-boundaries.json"
            reference_boundaries.write_text(json.dumps({"boundaries": [{"from_frame": 1, "to_frame": 2}]}), encoding="utf-8")
            generated_boundaries.write_text(json.dumps({"boundaries": [{"from_frame": 0, "to_frame": 1}, {"from_frame": 2, "to_frame": 3}]}), encoding="utf-8")
            output = root / "output"
            subprocess.run(["python3", str(SCRIPT), str(reference), str(generated), str(output), "--reference-shot-boundaries", str(reference_boundaries), "--generated-shot-boundaries", str(generated_boundaries)], check=True, capture_output=True, text=True)
            plan = json.loads((output / "reference-semantic-video-repair-plan.json").read_text(encoding="utf-8"))
        self.assertEqual({"reference_shots": 2, "generated_shots": 3}, plan["shot_structure_mismatch"])
        self.assertTrue(any(item["code"] == "SEMANTIC_SHOT_COUNT_MISMATCH" for item in plan["recommendations"]))


if __name__ == "__main__":
    unittest.main()
