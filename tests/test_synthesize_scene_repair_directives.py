import importlib.util
import pathlib
import unittest


SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "synthesize-scene-repair-directives.py"
SPEC = importlib.util.spec_from_file_location("scene_repair_directives", SCRIPT)
directives = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(directives)


class SceneRepairDirectiveTests(unittest.TestCase):
    def test_centroid_directive_preserves_signed_correction(self):
        plan = {"profile": "product", "recommendations": [{"code": "FOCUS_CENTROID_DRIFT_HIGH", "frame": "0007", "target": "product", "priority": 80, "observed": 0.3, "threshold": 0.15, "suggested_screen_correction": {"x": -0.2, "y": 0.1}}]}
        result = directives.synthesize(plan)
        directive = result["directives"][0]
        self.assertEqual("focus.screen_position", directive["control"])
        self.assertEqual({"x": -0.2, "y": 0.1}, directive["value"])

    def test_area_ratio_maps_to_inverse_square_root_visible_scale(self):
        plan = {"recommendations": [{"code": "FOCUS_AREA_RATIO_OUT_OF_RANGE", "frame": "0000", "target": "vehicle", "priority": 70, "observed": 4.0, "threshold": [0.75, 1.25]}]}
        directive = directives.synthesize(plan)["directives"][0]
        self.assertEqual("focus.visible_scale", directive["control"])
        self.assertAlmostEqual(0.5, directive["value"])

    def test_unknown_or_malformed_recommendations_do_not_create_controls(self):
        plan = {"recommendations": [{"code": "UNRECOGNIZED", "frame": "0000", "target": "x"}, {"code": "FOCUS_CENTROID_DRIFT_HIGH", "frame": "0001", "target": "x"}]}
        self.assertEqual([], directives.synthesize(plan)["directives"])

    def test_boundary_repair_maps_to_generic_silhouette_control(self):
        plan = {"recommendations": [{"code": "FOCUS_BOUNDARY_F1_LOW", "frame": "0001", "target": "person", "priority": 76, "observed": 0.2, "threshold": 0.5}]}
        directive = directives.synthesize(plan)["directives"][0]
        self.assertEqual("focus.silhouette", directive["control"])
        self.assertEqual("increase_boundary_agreement", directive["operation"])

    def test_safe_area_repair_maps_to_framing_control(self):
        plan = {"recommendations": [{"code": "FOCUS_ACTION_SAFE_AREA_VIOLATION", "frame": "0001", "target": "person", "priority": 82, "observed": True, "threshold": 0.05}]}
        directive = directives.synthesize(plan)["directives"][0]
        self.assertEqual("focus.action_safe_area", directive["control"])
        self.assertEqual(0.05, directive["value"])

    def test_appearance_repair_maps_to_lighting_control(self):
        plan = {"recommendations": [{"code": "APPEARANCE_LUMINANCE_DRIFT", "frame": "0001", "target": "scene_lighting", "priority": 50, "observed": 0.1, "threshold": 0.08, "suggested_luminance_correction": -0.1}]}
        directive = directives.synthesize(plan)["directives"][0]
        self.assertEqual("scene.luminance", directive["control"])
        self.assertAlmostEqual(-0.1, directive["value"])

    def test_secondary_class_topology_repair_remains_profile_generic(self):
        plan = {"profile": "product", "recommendations": [{"code": "CLASS_COMPONENT_COUNT_MISMATCH", "frame": "0001", "target": "label", "priority": 58, "observed": 2, "threshold": 1}]}
        directive = directives.synthesize(plan)["directives"][0]
        self.assertEqual("class.label.instance_topology", directive["control"])
        self.assertEqual("match_reference_components", directive["operation"])

    def test_secondary_class_centroid_repair_maps_to_class_screen_control(self):
        plan = {"profile": "product", "recommendations": [{"code": "CLASS_CENTROID_DRIFT_HIGH", "frame": "0001", "target": "label", "priority": 62, "observed": 0.3, "threshold": 0.2, "suggested_screen_correction": {"x": -0.2, "y": 0.1}}]}
        directive = directives.synthesize(plan)["directives"][0]
        self.assertEqual("class.label.screen_position", directive["control"])
        self.assertEqual({"x": -0.2, "y": 0.1}, directive["value"])

    def test_focus_context_separation_maps_to_generic_lighting_control(self):
        plan = {"profile": "product", "recommendations": [{"code": "FOCUS_CONTEXT_SEPARATION_LOW", "frame": "0001", "target": "product", "priority": 52, "observed": {"luminance_delta": 0.01, "mean_color_distance": 0.02}, "threshold": {"min_luminance_delta": 0.08, "min_color_distance": 0.12}}]}
        directive = directives.synthesize(plan)["directives"][0]
        self.assertEqual("focus.context_separation", directive["control"])
        self.assertEqual("increase_visible_contrast", directive["operation"])

    def test_class_appearance_repair_is_scoped_to_the_semantic_class(self):
        plan = {"recommendations": [{"code": "CLASS_APPEARANCE_COLOR_DRIFT", "frame": "0001", "target": "product", "priority": 44, "observed": .2, "threshold": .08, "suggested_rgb_correction": {"r": -.2, "g": 0.0, "b": .1}}]}
        directive = directives.synthesize(plan)["directives"][0]
        self.assertEqual("class.product.color_balance", directive["control"])
        self.assertEqual({"r": -.2, "g": 0.0, "b": .1}, directive["value"])

    def test_class_texture_contrast_repair_targets_material_detail(self):
        plan = {"recommendations": [{"code": "CLASS_APPEARANCE_TEXTURE_CONTRAST_DRIFT", "frame": "0001", "target": "product", "priority": 43, "observed": -.2, "threshold": .08, "suggested_luminance_contrast_correction": .2}]}
        directive = directives.synthesize(plan)["directives"][0]
        self.assertEqual("class.product.material_detail_contrast", directive["control"])
        self.assertEqual(.2, directive["value"])

    def test_focus_material_contrast_flicker_maps_to_timeline_material_control(self):
        directive = directives.directive_for({"code": "FOCUS_MATERIAL_CONTRAST_FLICKER", "frame": "0001", "target": "product", "priority": 51, "observed": .2, "threshold": .08})
        self.assertEqual("timeline.focus.material_detail_contrast", directive["control"])

    def test_relative_depth_repair_maps_to_generic_scene_geometry_control(self):
        plan = {"recommendations": [{"code": "DEPTH_ORDER_CORRELATION_LOW", "frame": "reference", "target": "scene_depth", "priority": 68, "observed": .4, "threshold": .75}]}
        directive = directives.synthesize(plan)["directives"][0]
        self.assertEqual("scene.depth_order", directive["control"])
        self.assertEqual("increase_relative_depth_agreement", directive["operation"])

    def test_depth_edge_repair_targets_occlusion_boundary_control(self):
        directive = directives.directive_for({"code": "DEPTH_DISCONTINUITY_EDGE_F1_LOW", "frame": "depth_0001", "target": "scene_depth_edges", "priority": 67})
        self.assertEqual("scene.depth_discontinuities", directive["control"])
        self.assertEqual("align_occlusion_and_silhouette_boundaries", directive["operation"])

    def test_class_and_temporal_depth_findings_become_distinct_directives(self):
        plan = {"recommendations": [
            {"code": "CLASS_DEPTH_ORDER_MISMATCH", "frame": "0002", "target": "class_depth_order.chair_before_desk", "priority": 70},
            {"code": "DEPTH_AGREEMENT_TEMPORAL_STEP_HIGH", "frame": "depth_0003", "target": "scene_depth_temporal_stability", "priority": 66},
        ]}
        directives_result = directives.synthesize(plan)["directives"]
        self.assertEqual("relation.depth_order.class_depth_order.chair_before_desk", directives_result[0]["control"])
        self.assertEqual("timeline.depth_order_stability", directives_result[1]["control"])

    def test_depth_polarity_flip_maps_to_temporal_depth_stability(self):
        directive = directives.directive_for({"code": "DEPTH_POLARITY_FLIP", "frame": "depth_0001", "target": "scene_depth_temporal_stability", "priority": 69})
        self.assertEqual("timeline.depth_order_stability", directive["control"])
        self.assertEqual("prevent_adjacent_front_back_order_reversal", directive["operation"])

    def test_structural_image_repair_maps_to_generic_scene_structure_control(self):
        directive = directives.directive_for({"code": "STRUCTURE_EDGE_F1_LOW", "frame": "0000", "target": "scene_structure", "priority": 52, "observed": 0.2, "threshold": 0.5})
        self.assertEqual("scene.image_structure", directive["control"])
        self.assertIn("camera.pose", directive["alternatives"])
        self.assertEqual("increase_reference_agreement", directive["operation"])

    def test_temporal_motion_repair_maps_to_timeline_control(self):
        directive = directives.directive_for({"code": "FOCUS_TEMPORAL_CENTROID_STEP_HIGH", "frame": "0001", "target": "vehicle", "priority": 80, "observed": .4, "threshold": .15})
        self.assertEqual("timeline.focus_motion_continuity", directive["control"])
        self.assertEqual("reduce_adjacent_frame_discontinuity", directive["operation"])

    def test_class_motion_repair_maps_signed_velocity_to_class_timeline_control(self):
        directive = directives.directive_for({"code": "REFERENCE_CLASS_MOTION_STEP_MISMATCH", "frame": "0001", "target": "support", "priority": 71, "observed": .25, "threshold": .1, "suggested_motion_correction": {"x": .25, "y": -.1}})
        self.assertEqual("timeline.class.support.screen_motion", directive["control"])
        self.assertEqual("add_normalized_velocity_correction", directive["operation"])
        self.assertEqual({"x": .25, "y": -.1}, directive["value"])

    def test_class_visibility_event_repair_maps_to_timeline_visibility(self):
        directive = directives.directive_for({"code": "REFERENCE_CLASS_VISIBILITY_EVENT_MISMATCH", "frame": "0001", "target": "vehicle", "priority": 73, "observed": {"reference_event": "enter", "generated_event": "absent"}, "threshold": "matching reference visibility event", "reference_event": "enter", "generated_event": "absent"})
        self.assertEqual("timeline.class.vehicle.visibility", directive["control"])
        self.assertEqual("match_reference_visibility_event", directive["operation"])
        self.assertEqual("enter", directive["value"])

    def test_relation_motion_repair_maps_signed_velocity_to_relation_timeline_control(self):
        directive = directives.directive_for({"code": "REFERENCE_RELATION_MOTION_MISMATCH", "frame": "0001", "target": "vehicle_to_trailer", "priority": 72, "observed": .25, "threshold": .1, "suggested_relative_motion_correction": {"x": -.25, "y": .1}})
        self.assertEqual("timeline.relation.vehicle_to_trailer.relative_motion", directive["control"])
        self.assertEqual("add_normalized_relative_velocity_correction", directive["operation"])
        self.assertEqual({"x": -.25, "y": .1}, directive["value"])

    def test_temporal_area_pumping_maps_to_framing_continuity(self):
        directive = directives.directive_for({"code": "FOCUS_AREA_PUMPING", "frame": "0001", "target": "vehicle", "priority": 75, "observed": 2.0, "threshold": [.6, 1.6]})
        self.assertEqual("timeline.focus_framing_continuity", directive["control"])
        self.assertEqual("stabilize_visible_area", directive["operation"])

    def test_temporal_speed_change_maps_to_easing_control(self):
        directive = directives.directive_for({"code": "FOCUS_TEMPORAL_SPEED_CHANGE_HIGH", "frame": "0002", "target": "vehicle", "priority": 79, "observed": .3, "threshold": .2})
        self.assertEqual("timeline.focus_motion_easing", directive["control"])
        self.assertEqual("smooth_screen_space_speed_change", directive["operation"])

    def test_shot_count_mismatch_maps_to_timeline_shot_structure(self):
        directive = directives.directive_for({"code": "SEMANTIC_SHOT_COUNT_MISMATCH", "frame": "sequence", "target": "shot_structure", "priority": 92, "observed": {"reference_shots": 2, "generated_shots": 3}, "threshold": 2})
        self.assertEqual("timeline.shot_structure", directive["control"])
        self.assertEqual("match_reference_shot_count", directive["operation"])

    def test_sequence_visibility_and_context_repairs_have_generator_controls(self):
        absent = directives.directive_for({"code": "FOCUS_ABSENT_FRACTION_HIGH", "frame": "sequence", "target": "vehicle", "priority": 90, "observed": .5, "threshold": .1})
        context = directives.directive_for({"code": "FOCUS_CONTEXT_CLASS_DIVERSITY_LOW", "frame": "0002", "target": "vehicle", "priority": 70, "observed": 1, "threshold": 2})
        self.assertEqual("timeline.focus_visibility", absent["control"])
        self.assertEqual("scene.context_diversity", context["control"])

    def test_reference_motion_mismatch_maps_to_aligned_timeline_control(self):
        directive = directives.directive_for({"code": "REFERENCE_FOCUS_MOTION_STEP_MISMATCH", "frame": "0001", "target": "vehicle", "priority": 75, "observed": .2, "threshold": .1})
        self.assertEqual("timeline.focus_motion_reference", directive["control"])

    def test_reference_focus_direction_mismatch_uses_existing_reference_motion_control(self):
        directive = directives.directive_for({"code": "REFERENCE_FOCUS_MOTION_DIRECTION_MISMATCH", "frame": "0001", "target": "vehicle", "priority": 76, "observed": .5, "threshold": .1, "suggested_motion_correction": {"x": .5, "y": 0}})
        self.assertEqual("timeline.focus_motion_reference", directive["control"])
        self.assertEqual("match_aligned_reference_dynamics", directive["operation"])

    def test_reference_focus_acceleration_mismatch_maps_to_easing_control(self):
        directive = directives.directive_for({"code": "REFERENCE_FOCUS_MOTION_ACCELERATION_MISMATCH", "frame": "0002", "target": "vehicle", "priority": 73, "observed": .2, "threshold": .1, "suggested_acceleration_correction": {"x": .2, "y": -.1}})
        self.assertEqual("timeline.focus_motion_easing", directive["control"])
        self.assertEqual("add_normalized_acceleration_correction", directive["operation"])
        self.assertEqual({"x": .2, "y": -.1}, directive["value"])

    def test_temporal_relation_drift_maps_to_timeline_relation_control(self):
        directive = directives.directive_for({"code": "RELATION_TEMPORAL_DRIFT_HIGH", "frame": "0001", "target": "product_on_table", "priority": 74, "observed": .3, "threshold": .15})
        self.assertEqual("timeline.relation.product_on_table.relative_position", directive["control"])

    def test_perceptual_feature_repair_maps_to_generic_scene_similarity_control(self):
        directive = directives.directive_for({"code": "PERCEPTUAL_FEATURE_DISTANCE_HIGH", "frame": "0001", "target": "scene_perceptual_similarity", "priority": 48, "observed": .4, "threshold": .25})
        self.assertEqual("scene.perceptual_similarity", directive["control"])
        self.assertEqual("increase_local_feature_agreement", directive["operation"])

    def test_class_perceptual_repair_is_scoped_to_its_semantic_class(self):
        directive = directives.directive_for({"code": "CLASS_PERCEPTUAL_FEATURE_DISTANCE_HIGH", "frame": "0001", "target": "dome", "priority": 50, "observed": .4, "threshold": .2, "semantic_patch_iou": .8})
        self.assertEqual("class.dome.perceptual_similarity", directive["control"])
        self.assertEqual(.8, directive["semantic_patch_iou"])

    def test_class_perceptual_temporal_repair_is_scoped_to_its_timeline(self):
        directive = directives.directive_for({"code": "CLASS_PERCEPTUAL_TEMPORAL_DISCONTINUITY_HIGH", "frame": "0001", "target": "dome", "priority": 56, "observed": .4, "threshold": .2, "temporal_patch_iou": .7})
        self.assertEqual("timeline.class.dome.perceptual_continuity", directive["control"])
        self.assertEqual(.7, directive["temporal_patch_iou"])

    def test_class_anchor_drift_repair_is_scoped_to_its_timeline(self):
        directive = directives.directive_for({"code": "CLASS_PERCEPTUAL_ANCHOR_DRIFT_HIGH", "frame": "0002", "target": "dome", "priority": 55, "observed": .4, "threshold": .2, "anchor_patch_iou": .7})
        self.assertEqual("timeline.class.dome.perceptual_anchor_stability", directive["control"])
        self.assertEqual(.7, directive["anchor_patch_iou"])

    def test_perceptual_temporal_repair_maps_to_timeline_continuity_control(self):
        directive = directives.directive_for({"code": "PERCEPTUAL_TEMPORAL_DISCONTINUITY_HIGH", "frame": "0001", "target": "scene_perceptual_continuity", "priority": 57, "observed": .4, "threshold": .2})
        self.assertEqual("timeline.perceptual_continuity", directive["control"])
        self.assertEqual("reduce_adjacent_feature_discontinuity", directive["operation"])

    def test_perceptual_patch_repair_preserves_local_screen_position(self):
        directive = directives.directive_for({"code": "PERCEPTUAL_PATCH_DISTANCE_HIGH", "frame": "0001", "target": "scene_perceptual_locality", "priority": 52, "observed": .4, "threshold": .2, "suggested_screen_position": {"x": .25, "y": .75}})
        self.assertEqual("scene.perceptual_locality", directive["control"])
        self.assertEqual({"x": .25, "y": .75}, directive["value"])

    def test_perceptual_patch_alignment_preserves_signed_correction(self):
        directive = directives.directive_for({"code": "PERCEPTUAL_PATCH_ALIGNMENT_DRIFT_HIGH", "frame": "0001", "target": "scene_perceptual_alignment", "priority": 64, "observed": .5, "threshold": .2, "suggested_screen_correction": {"x": -.25, "y": .5}})
        self.assertEqual("scene.perceptual_patch_alignment", directive["control"])
        self.assertEqual({"x": -.25, "y": .5}, directive["value"])


if __name__ == "__main__":
    unittest.main()
