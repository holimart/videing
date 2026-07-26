#!/usr/bin/env python3
"""Compare ordered reference/rendered relative-depth sequences and temporal stability."""
import argparse
import csv
import importlib.util
import json
import pathlib


ROOT = pathlib.Path(__file__).resolve().parents[1]
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".exr", ".pgm"}


def load_depth_critic():
    path = ROOT / "scripts" / "compare-relative-depth.py"
    spec = importlib.util.spec_from_file_location("relative_depth", path)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


def depth_maps(directory):
    maps = {path.stem: path for path in directory.iterdir() if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES}
    if not maps: raise ValueError("depth directory has no supported maps")
    return maps


def normalized_index(index, target_count, source_count):
    if target_count < 1 or source_count < 1: raise ValueError("map sequences must be non-empty")
    return 0 if target_count == 1 else round(index * (source_count - 1) / (target_count - 1))


def paired_maps(reference_directory, generated_directory, alignment="strict"):
    reference, generated = depth_maps(reference_directory), depth_maps(generated_directory)
    if alignment == "strict" and set(reference) != set(generated):
        missing_reference, missing_generated = sorted(set(generated) - set(reference)), sorted(set(reference) - set(generated))
        raise ValueError(f"depth map stems differ; missing reference={missing_reference}, missing generated={missing_generated}")
    if alignment == "strict": return [(name, reference[name], generated[name]) for name in sorted(reference)]
    reference_paths, generated_paths = [reference[name] for name in sorted(reference)], [generated[name] for name in sorted(generated)]
    return [(generated_path.stem, reference_paths[normalized_index(index, len(generated_paths), len(reference_paths))], generated_path) for index, generated_path in enumerate(generated_paths)]


def semantic_map(depth_stem, directory):
    candidates = [directory / f"{depth_stem}.png"]
    if depth_stem.startswith("depth_"):
        candidates.append(directory / f"semantic_{depth_stem[len('depth_'):]}.png")
    matches = [path for path in candidates if path.is_file()]
    if len(matches) != 1:
        raise ValueError(f"{depth_stem}: expected one matching semantic PNG in {directory}")
    return matches[0]


def shot_boundary_indexes(path, frame_count):
    if path is None: return set()
    data = json.loads(path.read_text(encoding="utf-8")); boundaries = data.get("boundaries")
    if not isinstance(boundaries, list): raise ValueError("shot-boundaries JSON needs a boundaries array")
    result = set()
    for boundary in boundaries:
        if not isinstance(boundary, dict) or not isinstance(boundary.get("from_frame"), int) or not isinstance(boundary.get("to_frame"), int) or boundary["to_frame"] != boundary["from_frame"] + 1 or not 0 < boundary["to_frame"] < frame_count:
            raise ValueError("shot boundaries must join adjacent in-range frames")
        result.add(boundary["to_frame"])
    return result


def summarize(rows, maximum_correlation_step, boundary_indexes=None):
    correlations = [row["relative_depth_rank_correlation"] for row in rows if row["relative_depth_rank_correlation"] is not None]
    steps, polarity_flips = [], []
    boundary_indexes = set(boundary_indexes or [])
    previous, previous_polarity = None, None
    for index, row in enumerate(rows):
        current = row["relative_depth_rank_correlation"]
        row["shot_boundary"] = index in boundary_indexes
        row["depth_agreement_step"] = None if previous is None or row["shot_boundary"] or current is None else abs(current - previous)
        if row["depth_agreement_step"] is not None: steps.append(row["depth_agreement_step"])
        polarity = row.get("polarity")
        row["depth_polarity_flip"] = previous_polarity is not None and not row["shot_boundary"] and polarity is not None and polarity != previous_polarity
        if row["depth_polarity_flip"]: polarity_flips.append(row["frame"])
        previous, previous_polarity = current, polarity
    return {"frame_count": len(rows), "available_frame_count": len(correlations), "mean_rank_correlation": sum(correlations) / len(correlations) if correlations else None, "maximum_rank_correlation_step": max(steps) if steps else None, "maximum_allowed_rank_correlation_step": maximum_correlation_step, "polarity_flip_count": len(polarity_flips), "polarity_flip_frames": polarity_flips}


def temporal_recommendations(rows, maximum_step):
    recommendations = [{"code": "DEPTH_AGREEMENT_TEMPORAL_STEP_HIGH", "frame": row["frame"], "priority": 66, "target": "scene_depth_temporal_stability", "observed": row["depth_agreement_step"], "threshold": maximum_step, "action": "Stabilize camera motion, object depth placement, and occlusion across this transition; the reference/render depth agreement changes too abruptly."} for row in rows if row["depth_agreement_step"] is not None and row["depth_agreement_step"] > maximum_step]
    recommendations += [{"code": "DEPTH_POLARITY_FLIP", "frame": row["frame"], "priority": 69, "target": "scene_depth_temporal_stability", "observed": {"previous": rows[index - 1].get("polarity"), "current": row.get("polarity")}, "threshold": "stable polarity within a continuous shot", "action": "Repair camera depth ordering, occlusion, or geometry: the reference/render front-back relationship reverses between continuous samples."} for index, row in enumerate(rows) if row.get("depth_polarity_flip")]
    return recommendations


