#!/usr/bin/env python3
"""Validate temporal continuity of any canonical semantic mask sequence."""
import argparse
import csv
import importlib.util
import json
import pathlib


ROOT = pathlib.Path(__file__).resolve().parents[1]


def load_critic():
    spec = importlib.util.spec_from_file_location("semantic_critic", ROOT / "scripts" / "compare-semantic-reference.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def class_iou(before, after, category):
    intersection = union = 0
    for left, right in zip(before, after):
        if left == category and right == category:
            intersection += 1
        if left == category or right == category:
            union += 1
    return intersection / union if union else None


def centroid(image, width, height, category):
    xs = ys = count = 0
    for index, value in enumerate(image):
        if value == category:
            xs += index % width
            ys += index // width
            count += 1
    return (xs / count, ys / count, count) if count else None


def safe_area_violation(image, width, height, profile):
    """True when a visible focus silhouette crosses the action-safe profile inset."""
    left = top = right = bottom = None
    for index, value in enumerate(image):
        if value != profile["focus"]:
            continue
        x, y = index % width, index // width
        left = x if left is None else min(left, x)
        right = x if right is None else max(right, x)
        top = y if top is None else min(top, y)
        bottom = y if bottom is None else max(bottom, y)
    if left is None:
        return None
    margin = profile["temporal"]["safe_area_margin"]
    horizontal_violation = width > 1 and (left < margin * (width - 1) or right > (1 - margin) * (width - 1))
    vertical_violation = height > 1 and (top < margin * (height - 1) or bottom > (1 - margin) * (height - 1))
    return horizontal_violation or vertical_violation


def focus_component_count(image, width, height, profile, critic):
    """Count visible focus islands using the profile's speckle floor."""
    return critic.component_count(image, width, height, profile["focus"], profile["minimum_component_pixels"])


def focus_coverage(image, profile):
    return sum(value == profile["focus"] for value in image) / max(1, len(image))


def context_coverage(image, profile):
    return sum(value != profile["focus"] and value != profile["background"] for value in image) / max(1, len(image))


def context_class_count(image, profile):
    return len({value for value in image if value != profile["focus"] and value != profile["background"]})


def focus_absent_fraction(focus_coverages):
    return sum(coverage <= 0 for coverage in focus_coverages) / max(1, len(focus_coverages))


def shot_boundary_pairs(path):
    """Read review-confirmed/detected frame boundaries from the RGB critic."""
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
        if boundary["to_frame"] != boundary["from_frame"] + 1:
            raise ValueError("shot boundaries must join adjacent frames")
        pairs.add((boundary["from_frame"], boundary["to_frame"]))
    return pairs


def screen_direction_reversals(images, width, height, profile, boundaries=frozenset()):
    previous_x = previous_sign = reversals = 0
    has_previous = False
    for index, image in enumerate(images):
        if index and (index - 1, index) in boundaries:
            has_previous = False
        point = centroid(image, width, height, profile["focus"])
        if point is None:
            has_previous = False
            continue
        if has_previous:
            delta = point[0] - previous_x
            sign = 1 if delta > .5 else -1 if delta < -.5 else 0
            if sign and previous_sign and sign != previous_sign: reversals += 1
            if sign: previous_sign = sign
        previous_x = point[0]; has_previous = True
    return reversals


def centroid_step_change(previous_step, current_step):
    """Screen-space acceleration proxy; visibility gaps deliberately reset it."""
    return abs(current_step - previous_step) if previous_step is not None and current_step is not None else None


def focus_screen_path_length(images, width, height, profile, boundaries=frozenset()):
    """Total focus-centroid travel in image diagonals; absence breaks the path."""
    diagonal = max(1.0, ((width - 1) ** 2 + (height - 1) ** 2) ** .5)
    total, previous = 0.0, None
    for index, image in enumerate(images):
        if index and (index - 1, index) in boundaries:
            previous = None
        point = centroid(image, width, height, profile["focus"])
        if point is None:
            previous = None
        elif previous is not None:
            total += ((point[0] - previous[0]) ** 2 + (point[1] - previous[1]) ** 2) ** .5 / diagonal
            previous = point
        else:
            previous = point
    return total


def sequence_recommendations(focus_path_length, profile):
    minimum = profile["temporal"]["min_focus_screen_path_length"]
    if minimum <= 0 or focus_path_length >= minimum:
        return []
    focus_name = profile["names"][profile["focus"]]
    return [{"code": "FOCUS_SCREEN_PATH_LENGTH_LOW", "frame": "sequence", "priority": 70, "target": focus_name, "observed": focus_path_length, "threshold": minimum, "action": "Restore the declared on-screen blocking/travel; inspect frozen animation, camera lock, culling, tracking, or use a static-shot profile."}]


def transition_metrics(before, after, width, height, profile):
    focus = profile["focus"]
    prior = centroid(before, width, height, focus)
    current = centroid(after, width, height, focus)
    if prior and current:
        diagonal = max(1.0, ((width - 1) ** 2 + (height - 1) ** 2) ** 0.5)
        focus_step = ((prior[0] - current[0]) ** 2 + (prior[1] - current[1]) ** 2) ** 0.5 / diagonal
        area_ratio = current[2] / prior[2]
    else:
        focus_step = area_ratio = None
    diagonal = max(1.0, ((width - 1) ** 2 + (height - 1) ** 2) ** .5)
    relation_drifts = []
    for relation in profile["relations"]:
        before_source, before_target = centroid(before, width, height, relation["source"]), centroid(before, width, height, relation["target"])
        after_source, after_target = centroid(after, width, height, relation["source"]), centroid(after, width, height, relation["target"])
        drift = None if not all((before_source, before_target, after_source, after_target)) else (((after_source[0] - after_target[0] - before_source[0] + before_target[0]) ** 2 + (after_source[1] - after_target[1] - before_source[1] + before_target[1]) ** 2) ** .5 / diagonal)
        relation_drifts.append({"name": relation["name"], "drift": drift})
    return {
        "focus_temporal_iou": class_iou(before, after, focus),
        "focus_centroid_step": focus_step,
        "focus_area_ratio": area_ratio,
        "class_temporal_iou": [class_iou(before, after, category) for category in range(len(profile["names"]))],
        "relation_temporal_drifts": relation_drifts,
    }


def csv_transition_row(row, fields):
    """Drop internal aggregate arrays while retaining the declared scalar columns."""
    return {field: row[field] for field in fields}


def build_recommendations(rows, profile):
    """Turn continuity failures into stable, renderer-agnostic controls.

    These are quality constraints on one generated sequence, rather than a
    comparison to a target video.  They therefore request continuity/repair,
    never a direction that would invent a particular camera path.
    """
    focus_name = profile["names"][profile["focus"]]
    temporal = profile["temporal"]
    recommendations = []
    for row in rows:
        frame = row["to_frame"]
        transition = f"{row['from_frame']}→{frame}"
        continuity = not row.get("shot_boundary", False)
        if continuity and row["focus_temporal_iou"] is None:
            recommendations.append({"code": "FOCUS_TEMPORAL_ABSENT", "frame": frame, "priority": 96, "target": focus_name, "observed": None, "threshold": "visible continuity", "action": f"Restore or intentionally time the focus visibility across {transition}; inspect culling, occlusion, tracking, or a scene-cut declaration."})
        elif continuity and row["focus_temporal_iou"] < temporal["min_focus_temporal_iou"]:
            recommendations.append({"code": "FOCUS_TEMPORAL_IOU_LOW", "frame": frame, "priority": 78, "target": focus_name, "observed": row["focus_temporal_iou"], "threshold": temporal["min_focus_temporal_iou"], "action": f"Reduce the focus silhouette discontinuity across {transition}; smooth pose, camera motion, occlusion, or semantic tracking."})
        if continuity and row["focus_centroid_step"] is not None and row["focus_centroid_step"] > temporal["max_focus_centroid_step"]:
            recommendations.append({"code": "FOCUS_TEMPORAL_CENTROID_STEP_HIGH", "frame": frame, "priority": 80, "target": focus_name, "observed": row["focus_centroid_step"], "threshold": temporal["max_focus_centroid_step"], "action": f"Smooth the focus screen-space trajectory across {transition}; inspect camera path, animation interpolation, or a scene-cut declaration."})
        if continuity and temporal["max_focus_centroid_step_change"] > 0 and row.get("focus_centroid_step_change") is not None and row["focus_centroid_step_change"] > temporal["max_focus_centroid_step_change"]:
            recommendations.append({"code": "FOCUS_TEMPORAL_SPEED_CHANGE_HIGH", "frame": frame, "priority": 79, "target": focus_name, "observed": row["focus_centroid_step_change"], "threshold": temporal["max_focus_centroid_step_change"], "action": f"Smooth the focus spacing across {transition}; inspect keyframe tangents, camera damping, animation interpolation, or an intentional impact/cut declaration."})
        if continuity and row["focus_area_ratio"] is not None and not temporal["min_focus_area_ratio"] <= row["focus_area_ratio"] <= temporal["max_focus_area_ratio"]:
            recommendations.append({"code": "FOCUS_AREA_PUMPING", "frame": frame, "priority": 75, "target": focus_name, "observed": row["focus_area_ratio"], "threshold": [temporal["min_focus_area_ratio"], temporal["max_focus_area_ratio"]], "action": f"Stabilize focus framing across {transition}; inspect camera distance/FOV, scale, occlusion, or a scene-cut declaration."})
        if row["to_focus_components"] > temporal["max_focus_components"]:
            recommendations.append({"code": "FOCUS_FRAGMENTATION_HIGH", "frame": frame, "priority": 76, "target": focus_name, "observed": row["to_focus_components"], "threshold": temporal["max_focus_components"], "action": "Repair the focus silhouette or occlusion so its visible components remain coherent."})
        if continuity and abs(row["focus_component_delta"]) > temporal["max_focus_component_delta"]:
            recommendations.append({"code": "FOCUS_COMPONENT_CHANGE_HIGH", "frame": frame, "priority": 77, "target": focus_name, "observed": row["focus_component_delta"], "threshold": temporal["max_focus_component_delta"], "action": f"Smooth the focus occlusion/topology transition across {transition}, or mark an intentional cut."})
        if row["to_focus_safe_area_violation"]:
            recommendations.append({"code": "FOCUS_ACTION_SAFE_AREA_VIOLATION", "frame": frame, "priority": 82, "target": focus_name, "observed": True, "threshold": temporal["safe_area_margin"], "action": "Move or reframe the focus inside the profile action-safe inset, unless this edge composition is intentional."})
        for relation in row.get("relation_temporal_drifts", []):
            if continuity and relation["drift"] is not None and relation["drift"] > profile["reference_thresholds"]["max_relation_drift"]:
                recommendations.append({"code": "RELATION_TEMPORAL_DRIFT_HIGH", "frame": frame, "priority": 74, "target": relation["name"], "observed": relation["drift"], "threshold": profile["reference_thresholds"]["max_relation_drift"], "action": f"Stabilize the declared relative placement across {transition}; inspect parent motion, animation, camera parallax, occlusion, or an intentional cut."})
    return sorted(recommendations, key=lambda item: (-item["priority"], item["frame"], item["code"], item["target"]))


def main():
    critic = load_critic()
    parser = argparse.ArgumentParser(description="Analyze temporal continuity in canonical semantic_*.png video masks.")
    parser.add_argument("mask_directory", type=pathlib.Path)
    parser.add_argument("output_directory", type=pathlib.Path)
    parser.add_argument("--profile", type=pathlib.Path, default=critic.DEFAULT_PROFILE)
    parser.add_argument("--shot-boundaries", type=pathlib.Path, help="review-required JSON from detect-video-shot-boundaries.py; suppresses only cross-cut continuity repairs")
    arguments = parser.parse_args()
    masks = sorted(arguments.mask_directory.glob("semantic_*.png"))
    if len(masks) < 2:
        parser.error("mask_directory needs at least two semantic_*.png masks")
    try:
        profile = critic.load_profile(arguments.profile)
        boundaries = shot_boundary_pairs(arguments.shot_boundaries) if arguments.shot_boundaries else set()
        width, height = critic.dimensions(masks[0])
        images = []
        for mask in masks:
            if critic.dimensions(mask) != (width, height):
                raise ValueError(f"{mask}: dimensions differ from the first semantic mask")
            images.append(critic.labels(mask, width, height, profile))
    except (OSError, ValueError) as error:
        parser.error(str(error))
    arguments.output_directory.mkdir(parents=True, exist_ok=True)
    rows, findings = [], []
    component_counts = [focus_component_count(image, width, height, profile, critic) for image in images]
    focus_coverages = [focus_coverage(image, profile) for image in images]
    context_coverages = [context_coverage(image, profile) for image in images]
    context_class_counts = [context_class_count(image, profile) for image in images]
    fields = ["from_frame", "to_frame", "shot_boundary", "focus_temporal_iou", "focus_centroid_step", "focus_centroid_step_change", "focus_area_ratio", "from_focus_coverage", "to_focus_coverage", "from_context_coverage", "to_context_coverage", "from_focus_components", "to_focus_components", "focus_component_delta", "from_focus_safe_area_violation", "to_focus_safe_area_violation"] + [f"class_{name}_temporal_iou" for name in profile["names"]] + [f"relation_{relation['name']}_temporal_drift" for relation in profile["relations"]]
    for index in range(1, len(images)):
        metrics = transition_metrics(images[index - 1], images[index], width, height, profile)
        is_boundary = (index - 1, index) in boundaries
        row = {"from_frame": masks[index - 1].stem[len("semantic_"):], "to_frame": masks[index].stem[len("semantic_"):], "shot_boundary": is_boundary, **metrics,
               "from_focus_safe_area_violation": safe_area_violation(images[index - 1], width, height, profile),
               "to_focus_safe_area_violation": safe_area_violation(images[index], width, height, profile),
               "from_focus_coverage": focus_coverages[index - 1], "to_focus_coverage": focus_coverages[index],
               "from_context_coverage": context_coverages[index - 1], "to_context_coverage": context_coverages[index],
               "from_focus_components": component_counts[index - 1], "to_focus_components": component_counts[index],
               "focus_component_delta": component_counts[index] - component_counts[index - 1]}
        row["focus_centroid_step_change"] = centroid_step_change(rows[-1]["focus_centroid_step"] if rows and not is_boundary and not rows[-1]["shot_boundary"] else None, metrics["focus_centroid_step"])
        for category, name in enumerate(profile["names"]):
            row[f"class_{name}_temporal_iou"] = metrics["class_temporal_iou"][category]
        for relation in metrics["relation_temporal_drifts"]:
            row[f"relation_{relation['name']}_temporal_drift"] = relation["drift"]
        rows.append(row)
        if is_boundary:
            findings.append(f"INFO SHOT_BOUNDARY {row['from_frame']}→{row['to_frame']}: cross-boundary temporal continuity findings are suppressed; review each shot's prompts and framing independently.")
        elif metrics["focus_centroid_step"] is not None and metrics["focus_centroid_step"] > profile["temporal"]["max_focus_centroid_step"]:
            findings.append(f"WARNING FOCUS_CENTROID_STEP_HIGH {row['from_frame']}→{row['to_frame']}: focus moved {metrics['focus_centroid_step']:.2%} of the diagonal.")
        if not is_boundary and profile["temporal"]["max_focus_centroid_step_change"] > 0 and row["focus_centroid_step_change"] is not None and row["focus_centroid_step_change"] > profile["temporal"]["max_focus_centroid_step_change"]:
            findings.append(f"WARNING FOCUS_TEMPORAL_SPEED_CHANGE_HIGH {row['from_frame']}→{row['to_frame']}: focus screen-space speed changed by {row['focus_centroid_step_change']:.2%} of the diagonal, above profile maximum {profile['temporal']['max_focus_centroid_step_change']:.0%}; smooth spacing or declare an impact/cut.")
        if not is_boundary and metrics["focus_temporal_iou"] is not None and metrics["focus_temporal_iou"] < profile["temporal"]["min_focus_temporal_iou"]:
            findings.append(f"WARNING FOCUS_TEMPORAL_IOU_LOW {row['from_frame']}→{row['to_frame']}: focus temporal IoU is {metrics['focus_temporal_iou']:.2%}.")
        if not is_boundary and metrics["focus_temporal_iou"] is None:
            findings.append(f"WARNING FOCUS_TEMPORAL_ABSENT {row['from_frame']}→{row['to_frame']}: focus class is absent in both frames or one frame.")
        if not is_boundary and metrics["focus_area_ratio"] is not None and not profile["temporal"]["min_focus_area_ratio"] <= metrics["focus_area_ratio"] <= profile["temporal"]["max_focus_area_ratio"]:
            findings.append(f"WARNING FOCUS_AREA_PUMPING {row['from_frame']}→{row['to_frame']}: focus area ratio is {metrics['focus_area_ratio']:.2f}, outside the profile range [{profile['temporal']['min_focus_area_ratio']:.2f}, {profile['temporal']['max_focus_area_ratio']:.2f}]; inspect zoom, camera distance, occlusion, or pose discontinuity.")
        if row["to_focus_components"] > profile["temporal"]["max_focus_components"]:
            findings.append(f"WARNING FOCUS_FRAGMENTATION_HIGH {row['to_frame']}: focus has {row['to_focus_components']} visible components, exceeding profile maximum {profile['temporal']['max_focus_components']}; inspect occlusion, mesh fragmentation, or mask classification.")
        if not is_boundary and abs(row["focus_component_delta"]) > profile["temporal"]["max_focus_component_delta"]:
            findings.append(f"WARNING FOCUS_COMPONENT_CHANGE_HIGH {row['from_frame']}→{row['to_frame']}: focus component count changed {row['focus_component_delta']:+d}, exceeding profile delta {profile['temporal']['max_focus_component_delta']}; inspect an occlusion or silhouette pop.")
        if row["to_focus_safe_area_violation"]:
            findings.append(f"WARNING FOCUS_ACTION_SAFE_AREA_VIOLATION {row['to_frame']}: focus silhouette crosses the {profile['temporal']['safe_area_margin']:.0%} action-safe inset; repair framing or declare an intentional edge composition.")
        if profile["temporal"]["max_focus_coverage"] > 0 and row["to_focus_coverage"] > profile["temporal"]["max_focus_coverage"]:
            findings.append(f"WARNING FOCUS_COVERAGE_DOMINANT {row['to_frame']}: focus covers {row['to_focus_coverage']:.2%}, above profile maximum {profile['temporal']['max_focus_coverage']:.0%}; widen/reframe or declare an intentional close-up profile.")
        if profile["temporal"]["min_context_coverage"] > 0 and row["to_context_coverage"] < profile["temporal"]["min_context_coverage"]:
            findings.append(f"WARNING FOCUS_CONTEXT_COVERAGE_LOW {row['to_frame']}: non-focus scene context covers {row['to_context_coverage']:.2%}, below profile minimum {profile['temporal']['min_context_coverage']:.0%}; widen/reframe or use an intentional isolated-close-up profile.")
        if profile["temporal"]["min_context_class_count"] > 0 and context_class_counts[index] < profile["temporal"]["min_context_class_count"]:
            findings.append(f"WARNING FOCUS_CONTEXT_CLASS_DIVERSITY_LOW {row['to_frame']}: only {context_class_counts[index]} non-focus context class(es) are visible, below profile minimum {profile['temporal']['min_context_class_count']}; add or reveal distinct environment layers, or use a deliberate minimal-context profile.")
    csv_path = arguments.output_directory / "semantic-temporal-quality.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(csv_transition_row(row, fields) for row in rows)
    recommendations = build_recommendations(rows, profile)
    repair_path = arguments.output_directory / "semantic-temporal-repair-plan.json"
    continuous_rows = [row for row in rows if not row["shot_boundary"]]
    average_iou = sum(row["focus_temporal_iou"] for row in continuous_rows if row["focus_temporal_iou"] is not None) / max(1, sum(row["focus_temporal_iou"] is not None for row in continuous_rows))
    area_ratios = [row["focus_area_ratio"] for row in continuous_rows if row["focus_area_ratio"] is not None]
    safe_violations = sum(safe_area_violation(image, width, height, profile) is True for image in images)
    absent_fraction = focus_absent_fraction(focus_coverages)
    direction_reversals = screen_direction_reversals(images, width, height, profile, boundaries)
    focus_path_length = focus_screen_path_length(images, width, height, profile, boundaries)
    step_changes = [row["focus_centroid_step_change"] for row in continuous_rows if row["focus_centroid_step_change"] is not None]
    relation_summaries = []
    for relation in profile["relations"]:
        values = [entry["drift"] for row in continuous_rows for entry in row["relation_temporal_drifts"] if entry["name"] == relation["name"] and entry["drift"] is not None]
        relation_summaries.append(f"Relation `{relation['name']}` temporal drift: max {max(values):.2%} (allowed max {profile['reference_thresholds']['max_relation_drift']:.0%})" if values else f"Relation `{relation['name']}` temporal drift: n/a (one or both classes absent)")
    if profile["temporal"]["max_focus_absent_fraction"] > 0 and absent_fraction > profile["temporal"]["max_focus_absent_fraction"]:
        findings.append(f"WARNING FOCUS_ABSENT_FRACTION_HIGH: focus is absent from {absent_fraction:.2%} of sampled frames, above profile maximum {profile['temporal']['max_focus_absent_fraction']:.0%}; repair framing/occlusion or declare a planned exit/cut profile.")
    if direction_reversals > profile["temporal"]["max_focus_screen_direction_reversals"]:
        findings.append(f"WARNING FOCUS_SCREEN_DIRECTION_REVERSALS_HIGH: focus reverses horizontal screen direction {direction_reversals} time(s), above profile maximum {profile['temporal']['max_focus_screen_direction_reversals']}; inspect camera-axis flips or declare intentional turns/cuts.")
    if profile["temporal"]["min_focus_screen_path_length"] > 0 and focus_path_length < profile["temporal"]["min_focus_screen_path_length"]:
        findings.append(f"WARNING FOCUS_SCREEN_PATH_LENGTH_LOW: focus traveled {focus_path_length:.2%} of the image diagonal, below declared minimum {profile['temporal']['min_focus_screen_path_length']:.0%}; inspect frozen blocking/animation or use a static-shot profile.")
    recommendations += sequence_recommendations(focus_path_length, profile)
    recommendations.sort(key=lambda item: (-item["priority"], item["frame"], item["code"], item["target"]))
    repair_path.write_text(json.dumps({"profile": profile["name"], "frame_count": len(images), "shot_boundaries": [{"from_frame": start, "to_frame": end} for start, end in sorted(boundaries)], "shot_boundaries_source": str(arguments.shot_boundaries) if arguments.shot_boundaries else None, "recommendations": recommendations}, indent=2) + "\n", encoding="utf-8")
    report = ["# Semantic temporal quality", "", f"Profile: `{profile['name']}`", f"Frames: {len(images)}", f"Shot boundaries: {len(boundaries)} (cross-boundary continuity signals excluded)", f"Average focus temporal IoU: {average_iou:.2%}", f"Focus coverage range: {min(focus_coverages):.2%}–{max(focus_coverages):.2%} (allowed max {profile['temporal']['max_focus_coverage']:.0%}, zero disables)", f"Focus absent fraction: {absent_fraction:.2%} (allowed max {profile['temporal']['max_focus_absent_fraction']:.0%}, zero disables)", f"Focus screen path length: {focus_path_length:.2%} (allowed min {profile['temporal']['min_focus_screen_path_length']:.0%}, zero disables)", f"Focus screen-direction reversals: {direction_reversals} (allowed max {profile['temporal']['max_focus_screen_direction_reversals']})", f"Focus speed-change range: {min(step_changes):.2%}–{max(step_changes):.2%} (allowed max {profile['temporal']['max_focus_centroid_step_change']:.0%}, zero disables)" if step_changes else "Focus speed-change range: n/a", f"Context coverage range: {min(context_coverages):.2%}–{max(context_coverages):.2%} (allowed min {profile['temporal']['min_context_coverage']:.0%}, zero disables)", f"Context class-count range: {min(context_class_counts)}–{max(context_class_counts)} (allowed min {profile['temporal']['min_context_class_count']}, zero disables)", f"Focus area-ratio range: {min(area_ratios):.2f}–{max(area_ratios):.2f} (allowed {profile['temporal']['min_focus_area_ratio']:.2f}–{profile['temporal']['max_focus_area_ratio']:.2f})" if area_ratios else "Focus area-ratio range: n/a", f"Focus component range: {min(component_counts)}–{max(component_counts)} (allowed max {profile['temporal']['max_focus_components']}; delta max {profile['temporal']['max_focus_component_delta']})", f"Focus action-safe violations: {safe_violations}/{len(images)} (inset {profile['temporal']['safe_area_margin']:.0%})", *relation_summaries, "", "## Findings", ""]
    report.extend(f"- {finding}" for finding in findings) if findings else report.append("- PASS No temporal semantic threshold was exceeded.")
    (arguments.output_directory / "semantic-temporal-quality.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    print(f"Wrote {csv_path}, semantic-temporal-quality.md, and {repair_path.name}")


if __name__ == "__main__":
    main()
