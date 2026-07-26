#!/usr/bin/env python3
"""Translate semantic-critic repair plans into generic generator control directives."""
import argparse
import json
import math
import pathlib


def directive_for(recommendation):
    code = recommendation.get("code")
    frame = recommendation.get("frame")
    target = recommendation.get("target")
    base = {"code": code, "frame": frame, "target": target, "priority": recommendation.get("priority", 0), "observed": recommendation.get("observed"), "threshold": recommendation.get("threshold")}
    if code == "FOCUS_CENTROID_DRIFT_HIGH":
        correction = recommendation.get("suggested_screen_correction")
        if not isinstance(correction, dict) or not all(isinstance(correction.get(axis), (int, float)) for axis in ("x", "y")):
            return None
        return {**base, "control": "focus.screen_position", "operation": "add_normalized_screen_offset", "value": {"x": correction["x"], "y": correction["y"]}, "alternatives": ["camera.target_screen_position", "focus.world_position"], "reason": "Align the focus centroid with the reference in image space."}
    if code == "CLASS_CENTROID_DRIFT_HIGH":
        correction = recommendation.get("suggested_screen_correction")
        if not isinstance(correction, dict) or not all(isinstance(correction.get(axis), (int, float)) for axis in ("x", "y")):
            return None
        return {**base, "control": f"class.{target}.screen_position", "operation": "add_normalized_screen_offset", "value": {"x": correction["x"], "y": correction["y"]}, "alternatives": ["camera.target_screen_position", f"class.{target}.world_position", "camera.composition"], "reason": "Align this class's visible centroid with the reference in image space."}
    if code == "FOCUS_ACTION_SAFE_AREA_VIOLATION":
        return {**base, "control": "focus.action_safe_area", "operation": "move_inside_profile_inset", "value": recommendation.get("threshold"), "alternatives": ["camera.framing", "focus.world_position", "camera.path_keyframes"], "reason": "Keep the visible focus inside the declared action-safe inset unless the edge composition is intentional."}
    if code == "FOCUS_AREA_RATIO_OUT_OF_RANGE":
        ratio = recommendation.get("observed")
        if not isinstance(ratio, (int, float)) or ratio <= 0:
            return None
        scale = 1.0 / math.sqrt(ratio)
        return {**base, "control": "focus.visible_scale", "operation": "multiply", "value": scale, "alternatives": ["camera.distance", "camera.field_of_view", "focus.occlusion"], "reason": "Approximate the reference visible focus area; choose one scene control, then rerender."}
    if code == "FOCUS_BOUNDING_BOX_IOU_LOW":
        return {**base, "control": "focus.framing_extent", "operation": "match_reference", "value": None, "alternatives": ["camera.distance", "camera.field_of_view", "focus.scale", "focus.pose", "focus.occlusion"], "reason": "Match the focus bounding box before fine silhouette changes."}
    if code == "FOCUS_BOUNDARY_F1_LOW":
        return {**base, "control": "focus.silhouette", "operation": "increase_boundary_agreement", "value": None, "alternatives": ["focus.mesh", "focus.pose", "focus.scale", "focus.occlusion"], "reason": "Improve the visible focus outline after its framing is matched."}
    if code in ("FOCUS_IOU_LOW", "CLASS_IOU_LOW"):
        return {**base, "control": f"class.{target}.visibility", "operation": "increase_match", "value": None, "alternatives": ["class.geometry", "class.placement", "class.occlusion", "class.reference_mapping"], "reason": "Restore the class's visible semantic evidence."}
    if code == "FOCUS_COMPONENT_COUNT_MISMATCH":
        return {**base, "control": "focus.instance_topology", "operation": "match_reference_components", "value": None, "alternatives": ["focus.instance_count", "focus.occlusion", "focus.fragmentation"], "reason": "Resolve missing, duplicated, merged, or fragmented focus instances."}
    if code == "FOCUS_CONTEXT_SEPARATION_LOW":
        return {**base, "control": "focus.context_separation", "operation": "increase_visible_contrast", "value": None, "alternatives": ["lighting.key_intensity", "lighting.fill_intensity", "lighting.rim_intensity", "lighting.color", "focus.material", "camera.framing"], "reason": "Make the focus distinguishable from its visible semantic context without losing its semantic evidence."}
    if code == "FOCUS_MATERIAL_CONTRAST_FLICKER":
        return {**base, "control": "timeline.focus.material_detail_contrast", "operation": "reduce_adjacent_frame_contrast_discontinuity", "value": None, "alternatives": ["focus.albedo_texture", "focus.emission", "focus.local_lighting", "focus.post_process", "focus.visibility", "shot.cut"], "reason": "Keep within-focus material/detail contrast stable between adjacent frames unless a change is intentional."}
    if code == "CLASS_COMPONENT_COUNT_MISMATCH":
        return {**base, "control": f"class.{target}.instance_topology", "operation": "match_reference_components", "value": None, "alternatives": [f"class.{target}.instance_count", f"class.{target}.occlusion", f"class.{target}.fragmentation"], "reason": "Resolve missing, duplicated, merged, or fragmented instances of this semantic class."}
    if code == "RELATION_DRIFT_HIGH":
        return {**base, "control": f"relation.{target}.relative_position", "operation": "match_reference", "value": None, "alternatives": ["camera.composition", "source.world_position", "target.world_position", "occlusion"], "reason": "Correct the relative composition of the linked semantic classes."}
    if code == "RELATION_TEMPORAL_DRIFT_HIGH":
        return {**base, "control": f"timeline.relation.{target}.relative_position", "operation": "stabilize_relative_motion", "value": None, "alternatives": ["camera.path_keyframes", "source.animation", "target.animation", "parenting", "occlusion", "shot.cut"], "reason": "Keep the declared class relationship stable through the transition unless the change is intentional."}
    if code == "SEMANTIC_TIMING_DRIFT_HIGH":
        return {**base, "control": "timeline.semantic_event_timing", "operation": "match_reference", "value": None, "alternatives": ["animation.speed", "camera.path_keyframes", "shot.duration"], "reason": "Reduce the semantic time shift needed to align the sequence."}
    if code == "SEMANTIC_SHOT_COUNT_MISMATCH":
        return {**base, "control": "timeline.shot_structure", "operation": "match_reference_shot_count", "value": recommendation.get("threshold"), "alternatives": ["shot.cut", "shot.duration", "camera.path_keyframes", "animation.event_timing"], "reason": "Match the reference shot structure before using global temporal alignment to guide local scene repairs."}
    if code in ("REFERENCE_FOCUS_TEMPORAL_IOU_MISMATCH", "REFERENCE_FOCUS_MOTION_STEP_MISMATCH", "REFERENCE_FOCUS_MOTION_DIRECTION_MISMATCH"):
        return {**base, "control": "timeline.focus_motion_reference", "operation": "match_aligned_reference_dynamics", "value": None, "alternatives": ["camera.path_keyframes", "animation.interpolation", "animation.speed", "focus.pose", "focus.occlusion"], "reason": "Match the reference focus motion and silhouette evolution after semantic frame alignment."}
    if code == "REFERENCE_FOCUS_MOTION_ACCELERATION_MISMATCH":
        correction = recommendation.get("suggested_acceleration_correction")
        if not isinstance(correction, dict) or not all(isinstance(correction.get(axis), (int, float)) and -1 <= correction[axis] <= 1 for axis in ("x", "y")):
            return None
        return {**base, "control": "timeline.focus_motion_easing", "operation": "add_normalized_acceleration_correction", "value": correction, "alternatives": ["camera.path_keyframes", "camera.interpolation", "focus.animation", "animation.interpolation", "shot.duration"], "reason": "Correct focus acceleration toward the aligned reference without changing its unrelated static composition."}
    if code == "REFERENCE_CLASS_MOTION_STEP_MISMATCH":
        correction = recommendation.get("suggested_motion_correction")
        if not isinstance(correction, dict) or not all(isinstance(correction.get(axis), (int, float)) and -1 <= correction[axis] <= 1 for axis in ("x", "y")):
            return None
        return {**base, "control": f"timeline.class.{target}.screen_motion", "operation": "add_normalized_velocity_correction", "value": correction, "alternatives": ["camera.path_keyframes", f"class.{target}.animation", f"class.{target}.parenting", f"class.{target}.occlusion", "shot.cut"], "reason": "Correct this class's signed screen-space velocity toward the aligned reference transition."}
    if code == "REFERENCE_CLASS_VISIBILITY_EVENT_MISMATCH":
        reference_event, generated_event = recommendation.get("reference_event"), recommendation.get("generated_event")
        if reference_event not in ("enter", "exit", "visible", "absent") or generated_event not in ("enter", "exit", "visible", "absent"):
            return None
        return {**base, "reference_event": reference_event, "generated_event": generated_event, "control": f"timeline.class.{target}.visibility", "operation": "match_reference_visibility_event", "value": reference_event, "alternatives": [f"class.{target}.animation", f"class.{target}.culling", f"class.{target}.occlusion", "camera.path_keyframes", "shot.cut"], "reason": "Match this class's reference enter, exit, or sustained-visibility timing on the aligned transition."}
    if code == "REFERENCE_RELATION_MOTION_MISMATCH":
        correction = recommendation.get("suggested_relative_motion_correction")
        if not isinstance(correction, dict) or not all(isinstance(correction.get(axis), (int, float)) and -1 <= correction[axis] <= 1 for axis in ("x", "y")):
            return None
        return {**base, "control": f"timeline.relation.{target}.relative_motion", "operation": "add_normalized_relative_velocity_correction", "value": correction, "alternatives": ["camera.path_keyframes", "source.animation", "target.animation", "parenting", "occlusion", "shot.cut"], "reason": "Correct the linked classes' signed relative velocity toward the aligned reference transition."}
    if code == "REFERENCE_FOCUS_AREA_DYNAMICS_MISMATCH":
        return {**base, "control": "timeline.focus_framing_reference", "operation": "match_aligned_reference_area_dynamics", "value": None, "alternatives": ["camera.distance", "camera.field_of_view", "camera.path_keyframes", "focus.scale", "focus.occlusion"], "reason": "Match the reference focus visible-area evolution after semantic frame alignment."}
    if code == "FOCUS_TEMPORAL_ABSENT":
        return {**base, "control": "timeline.focus_visibility", "operation": "maintain_or_intentionally_time_visibility", "value": None, "alternatives": ["focus.culling", "focus.occlusion", "camera.path_keyframes", "shot.cut"], "reason": "Avoid an unintended focus disappearance between adjacent video frames."}
    if code in ("FOCUS_TEMPORAL_IOU_LOW", "FOCUS_TEMPORAL_CENTROID_STEP_HIGH"):
        return {**base, "control": "timeline.focus_motion_continuity", "operation": "reduce_adjacent_frame_discontinuity", "value": None, "alternatives": ["animation.interpolation", "camera.path_keyframes", "focus.pose", "focus.occlusion", "shot.cut"], "reason": "Make focus motion and silhouette evolution continuous unless the transition is an intentional cut."}
    if code == "FOCUS_TEMPORAL_SPEED_CHANGE_HIGH":
        return {**base, "control": "timeline.focus_motion_easing", "operation": "smooth_screen_space_speed_change", "value": None, "alternatives": ["animation.keyframe_tangents", "camera.path_keyframes", "camera.damping", "animation.timing", "shot.cut"], "reason": "Remove an unintended adjacent-frame acceleration/deceleration pop without prescribing a motion direction."}
    if code == "FOCUS_AREA_PUMPING":
        return {**base, "control": "timeline.focus_framing_continuity", "operation": "stabilize_visible_area", "value": None, "alternatives": ["camera.distance", "camera.field_of_view", "camera.path_keyframes", "focus.scale", "focus.occlusion"], "reason": "Prevent unintended frame-to-frame focus scale or framing pumping."}
    if code == "FOCUS_FRAGMENTATION_HIGH":
        return {**base, "control": "timeline.focus_silhouette_continuity", "operation": "reduce_fragmentation", "value": None, "alternatives": ["focus.mesh", "focus.pose", "focus.occlusion", "semantic.mapping"], "reason": "Keep the visible focus silhouette coherent through the sequence."}
    if code == "FOCUS_COMPONENT_CHANGE_HIGH":
        return {**base, "control": "timeline.focus_occlusion_continuity", "operation": "smooth_topology_transition", "value": None, "alternatives": ["focus.occlusion", "focus.animation", "camera.path_keyframes", "shot.cut"], "reason": "Avoid unexplained focus component pops between adjacent frames."}
    if code == "FOCUS_SCREEN_DIRECTION_REVERSALS_HIGH":
        return {**base, "control": "timeline.focus_screen_direction", "operation": "preserve_declared_screen_direction", "value": None, "alternatives": ["camera.path_keyframes", "focus.animation", "shot.cut"], "reason": "Remove unintended horizontal direction reversals while preserving deliberate turns or cuts."}
    if code == "FOCUS_SCREEN_PATH_LENGTH_LOW":
        return {**base, "control": "timeline.focus_screen_travel", "operation": "meet_declared_minimum_path_length", "value": recommendation.get("threshold"), "alternatives": ["camera.path_keyframes", "focus.animation", "shot.duration"], "reason": "Restore declared on-screen travel when a moving shot remains visually frozen."}
    if code in ("FOCUS_ABSENT_FRACTION_HIGH", "FOCUS_CONTEXT_COVERAGE_LOW", "FOCUS_CONTEXT_CLASS_DIVERSITY_LOW"):
        operation = {"FOCUS_ABSENT_FRACTION_HIGH": "increase_visible_duration", "FOCUS_CONTEXT_COVERAGE_LOW": "increase_visible_context_coverage", "FOCUS_CONTEXT_CLASS_DIVERSITY_LOW": "increase_visible_context_class_diversity"}[code]
        control = {"FOCUS_ABSENT_FRACTION_HIGH": "timeline.focus_visibility", "FOCUS_CONTEXT_COVERAGE_LOW": "scene.context_visibility", "FOCUS_CONTEXT_CLASS_DIVERSITY_LOW": "scene.context_diversity"}[code]
        alternatives = {"FOCUS_ABSENT_FRACTION_HIGH": ["focus.culling", "focus.occlusion", "camera.path_keyframes", "shot.cut"], "FOCUS_CONTEXT_COVERAGE_LOW": ["camera.framing", "camera.distance", "occluders", "set.visibility"], "FOCUS_CONTEXT_CLASS_DIVERSITY_LOW": ["camera.framing", "set.visibility", "scene.dressing", "semantic.mapping"]}[code]
        return {**base, "control": control, "operation": operation, "value": recommendation.get("threshold"), "alternatives": alternatives, "reason": "Repair the declared temporal visibility/composition contract without changing unrelated shot semantics."}
    if code == "FOCUS_COVERAGE_DOMINANT":
        return {**base, "control": "focus.framing_dominance", "operation": "reduce_visible_coverage", "value": recommendation.get("threshold"), "alternatives": ["camera.distance", "camera.field_of_view", "camera.framing", "focus.occlusion"], "reason": "Prevent the focus from unintentionally dominating the frame outside the profile close-up limit."}
    if code == "APPEARANCE_LUMINANCE_DRIFT":
        return {**base, "control": "scene.luminance", "operation": "add_relative_luminance", "value": recommendation.get("suggested_luminance_correction"), "alternatives": ["camera.exposure", "lighting.key_intensity", "lighting.fill_intensity", "material.brightness"], "reason": "Move rendered luminance toward the reference image."}
    if code == "APPEARANCE_COLOR_BALANCE_DRIFT":
        return {**base, "control": "scene.color_balance", "operation": "add_relative_rgb", "value": recommendation.get("suggested_rgb_correction"), "alternatives": ["lighting.color", "camera.white_balance", "material.palette"], "reason": "Move rendered RGB balance toward the reference image."}
    if code == "CLASS_APPEARANCE_LUMINANCE_DRIFT":
        return {**base, "control": f"class.{target}.luminance", "operation": "add_relative_luminance", "value": recommendation.get("suggested_luminance_correction"), "alternatives": [f"class.{target}.material_brightness", f"class.{target}.local_lighting", "camera.exposure"], "reason": "Move this semantic class's luminance toward the reference without changing unrelated classes."}
    if code == "CLASS_APPEARANCE_COLOR_DRIFT":
        return {**base, "control": f"class.{target}.color_balance", "operation": "add_relative_rgb", "value": recommendation.get("suggested_rgb_correction"), "alternatives": [f"class.{target}.material_palette", f"class.{target}.local_lighting_color", "camera.white_balance"], "reason": "Move this semantic class's RGB balance toward the reference without changing unrelated classes."}
    if code == "CLASS_APPEARANCE_TEXTURE_CONTRAST_DRIFT":
        value = recommendation.get("suggested_luminance_contrast_correction")
        if not isinstance(value, (int, float)) or not -1 <= value <= 1:
            return None
        return {**base, "control": f"class.{target}.material_detail_contrast", "operation": "add_relative_luminance_contrast", "value": value, "alternatives": [f"class.{target}.albedo_texture", f"class.{target}.roughness_texture", f"class.{target}.normal_strength", f"class.{target}.local_lighting"], "reason": "Match within-class tonal/material detail toward the reference after semantic correspondence is established."}
    if code == "DEPTH_ORDER_CORRELATION_LOW":
        return {**base, "control": "scene.depth_order", "operation": "increase_relative_depth_agreement", "value": None, "alternatives": ["camera.pose", "camera.field_of_view", "class.world_position", "class.occlusion", "class.geometry"], "reason": "Align relative depth ordering and occlusion with the reference without assuming an absolute monocular depth scale."}
    if code == "DEPTH_DISCONTINUITY_EDGE_F1_LOW":
        return {**base, "control": "scene.depth_discontinuities", "operation": "align_occlusion_and_silhouette_boundaries", "value": None, "alternatives": ["camera.pose", "camera.field_of_view", "class.geometry", "class.occlusion", "class.world_position"], "reason": "Align image-space depth boundaries so broad depth order does not hide misplaced silhouettes or occlusion edges."}
    if code == "CLASS_DEPTH_ORDER_MISMATCH":
        return {**base, "control": f"relation.depth_order.{target}", "operation": "match_reference_front_back_order", "value": None, "alternatives": ["class.world_position", "class.occlusion", "class.geometry", "camera.pose", "camera.field_of_view"], "reason": "Restore this semantically identified front/back relationship without treating monocular depth as metric geometry."}
    if code == "DEPTH_AGREEMENT_TEMPORAL_STEP_HIGH":
        return {**base, "control": "timeline.depth_order_stability", "operation": "reduce_adjacent_depth_agreement_discontinuity", "value": None, "alternatives": ["camera.path_keyframes", "class.world_position", "class.animation", "class.occlusion", "shot.cut"], "reason": "Keep relative depth and occlusion behavior stable between continuous video samples; preserve an explicitly reviewed shot cut."}
    if code == "DEPTH_POLARITY_FLIP":
        return {**base, "control": "timeline.depth_order_stability", "operation": "prevent_adjacent_front_back_order_reversal", "value": None, "alternatives": ["camera.path_keyframes", "class.world_position", "class.animation", "class.occlusion", "shot.cut"], "reason": "Keep the reference/render front-back relationship consistent through a continuous shot; a reviewed cut remains an allowed reset."}
    if code == "PERCEPTUAL_FEATURE_DISTANCE_HIGH":
        return {**base, "control": "scene.perceptual_similarity", "operation": "increase_local_feature_agreement", "value": None, "alternatives": ["camera.pose", "camera.field_of_view", "scene.geometry", "material.layout", "lighting.direction", "occlusion"], "reason": "Improve local visual-feature agreement after semantic composition and identity evidence are established."}
    if code == "CLASS_PERCEPTUAL_FEATURE_DISTANCE_HIGH":
        return {**base, "semantic_patch_iou": recommendation.get("semantic_patch_iou"), "control": f"class.{target}.perceptual_similarity", "operation": "increase_local_feature_agreement", "value": None, "alternatives": [f"class.{target}.geometry", f"class.{target}.material", f"class.{target}.local_lighting", f"class.{target}.occlusion"], "reason": "Improve learned visual-feature agreement inside this semantically matched class."}
    if code == "CLASS_PERCEPTUAL_TEMPORAL_DISCONTINUITY_HIGH":
        return {**base, "temporal_patch_iou": recommendation.get("temporal_patch_iou"), "control": f"timeline.class.{target}.perceptual_continuity", "operation": "reduce_adjacent_feature_discontinuity", "value": None, "alternatives": [f"class.{target}.animation", f"class.{target}.material_stability", f"class.{target}.lighting_stability", f"class.{target}.occlusion", "shot.cut"], "reason": "Make this class's learned visual evidence evolve continuously unless the transition is intentionally cut."}
    if code == "CLASS_PERCEPTUAL_ANCHOR_DRIFT_HIGH":
        return {**base, "anchor_patch_iou": recommendation.get("anchor_patch_iou"), "control": f"timeline.class.{target}.perceptual_anchor_stability", "operation": "reduce_drift_from_first_visible_state", "value": None, "alternatives": [f"class.{target}.material_stability", f"class.{target}.lighting_stability", f"class.{target}.deformation", f"class.{target}.occlusion", "shot.cut"], "reason": "Keep this class's learned visual evidence near its first visible state unless the change is intentional."}
    if code == "PERCEPTUAL_TEMPORAL_DISCONTINUITY_HIGH":
        return {**base, "control": "timeline.perceptual_continuity", "operation": "reduce_adjacent_feature_discontinuity", "value": None, "alternatives": ["camera.path_keyframes", "animation.interpolation", "lighting.stability", "material.stability", "scene.visibility", "shot.cut"], "reason": "Make high-level visual evidence evolve continuously between frames unless a transition is intentionally cut."}
    if code == "PERCEPTUAL_PATCH_DISTANCE_HIGH":
        position = recommendation.get("suggested_screen_position")
        if not isinstance(position, dict) or not all(isinstance(position.get(axis), (int, float)) and 0 <= position[axis] <= 1 for axis in ("x", "y")):
            return None
        return {**base, "control": "scene.perceptual_locality", "operation": "inspect_highest_feature_disagreement_region", "value": {"x": position["x"], "y": position["y"]}, "alternatives": ["camera.pose", "scene.geometry", "material.layout", "lighting.direction", "occlusion"], "reason": "Use the learned feature mismatch location to inspect local rendered disagreement after semantic evidence is established."}
    if code == "PERCEPTUAL_PATCH_ALIGNMENT_DRIFT_HIGH":
        correction = recommendation.get("suggested_screen_correction")
        if not isinstance(correction, dict) or not all(isinstance(correction.get(axis), (int, float)) and -1 <= correction[axis] <= 1 for axis in ("x", "y")):
            return None
        return {**base, "control": "scene.perceptual_patch_alignment", "operation": "add_normalized_screen_offset", "value": correction, "alternatives": ["camera.target_screen_position", "camera.path_keyframes", "scene.world_position"], "reason": "Use high-confidence learned patch correspondence to correct coherent screen-space composition drift."}
    if code in ("STRUCTURE_LUMINANCE_CORRELATION_LOW", "STRUCTURE_GRADIENT_CORRELATION_LOW", "STRUCTURE_EDGE_F1_LOW"):
        return {**base, "control": "scene.image_structure", "operation": "increase_reference_agreement", "value": None, "alternatives": ["camera.pose", "camera.field_of_view", "scene.geometry", "material.layout", "lighting.direction", "occlusion"], "reason": "Align image-space structure, interior boundaries, and broad light layout with the reference after semantic composition is established."}
    return None


