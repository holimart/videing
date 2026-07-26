#!/usr/bin/env python3
"""Compare reference and render appearance inside matching canonical semantic classes."""
import argparse
import csv
import importlib.util
import json
import pathlib


ROOT = pathlib.Path(__file__).resolve().parents[1]


def load_module(name, filename):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def class_mean_rgb(labels, rgb, category):
    total, count = [0.0, 0.0, 0.0], 0
    for index, value in enumerate(labels):
        if value != category:
            continue
        offset = index * 3
        total[0] += rgb[offset] / 255.0
        total[1] += rgb[offset + 1] / 255.0
        total[2] += rgb[offset + 2] / 255.0
        count += 1
    return ([value / count for value in total] if count else None), count


def class_luminance_stddev(labels, rgb, category):
    """Within-class tonal variation: a coarse material-detail signal."""
    values = []
    for index, value in enumerate(labels):
        if value == category:
            offset = index * 3
            values.append(luminance([rgb[offset] / 255.0, rgb[offset + 1] / 255.0, rgb[offset + 2] / 255.0]))
    if not values:
        return None
    mean = sum(values) / len(values)
    return (sum((value - mean) ** 2 for value in values) / len(values)) ** .5


def luminance(rgb):
    return .2126 * rgb[0] + .7152 * rgb[1] + .0722 * rgb[2]


def metrics(reference_labels, reference_rgb, generated_labels, generated_rgb, profile):
    """Return a row for each class visible in both reference and generated masks."""
    rows = []
    for category, name in enumerate(profile["names"]):
        reference_mean, reference_pixels = class_mean_rgb(reference_labels, reference_rgb, category)
        generated_mean, generated_pixels = class_mean_rgb(generated_labels, generated_rgb, category)
        if reference_mean is None or generated_mean is None:
            continue
        delta = [generated_mean[index] - reference_mean[index] for index in range(3)]
        reference_contrast = class_luminance_stddev(reference_labels, reference_rgb, category)
        generated_contrast = class_luminance_stddev(generated_labels, generated_rgb, category)
        rows.append({"class": name, "reference_pixels": reference_pixels, "generated_pixels": generated_pixels, "mean_red_delta": delta[0], "mean_green_delta": delta[1], "mean_blue_delta": delta[2], "mean_luminance_delta": luminance(delta), "mean_absolute_rgb_error": sum(abs(value) for value in delta) / 3.0, "reference_luminance_stddev": reference_contrast, "generated_luminance_stddev": generated_contrast, "luminance_stddev_delta": generated_contrast - reference_contrast})
    return rows


def recommendations(rows, profile, luminance_threshold, color_threshold, contrast_threshold=.08):
    result = []
    for row in rows:
        if row["class"] == profile["names"][profile["background"]]:
            continue
        if abs(row["mean_luminance_delta"]) > luminance_threshold:
            result.append({"code": "CLASS_APPEARANCE_LUMINANCE_DRIFT", "frame": row["frame"], "priority": 48, "target": row["class"], "observed": row["mean_luminance_delta"], "threshold": luminance_threshold, "suggested_luminance_correction": -row["mean_luminance_delta"], "action": "Adjust this class's material brightness, local lighting, or exposure contribution toward the reference."})
        color_drift = max(row["mean_red_delta"], row["mean_green_delta"], row["mean_blue_delta"]) - min(row["mean_red_delta"], row["mean_green_delta"], row["mean_blue_delta"])
        if color_drift > color_threshold:
            result.append({"code": "CLASS_APPEARANCE_COLOR_DRIFT", "frame": row["frame"], "priority": 44, "target": row["class"], "observed": color_drift, "threshold": color_threshold, "suggested_rgb_correction": {"r": -row["mean_red_delta"], "g": -row["mean_green_delta"], "b": -row["mean_blue_delta"]}, "action": "Adjust this class's material palette or local lighting color toward the reference."})
        contrast_delta = row.get("luminance_stddev_delta")
        if isinstance(contrast_delta, (int, float)) and abs(contrast_delta) > contrast_threshold:
            result.append({"code": "CLASS_APPEARANCE_TEXTURE_CONTRAST_DRIFT", "frame": row["frame"], "priority": 43, "target": row["class"], "observed": contrast_delta, "threshold": contrast_threshold, "suggested_luminance_contrast_correction": -contrast_delta, "action": "Adjust this class's material texture/detail contrast or local lighting variation toward the reference after confirming the semantic region matches."})
    return sorted(result, key=lambda item: (-item["priority"], -abs(item["observed"]), item["frame"], item["code"], item["target"]))


