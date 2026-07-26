#!/usr/bin/env python3
"""Compare provider-agnostic relative-depth maps for reference-driven scene repair.

Inputs can be 8/16-bit PNG, EXR, or any image format ffmpeg decodes.  The
comparison uses rank order, so it remains valid for monocular models whose
absolute scale and depth polarity differ from a rendered depth pass.
"""
import argparse
import csv
import importlib.util
import json
import pathlib
import subprocess


ROOT = pathlib.Path(__file__).resolve().parents[1]


def run(arguments):
    completed = subprocess.run(arguments, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
    if completed.returncode:
        raise RuntimeError(completed.stderr.decode("utf-8", "replace").strip())
    return completed.stdout


def dimensions(path):
    width, height = run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", str(path)]).decode("ascii").strip().split(",")
    return int(width), int(height)


def depth(path, width, height):
    raw = run(["ffmpeg", "-v", "error", "-i", str(path), "-vf", f"scale={width}:{height}:flags=neighbor", "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "gray16le", "-"])
    if len(raw) != width * height * 2:
        raise ValueError(f"{path}: expected {width * height * 2} depth bytes, read {len(raw)}")
    return [raw[index] | raw[index + 1] << 8 for index in range(0, len(raw), 2)]


def ranks(values):
    """Average ranks preserve ties in flat regions without third-party packages."""
    ordered = sorted(enumerate(values), key=lambda item: item[1])
    result = [0.0] * len(values)
    start = 0
    while start < len(ordered):
        end = start + 1
        while end < len(ordered) and ordered[end][1] == ordered[start][1]:
            end += 1
        rank = (start + end - 1) / 2.0
        for index in range(start, end):
            result[ordered[index][0]] = rank
        start = end
    return result


def correlation(first, second):
    count = len(first)
    first_mean, second_mean = sum(first) / count, sum(second) / count
    numerator = sum((left - first_mean) * (right - second_mean) for left, right in zip(first, second))
    first_scale = sum((value - first_mean) ** 2 for value in first) ** .5
    second_scale = sum((value - second_mean) ** 2 for value in second) ** .5
    return numerator / (first_scale * second_scale) if first_scale and second_scale else None


def normalized(values, invert=False):
    low, high = min(values), max(values)
    if low == high:
        return None
    result = [(value - low) / (high - low) for value in values]
    return [1.0 - value for value in result] if invert else result


def depth_edge_f1(reference, generated, width, height, minimum_step=.08):
    """Exact depth-discontinuity overlap after normalizing scale and polarity.

    This deliberately complements rank correlation: a scene can preserve broad
    ordering while placing an occlusion boundary at the wrong image location.
    """
    if len(reference) != width * height or len(generated) != width * height:
        raise ValueError("depth values must match width and height")
    reference, generated = normalized(reference), normalized(generated)
    if reference is None or generated is None:
        return None
    def edges(values):
        result = set()
        for y in range(height):
            for x in range(width):
                index = y * width + x
                if x + 1 < width and abs(values[index] - values[index + 1]) >= minimum_step:
                    result.update((index, index + 1))
                if y + 1 < height and abs(values[index] - values[index + width]) >= minimum_step:
                    result.update((index, index + width))
        return result
    reference_edges, generated_edges = edges(reference), edges(generated)
    if not reference_edges and not generated_edges:
        return 1.0
    if not reference_edges or not generated_edges:
        return 0.0
    return 2.0 * len(reference_edges & generated_edges) / (len(reference_edges) + len(generated_edges))


def selected_depth(reference_depth, generated_depth, reference_labels, generated_labels, category):
    """Restrict depth evidence to pixels classified as the same semantic class."""
    if len(reference_depth) != len(generated_depth) or len(reference_depth) != len(reference_labels) or len(reference_depth) != len(generated_labels):
        raise ValueError("depth and semantic arrays must have matching dimensions")
    selected = [(reference_depth[index], generated_depth[index]) for index in range(len(reference_depth)) if reference_labels[index] == category and generated_labels[index] == category]
    if not selected:
        raise ValueError("no overlapping pixels for the selected semantic class")
    return [pair[0] for pair in selected], [pair[1] for pair in selected]


def median(values):
    ordered = sorted(values)
    middle = len(ordered) // 2
    return ordered[middle] if len(ordered) % 2 else (ordered[middle - 1] + ordered[middle]) / 2.0


def class_depth_order(reference_depth, generated_depth, reference_labels, generated_labels, names, minimum_pixels=16, minimum_separation=.03):
    """Compare pairwise semantic front/back ordering without requiring pixel overlap.

    Relative monocular maps can have either polarity and different scale.  Per-map
    normalization plus a globally selected polarity makes class median ordering
    useful for occlusion and placement repairs even when silhouettes differ.
    """
    if not 0 <= minimum_separation <= 1:
        raise ValueError("minimum class depth separation must be from zero to one")
    if not (len(reference_depth) == len(generated_depth) == len(reference_labels) == len(generated_labels)):
        raise ValueError("depth and semantic arrays must have matching dimensions")
    reference_normalized, generated_normalized = normalized(reference_depth), normalized(generated_depth)
    if reference_normalized is None or generated_normalized is None:
        return {"class_depth_pair_count": 0, "class_depth_order_agreement": None, "class_depth_polarity": None, "class_depth_mismatches": []}
    medians = {}
    for category, name in enumerate(names):
        reference_values = [reference_normalized[index] for index, label in enumerate(reference_labels) if label == category]
        generated_values = [generated_normalized[index] for index, label in enumerate(generated_labels) if label == category]
        if len(reference_values) >= minimum_pixels and len(generated_values) >= minimum_pixels:
            medians[name] = (median(reference_values), median(generated_values))
    pairs = []
    ordered_names = sorted(medians)
    for first_index, first in enumerate(ordered_names):
        for second in ordered_names[first_index + 1:]:
            reference_difference = medians[first][0] - medians[second][0]
            generated_difference = medians[first][1] - medians[second][1]
            if abs(reference_difference) >= minimum_separation and abs(generated_difference) >= minimum_separation:
                pairs.append((first, second, reference_difference, generated_difference))
    if not pairs:
        return {"class_depth_pair_count": 0, "class_depth_order_agreement": None, "class_depth_polarity": None, "class_depth_mismatches": []}
    direct = sum(reference_difference * generated_difference > 0 for _, _, reference_difference, generated_difference in pairs)
    inverted = len(pairs) - direct
    polarity, matches = ("same", direct) if direct >= inverted else ("inverted", inverted)
    mismatches = []
    for first, second, reference_difference, generated_difference in pairs:
        agrees = reference_difference * generated_difference > 0
        if polarity == "inverted": agrees = not agrees
        if not agrees:
            reference_front, reference_back = (first, second) if reference_difference < 0 else (second, first)
            mismatches.append({"front": reference_front, "back": reference_back})
    return {"class_depth_pair_count": len(pairs), "class_depth_order_agreement": matches / len(pairs), "class_depth_polarity": polarity, "class_depth_mismatches": mismatches}


def load_semantic_critic():
    spec = importlib.util.spec_from_file_location("semantic_critic", ROOT / "scripts" / "compare-semantic-reference.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def metrics(reference, generated, minimum_pixels=1, width=None, height=None, minimum_edge_step=.08):
    if len(reference) != len(generated) or not reference:
        raise ValueError("reference and generated depth arrays must be equally non-empty")
    if len(reference) < minimum_pixels:
        return {"relative_depth_rank_correlation": None, "relative_depth_order_agreement": None, "normalized_depth_mae": None, "polarity": None, "relative_depth_edge_f1": None}
    rank_correlation = correlation(ranks(reference), ranks(generated))
    if rank_correlation is None:
        return {"relative_depth_rank_correlation": None, "relative_depth_order_agreement": None, "normalized_depth_mae": None, "polarity": None, "relative_depth_edge_f1": None}
    polarity = "same" if rank_correlation >= 0 else "inverted"
    reference_normalized = normalized(reference)
    generated_normalized = normalized(generated, invert=polarity == "inverted")
    mae = sum(abs(left - right) for left, right in zip(reference_normalized, generated_normalized)) / len(reference)
    direction = -1 if polarity == "inverted" else 1
    agreement = sum((reference[index] - reference[index - 1]) * direction * (generated[index] - generated[index - 1]) >= 0 for index in range(1, len(reference))) / max(1, len(reference) - 1)
    edge_f1 = depth_edge_f1(reference, generated, width, height, minimum_edge_step) if width is not None and height is not None else None
    return {"relative_depth_rank_correlation": abs(rank_correlation), "relative_depth_order_agreement": agreement, "normalized_depth_mae": mae, "polarity": polarity, "relative_depth_edge_f1": edge_f1}


def recommendations(row, minimum_rank_correlation, minimum_edge_f1=None):
    if row["relative_depth_rank_correlation"] is None:
        return [{"code": "DEPTH_COMPARISON_UNAVAILABLE", "frame": "reference", "priority": 20, "target": "scene_depth", "observed": None, "threshold": minimum_rank_correlation, "action": "Use depth maps with non-flat relative depth variation before applying depth-based repairs."}]
    result = []
    if row["relative_depth_rank_correlation"] < minimum_rank_correlation:
        result.append({"code": "DEPTH_ORDER_CORRELATION_LOW", "frame": "reference", "priority": 68, "target": "scene_depth", "observed": row["relative_depth_rank_correlation"], "threshold": minimum_rank_correlation, "polarity": row["polarity"], "action": "Repair camera pose, object depth ordering, occlusion, or geometry to match the reference relative-depth structure."})
    if minimum_edge_f1 is not None and row.get("relative_depth_edge_f1") is not None and row["relative_depth_edge_f1"] < minimum_edge_f1:
        result.append({"code": "DEPTH_DISCONTINUITY_EDGE_F1_LOW", "frame": "reference", "priority": 67, "target": "scene_depth_edges", "observed": row["relative_depth_edge_f1"], "threshold": minimum_edge_f1, "action": "Align depth discontinuity boundaries with the reference by repairing silhouette, geometry, occlusion, or camera framing."})
    return result


def class_depth_recommendations(result, minimum_agreement):
    if result["class_depth_order_agreement"] is None or result["class_depth_order_agreement"] >= minimum_agreement:
        return []
    return [{"code": "CLASS_DEPTH_ORDER_MISMATCH", "frame": "reference", "priority": 70, "target": f"class_depth_order.{item['front']}_before_{item['back']}", "observed": result["class_depth_order_agreement"], "threshold": minimum_agreement, "polarity": result["class_depth_polarity"], "action": f"Place {item['front']} in front of {item['back']} or repair their occlusion/camera relationship to match the reference."} for item in result["class_depth_mismatches"]]


def main():
    parser = argparse.ArgumentParser(description="Compare normalized relative depth maps from local depth providers or rendered depth passes.")
    parser.add_argument("reference_depth", type=pathlib.Path)
    parser.add_argument("generated_depth", type=pathlib.Path)
    parser.add_argument("output_directory", type=pathlib.Path)
    parser.add_argument("--minimum-rank-correlation", type=float, default=.75)
    parser.add_argument("--minimum-depth-edge-f1", type=float, default=.50, help="minimum normalized depth-discontinuity edge F1 (default: .50)")
    parser.add_argument("--reference-semantic-mask", type=pathlib.Path)
    parser.add_argument("--generated-semantic-mask", type=pathlib.Path)
    parser.add_argument("--profile", type=pathlib.Path)
    parser.add_argument("--class-name", help="profile class used for depth filtering; defaults to focus_class")
    parser.add_argument("--minimum-compared-pixels", type=int, default=16, help="minimum overlapping class pixels required for semantic-filtered depth evidence (default: 16)")
    parser.add_argument("--minimum-class-depth-pixels", type=int, default=16, help="minimum pixels of each class required for pairwise class depth ordering (default: 16)")
    parser.add_argument("--minimum-class-depth-separation", type=float, default=.03, help="normalized class-median separation required to compare depth order (default: .03)")
    parser.add_argument("--minimum-class-depth-order-agreement", type=float, default=.75, help="minimum semantic class-pair front/back agreement (default: .75)")
    arguments = parser.parse_args()
    if not 0 <= arguments.minimum_rank_correlation <= 1 or not 0 <= arguments.minimum_depth_edge_f1 <= 1:
        parser.error("depth thresholds must be from zero to one")
    if arguments.minimum_compared_pixels < 1:
        parser.error("minimum_compared_pixels must be positive")
    if arguments.minimum_class_depth_pixels < 1:
        parser.error("minimum_class_depth_pixels must be positive")
    if not 0 <= arguments.minimum_class_depth_separation <= 1 or not 0 <= arguments.minimum_class_depth_order_agreement <= 1:
        parser.error("class depth thresholds must be from zero to one")
    if (arguments.reference_semantic_mask is None) != (arguments.generated_semantic_mask is None):
        parser.error("reference and generated semantic masks must be set together")
    if arguments.class_name and arguments.reference_semantic_mask is None:
        parser.error("--class-name requires both semantic masks")
    try:
        width, height = dimensions(arguments.reference_depth)
        reference_values = depth(arguments.reference_depth, width, height)
        generated_values = depth(arguments.generated_depth, width, height)
        full_reference_values, full_generated_values = reference_values, generated_values
        compared_class = None
        class_depth_result = None
        if arguments.reference_semantic_mask:
            semantic = load_semantic_critic()
            profile = semantic.load_profile(arguments.profile or semantic.DEFAULT_PROFILE)
            class_name = arguments.class_name or profile["names"][profile["focus"]]
            if class_name not in profile["names"]:
                raise ValueError(f"class_name is not in profile: {class_name}")
            compared_class = class_name
            category = profile["names"].index(class_name)
            reference_values, generated_values = selected_depth(reference_values, generated_values, semantic.labels(arguments.reference_semantic_mask, width, height, profile), semantic.labels(arguments.generated_semantic_mask, width, height, profile), category)
            class_depth_result = class_depth_order(depth(arguments.reference_depth, width, height), depth(arguments.generated_depth, width, height), semantic.labels(arguments.reference_semantic_mask, width, height, profile), semantic.labels(arguments.generated_semantic_mask, width, height, profile), profile["names"], arguments.minimum_class_depth_pixels, arguments.minimum_class_depth_separation)
        row = metrics(reference_values, generated_values, arguments.minimum_compared_pixels if compared_class is not None else 1)
        row["relative_depth_edge_f1"] = depth_edge_f1(full_reference_values, full_generated_values, width, height)
    except (OSError, RuntimeError, ValueError) as error:
        parser.error(str(error))
    row.update({"reference_depth": str(arguments.reference_depth), "generated_depth": str(arguments.generated_depth), "width": width, "height": height, "compared_class": compared_class, "compared_pixels": len(reference_values)})
    arguments.output_directory.mkdir(parents=True, exist_ok=True)
    with (arguments.output_directory / "relative-depth-comparison.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(row)); writer.writeheader(); writer.writerow(row)
    plan = recommendations(row, arguments.minimum_rank_correlation, arguments.minimum_depth_edge_f1)
    if class_depth_result is not None:
        row.update({key: value for key, value in class_depth_result.items() if key != "class_depth_mismatches"})
        plan += class_depth_recommendations(class_depth_result, arguments.minimum_class_depth_order_agreement)
    (arguments.output_directory / "relative-depth-repair-plan.json").write_text(json.dumps({"reference_depth": str(arguments.reference_depth), "generated_depth": str(arguments.generated_depth), "recommendations": plan}, indent=2) + "\n", encoding="utf-8")
    print("Wrote relative-depth-comparison.csv and relative-depth-repair-plan.json")


if __name__ == "__main__":
    main()