def main():
    parser = argparse.ArgumentParser(description="Compare matching relative-depth video map sequences and emit per-frame plus temporal repair evidence.")
    parser.add_argument("reference_directory", type=pathlib.Path); parser.add_argument("generated_directory", type=pathlib.Path); parser.add_argument("output_directory", type=pathlib.Path)
    parser.add_argument("--alignment", choices=("strict", "normalized"), default="strict", help="strict requires matching stems; normalized aligns sparse generated samples across the reference sequence")
    parser.add_argument("--minimum-rank-correlation", type=float, default=.75); parser.add_argument("--minimum-depth-edge-f1", type=float, default=.50); parser.add_argument("--maximum-rank-correlation-step", type=float, default=.25)
    parser.add_argument("--shot-boundaries", type=pathlib.Path, help="optional reviewed output from detect-video-shot-boundaries.py; suppresses only cross-cut temporal depth steps")
    parser.add_argument("--reference-semantic-directory", type=pathlib.Path); parser.add_argument("--generated-semantic-directory", type=pathlib.Path); parser.add_argument("--profile", type=pathlib.Path)
    parser.add_argument("--minimum-class-depth-pixels", type=int, default=16); parser.add_argument("--minimum-class-depth-separation", type=float, default=.03); parser.add_argument("--minimum-class-depth-order-agreement", type=float, default=.75)
    arguments = parser.parse_args()
    if not arguments.reference_directory.is_dir() or not arguments.generated_directory.is_dir() or (arguments.shot_boundaries is not None and not arguments.shot_boundaries.is_file()): parser.error("reference_directory, generated_directory, and optional shot-boundaries must exist")
    if not 0 <= arguments.minimum_rank_correlation <= 1 or not 0 <= arguments.minimum_depth_edge_f1 <= 1 or not 0 <= arguments.maximum_rank_correlation_step <= 1: parser.error("thresholds must be from zero to one")
    if arguments.minimum_class_depth_pixels < 1 or not 0 <= arguments.minimum_class_depth_separation <= 1 or not 0 <= arguments.minimum_class_depth_order_agreement <= 1: parser.error("class depth thresholds are invalid")
    if (arguments.reference_semantic_directory is None) != (arguments.generated_semantic_directory is None): parser.error("reference and generated semantic directories must be set together")
    if arguments.reference_semantic_directory and (not arguments.reference_semantic_directory.is_dir() or not arguments.generated_semantic_directory.is_dir()): parser.error("semantic directories must exist")
    try:
        critic = load_depth_critic(); rows = []; class_results = []; pairs = paired_maps(arguments.reference_directory, arguments.generated_directory, arguments.alignment); boundaries = shot_boundary_indexes(arguments.shot_boundaries, len(pairs))
        semantic = critic.load_semantic_critic() if arguments.reference_semantic_directory else None
        profile = semantic.load_profile(arguments.profile or semantic.DEFAULT_PROFILE) if semantic else None
        for frame, reference, generated in pairs:
            width, height = critic.dimensions(reference)
            reference_values, generated_values = critic.depth(reference, width, height), critic.depth(generated, width, height)
            row = critic.metrics(reference_values, generated_values, width=width, height=height)
            row.update({"frame": frame, "reference_depth": str(reference), "generated_depth": str(generated), "width": width, "height": height})
            if semantic:
                reference_mask, generated_mask = semantic_map(frame, arguments.reference_semantic_directory), semantic_map(frame, arguments.generated_semantic_directory)
                if critic.dimensions(reference_mask) != (width, height) or critic.dimensions(generated_mask) != (width, height): raise ValueError(f"{frame}: semantic/depth dimensions differ")
                class_result = critic.class_depth_order(reference_values, generated_values, semantic.labels(reference_mask, width, height, profile), semantic.labels(generated_mask, width, height, profile), profile["names"], arguments.minimum_class_depth_pixels, arguments.minimum_class_depth_separation)
                row.update({key: value for key, value in class_result.items() if key != "class_depth_mismatches"}); class_results.append((frame, class_result))
            rows.append(row)
        summary = summarize(rows, arguments.maximum_rank_correlation_step, boundaries)
    except (OSError, RuntimeError, ValueError) as error:
        parser.error(str(error))
    arguments.output_directory.mkdir(parents=True, exist_ok=True)
    fields = list(rows[0])
    with (arguments.output_directory / "relative-depth-video-comparison.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields); writer.writeheader(); writer.writerows(rows)
    recommendations = []
    for row in rows:
        for item in critic.recommendations(row, arguments.minimum_rank_correlation, arguments.minimum_depth_edge_f1):
            item["frame"] = row["frame"]; recommendations.append(item)
    for frame, result in class_results:
        for item in critic.class_depth_recommendations(result, arguments.minimum_class_depth_order_agreement):
            item["frame"] = frame; recommendations.append(item)
    recommendations += temporal_recommendations(rows, arguments.maximum_rank_correlation_step)
    (arguments.output_directory / "relative-depth-video-repair-plan.json").write_text(json.dumps({"summary": summary, "alignment": arguments.alignment, "shot_boundaries": sorted(boundaries), "shot_boundaries_source": str(arguments.shot_boundaries) if arguments.shot_boundaries else None, "recommendations": recommendations}, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(rows)} relative-depth video comparisons: {arguments.output_directory}")


if __name__ == "__main__":
    main()