def synthesize(plan):
    if not isinstance(plan, dict) or not isinstance(plan.get("recommendations"), list):
        raise ValueError("repair plan needs a recommendations list")
    directives = [directive for recommendation in plan["recommendations"] if isinstance(recommendation, dict) for directive in [directive_for(recommendation)] if directive is not None]
    directives.sort(key=lambda item: (-item["priority"], item["frame"], item["code"], item["target"]))
    return {"version": 1, "profile": plan.get("profile"), "directives": directives}


def main():
    parser = argparse.ArgumentParser(description="Create generic scene-control directives from a semantic repair plan.")
    parser.add_argument("repair_plan", type=pathlib.Path)
    parser.add_argument("output", type=pathlib.Path)
    arguments = parser.parse_args()
    if not arguments.repair_plan.is_file():
        parser.error(f"repair plan does not exist: {arguments.repair_plan}")
    try:
        plan = json.loads(arguments.repair_plan.read_text(encoding="utf-8"))
        result = synthesize(plan)
    except (OSError, ValueError, json.JSONDecodeError) as error:
        parser.error(str(error))
    result["source_repair_plan"] = str(arguments.repair_plan)
    arguments.output.parent.mkdir(parents=True, exist_ok=True)
    arguments.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {arguments.output} ({len(result['directives'])} scene-control directive(s))")


if __name__ == "__main__":
    main()