def frame_for_mask(frames_directory, mask):
    frame_id = mask.stem[len("semantic_"):]
    matches = sorted(path for path in frames_directory.glob("*.png") if path.stem.endswith(f"_{frame_id}") or path.stem == frame_id)
    if len(matches) != 1:
        raise ValueError(f"{mask}: expected exactly one rendered PNG matching frame suffix {frame_id}, found {len(matches)}")
    return matches[0]


def main():
    semantic = load_module("semantic_critic", "compare-semantic-reference.py")
    appearance = load_module("appearance_critic", "compare-appearance-reference.py")
    parser = argparse.ArgumentParser(description="Compare per-class rendered appearance against a reference image and canonical mask.")
    parser.add_argument("reference_image", type=pathlib.Path)
    parser.add_argument("reference_semantic_mask", type=pathlib.Path)
    parser.add_argument("rendered_frame_directory", type=pathlib.Path)
    parser.add_argument("generated_semantic_directory", type=pathlib.Path)
    parser.add_argument("output_directory", type=pathlib.Path)
    parser.add_argument("--profile", type=pathlib.Path, default=semantic.DEFAULT_PROFILE)
    parser.add_argument("--luminance-threshold", type=float, default=.08)
    parser.add_argument("--color-threshold", type=float, default=.08)
    parser.add_argument("--texture-contrast-threshold", type=float, default=.08)
    arguments = parser.parse_args()
    if not 0 <= arguments.luminance_threshold <= 1 or not 0 <= arguments.color_threshold <= 1 or not 0 <= arguments.texture_contrast_threshold <= 1:
        parser.error("appearance thresholds must be numbers from zero to one")
    try:
        profile = semantic.load_profile(arguments.profile)
        width, height = appearance.dimensions(arguments.reference_image)
        reference_labels = semantic.labels(arguments.reference_semantic_mask, width, height, profile)
        reference_rgb = appearance.rgb(arguments.reference_image, width, height)
        masks = sorted(arguments.generated_semantic_directory.glob("semantic_*.png"))
        if not masks:
            raise ValueError("generated_semantic_directory needs semantic_*.png masks")
        rows = []
        for mask in masks:
            frame = frame_for_mask(arguments.rendered_frame_directory, mask)
            for row in metrics(reference_labels, reference_rgb, semantic.labels(mask, width, height, profile), appearance.rgb(frame, width, height), profile):
                rows.append({"frame": mask.stem[len("semantic_"):], **row})
    except (OSError, RuntimeError, ValueError) as error:
        parser.error(str(error))
    arguments.output_directory.mkdir(parents=True, exist_ok=True)
    fields = ["frame", "class", "reference_pixels", "generated_pixels", "mean_absolute_rgb_error", "mean_red_delta", "mean_green_delta", "mean_blue_delta", "mean_luminance_delta", "reference_luminance_stddev", "generated_luminance_stddev", "luminance_stddev_delta"]
    with (arguments.output_directory / "semantic-reference-appearance-comparison.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields); writer.writeheader(); writer.writerows(rows)
    plan = recommendations(rows, profile, arguments.luminance_threshold, arguments.color_threshold, arguments.texture_contrast_threshold)
    (arguments.output_directory / "semantic-reference-appearance-repair-plan.json").write_text(json.dumps({"profile": profile["name"], "reference_image": str(arguments.reference_image), "reference_semantic_mask": str(arguments.reference_semantic_mask), "recommendations": plan}, indent=2) + "\n", encoding="utf-8")
    print("Wrote semantic-reference-appearance-comparison.csv and semantic-reference-appearance-repair-plan.json")


if __name__ == "__main__":
    main()
