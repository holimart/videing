#!/usr/bin/env python3
"""Compare reference/rendered images with an offline local visual encoder.

This optional critic complements pixel, structure, depth, and semantic evidence.
It deliberately loads a pre-downloaded Transformers-compatible image encoder
with ``local_files_only=True`` and emits only generic scene repair guidance.
"""
import argparse
import csv
import json
import math
import pathlib
import statistics


ROOT = pathlib.Path(__file__).resolve().parents[1]


def load_semantic():
    import importlib.util
    spec = importlib.util.spec_from_file_location("semantic_critic", ROOT / "scripts" / "compare-semantic-reference.py")
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


def local_model_directory(path):
    if not path.is_dir() or not (path / "config.json").is_file():
        raise ValueError(f"{path}: local model directory needs config.json")
    return path


def load_threshold_calibration(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    suggested = data.get("suggested") if isinstance(data, dict) else None
    if not isinstance(data, dict) or data.get("version") != 1 or not isinstance(suggested, dict):
        raise ValueError(f"{path}: expected a version 1 perceptual threshold calibration")
    result = {}
    for key in ("maximum_feature_distance", "maximum_adjacent_feature_distance", "maximum_patch_feature_distance", "maximum_class_patch_feature_distance", "maximum_class_adjacent_feature_distance", "maximum_class_anchor_feature_distance"):
        value = suggested.get(key)
        if value is not None and (not isinstance(value, (int, float)) or not 0 <= value <= 2):
            raise ValueError(f"{path}: {key} must be null or a number from zero to two")
        if key == "maximum_feature_distance" and value is None:
            raise ValueError(f"{path}: maximum_feature_distance must be a number from zero to two")
        result[key] = value
    return result


def cosine_similarity(left, right):
    if len(left) != len(right) or not left:
        raise ValueError("feature vectors must be non-empty and have equal length")
    dot = sum(a * b for a, b in zip(left, right))
    left_norm = sum(a * a for a in left) ** .5
    right_norm = sum(b * b for b in right) ** .5
    if not left_norm or not right_norm:
        raise ValueError("feature vectors must be non-zero")
    return dot / (left_norm * right_norm)


def patch_grid_dimensions(count):
    columns = math.isqrt(count)
    if columns * columns != count:
        columns = count
    return columns, count // columns


def patch_summary(reference_patches, generated_patches):
    """Summarize DINO patch disagreement and localize its worst token."""
    if len(reference_patches) != len(generated_patches) or not reference_patches:
        raise ValueError("reference and generated patch features must have equal non-empty lengths")
    distances = [max(0.0, 1.0 - cosine_similarity(reference, generated)) for reference, generated in zip(reference_patches, generated_patches)]
    worst_index = max(range(len(distances)), key=lambda index: (distances[index], -index))
    columns, rows = patch_grid_dimensions(len(distances))
    return {"patch_feature_distance_mean": sum(distances) / len(distances), "patch_feature_distance_max": distances[worst_index], "worst_patch_screen_x": (worst_index % columns) / max(1, columns - 1), "worst_patch_screen_y": (worst_index // columns) / max(1, rows - 1)}


def patch_alignment_summary(reference_patches, generated_patches):
    """Estimate coherent patch correspondence drift in normalized screen space."""
    if len(reference_patches) != len(generated_patches) or not reference_patches:
        raise ValueError("reference and generated patch features must have equal non-empty lengths")
    columns, rows = patch_grid_dimensions(len(reference_patches))
    offsets_x, offsets_y, similarities = [], [], []
    for reference_index, reference in enumerate(reference_patches):
        generated_index = max(range(len(generated_patches)), key=lambda index: (cosine_similarity(reference, generated_patches[index]), -index))
        similarities.append(cosine_similarity(reference, generated_patches[generated_index]))
        offsets_x.append(((generated_index % columns) - (reference_index % columns)) / max(1, columns - 1))
        offsets_y.append(((generated_index // columns) - (reference_index // columns)) / max(1, rows - 1))
    offset_x, offset_y = statistics.median(offsets_x), statistics.median(offsets_y)
    return {"patch_alignment_match_similarity": statistics.median(similarities), "patch_alignment_offset_x": offset_x, "patch_alignment_offset_y": offset_y, "patch_alignment_displacement": (offset_x * offset_x + offset_y * offset_y) ** .5}


def class_patch_distances(reference_patches, generated_patches, reference_classes, generated_classes, names):
    """Mean learned patch distance only where both masks assign the same class."""
    if not (len(reference_patches) == len(generated_patches) == len(reference_classes) == len(generated_classes)):
        raise ValueError("patch features and patch classes must have equal lengths")
    grouped = {index: [] for index in range(len(names))}
    reference_counts = {index: 0 for index in range(len(names))}
    generated_counts = {index: 0 for index in range(len(names))}
    for reference, generated, reference_class, generated_class in zip(reference_patches, generated_patches, reference_classes, generated_classes):
        if reference_class in reference_counts:
            reference_counts[reference_class] += 1
        if generated_class in generated_counts:
            generated_counts[generated_class] += 1
        if reference_class == generated_class and reference_class in grouped:
            grouped[reference_class].append(max(0.0, 1.0 - cosine_similarity(reference, generated)))
    return [{"class": names[index], "reference_patches": reference_counts[index], "generated_patches": generated_counts[index], "matched_patches": len(distances), "class_semantic_patch_iou": len(distances) / (reference_counts[index] + generated_counts[index] - len(distances)), "class_patch_feature_distance": sum(distances) / len(distances) if distances else None} for index, distances in grouped.items() if reference_counts[index] or generated_counts[index]]


def class_patch_recommendations(rows, maximum_distance, background_name=None, minimum_patch_iou=.5):
    if not 0 <= maximum_distance <= 2 or not 0 <= minimum_patch_iou <= 1:
        raise ValueError("class patch thresholds must be in their valid ranges")
    return [{"code": "CLASS_PERCEPTUAL_FEATURE_DISTANCE_HIGH", "frame": row["frame"], "priority": 50, "target": row["class"], "observed": row["class_patch_feature_distance"], "threshold": maximum_distance, "semantic_patch_iou": row["class_semantic_patch_iou"], "action": "Inspect this class's geometry, material layout, local lighting, or occlusion after semantic correspondence is confirmed."} for row in rows if row["class"] != background_name and row["class_patch_feature_distance"] is not None and row["class_semantic_patch_iou"] >= minimum_patch_iou and row["class_patch_feature_distance"] > maximum_distance]


def class_pooled_features(patches, classes, names):
    """Mean each class's DINO tokens to make an adjacent-frame appearance trace."""
    if len(patches) != len(classes):
        raise ValueError("patch features and patch classes must have equal lengths")
    grouped = {index: [] for index in range(len(names))}
    for patch, class_index in zip(patches, classes):
        if class_index in grouped:
            grouped[class_index].append(patch)
    return {names[index]: [sum(vector[component] for vector in vectors) / len(vectors) for component in range(len(vectors[0]))] for index, vectors in grouped.items() if vectors}


def class_temporal_distances(previous, current):
    """Cosine distance of class-pooled DINO features where classes persist."""
    return {name: max(0.0, 1.0 - cosine_similarity(previous[name], vector)) for name, vector in current.items() if name in previous}


def class_temporal_patch_iou(previous_classes, current_classes, names):
    """Token-grid IoU for each class, used to qualify temporal appearance evidence."""
    if len(previous_classes) != len(current_classes):
        raise ValueError("previous and current patch classes must have equal lengths")
    result = {}
    for index, name in enumerate(names):
        intersection = sum(previous == current == index for previous, current in zip(previous_classes, current_classes))
        union = sum(previous == index or current == index for previous, current in zip(previous_classes, current_classes))
        if union:
            result[name] = intersection / union
    return result


def class_temporal_recommendations(rows, maximum_distance, background_name=None, minimum_patch_iou=.5):
    if not 0 <= maximum_distance <= 2 or not 0 <= minimum_patch_iou <= 1:
        raise ValueError("class temporal thresholds must be in their valid ranges")
    return [{"code": "CLASS_PERCEPTUAL_TEMPORAL_DISCONTINUITY_HIGH", "frame": row["frame"], "priority": 56, "target": row["class"], "observed": row["class_adjacent_feature_distance"], "threshold": maximum_distance, "temporal_patch_iou": row["class_temporal_patch_iou"], "action": "Reduce this class's adjacent-frame learned-feature discontinuity; inspect animation, material or lighting flicker, geometry visibility, and intentional cuts."} for row in rows if row["class"] != background_name and row["class_adjacent_feature_distance"] is not None and row["class_temporal_patch_iou"] is not None and row["class_temporal_patch_iou"] >= minimum_patch_iou and row["class_adjacent_feature_distance"] > maximum_distance]


def class_anchor_recommendations(rows, maximum_distance, background_name=None, minimum_patch_iou=.5):
    if not 0 <= maximum_distance <= 2 or not 0 <= minimum_patch_iou <= 1:
        raise ValueError("class anchor thresholds must be in their valid ranges")
    return [{"code": "CLASS_PERCEPTUAL_ANCHOR_DRIFT_HIGH", "frame": row["frame"], "priority": 55, "target": row["class"], "observed": row["class_anchor_feature_distance"], "threshold": maximum_distance, "anchor_patch_iou": row["class_anchor_patch_iou"], "action": "Reduce this class's drift from its first visible video state; inspect gradual material or lighting changes, deformation, and visibility changes after intentional motion is ruled out."} for row in rows if row["class"] != background_name and row["class_anchor_feature_distance"] is not None and row["class_anchor_patch_iou"] is not None and row["class_anchor_patch_iou"] >= minimum_patch_iou and row["class_anchor_feature_distance"] > maximum_distance]


def patch_classes(labels, width, height, patch_count):
    columns, rows = patch_grid_dimensions(patch_count)
    return [labels[min(height - 1, int((row + .5) * height / rows)) * width + min(width - 1, int((column + .5) * width / columns))] for row in range(rows) for column in range(columns)]


def recommendations(rows, maximum_feature_distance=.25, maximum_adjacent_feature_distance=None, maximum_patch_feature_distance=None, maximum_patch_alignment_displacement=None, minimum_patch_alignment_match_similarity=.5):
    result = []
    for row in rows:
        if row["feature_distance"] > maximum_feature_distance:
            result.append({"code": "PERCEPTUAL_FEATURE_DISTANCE_HIGH", "frame": row["frame"], "priority": 48, "target": "scene_perceptual_similarity", "observed": row["feature_distance"], "threshold": maximum_feature_distance, "action": "Improve high-level visual agreement after semantic framing is stable; inspect geometry, camera pose, material layout, lighting, and occlusion."})
        if maximum_adjacent_feature_distance is not None and row["adjacent_feature_distance"] is not None and row["adjacent_feature_distance"] > maximum_adjacent_feature_distance:
            result.append({"code": "PERCEPTUAL_TEMPORAL_DISCONTINUITY_HIGH", "frame": row["frame"], "priority": 57, "target": "scene_perceptual_continuity", "observed": row["adjacent_feature_distance"], "threshold": maximum_adjacent_feature_distance, "action": "Reduce the adjacent-frame perceptual discontinuity; inspect camera/animation interpolation, lighting or material flicker, geometry visibility, and intentional cuts."})
        if maximum_patch_feature_distance is not None and row["patch_feature_distance_max"] > maximum_patch_feature_distance:
            result.append({"code": "PERCEPTUAL_PATCH_DISTANCE_HIGH", "frame": row["frame"], "priority": 52, "target": "scene_perceptual_locality", "observed": row["patch_feature_distance_max"], "threshold": maximum_patch_feature_distance, "suggested_screen_position": {"x": row["worst_patch_screen_x"], "y": row["worst_patch_screen_y"]}, "action": "Inspect the highest-disagreement image region after semantic framing is stable; repair its local geometry, material layout, lighting, or occlusion."})
        if maximum_patch_alignment_displacement is not None and row["patch_alignment_displacement"] is not None and row["patch_alignment_match_similarity"] >= minimum_patch_alignment_match_similarity and row["patch_alignment_displacement"] > maximum_patch_alignment_displacement:
            result.append({"code": "PERCEPTUAL_PATCH_ALIGNMENT_DRIFT_HIGH", "frame": row["frame"], "priority": 64, "target": "scene_perceptual_alignment", "observed": row["patch_alignment_displacement"], "threshold": maximum_patch_alignment_displacement, "match_similarity": row["patch_alignment_match_similarity"], "suggested_screen_correction": {"x": -row["patch_alignment_offset_x"], "y": -row["patch_alignment_offset_y"]}, "action": "Align the coherent learned patch correspondence with camera framing or scene placement; inspect local geometry only after the high-confidence screen drift is corrected."})
    return sorted(result, key=lambda item: (-item["priority"], -item["observed"], item["frame"]))


def image_features(image_path, processor, model, torch, image_module, device):
    with image_module.open(image_path) as image:
        inputs = processor(images=image.convert("RGB"), return_tensors="pt").to(device)
    with torch.no_grad():
        outputs = model(**inputs)
    pooled = getattr(outputs, "pooler_output", None)
    if pooled is None:
        pooled = outputs.last_hidden_state[:, 0, :]
    return {"global": pooled[0].detach().float().cpu().tolist(), "patches": outputs.last_hidden_state[0, 1:, :].detach().float().cpu().tolist()}


def main():
    parser = argparse.ArgumentParser(description="Compare reference/rendered images with a local DINOv2-compatible visual feature encoder.")
    parser.add_argument("reference_image", type=pathlib.Path)
    parser.add_argument("rendered_frame_directory", type=pathlib.Path)
    parser.add_argument("output_directory", type=pathlib.Path)
    parser.add_argument("--model-directory", required=True, type=pathlib.Path)
    parser.add_argument("--frame-glob", default="*.png")
    parser.add_argument("--maximum-feature-distance", type=float)
    parser.add_argument("--maximum-adjacent-feature-distance", type=float, help="optional video-continuity gate; leave unset to disable")
    parser.add_argument("--maximum-patch-feature-distance", type=float, help="optional localized perceptual gate; leave unset to disable")
    parser.add_argument("--maximum-patch-alignment-displacement", type=float, help="optional high-confidence patch-correspondence screen-drift gate")
    parser.add_argument("--reference-semantic-mask", type=pathlib.Path, help="reviewed canonical mask for class-conditioned learned evidence")
    parser.add_argument("--generated-semantic-directory", type=pathlib.Path, help="semantic_*.png masks paired with rendered frames")
    parser.add_argument("--profile", type=pathlib.Path, help="semantic profile required with semantic masks")
    parser.add_argument("--maximum-class-patch-feature-distance", type=float, help="optional class-conditioned learned-feature gate")
    parser.add_argument("--minimum-class-patch-iou", type=float, default=.5, help="minimum reference/generated semantic patch IoU required before a class appearance repair")
    parser.add_argument("--maximum-class-adjacent-feature-distance", type=float, help="optional class-conditioned learned temporal-continuity gate")
    parser.add_argument("--maximum-class-anchor-feature-distance", type=float, help="optional class-conditioned learned drift-from-first-visible-frame gate")
    parser.add_argument("--minimum-class-temporal-patch-iou", type=float, default=.5, help="minimum adjacent semantic patch IoU required before a class temporal appearance repair")
    parser.add_argument("--minimum-class-anchor-patch-iou", type=float, default=.5, help="minimum first/current semantic patch IoU required before a class anchor-drift repair")
    parser.add_argument("--minimum-patch-alignment-match-similarity", type=float, default=.5)
    parser.add_argument("--threshold-calibration", type=pathlib.Path, help="approved calibrate-perceptual-thresholds.py JSON; explicit threshold flags override it")
    parser.add_argument("--device", default="cuda")
    arguments = parser.parse_args()
    if not arguments.reference_image.is_file() or not arguments.rendered_frame_directory.is_dir():
        parser.error("reference_image and rendered_frame_directory must exist")
    try:
        calibration = load_threshold_calibration(arguments.threshold_calibration) if arguments.threshold_calibration else {}
        maximum_feature_distance = arguments.maximum_feature_distance if arguments.maximum_feature_distance is not None else calibration.get("maximum_feature_distance", .25)
        maximum_adjacent_feature_distance = arguments.maximum_adjacent_feature_distance if arguments.maximum_adjacent_feature_distance is not None else calibration.get("maximum_adjacent_feature_distance")
        maximum_patch_feature_distance = arguments.maximum_patch_feature_distance if arguments.maximum_patch_feature_distance is not None else calibration.get("maximum_patch_feature_distance")
        maximum_class_patch_feature_distance = arguments.maximum_class_patch_feature_distance if arguments.maximum_class_patch_feature_distance is not None else calibration.get("maximum_class_patch_feature_distance")
        maximum_class_adjacent_feature_distance = arguments.maximum_class_adjacent_feature_distance if arguments.maximum_class_adjacent_feature_distance is not None else calibration.get("maximum_class_adjacent_feature_distance")
        maximum_class_anchor_feature_distance = arguments.maximum_class_anchor_feature_distance if arguments.maximum_class_anchor_feature_distance is not None else calibration.get("maximum_class_anchor_feature_distance")
    except (OSError, ValueError, json.JSONDecodeError) as error:
        parser.error(str(error))
    semantic_enabled = arguments.reference_semantic_mask is not None or arguments.generated_semantic_directory is not None or arguments.profile is not None
    if semantic_enabled and (arguments.reference_semantic_mask is None or arguments.generated_semantic_directory is None or arguments.profile is None):
        parser.error("reference-semantic-mask, generated-semantic-directory, and profile must be set together")
    if semantic_enabled and (not arguments.reference_semantic_mask.is_file() or not arguments.generated_semantic_directory.is_dir() or not arguments.profile.is_file()):
        parser.error("semantic mask inputs must exist")
    if not 0 <= maximum_feature_distance <= 2 or (maximum_adjacent_feature_distance is not None and not 0 <= maximum_adjacent_feature_distance <= 2) or (maximum_patch_feature_distance is not None and not 0 <= maximum_patch_feature_distance <= 2) or (maximum_class_patch_feature_distance is not None and not 0 <= maximum_class_patch_feature_distance <= 2) or (maximum_class_adjacent_feature_distance is not None and not 0 <= maximum_class_adjacent_feature_distance <= 2) or (maximum_class_anchor_feature_distance is not None and not 0 <= maximum_class_anchor_feature_distance <= 2) or not 0 <= arguments.minimum_class_patch_iou <= 1 or not 0 <= arguments.minimum_class_temporal_patch_iou <= 1 or not 0 <= arguments.minimum_class_anchor_patch_iou <= 1 or (arguments.maximum_patch_alignment_displacement is not None and not 0 <= arguments.maximum_patch_alignment_displacement <= 2) or not -1 <= arguments.minimum_patch_alignment_match_similarity <= 1:
        parser.error("feature-distance thresholds must be from zero to two")
    frames = sorted(path for path in arguments.rendered_frame_directory.glob(arguments.frame_glob) if path.is_file())
    if not frames:
        parser.error(f"no {arguments.frame_glob} frames in {arguments.rendered_frame_directory}")
    try:
        local_model_directory(arguments.model_directory)
        try:
            import torch
            from PIL import Image
            from transformers import AutoImageProcessor, AutoModel
        except ImportError as error:
            raise RuntimeError("perceptual comparison requires local torch, Pillow, and transformers") from error
        processor = AutoImageProcessor.from_pretrained(str(arguments.model_directory), local_files_only=True)
        model = AutoModel.from_pretrained(str(arguments.model_directory), local_files_only=True).to(arguments.device).eval()
        reference_features = image_features(arguments.reference_image, processor, model, torch, Image, arguments.device)
        semantic = load_semantic() if semantic_enabled else None
        profile = semantic.load_profile(arguments.profile) if semantic_enabled else None
        reference_labels = semantic.labels(arguments.reference_semantic_mask, *Image.open(arguments.reference_image).size, profile) if semantic_enabled else None
        reference_patch_classes = patch_classes(reference_labels, *Image.open(arguments.reference_image).size, len(reference_features["patches"])) if semantic_enabled else None
        rows = []
        class_rows = []
        previous_feature = None
        previous_class_features = {}
        previous_patch_classes = []
        anchor_class_features = {}
        anchor_patch_classes = []
        for frame in frames:
            features = image_features(frame, processor, model, torch, Image, arguments.device)
            similarity = cosine_similarity(reference_features["global"], features["global"])
            adjacent_distance = None if previous_feature is None else 1.0 - cosine_similarity(previous_feature, features["global"])
            alignment = patch_alignment_summary(reference_features["patches"], features["patches"]) if arguments.maximum_patch_alignment_displacement is not None else {"patch_alignment_match_similarity": None, "patch_alignment_offset_x": None, "patch_alignment_offset_y": None, "patch_alignment_displacement": None}
            rows.append({"frame": frame.stem, "feature_cosine_similarity": similarity, "feature_distance": max(0.0, 1.0 - similarity), "adjacent_feature_distance": None if adjacent_distance is None else max(0.0, adjacent_distance), **patch_summary(reference_features["patches"], features["patches"]), **alignment})
            if semantic_enabled:
                mask = arguments.generated_semantic_directory / f"semantic_{frame.stem[-4:]}.png"
                if not mask.is_file(): raise ValueError(f"missing generated semantic mask for {frame.stem}: {mask}")
                width, height = Image.open(arguments.reference_image).size
                generated_labels = semantic.labels(mask, width, height, profile)
                generated_patch_classes = patch_classes(generated_labels, width, height, len(features["patches"]))
                current_class_features = class_pooled_features(features["patches"], generated_patch_classes, profile["names"])
                class_temporal = class_temporal_distances(previous_class_features, current_class_features)
                class_temporal_iou = class_temporal_patch_iou(previous_patch_classes, generated_patch_classes, profile["names"]) if previous_patch_classes else {}
                class_anchor = class_temporal_distances(anchor_class_features, current_class_features)
                class_anchor_iou = class_temporal_patch_iou(anchor_patch_classes, generated_patch_classes, profile["names"]) if anchor_patch_classes else {}
                class_rows.extend({"frame": frame.stem, "class_adjacent_feature_distance": class_temporal.get(row["class"]), "class_temporal_patch_iou": class_temporal_iou.get(row["class"]), "class_anchor_feature_distance": class_anchor.get(row["class"]), "class_anchor_patch_iou": class_anchor_iou.get(row["class"]), **row} for row in class_patch_distances(reference_features["patches"], features["patches"], reference_patch_classes, generated_patch_classes, profile["names"]))
                previous_class_features = current_class_features
                previous_patch_classes = generated_patch_classes
                if not anchor_class_features:
                    anchor_class_features = current_class_features
                    anchor_patch_classes = generated_patch_classes
            previous_feature = features["global"]
    except (OSError, RuntimeError, ValueError) as error:
        parser.error(str(error))
    arguments.output_directory.mkdir(parents=True, exist_ok=True)
    with (arguments.output_directory / "reference-perceptual-comparison.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["frame", "feature_cosine_similarity", "feature_distance", "adjacent_feature_distance", "patch_feature_distance_mean", "patch_feature_distance_max", "worst_patch_screen_x", "worst_patch_screen_y", "patch_alignment_match_similarity", "patch_alignment_offset_x", "patch_alignment_offset_y", "patch_alignment_displacement"])
        writer.writeheader(); writer.writerows(rows)
    if semantic_enabled:
        with (arguments.output_directory / "semantic-perceptual-comparison.csv").open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=["frame", "class", "reference_patches", "generated_patches", "matched_patches", "class_semantic_patch_iou", "class_patch_feature_distance", "class_adjacent_feature_distance", "class_temporal_patch_iou", "class_anchor_feature_distance", "class_anchor_patch_iou"]); writer.writeheader(); writer.writerows(class_rows)
    plan = recommendations(rows, maximum_feature_distance, maximum_adjacent_feature_distance, maximum_patch_feature_distance, arguments.maximum_patch_alignment_displacement, arguments.minimum_patch_alignment_match_similarity)
    if maximum_class_patch_feature_distance is not None:
        plan.extend(class_patch_recommendations(class_rows, maximum_class_patch_feature_distance, profile["names"][profile["background"]] if profile else None, arguments.minimum_class_patch_iou))
    if maximum_class_adjacent_feature_distance is not None:
        plan.extend(class_temporal_recommendations(class_rows, maximum_class_adjacent_feature_distance, profile["names"][profile["background"]] if profile else None, arguments.minimum_class_temporal_patch_iou))
    if maximum_class_anchor_feature_distance is not None:
        plan.extend(class_anchor_recommendations(class_rows, maximum_class_anchor_feature_distance, profile["names"][profile["background"]] if profile else None, arguments.minimum_class_anchor_patch_iou))
    plan.sort(key=lambda item: (-item["priority"], item["frame"], item["target"]))
    provenance = {"reference_image": str(arguments.reference_image), "model_directory": str(arguments.model_directory), "device": arguments.device, "local_files_only": True, "threshold_calibration": str(arguments.threshold_calibration) if arguments.threshold_calibration else None, "maximum_feature_distance": maximum_feature_distance, "maximum_adjacent_feature_distance": maximum_adjacent_feature_distance, "maximum_patch_feature_distance": maximum_patch_feature_distance, "maximum_class_patch_feature_distance": maximum_class_patch_feature_distance, "maximum_class_adjacent_feature_distance": maximum_class_adjacent_feature_distance, "maximum_class_anchor_feature_distance": maximum_class_anchor_feature_distance, "minimum_class_patch_iou": arguments.minimum_class_patch_iou, "minimum_class_temporal_patch_iou": arguments.minimum_class_temporal_patch_iou, "minimum_class_anchor_patch_iou": arguments.minimum_class_anchor_patch_iou, "reference_semantic_mask": str(arguments.reference_semantic_mask) if semantic_enabled else None, "generated_semantic_directory": str(arguments.generated_semantic_directory) if semantic_enabled else None, "profile": profile["name"] if semantic_enabled else None, "maximum_patch_alignment_displacement": arguments.maximum_patch_alignment_displacement, "minimum_patch_alignment_match_similarity": arguments.minimum_patch_alignment_match_similarity, "recommendations": plan}
    (arguments.output_directory / "reference-perceptual-repair-plan.json").write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")
    average_distance = sum(row["feature_distance"] for row in rows) / len(rows)
    adjacent_distances = [row["adjacent_feature_distance"] for row in rows if row["adjacent_feature_distance"] is not None]
    maximum_patch_distance = max(row["patch_feature_distance_max"] for row in rows)
    report = ["# Local perceptual reference comparison", "", f"Reference: `{arguments.reference_image}`", f"Frames: {len(rows)}", f"Average feature distance: {average_distance:.3f}", f"Maximum patch feature distance: {maximum_patch_distance:.3f}", f"Maximum adjacent feature distance: {max(adjacent_distances):.3f}" if adjacent_distances else "Maximum adjacent feature distance: n/a (one frame)", "", "## Repair plan", ""]
    report.extend(f"- **{item['code']}** frame `{item['frame']}`: {item['action']}" for item in plan) if plan else report.append("- PASS No perceptual feature threshold was exceeded.")
    (arguments.output_directory / "reference-perceptual-comparison.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    print("Wrote reference-perceptual-comparison.csv and reference-perceptual-comparison.md")


if __name__ == "__main__":
    main()
