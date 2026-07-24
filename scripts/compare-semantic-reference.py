#!/usr/bin/env python3
"""Compare canonical semantic reference masks with generated Unity ID masks.

The script deliberately has no Python package dependency. ffmpeg decodes PNGs to
RGB24; every comparison is then exact and reproducible.  A reference mask may be
created by SAM 2 or another segmentation tool, but it must be mapped to this
project's fixed palette before it becomes a scene-target signal.
"""
import argparse
import csv
import json
import pathlib
import subprocess
import sys

DEFAULT_PROFILE = pathlib.Path(__file__).resolve().parents[1] / "configs" / "semantic-profiles" / "scene-composition.json"


def load_profile(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    classes = data.get("classes")
    if not isinstance(classes, list) or not classes:
        raise ValueError(f"{path}: classes must be a non-empty list")
    names, colours, background = [], [], None
    for index, item in enumerate(classes):
        name, rgb = item.get("name"), item.get("rgb")
        if not isinstance(name, str) or not isinstance(rgb, list) or len(rgb) != 3 or any(not isinstance(value, int) or value < 0 or value > 255 for value in rgb):
            raise ValueError(f"{path}: class {index} needs a name and three integer RGB values")
        if name in names or tuple(rgb) in colours:
            raise ValueError(f"{path}: class names and RGB values must be unique")
        names.append(name)
        colours.append(tuple(rgb))
        if item.get("background", False):
            if background is not None: raise ValueError(f"{path}: exactly one class must be background")
            background = index
    if background is None: raise ValueError(f"{path}: exactly one class must be background")
    focus_name = data.get("focus_class", names[background])
    if focus_name not in names: raise ValueError(f"{path}: focus_class must name a declared class")
    minimum_component_pixels = data.get("minimum_component_pixels", 4)
    if not isinstance(minimum_component_pixels, int) or minimum_component_pixels < 1:
        raise ValueError(f"{path}: minimum_component_pixels must be a positive integer")
    relations = []
    relation_names = set()
    for item in data.get("relations", []):
        source, target = item.get("source"), item.get("target")
        name = item.get("name", f"{source}_to_{target}")
        if not isinstance(name, str) or not isinstance(source, str) or not isinstance(target, str) or source not in names or target not in names or source == target or name in relation_names:
            raise ValueError(f"{path}: each relation needs a unique name and two different declared classes")
        relation_names.add(name)
        relations.append({"name": name, "source": names.index(source), "target": names.index(target)})
    return {"name": data.get("name", path.stem), "names": names, "palette": {colour: index for index, colour in enumerate(colours)}, "background": background, "focus": names.index(focus_name), "minimum_component_pixels": minimum_component_pixels, "relations": relations}


def run(arguments):
    completed = subprocess.run(arguments, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
    if completed.returncode:
        raise RuntimeError(completed.stderr.decode("utf-8", "replace").strip())
    return completed.stdout


def dimensions(path):
    output = run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", str(path)])
    width, height = output.decode("ascii").strip().split(",")
    return int(width), int(height)


def labels(path, width, height, profile):
    raw = run(["ffmpeg", "-v", "error", "-i", str(path), "-vf", f"scale={width}:{height}:flags=neighbor", "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"])
    expected = width * height * 3
    if len(raw) != expected:
        raise RuntimeError(f"{path}: expected {expected} RGB bytes, read {len(raw)}")
    result = bytearray(width * height)
    unknown = 0
    for pixel in range(width * height):
        offset = pixel * 3
        category = profile["palette"].get((raw[offset], raw[offset + 1], raw[offset + 2]))
        if category is None:
            unknown += 1
            category = profile["background"]
        result[pixel] = category
    if unknown:
        raise ValueError(f"{path}: {unknown}/{width * height} pixels are not canonical palette IDs; export a nearest-neighbour palette mask, not a blended preview.")
    return result


def component_count(image, width, height, category, minimum_pixels):
    """Count 4-connected visible object regions, ignoring segmentation speckle."""
    visited = bytearray(len(image))
    components = 0
    for start, value in enumerate(image):
        if value != category or visited[start]:
            continue
        stack, visited[start], size = [start], 1, 0
        while stack:
            pixel = stack.pop()
            size += 1
            x, y = pixel % width, pixel // width
            for neighbour in (pixel - 1 if x else -1, pixel + 1 if x + 1 < width else -1, pixel - width if y else -1, pixel + width if y + 1 < height else -1):
                if neighbour >= 0 and not visited[neighbour] and image[neighbour] == category:
                    visited[neighbour] = 1
                    stack.append(neighbour)
        if size >= minimum_pixels:
            components += 1
    return components


def metrics(reference, generated, width, height, profile):
    class_count = len(profile["names"])
    totals = [0] * class_count
    expected_totals = [0] * class_count
    intersections = [0] * class_count
    unions = [0] * class_count
    expected_focus_x = expected_focus_y = generated_focus_x = generated_focus_y = 0
    expected_x = [0] * class_count
    expected_y = [0] * class_count
    generated_x = [0] * class_count
    generated_y = [0] * class_count
    changed = 0
    for pixel, (expected, actual) in enumerate(zip(reference, generated)):
        totals[actual] += 1
        expected_totals[expected] += 1
        x, y = pixel % width, pixel // width
        expected_x[expected] += x
        expected_y[expected] += y
        generated_x[actual] += x
        generated_y[actual] += y
        if expected == profile["focus"]:
            expected_focus_x += x
            expected_focus_y += y
        if actual == profile["focus"]:
            generated_focus_x += x
            generated_focus_y += y
        if expected != actual:
            changed += 1
        for category in range(class_count):
            if expected == category and actual == category:
                intersections[category] += 1
            if expected == category or actual == category:
                unions[category] += 1
    ious = [intersections[index] / unions[index] if unions[index] else None for index in range(class_count)]
    active = [value for index, value in enumerate(ious) if index != profile["background"] and value is not None]
    expected_focus_count = expected_totals[profile["focus"]]
    generated_focus_count = totals[profile["focus"]]
    expected_components = component_count(reference, width, height, profile["focus"], profile["minimum_component_pixels"])
    generated_components = component_count(generated, width, height, profile["focus"], profile["minimum_component_pixels"])
    if expected_focus_count and generated_focus_count:
        dx = generated_focus_x / generated_focus_count - expected_focus_x / expected_focus_count
        dy = generated_focus_y / generated_focus_count - expected_focus_y / expected_focus_count
        focus_centroid_distance = (dx * dx + dy * dy) ** 0.5 / ((max(1, width - 1) ** 2 + max(1, height - 1) ** 2) ** 0.5)
    else:
        focus_centroid_distance = None
    relation_drifts = {}
    diagonal = ((max(1, width - 1) ** 2 + max(1, height - 1) ** 2) ** 0.5)
    for relation in profile["relations"]:
        source, target = relation["source"], relation["target"]
        if not expected_totals[source] or not expected_totals[target] or not totals[source] or not totals[target]:
            relation_drifts[relation["name"]] = None
            continue
        expected_dx = expected_x[target] / expected_totals[target] - expected_x[source] / expected_totals[source]
        expected_dy = expected_y[target] / expected_totals[target] - expected_y[source] / expected_totals[source]
        generated_dx = generated_x[target] / totals[target] - generated_x[source] / totals[source]
        generated_dy = generated_y[target] / totals[target] - generated_y[source] / totals[source]
        relation_drifts[relation["name"]] = ((generated_dx - expected_dx) ** 2 + (generated_dy - expected_dy) ** 2) ** 0.5 / diagonal
    return {
        "pixel_agreement": 1.0 - changed / len(reference),
        "macro_iou": sum(active) / len(active) if active else 1.0,
        "focus_iou": ious[profile["focus"]],
        "focus_coverage": totals[profile["focus"]] / len(reference),
        "focus_area_ratio": generated_focus_count / expected_focus_count if expected_focus_count else None,
        "focus_centroid_distance": focus_centroid_distance,
        "reference_focus_components": expected_components,
        "generated_focus_components": generated_components,
        "focus_component_delta": generated_components - expected_components,
        "identified_coverage": 1.0 - totals[profile["background"]] / len(reference),
        "ious": ious,
        "reference_class_coverage": [count / len(reference) for count in expected_totals],
        "generated_class_coverage": [count / len(reference) for count in totals],
        "relation_drifts": relation_drifts,
    }


def percent(value):
    return "n/a" if value is None else f"{value:.2%}"


def class_metric_fields(profile):
    fields = []
    for name in profile["names"]:
        fields.extend((f"class_{name}_iou", f"reference_{name}_coverage", f"generated_{name}_coverage"))
    return fields


def relation_metric_fields(profile):
    return [f"relation_{relation['name']}_drift" for relation in profile["relations"]]


def csv_row(row, profile):
    result = {key: value for key, value in row.items() if key not in ("ious", "reference_class_coverage", "generated_class_coverage", "relation_drifts")}
    for index, name in enumerate(profile["names"]):
        result[f"class_{name}_iou"] = row["ious"][index]
        result[f"reference_{name}_coverage"] = row["reference_class_coverage"][index]
        result[f"generated_{name}_coverage"] = row["generated_class_coverage"][index]
    for relation in profile["relations"]:
        result[f"relation_{relation['name']}_drift"] = row["relation_drifts"][relation["name"]]
    return result


def main():
    parser = argparse.ArgumentParser(description="Score generated semantic masks against a canonical reference mask.")
    parser.add_argument("reference_mask", type=pathlib.Path)
    parser.add_argument("generated_mask_directory", type=pathlib.Path)
    parser.add_argument("output_directory", type=pathlib.Path)
    parser.add_argument("--profile", type=pathlib.Path, default=DEFAULT_PROFILE, help="semantic profile JSON (default: scene-composition)")
    arguments = parser.parse_args()
    if not arguments.reference_mask.is_file():
        parser.error(f"reference mask does not exist: {arguments.reference_mask}")
    masks = sorted(arguments.generated_mask_directory.glob("semantic_*.png"))
    if not masks:
        parser.error(f"no semantic_*.png masks in {arguments.generated_mask_directory}")
    for executable in ("ffmpeg", "ffprobe"):
        if not shutil_which(executable):
            parser.error(f"{executable} is required on PATH")

    try:
        profile = load_profile(arguments.profile)
    except (OSError, ValueError, json.JSONDecodeError) as error:
        parser.error(f"invalid semantic profile: {error}")
    width, height = dimensions(arguments.reference_mask)
    reference = labels(arguments.reference_mask, width, height, profile)
    arguments.output_directory.mkdir(parents=True, exist_ok=True)
    rows = []
    for mask in masks:
        row = metrics(reference, labels(mask, width, height, profile), width, height, profile)
        row["frame"] = mask.stem[len("semantic_"):]
        rows.append(row)

    fields = ["frame", "pixel_agreement", "macro_iou", "focus_iou", "focus_coverage", "focus_area_ratio", "focus_centroid_distance", "reference_focus_components", "generated_focus_components", "focus_component_delta", "identified_coverage"] + class_metric_fields(profile) + relation_metric_fields(profile)
    csv_path = arguments.output_directory / "reference-semantic-comparison.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            flattened = csv_row(row, profile)
            writer.writerow({field: flattened[field] for field in fields})

    average_macro = sum(row["macro_iou"] for row in rows) / len(rows)
    findings = []
    if average_macro < 0.35:
        findings.append("WARNING REFERENCE_SEMANTIC_MACRO_IOU_LOW: average non-background class IoU is below 35%; repair composition, class visibility, or reference class mapping.")
    if any(row["focus_iou"] is not None and row["focus_iou"] < 0.20 for row in rows):
        findings.append(f"WARNING REFERENCE_FOCUS_IOU_LOW: at least one sampled frame has {profile['names'][profile['focus']]} IoU below 20%; repair framing, visibility, or geometry.")
    if any(row["focus_centroid_distance"] is not None and row["focus_centroid_distance"] > 0.15 for row in rows):
        findings.append(f"WARNING REFERENCE_FOCUS_CENTROID_DRIFT_HIGH: at least one sampled frame places {profile['names'][profile['focus']]} over 15% of the image diagonal from the reference centroid; repair camera framing or object placement.")
    if any(row["focus_component_delta"] != 0 for row in rows):
        findings.append(f"WARNING REFERENCE_FOCUS_COMPONENT_COUNT_MISMATCH: at least one sampled frame has a different visible {profile['names'][profile['focus']]} component count; inspect missing, duplicated, fragmented, or occluded objects.")
    class_iou_averages = []
    for index, name in enumerate(profile["names"]):
        values = [row["ious"][index] for row in rows if row["ious"][index] is not None]
        average = sum(values) / len(values) if values else None
        class_iou_averages.append(average)
        if index != profile["background"] and average is not None and average < 0.15:
            findings.append(f"WARNING REFERENCE_CLASS_IOU_LOW: `{name}` average IoU is {average:.2%}; repair this category's visibility, placement, scale, or reference mapping.")
    relation_averages = {}
    for relation in profile["relations"]:
        values = [row["relation_drifts"][relation["name"]] for row in rows if row["relation_drifts"][relation["name"]] is not None]
        average = sum(values) / len(values) if values else None
        relation_averages[relation["name"]] = average
        if average is not None and average > 0.15:
            findings.append(f"WARNING REFERENCE_RELATION_DRIFT_HIGH: `{relation['name']}` average offset drift is {average:.2%} of the image diagonal; repair the relative placement or camera composition of `{profile['names'][relation['source']]}` and `{profile['names'][relation['target']]}`.")
    if not findings:
        findings.append("PASS No reference-semantic threshold was exceeded.")

    markdown = ["# Reference semantic comparison", "", f"Reference: `{arguments.reference_mask}`", f"Profile: `{profile['name']}` (focus class: `{profile['names'][profile['focus']]}`)", f"Comparison grid: {width}×{height} (nearest-neighbour resize)", "", "| Frame | Pixel agreement | Macro IoU | Focus IoU | Focus coverage | Focus area ratio | Focus centroid drift | Reference components | Generated components | Component delta | Identified coverage |", "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for row in rows:
        markdown.append(f"| {row['frame']} | {percent(row['pixel_agreement'])} | {percent(row['macro_iou'])} | {percent(row['focus_iou'])} | {percent(row['focus_coverage'])} | {percent(row['focus_area_ratio'])} | {percent(row['focus_centroid_distance'])} | {row['reference_focus_components']} | {row['generated_focus_components']} | {row['focus_component_delta']:+d} | {percent(row['identified_coverage'])} |")
    markdown.extend(["", "## Class-level IoU", "", "| Class | Average IoU |", "|---|---:|"])
    for index, name in enumerate(profile["names"]):
        markdown.append(f"| {name} | {percent(class_iou_averages[index])} |")
    if profile["relations"]:
        markdown.extend(["", "## Relative-position drift", "", "| Relation | Average drift |", "|---|---:|"])
        for relation in profile["relations"]:
            markdown.append(f"| {relation['name']} | {percent(relation_averages[relation['name']])} |")
    markdown.extend(["", "## Findings", ""])
    markdown.extend(f"- {finding}" for finding in findings)
    (arguments.output_directory / "reference-semantic-comparison.md").write_text("\n".join(markdown) + "\n", encoding="utf-8")
    print(f"Wrote {csv_path} and {arguments.output_directory / 'reference-semantic-comparison.md'}")


def shutil_which(executable):
    # Avoid a non-standard image/Python dependency; this is equivalent to which.
    import shutil
    return shutil.which(executable)


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, ValueError) as error:
        print(f"semantic reference comparison failed: {error}", file=sys.stderr)
        sys.exit(1)
