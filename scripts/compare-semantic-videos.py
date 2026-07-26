#!/usr/bin/env python3
"""Compare a generated semantic video sequence with a reference video sequence."""
import argparse
import csv
import importlib.util
import json
import math
import pathlib


ROOT = pathlib.Path(__file__).resolve().parents[1]
DEFAULT_DYNAMICS_THRESHOLDS = {"max_focus_temporal_iou_error": .35, "max_focus_motion_step_error": .10, "max_focus_motion_vector_error": .10, "max_focus_motion_acceleration_error": .10, "max_focus_area_ratio_log_error": .30, "max_class_motion_step_error": .10, "max_relation_motion_step_error": .10}


def load_critic():
    spec = importlib.util.spec_from_file_location("semantic_critic", ROOT / "scripts" / "compare-semantic-reference.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def normalized_index(index, source_count, target_count):
    """Map a source sequence index to the nearest normalized-time target index."""
    if source_count < 1 or target_count < 1:
        raise ValueError("both sequences need at least one mask")
    if source_count == 1 or target_count == 1:
        return 0
    return int(round(index * (target_count - 1) / float(source_count - 1)))


def normalized_time(index, count):
    return index / float(count - 1) if count > 1 else 0.0


def analysis_dimensions(width, height, maximum_width=None):
    """Return an aspect-preserving analysis grid without upscaling masks."""
    if maximum_width is None or maximum_width >= width:
        return width, height
    if maximum_width < 1:
        raise ValueError("analysis width must be positive")
    return maximum_width, max(1, int(round(height * maximum_width / width)))


def resize_labels_nearest(labels, source_width, source_height, target_width, target_height):
    """Resize decoded class IDs exactly, without an RGB colour conversion."""
    if (source_width, source_height) == (target_width, target_height):
        return labels
    output = bytearray(target_width * target_height)
    for target_y in range(target_height):
        source_y = min(source_height - 1, int((target_y + .5) * source_height / target_height))
        source_start = source_y * source_width
        target_start = target_y * target_width
        for target_x in range(target_width):
            source_x = min(source_width - 1, int((target_x + .5) * source_width / target_width))
            output[target_start + target_x] = labels[source_start + source_x]
    return output


def labels_for_analysis(path, target_width, target_height, profile, critic):
    """Decode at native resolution, validate IDs, then resize integer labels."""
    source_width, source_height = critic.dimensions(path)
    native_labels = critic.labels(path, source_width, source_height, profile)
    return resize_labels_nearest(native_labels, source_width, source_height, target_width, target_height)


def alignment_label(mode):
    labels = {
        "semantic_dtw": "semantic dynamic time warping",
        "normalized_time": "normalized time, nearest reference frame",
    }
    return labels[mode]


def focus_aware_alignment_cost(metrics):
    """Cost in [0,1] prioritizing focus identity and placement when visible."""
    components = [(1.0 - metrics["macro_iou"], 0.5)]
    if metrics["focus_iou"] is not None:
        components.append((1.0 - metrics["focus_iou"], 0.4))
    if metrics["focus_centroid_distance"] is not None:
        components.append((min(1.0, metrics["focus_centroid_distance"]), 0.1))
    total_weight = sum(weight for _, weight in components)
    return sum(cost * weight for cost, weight in components) / total_weight


def focus_transition_metrics(before, after, width, height, profile):
    """Measure one focus transition without assuming a particular scene type."""
    focus = profile["focus"]
    intersection = union = 0
    before_x = before_y = before_count = after_x = after_y = after_count = 0
    for index, (left, right) in enumerate(zip(before, after)):
        if left == focus:
            before_count += 1; before_x += index % width; before_y += index // width
        if right == focus:
            after_count += 1; after_x += index % width; after_y += index // width
        if left == focus and right == focus: intersection += 1
        if left == focus or right == focus: union += 1
    temporal_iou = intersection / union if union else None
    if not before_count or not after_count:
        return {"focus_temporal_iou": temporal_iou, "focus_centroid_step": None, "focus_motion_vector": None, "focus_area_ratio": None}
    diagonal = max(1.0, ((width - 1) ** 2 + (height - 1) ** 2) ** .5)
    vector = {"x": (after_x / after_count - before_x / before_count) / diagonal, "y": (after_y / after_count - before_y / before_count) / diagonal}
    return {"focus_temporal_iou": temporal_iou, "focus_centroid_step": math.hypot(vector["x"], vector["y"]), "focus_motion_vector": vector, "focus_area_ratio": after_count / before_count}


def class_motion_metrics(before, after, width, height, profile):
    """Measure centroid motion vectors for every visible canonical class.

    This is semantic motion evidence, not pixel optical flow: it remains
    deterministic, class-scoped, and interpretable when texture or illumination
    changes. A vector is emitted only when a class is visible in both frames.
    """
    diagonal = max(1.0, ((width - 1) ** 2 + (height - 1) ** 2) ** .5)
    result = []
    names = profile.get("names")
    if not isinstance(names, list):
        return result
    for category, name in enumerate(names):
        if category == profile.get("background", 0):
            continue
        before_points = [(index % width, index // width) for index, value in enumerate(before) if value == category]
        after_points = [(index % width, index // width) for index, value in enumerate(after) if value == category]
        if not before_points or not after_points:
            continue
        before_x = sum(point[0] for point in before_points) / len(before_points)
        before_y = sum(point[1] for point in before_points) / len(before_points)
        after_x = sum(point[0] for point in after_points) / len(after_points)
        after_y = sum(point[1] for point in after_points) / len(after_points)
        vector = {"x": (after_x - before_x) / diagonal, "y": (after_y - before_y) / diagonal}
        result.append({"name": name, "motion_vector": vector, "motion_step": math.hypot(vector["x"], vector["y"])})
    return result


def class_motion_disagreement(reference_before, reference_after, generated_before, generated_after, width, height, profile):
    """Compare class centroid velocities and retain a signed repair vector."""
    reference = {item["name"]: item for item in class_motion_metrics(reference_before, reference_after, width, height, profile)}
    generated = {item["name"]: item for item in class_motion_metrics(generated_before, generated_after, width, height, profile)}
    result = []
    for name in sorted(reference.keys() & generated.keys()):
        reference_vector, generated_vector = reference[name]["motion_vector"], generated[name]["motion_vector"]
        correction = {axis: reference_vector[axis] - generated_vector[axis] for axis in ("x", "y")}
        result.append({"name": name, "reference_motion_vector": reference_vector, "generated_motion_vector": generated_vector, "motion_step_error": math.hypot(correction["x"], correction["y"]), "suggested_motion_correction": correction})
    return result


def class_visibility_event_disagreement(reference_before, reference_after, generated_before, generated_after, profile):
    """Compare canonical enter/exit/visibility state without assuming motion.

    Unlike centroid motion, this retains evidence for a class that is newly
    revealed, culled, occluded, or incorrectly absent in one sequence.
    """
    names = profile.get("names")
    if not isinstance(names, list):
        return []
    def event(before, after, category):
        was_visible, is_visible = category in before, category in after
        return "visible" if was_visible and is_visible else "enter" if is_visible else "exit" if was_visible else "absent"
    result = []
    for category, name in enumerate(names):
        if category == profile.get("background", 0):
            continue
        reference_event = event(reference_before, reference_after, category)
        generated_event = event(generated_before, generated_after, category)
        if reference_event != generated_event:
            result.append({"name": name, "reference_event": reference_event, "generated_event": generated_event})
    return result


def relation_motion_disagreement(reference_before, reference_after, generated_before, generated_after, width, height, profile):
    """Compare change in declared source-to-target vectors across a transition.

    Relative motion cancels shared camera panning, making it a useful signal for
    interaction and attachment errors that absolute class velocity cannot localize.
    """
    diagonal = max(1.0, ((width - 1) ** 2 + (height - 1) ** 2) ** .5)
    def centroids(labels):
        result = {}
        for category in {relation[key] for relation in profile.get("relations", []) for key in ("source", "target")}:
            points = [(index % width, index // width) for index, value in enumerate(labels) if value == category]
            if points:
                result[category] = (sum(point[0] for point in points) / len(points), sum(point[1] for point in points) / len(points))
        return result
    def relation_vectors(before, after):
        before_centroids, after_centroids = centroids(before), centroids(after)
        result = {}
        for relation in profile.get("relations", []):
            source, target = relation["source"], relation["target"]
            if not all(category in before_centroids and category in after_centroids for category in (source, target)):
                continue
            before_vector = {"x": (before_centroids[target][0] - before_centroids[source][0]) / diagonal, "y": (before_centroids[target][1] - before_centroids[source][1]) / diagonal}
            after_vector = {"x": (after_centroids[target][0] - after_centroids[source][0]) / diagonal, "y": (after_centroids[target][1] - after_centroids[source][1]) / diagonal}
            result[relation["name"]] = {axis: after_vector[axis] - before_vector[axis] for axis in ("x", "y")}
        return result
    reference, generated = relation_vectors(reference_before, reference_after), relation_vectors(generated_before, generated_after)
    result = []
    for name in sorted(reference.keys() & generated.keys()):
        correction = {axis: reference[name][axis] - generated[name][axis] for axis in ("x", "y")}
        result.append({"name": name, "reference_relative_motion": reference[name], "generated_relative_motion": generated[name], "motion_step_error": math.hypot(correction["x"], correction["y"]), "suggested_relative_motion_correction": correction})
    return result


def transition_disagreement(reference_before, reference_after, generated_before, generated_after, width, height, profile):
    """Return reference/generation focus dynamics and comparable absolute errors."""
    reference = focus_transition_metrics(reference_before, reference_after, width, height, profile)
    generated = focus_transition_metrics(generated_before, generated_after, width, height, profile)
    result = {f"reference_{key}": value for key, value in reference.items()}
    result.update({f"generated_{key}": value for key, value in generated.items()})
    result["focus_temporal_iou_error"] = abs(reference["focus_temporal_iou"] - generated["focus_temporal_iou"]) if reference["focus_temporal_iou"] is not None and generated["focus_temporal_iou"] is not None else None
    result["focus_motion_step_error"] = abs(reference["focus_centroid_step"] - generated["focus_centroid_step"]) if reference["focus_centroid_step"] is not None and generated["focus_centroid_step"] is not None else None
    result["focus_motion_vector_error"] = math.hypot(reference["focus_motion_vector"]["x"] - generated["focus_motion_vector"]["x"], reference["focus_motion_vector"]["y"] - generated["focus_motion_vector"]["y"]) if reference["focus_motion_vector"] is not None and generated["focus_motion_vector"] is not None else None
    result["focus_area_ratio_log_error"] = abs(math.log(reference["focus_area_ratio"] / generated["focus_area_ratio"])) if reference["focus_area_ratio"] and generated["focus_area_ratio"] else None
    result["class_motion_errors"] = class_motion_disagreement(reference_before, reference_after, generated_before, generated_after, width, height, profile)
    result["class_visibility_events"] = class_visibility_event_disagreement(reference_before, reference_after, generated_before, generated_after, profile)
    result["relation_motion_errors"] = relation_motion_disagreement(reference_before, reference_after, generated_before, generated_after, width, height, profile)
    return result


def focus_acceleration_disagreement(previous, current):
    """Compare signed change in focus velocity across two aligned transitions."""
    required = ("reference_focus_motion_vector", "generated_focus_motion_vector")
    if any(previous.get(key) is None or current.get(key) is None for key in required):
        return {"focus_motion_acceleration_error": None, "reference_focus_acceleration": None, "generated_focus_acceleration": None, "suggested_focus_acceleration_correction": None}
    reference = {axis: current["reference_focus_motion_vector"][axis] - previous["reference_focus_motion_vector"][axis] for axis in ("x", "y")}
    generated = {axis: current["generated_focus_motion_vector"][axis] - previous["generated_focus_motion_vector"][axis] for axis in ("x", "y")}
    correction = {axis: reference[axis] - generated[axis] for axis in ("x", "y")}
    return {"focus_motion_acceleration_error": math.hypot(correction["x"], correction["y"]), "reference_focus_acceleration": reference, "generated_focus_acceleration": generated, "suggested_focus_acceleration_correction": correction}


def semantic_dtw_pairs(costs):
    """Return an endpoint-preserving, monotonic minimum-cost alignment path.

    ``costs[generated_index][reference_index]`` must be a non-empty rectangle.
    A deterministic tie-break prefers matching both next frames, then advancing
    the generated frame, then advancing the reference frame.
    """
    if not costs or not costs[0] or any(len(row) != len(costs[0]) for row in costs):
        raise ValueError("semantic DTW needs a non-empty rectangular cost matrix")
    generated_count, reference_count = len(costs), len(costs[0])
    infinity = float("inf")
    accumulated = [[infinity] * (reference_count + 1) for _ in range(generated_count + 1)]
    previous = [[None] * (reference_count + 1) for _ in range(generated_count + 1)]
    accumulated[0][0] = 0.0
    for generated_index in range(1, generated_count + 1):
        for reference_index in range(1, reference_count + 1):
            candidates = (
                (accumulated[generated_index - 1][reference_index - 1], (generated_index - 1, reference_index - 1)),
                (accumulated[generated_index - 1][reference_index], (generated_index - 1, reference_index)),
                (accumulated[generated_index][reference_index - 1], (generated_index, reference_index - 1)),
            )
            best_cost, best_previous = min(candidates, key=lambda item: item[0])
            accumulated[generated_index][reference_index] = costs[generated_index - 1][reference_index - 1] + best_cost
            previous[generated_index][reference_index] = best_previous
    path = []
    generated_index, reference_index = generated_count, reference_count
    while generated_index or reference_index:
        path.append((generated_index - 1, reference_index - 1))
        generated_index, reference_index = previous[generated_index][reference_index]
    return list(reversed(path))


def semantic_dtw_mapping(costs):
    """Choose one lowest-cost reference match for every generated frame."""
    mapping = {}
    for generated_index, reference_index in semantic_dtw_pairs(costs):
        candidate = (costs[generated_index][reference_index], reference_index)
        if generated_index not in mapping or candidate < (costs[generated_index][mapping[generated_index]], mapping[generated_index]):
            mapping[generated_index] = reference_index
    return [mapping[index] for index in range(len(costs))]


def read_shot_boundaries(path, frame_count):
    if path is None:
        return set()
    data = json.loads(path.read_text(encoding="utf-8"))
    boundaries = data.get("boundaries")
    if not isinstance(boundaries, list):
        raise ValueError("shot-boundaries JSON needs a boundaries array")
    pairs = set()
    for boundary in boundaries:
        if not isinstance(boundary, dict) or not isinstance(boundary.get("from_frame"), int) or not isinstance(boundary.get("to_frame"), int):
            raise ValueError("shot-boundaries JSON has an invalid frame transition")
        start, end = boundary["from_frame"], boundary["to_frame"]
        if end != start + 1 or start < 0 or end >= frame_count:
            raise ValueError("shot boundary must join adjacent in-range frames")
        pairs.add((start, end))
    return pairs


def shot_spans(frame_count, boundaries):
    spans, start = [], 0
    for index in range(1, frame_count):
        if (index - 1, index) in boundaries:
            spans.append((start, index - 1)); start = index
    return [*spans, (start, frame_count - 1)]


def shot_aware_reference_indexes(costs, reference_spans, generated_spans, alignment):
    """Align corresponding shots independently, preserving global frame IDs."""
    if len(reference_spans) != len(generated_spans):
        raise ValueError("reference and generated shot-boundary reports must define the same number of shots")
    result = []
    for (reference_start, reference_end), (generated_start, generated_end) in zip(reference_spans, generated_spans):
        reference_count, generated_count = reference_end - reference_start + 1, generated_end - generated_start + 1
        if alignment == "semantic_dtw":
            local_costs = [row[reference_start:reference_end + 1] for row in costs[generated_start:generated_end + 1]]
            local_indexes = semantic_dtw_mapping(local_costs)
        else:
            local_indexes = [normalized_index(index, generated_count, reference_count) for index in range(generated_count)]
        result.extend(reference_start + index for index in local_indexes)
    return result


def shot_index_for(frame_index, spans):
    return next(index for index, (start, end) in enumerate(spans) if start <= frame_index <= end)


def video_recommendations(rows, profile, build_recommendations, shot_structure_mismatch=None):
    recommendations = build_recommendations(rows, profile)
    thresholds = {**DEFAULT_DYNAMICS_THRESHOLDS, **profile.get("reference_thresholds", {})}
    if shot_structure_mismatch is not None:
        recommendations.append({"code": "SEMANTIC_SHOT_COUNT_MISMATCH", "frame": "sequence", "priority": 92, "target": "shot_structure", "observed": shot_structure_mismatch, "threshold": shot_structure_mismatch["reference_shots"], "action": "Match the reviewed reference shot count before trusting cross-shot timing or composition; add/remove/retime cuts and provide paired boundary reports on the next render."})
    for row in rows:
        if row["normalized_time_offset"] > 0.20:
            recommendations.append({"code": "SEMANTIC_TIMING_DRIFT_HIGH", "frame": row["frame"], "priority": 55, "target": "sequence_timing", "observed": row["normalized_time_offset"], "threshold": 0.20, "action": "Match the reference event timing by changing animation speed, camera timing, or the path keyframes; semantic alignment required a large time shift."})
        focus_name = profile.get("names", ["focus"])[profile.get("focus", 0)]
        if row.get("focus_temporal_iou_error") is not None and row["focus_temporal_iou_error"] > thresholds["max_focus_temporal_iou_error"]:
            recommendations.append({"code": "REFERENCE_FOCUS_TEMPORAL_IOU_MISMATCH", "frame": row["frame"], "priority": 74, "target": focus_name, "observed": row["focus_temporal_iou_error"], "threshold": thresholds["max_focus_temporal_iou_error"], "action": "Match the reference focus silhouette evolution between aligned frames; inspect pose, occlusion, animation interpolation, camera motion, or an intentional cut."})
        if row.get("focus_motion_step_error") is not None and row["focus_motion_step_error"] > thresholds["max_focus_motion_step_error"]:
            recommendations.append({"code": "REFERENCE_FOCUS_MOTION_STEP_MISMATCH", "frame": row["frame"], "priority": 75, "target": focus_name, "observed": row["focus_motion_step_error"], "threshold": thresholds["max_focus_motion_step_error"], "action": "Match the reference focus screen-space velocity between aligned frames; inspect camera path, animation timing, or motion interpolation."})
        if row.get("focus_motion_vector_error") is not None and row["focus_motion_vector_error"] > thresholds["max_focus_motion_vector_error"]:
            reference_vector, generated_vector = row["reference_focus_motion_vector"], row["generated_focus_motion_vector"]
            correction = {axis: reference_vector[axis] - generated_vector[axis] for axis in ("x", "y")}
            recommendations.append({"code": "REFERENCE_FOCUS_MOTION_DIRECTION_MISMATCH", "frame": row["frame"], "priority": 76, "target": focus_name, "observed": row["focus_motion_vector_error"], "threshold": thresholds["max_focus_motion_vector_error"], "reference_motion_vector": reference_vector, "generated_motion_vector": generated_vector, "suggested_motion_correction": correction, "action": "Match the focus's signed reference screen-space velocity; inspect reversed camera travel, animation direction, parenting, or interpolation."})
        if row.get("focus_motion_acceleration_error") is not None and row["focus_motion_acceleration_error"] > thresholds["max_focus_motion_acceleration_error"]:
            recommendations.append({"code": "REFERENCE_FOCUS_MOTION_ACCELERATION_MISMATCH", "frame": row["frame"], "priority": 73, "target": focus_name, "observed": row["focus_motion_acceleration_error"], "threshold": thresholds["max_focus_motion_acceleration_error"], "reference_acceleration": row["reference_focus_acceleration"], "generated_acceleration": row["generated_focus_acceleration"], "suggested_acceleration_correction": row["suggested_focus_acceleration_correction"], "action": "Match the focus's reference acceleration and easing; inspect camera/animation keyframe spacing, interpolation tangents, and intentional timing changes."})
        if row.get("focus_area_ratio_log_error") is not None and row["focus_area_ratio_log_error"] > thresholds["max_focus_area_ratio_log_error"]:
            recommendations.append({"code": "REFERENCE_FOCUS_AREA_DYNAMICS_MISMATCH", "frame": row["frame"], "priority": 72, "target": focus_name, "observed": row["focus_area_ratio_log_error"], "threshold": thresholds["max_focus_area_ratio_log_error"], "action": "Match the reference focus framing/scale evolution between aligned frames; inspect camera distance, FOV, scale, or occlusion."})
        for motion in row.get("class_motion_errors", []):
            if motion.get("name") == focus_name or motion.get("motion_step_error") is None or motion["motion_step_error"] <= thresholds["max_class_motion_step_error"]:
                continue
            recommendations.append({"code": "REFERENCE_CLASS_MOTION_STEP_MISMATCH", "frame": row["frame"], "priority": 71, "target": motion["name"], "observed": motion["motion_step_error"], "threshold": thresholds["max_class_motion_step_error"], "reference_motion_vector": motion["reference_motion_vector"], "generated_motion_vector": motion["generated_motion_vector"], "suggested_motion_correction": motion["suggested_motion_correction"], "action": "Match this visible class's reference screen-space velocity; inspect its animation, parent motion, camera path, occlusion, or interpolation."})
        for visibility in row.get("class_visibility_events", []):
            recommendations.append({"code": "REFERENCE_CLASS_VISIBILITY_EVENT_MISMATCH", "frame": row["frame"], "priority": 73, "target": visibility["name"], "observed": {"reference_event": visibility["reference_event"], "generated_event": visibility["generated_event"]}, "threshold": "matching reference visibility event", "reference_event": visibility["reference_event"], "generated_event": visibility["generated_event"], "action": "Match this class's reference enter, exit, sustained visibility, or absence timing; inspect culling, occlusion, animation, camera path, and intentional cuts."})
        for relation in row.get("relation_motion_errors", []):
            if relation["motion_step_error"] <= thresholds["max_relation_motion_step_error"]:
                continue
            recommendations.append({"code": "REFERENCE_RELATION_MOTION_MISMATCH", "frame": row["frame"], "priority": 72, "target": relation["name"], "observed": relation["motion_step_error"], "threshold": thresholds["max_relation_motion_step_error"], "reference_relative_motion": relation["reference_relative_motion"], "generated_relative_motion": relation["generated_relative_motion"], "suggested_relative_motion_correction": relation["suggested_relative_motion_correction"], "action": "Match this declared pair's reference relative motion; inspect parenting, interaction animation, object trajectories, camera parallax, occlusion, or an intentional cut."})
    return sorted(recommendations, key=lambda item: (-item["priority"], -abs(item["observed"] if isinstance(item["observed"], (int, float)) else 0), item["frame"], item["code"], item["target"]))


def masks(directory):
    result = sorted(directory.glob("semantic_*.png"))
    if not result:
        raise ValueError(f"{directory}: no semantic_*.png masks")
    return result


def frame_name(path):
    return path.stem[len("semantic_"):]


def main():
    critic = load_critic()
    parser = argparse.ArgumentParser(description="Compare profile-canonical generated and reference semantic video masks at normalized time.")
    parser.add_argument("reference_mask_directory", type=pathlib.Path)
    parser.add_argument("generated_mask_directory", type=pathlib.Path)
    parser.add_argument("output_directory", type=pathlib.Path)
    parser.add_argument("--profile", type=pathlib.Path, default=critic.DEFAULT_PROFILE)
    parser.add_argument("--alignment", choices=("semantic_dtw", "normalized_time"), default="semantic_dtw", help="frame alignment mode (default: semantic_dtw)")
    parser.add_argument("--analysis-width", type=int, help="maximum nearest-neighbour semantic analysis width; never upscales masks")
    parser.add_argument("--reference-shot-boundaries", type=pathlib.Path, help="review-required boundary JSON for the reference frame sequence")
    parser.add_argument("--generated-shot-boundaries", type=pathlib.Path, help="review-required boundary JSON for the generated frame sequence")
    arguments = parser.parse_args()
    try:
        profile = critic.load_profile(arguments.profile)
        reference_paths = masks(arguments.reference_mask_directory)
        generated_paths = masks(arguments.generated_mask_directory)
        source_width, source_height = critic.dimensions(reference_paths[0])
        width, height = analysis_dimensions(source_width, source_height, arguments.analysis_width)
        reference_images = []
        for path in reference_paths:
            if critic.dimensions(path) != (source_width, source_height):
                raise ValueError(f"{path}: reference mask dimensions differ from the first frame")
            reference_images.append(labels_for_analysis(path, width, height, profile, critic))
        generated_images = [labels_for_analysis(path, width, height, profile, critic) for path in generated_paths]
        if (arguments.reference_shot_boundaries is None) != (arguments.generated_shot_boundaries is None):
            raise ValueError("reference and generated shot boundaries must be supplied together")
        reference_boundaries = read_shot_boundaries(arguments.reference_shot_boundaries, len(reference_images))
        generated_boundaries = read_shot_boundaries(arguments.generated_shot_boundaries, len(generated_images))
    except (OSError, RuntimeError, ValueError) as error:
        parser.error(str(error))
    arguments.output_directory.mkdir(parents=True, exist_ok=True)
    reference_spans, generated_spans = shot_spans(len(reference_images), reference_boundaries), shot_spans(len(generated_images), generated_boundaries)
    shot_structure_mismatch = {"reference_shots": len(reference_spans), "generated_shots": len(generated_spans)} if arguments.reference_shot_boundaries and len(reference_spans) != len(generated_spans) else None
    if arguments.alignment == "semantic_dtw":
        costs = [[focus_aware_alignment_cost(critic.metrics(reference, generated, width, height, profile)) for reference in reference_images] for generated in generated_images]
        reference_indexes = shot_aware_reference_indexes(costs, reference_spans, generated_spans, arguments.alignment) if arguments.reference_shot_boundaries and shot_structure_mismatch is None else semantic_dtw_mapping(costs)
    else:
        costs = None
        reference_indexes = shot_aware_reference_indexes(None, reference_spans, generated_spans, arguments.alignment) if arguments.reference_shot_boundaries and shot_structure_mismatch is None else [normalized_index(index, len(generated_images), len(reference_images)) for index in range(len(generated_images))]
    rows = []
    for index, image in enumerate(generated_images):
        reference_index = reference_indexes[index]
        row = critic.metrics(reference_images[reference_index], image, width, height, profile)
        row["frame"] = frame_name(generated_paths[index])
        row["reference_frame"] = frame_name(reference_paths[reference_index])
        row["reference_shot"] = shot_index_for(reference_index, reference_spans)
        row["generated_shot"] = shot_index_for(index, generated_spans)
        row["alignment_cost"] = costs[index][reference_index] if costs is not None else focus_aware_alignment_cost(row)
        row["normalized_time_offset"] = abs(normalized_time(index, len(generated_images)) - normalized_time(reference_index, len(reference_images)))
        if index and (index - 1, index) not in generated_boundaries and reference_indexes[index] == reference_indexes[index - 1] + 1 and (reference_indexes[index - 1], reference_indexes[index]) not in reference_boundaries:
            row.update(transition_disagreement(reference_images[reference_indexes[index - 1]], reference_images[reference_index], generated_images[index - 1], image, width, height, profile))
        else:
            row.update({"reference_focus_temporal_iou": None, "generated_focus_temporal_iou": None, "focus_temporal_iou_error": None, "reference_focus_centroid_step": None, "generated_focus_centroid_step": None, "reference_focus_motion_vector": None, "generated_focus_motion_vector": None, "focus_motion_step_error": None, "focus_motion_vector_error": None, "reference_focus_area_ratio": None, "generated_focus_area_ratio": None, "focus_area_ratio_log_error": None, "class_motion_errors": [], "class_visibility_events": [], "relation_motion_errors": []})
        previous = rows[-1] if rows else None
        row.update(focus_acceleration_disagreement(previous, row) if previous is not None else {"focus_motion_acceleration_error": None, "reference_focus_acceleration": None, "generated_focus_acceleration": None, "suggested_focus_acceleration_correction": None})
        rows.append(row)
    dynamics_fields = ["reference_focus_temporal_iou", "generated_focus_temporal_iou", "focus_temporal_iou_error", "reference_focus_centroid_step", "generated_focus_centroid_step", "reference_focus_motion_vector", "generated_focus_motion_vector", "focus_motion_step_error", "focus_motion_vector_error", "focus_motion_acceleration_error", "reference_focus_acceleration", "generated_focus_acceleration", "suggested_focus_acceleration_correction", "reference_focus_area_ratio", "generated_focus_area_ratio", "focus_area_ratio_log_error", "class_motion_errors", "class_visibility_events", "relation_motion_errors"]
    fields = ["reference_frame", "generated_frame", "reference_shot", "generated_shot", "alignment_cost", "normalized_time_offset"] + dynamics_fields + [field for field in critic.comparison_fields(profile) if field != "frame"]
    csv_path = arguments.output_directory / "reference-semantic-video-comparison.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            flat = critic.csv_row(row, profile)
            flat["reference_frame"] = row["reference_frame"]
            flat["generated_frame"] = row["frame"]
            flat["reference_shot"] = row["reference_shot"]
            flat["generated_shot"] = row["generated_shot"]
            flat["class_motion_errors"] = json.dumps(row["class_motion_errors"], sort_keys=True)
            flat["class_visibility_events"] = json.dumps(row["class_visibility_events"], sort_keys=True)
            flat["relation_motion_errors"] = json.dumps(row["relation_motion_errors"], sort_keys=True)
            flat["reference_focus_motion_vector"] = json.dumps(row["reference_focus_motion_vector"], sort_keys=True) if row["reference_focus_motion_vector"] is not None else ""
            flat["generated_focus_motion_vector"] = json.dumps(row["generated_focus_motion_vector"], sort_keys=True) if row["generated_focus_motion_vector"] is not None else ""
            for field in ("reference_focus_acceleration", "generated_focus_acceleration", "suggested_focus_acceleration_correction"):
                flat[field] = json.dumps(row[field], sort_keys=True) if row[field] is not None else ""
            writer.writerow({field: flat[field] for field in fields})
    recommendations = video_recommendations(rows, profile, critic.build_recommendations, shot_structure_mismatch)
    repair_path = arguments.output_directory / "reference-semantic-video-repair-plan.json"
    repair_path.write_text(json.dumps({"profile": profile["name"], "reference_frames": len(reference_paths), "generated_frames": len(generated_paths), "alignment": arguments.alignment, "reference_shot_boundaries": [{"from_frame": start, "to_frame": end} for start, end in sorted(reference_boundaries)], "generated_shot_boundaries": [{"from_frame": start, "to_frame": end} for start, end in sorted(generated_boundaries)], "shot_structure_mismatch": shot_structure_mismatch, "analysis_dimensions": {"width": width, "height": height}, "recommendations": recommendations}, indent=2) + "\n", encoding="utf-8")
    average_macro = sum(row["macro_iou"] for row in rows) / len(rows)
    average_timing_offset = sum(row["normalized_time_offset"] for row in rows) / len(rows)
    dynamic_samples = [row["focus_motion_step_error"] for row in rows if row["focus_motion_step_error"] is not None]
    acceleration_samples = [row["focus_motion_acceleration_error"] for row in rows if row["focus_motion_acceleration_error"] is not None]
    alignment_note = "global fallback; shot-count repair required" if shot_structure_mismatch else "cross-shot dynamics excluded"
    report = ["# Reference semantic video comparison", "", f"Profile: `{profile['name']}`", f"Reference frames: {len(reference_paths)}", f"Generated frames: {len(generated_paths)}", f"Reference/generated shots: {len(reference_spans)}/{len(generated_spans)} ({alignment_note})", f"Analysis grid: {width}×{height} (nearest-neighbour canonical IDs)", f"Alignment: {alignment_label(arguments.alignment)}", f"Average macro IoU: {average_macro:.2%}", f"Average normalized timing offset: {average_timing_offset:.2%}", f"Aligned focus-motion transition samples: {len(dynamic_samples)}", f"Maximum focus-motion step error: {max(dynamic_samples):.2%}" if dynamic_samples else "Maximum focus-motion step error: n/a (alignment did not yield adjacent reference transitions)", f"Aligned focus-acceleration samples: {len(acceleration_samples)}", f"Maximum focus-acceleration error: {max(acceleration_samples):.2%}" if acceleration_samples else "Maximum focus-acceleration error: n/a (fewer than two continuous aligned transitions)", "", "## Top repair tasks", ""]
    if recommendations:
        report.extend(f"- **{item['code']}** generated `{item['frame']}`, target `{item['target']}`: {item['action']}" for item in recommendations[:10])
    else:
        report.append("- PASS No deterministic repair recommendation was generated.")
    report.append("\nFull machine-readable plan: `reference-semantic-video-repair-plan.json`.")
    (arguments.output_directory / "reference-semantic-video-comparison.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    print(f"Wrote {csv_path} and reference-semantic-video-comparison.md")


if __name__ == "__main__":
    main()
