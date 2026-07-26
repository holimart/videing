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
    detector_review = data.get("detector_review", {})
    if not isinstance(detector_review, dict):
        raise ValueError(f"{path}: detector_review must be an object")
    detector_expected_classes = detector_review.get("expected_classes", [focus_name])
    detector_minimum_score = detector_review.get("minimum_score", 0.35)
    detector_query_aliases = detector_review.get("query_aliases", {})
    detector_query_mode = detector_review.get("query_mode", "combined")
    detector_duplicate_box_iou = detector_review.get("duplicate_box_iou", 0.85)
    if (not isinstance(detector_expected_classes, list) or not detector_expected_classes
            or any(not isinstance(name, str) or name not in names or name == names[background] for name in detector_expected_classes)
            or len(set(detector_expected_classes)) != len(detector_expected_classes)):
        raise ValueError(f"{path}: detector_review.expected_classes must be distinct non-background declared classes")
    if not isinstance(detector_minimum_score, (int, float)) or not 0 <= detector_minimum_score <= 1:
        raise ValueError(f"{path}: detector_review.minimum_score must be a number from zero to one")
    if detector_query_mode not in ("combined", "per_class"):
        raise ValueError(f"{path}: detector_review.query_mode must be combined or per_class")
    if not isinstance(detector_duplicate_box_iou, (int, float)) or not 0 <= detector_duplicate_box_iou <= 1:
        raise ValueError(f"{path}: detector_review.duplicate_box_iou must be a number from zero to one")
    if (not isinstance(detector_query_aliases, dict)
            or any(not isinstance(name, str) or name not in names or name == names[background]
                   or not isinstance(aliases, list) or not aliases
                   or any(not isinstance(alias, str) or not alias.strip() for alias in aliases)
                   for name, aliases in detector_query_aliases.items())):
        raise ValueError(f"{path}: detector_review.query_aliases must map declared non-background classes to non-empty query lists")
    detector_query_aliases = {name: [alias.strip().lower() for alias in aliases] for name, aliases in detector_query_aliases.items()}
    detector_query_owners = {}
    for name in names:
        if name == names[background]:
            continue
        for query in [name.replace("_", " "), *detector_query_aliases.get(name, [])]:
            owner = detector_query_owners.setdefault(query, name)
            if owner != name:
                raise ValueError(f"{path}: detector query {query!r} maps to more than one semantic class")
    minimum_component_pixels = data.get("minimum_component_pixels", 4)
    if not isinstance(minimum_component_pixels, int) or minimum_component_pixels < 1:
        raise ValueError(f"{path}: minimum_component_pixels must be a positive integer")
    relation_items = data.get("relations", [])
    if not isinstance(relation_items, list):
        raise ValueError(f"{path}: relations must be a list")
    relations = []
    relation_names = set()
    for item in relation_items:
        if not isinstance(item, dict):
            raise ValueError(f"{path}: each relation must be an object")
        source, target = item.get("source"), item.get("target")
        name = item.get("name", f"{source}_to_{target}")
        if not isinstance(name, str) or not isinstance(source, str) or not isinstance(target, str) or source not in names or target not in names or source == target or name in relation_names:
            raise ValueError(f"{path}: each relation needs a unique name and two different declared classes")
        relation_names.add(name)
        relations.append({"name": name, "source": names.index(source), "target": names.index(target)})
    temporal = data.get("temporal", {})
    if not isinstance(temporal, dict):
        raise ValueError(f"{path}: temporal must be an object")
    max_focus_centroid_step = temporal.get("max_focus_centroid_step", 0.30)
    max_focus_centroid_step_change = temporal.get("max_focus_centroid_step_change", 0.20)
    min_focus_screen_path_length = temporal.get("min_focus_screen_path_length", 0.0)
    min_focus_temporal_iou = temporal.get("min_focus_temporal_iou", 0.02)
    safe_area_margin = temporal.get("safe_area_margin", 0.05)
    min_focus_area_ratio = temporal.get("min_focus_area_ratio", 0.60)
    max_focus_area_ratio = temporal.get("max_focus_area_ratio", 1.60)
    max_focus_components = temporal.get("max_focus_components", 3)
    max_focus_component_delta = temporal.get("max_focus_component_delta", 2)
    max_focus_coverage = temporal.get("max_focus_coverage", 0.65)
    min_context_coverage = temporal.get("min_context_coverage", 0.03)
    max_focus_absent_fraction = temporal.get("max_focus_absent_fraction", 0.10)
    max_focus_screen_direction_reversals = temporal.get("max_focus_screen_direction_reversals", 1)
    min_context_class_count = temporal.get("min_context_class_count", min(2, max(0, len(names) - 2)))
    min_focus_context_luminance_delta = temporal.get("min_focus_context_luminance_delta", 0.08)
    min_focus_context_color_distance = temporal.get("min_focus_context_color_distance", 0.12)
    max_focus_context_luminance_delta_step = temporal.get("max_focus_context_luminance_delta_step", 0.06)
    max_focus_context_color_distance_step = temporal.get("max_focus_context_color_distance_step", 0.06)
    if any(not isinstance(value, (int, float)) or value < 0 or value > 1 for value in (max_focus_centroid_step, max_focus_centroid_step_change, min_focus_screen_path_length, min_focus_temporal_iou, safe_area_margin, max_focus_coverage, min_context_coverage, max_focus_absent_fraction)):
        raise ValueError(f"{path}: temporal thresholds must be numbers from zero to one")
    if safe_area_margin >= .5:
        raise ValueError(f"{path}: temporal.safe_area_margin must be below 0.5")
    if not isinstance(min_focus_area_ratio, (int, float)) or not isinstance(max_focus_area_ratio, (int, float)) or min_focus_area_ratio <= 0 or max_focus_area_ratio <= 0 or min_focus_area_ratio > max_focus_area_ratio:
        raise ValueError(f"{path}: temporal focus-area ratios must be positive numbers with min <= max")
    if not isinstance(max_focus_components, int) or not isinstance(max_focus_component_delta, int) or max_focus_components < 1 or max_focus_component_delta < 0:
        raise ValueError(f"{path}: temporal focus-component thresholds must be non-negative integers (components >= 1)")
    if not isinstance(max_focus_screen_direction_reversals, int) or max_focus_screen_direction_reversals < 0:
        raise ValueError(f"{path}: temporal.max_focus_screen_direction_reversals must be a non-negative integer")
    if not isinstance(min_context_class_count, int) or min_context_class_count < 0 or min_context_class_count > len(names) - 2:
        raise ValueError(f"{path}: temporal.min_context_class_count must be a non-negative feasible class count")
    if any(not isinstance(value, (int, float)) or value < 0 or value > 1 for value in (min_focus_context_luminance_delta, min_focus_context_color_distance, max_focus_context_luminance_delta_step, max_focus_context_color_distance_step)):
        raise ValueError(f"{path}: temporal focus-context appearance thresholds must be numbers from zero to one")
    reference_defaults = {"min_macro_iou": 0.35, "min_focus_iou": 0.20, "max_focus_centroid_distance": 0.15, "min_focus_bbox_iou": 0.50, "min_focus_boundary_f1": 0.50, "min_focus_area_ratio": 0.75, "max_focus_area_ratio": 1.25, "min_class_iou": 0.15, "max_class_centroid_distance": 0.20, "max_class_component_delta": 1, "max_relation_drift": 0.15, "max_focus_temporal_iou_error": 0.35, "max_focus_motion_step_error": 0.10, "max_focus_motion_vector_error": 0.10, "max_focus_motion_acceleration_error": 0.10, "max_focus_area_ratio_log_error": 0.30, "max_class_motion_step_error": 0.10, "max_relation_motion_step_error": 0.10}
    reference = data.get("reference_thresholds", {})
    if not isinstance(reference, dict) or any(key not in reference_defaults for key in reference):
        raise ValueError(f"{path}: reference_thresholds must contain only supported threshold names")
    reference = {key: reference.get(key, default) for key, default in reference_defaults.items()}
    if any(not isinstance(value, (int, float)) or value < 0 for value in reference.values()):
        raise ValueError(f"{path}: reference thresholds must be non-negative numbers")
    if not isinstance(reference["max_class_component_delta"], int) or reference["max_class_component_delta"] < 0:
        raise ValueError(f"{path}: max_class_component_delta must be a non-negative integer")
    if any(reference[key] > 1 for key in ("min_macro_iou", "min_focus_iou", "max_focus_centroid_distance", "min_focus_bbox_iou", "min_focus_boundary_f1", "min_class_iou", "max_class_centroid_distance", "max_relation_drift", "max_focus_temporal_iou_error", "max_focus_motion_step_error", "max_focus_motion_vector_error", "max_focus_motion_acceleration_error", "max_focus_area_ratio_log_error", "max_class_motion_step_error", "max_relation_motion_step_error")) or reference["min_focus_area_ratio"] <= 0 or reference["max_focus_area_ratio"] <= 0 or reference["min_focus_area_ratio"] > reference["max_focus_area_ratio"]:
        raise ValueError(f"{path}: reference threshold ranges are invalid")
    return {"name": data.get("name", path.stem), "names": names, "colours": colours, "palette": {colour: index for index, colour in enumerate(colours)}, "background": background, "focus": names.index(focus_name), "minimum_component_pixels": minimum_component_pixels, "relations": relations, "detector_review": {"expected_classes": detector_expected_classes, "minimum_score": detector_minimum_score, "query_aliases": detector_query_aliases, "query_mode": detector_query_mode, "duplicate_box_iou": detector_duplicate_box_iou}, "temporal": {"max_focus_centroid_step": max_focus_centroid_step, "max_focus_centroid_step_change": max_focus_centroid_step_change, "min_focus_screen_path_length": min_focus_screen_path_length, "min_focus_temporal_iou": min_focus_temporal_iou, "safe_area_margin": safe_area_margin, "min_focus_area_ratio": min_focus_area_ratio, "max_focus_area_ratio": max_focus_area_ratio, "max_focus_components": max_focus_components, "max_focus_component_delta": max_focus_component_delta, "max_focus_coverage": max_focus_coverage, "min_context_coverage": min_context_coverage, "max_focus_absent_fraction": max_focus_absent_fraction, "max_focus_screen_direction_reversals": max_focus_screen_direction_reversals, "min_context_class_count": min_context_class_count, "min_focus_context_luminance_delta": min_focus_context_luminance_delta, "min_focus_context_color_distance": min_focus_context_color_distance, "max_focus_context_luminance_delta_step": max_focus_context_luminance_delta_step, "max_focus_context_color_distance_step": max_focus_context_color_distance_step}, "reference_thresholds": reference}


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


def component_counts(image, width, height, class_count, minimum_pixels):
    """Count qualifying 4-connected components for every class in one pass.

    Canonical masks assign exactly one class to each pixel, so a shared visited
    map can traverse every component once while preserving each class's
    speckle floor. This avoids one full raster traversal per declared class.
    """
    visited = bytearray(len(image))
    counts = [0] * class_count
    for start, category in enumerate(image):
        if visited[start]:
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
            counts[category] += 1
    return counts


def bounding_box_iou(first, second):
    """Return inclusive-pixel bounding-box IoU, or None when either is absent."""
    if first is None or second is None:
        return None
    first_left, first_top, first_right, first_bottom = first
    second_left, second_top, second_right, second_bottom = second
    overlap_left = max(first_left, second_left)
    overlap_top = max(first_top, second_top)
    overlap_right = min(first_right, second_right)
    overlap_bottom = min(first_bottom, second_bottom)
    overlap_width = max(0, overlap_right - overlap_left + 1)
    overlap_height = max(0, overlap_bottom - overlap_top + 1)
    intersection = overlap_width * overlap_height
    first_area = (first_right - first_left + 1) * (first_bottom - first_top + 1)
    second_area = (second_right - second_left + 1) * (second_bottom - second_top + 1)
    return intersection / (first_area + second_area - intersection)


def boundary_pixels(image, width, height, category):
    """Return 4-connected silhouette boundary pixels for one canonical class."""
    result = set()
    for pixel, value in enumerate(image):
        if value != category:
            continue
        x, y = pixel % width, pixel // width
        neighbours = (pixel - 1 if x else -1, pixel + 1 if x + 1 < width else -1, pixel - width if y else -1, pixel + width if y + 1 < height else -1)
        if any(neighbour < 0 or image[neighbour] != category for neighbour in neighbours):
            result.add(pixel)
    return result


def boundary_map(image, width, height, category):
    """Return a compact raster boundary map for the selected canonical class."""
    result = bytearray(len(image))
    for pixel, value in enumerate(image):
        if value != category:
            continue
        x, y = pixel % width, pixel // width
        neighbours = (pixel - 1 if x else -1, pixel + 1 if x + 1 < width else -1, pixel - width if y else -1, pixel + width if y + 1 < height else -1)
        if any(neighbour < 0 or image[neighbour] != category for neighbour in neighbours):
            result[pixel] = 1
    return result


def dilate_pixels(pixels, width, height):
    result = set()
    for pixel in pixels:
        x, y = pixel % width, pixel // width
        result.add(pixel)
        if x: result.add(pixel - 1)
        if x + 1 < width: result.add(pixel + 1)
        if y: result.add(pixel - width)
        if y + 1 < height: result.add(pixel + width)
    return result


def dilate_map(pixels, width, height):
    """Dilate a compact raster map by one 4-connected pixel."""
    result = bytearray(len(pixels))
    for pixel, active in enumerate(pixels):
        if not active:
            continue
        x, y = pixel % width, pixel // width
        result[pixel] = 1
        if x: result[pixel - 1] = 1
        if x + 1 < width: result[pixel + 1] = 1
        if y: result[pixel - width] = 1
        if y + 1 < height: result[pixel + width] = 1
    return result


def boundary_f1(reference, generated, width, height, category):
    """One-pixel-tolerant boundary F1; None means neither focus is visible."""
    expected = boundary_map(reference, width, height, category)
    actual = boundary_map(generated, width, height, category)
    expected_count, actual_count = sum(expected), sum(actual)
    if not expected_count and not actual_count:
        return None
    if not expected_count or not actual_count:
        return 0.0
    expected_dilated = dilate_map(expected, width, height)
    actual_dilated = dilate_map(actual, width, height)
    precision = sum(active and expected_dilated[index] for index, active in enumerate(actual)) / actual_count
    recall = sum(active and actual_dilated[index] for index, active in enumerate(expected)) / expected_count
    return 2 * precision * recall / (precision + recall) if precision + recall else 0.0


def focus_safe_area_violation(image, width, height, focus, margin):
    """Return whether a visible focus crosses the profile action-safe inset."""
    left = top = right = bottom = None
    for pixel, category in enumerate(image):
        if category != focus:
            continue
        x, y = pixel % width, pixel // width
        left = x if left is None else min(left, x)
        top = y if top is None else min(top, y)
        right = x if right is None else max(right, x)
        bottom = y if bottom is None else max(bottom, y)
    if left is None:
        return None
    horizontal = width > 1 and (left < margin * (width - 1) or right > (1 - margin) * (width - 1))
    vertical = height > 1 and (top < margin * (height - 1) or bottom > (1 - margin) * (height - 1))
    return horizontal or vertical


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
    expected_focus_bounds = None
    generated_focus_bounds = None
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
            if expected_focus_bounds is None:
                expected_focus_bounds = [x, y, x, y]
            else:
                expected_focus_bounds[0] = min(expected_focus_bounds[0], x)
                expected_focus_bounds[1] = min(expected_focus_bounds[1], y)
                expected_focus_bounds[2] = max(expected_focus_bounds[2], x)
                expected_focus_bounds[3] = max(expected_focus_bounds[3], y)
        if actual == profile["focus"]:
            generated_focus_x += x
            generated_focus_y += y
            if generated_focus_bounds is None:
                generated_focus_bounds = [x, y, x, y]
            else:
                generated_focus_bounds[0] = min(generated_focus_bounds[0], x)
                generated_focus_bounds[1] = min(generated_focus_bounds[1], y)
                generated_focus_bounds[2] = max(generated_focus_bounds[2], x)
                generated_focus_bounds[3] = max(generated_focus_bounds[3], y)
        if expected != actual:
            changed += 1
        if expected == actual:
            intersections[expected] += 1
    # A per-class union is |reference| + |generated| - |intersection|.  This
    # avoids scanning every declared class for every pixel, which matters for
    # high-resolution video sequences and larger generic taxonomies.
    unions = [expected_totals[index] + totals[index] - intersections[index] for index in range(class_count)]
    ious = [intersections[index] / unions[index] if unions[index] else None for index in range(class_count)]
    active = [value for index, value in enumerate(ious) if index != profile["background"] and value is not None]
    expected_focus_count = expected_totals[profile["focus"]]
    generated_focus_count = totals[profile["focus"]]
    reference_components = component_counts(reference, width, height, class_count, profile["minimum_component_pixels"])
    generated_components = component_counts(generated, width, height, class_count, profile["minimum_component_pixels"])
    expected_components = reference_components[profile["focus"]]
    generated_focus_components = generated_components[profile["focus"]]
    diagonal = max(1.0, ((width - 1) ** 2 + (height - 1) ** 2) ** 0.5)
    class_centroid_distances = []
    class_centroid_offset_x = []
    class_centroid_offset_y = []
    for category in range(class_count):
        if not expected_totals[category] or not totals[category]:
            class_centroid_distances.append(None)
            class_centroid_offset_x.append(None)
            class_centroid_offset_y.append(None)
            continue
        offset_x = (generated_x[category] / totals[category] - expected_x[category] / expected_totals[category]) / max(1.0, width - 1)
        offset_y = (generated_y[category] / totals[category] - expected_y[category] / expected_totals[category]) / max(1.0, height - 1)
        class_centroid_offset_x.append(offset_x)
        class_centroid_offset_y.append(offset_y)
        class_centroid_distances.append((offset_x * offset_x * (width - 1) ** 2 + offset_y * offset_y * (height - 1) ** 2) ** 0.5 / diagonal)
    if expected_focus_count and generated_focus_count:
        dx = generated_focus_x / generated_focus_count - expected_focus_x / expected_focus_count
        dy = generated_focus_y / generated_focus_count - expected_focus_y / expected_focus_count
        focus_centroid_distance = (dx * dx + dy * dy) ** 0.5 / max(1.0, ((width - 1) ** 2 + (height - 1) ** 2) ** 0.5)
        focus_centroid_offset_x = dx / max(1.0, width - 1)
        focus_centroid_offset_y = dy / max(1.0, height - 1)
    else:
        focus_centroid_distance = None
        focus_centroid_offset_x = None
        focus_centroid_offset_y = None
    relation_drifts = {}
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
        "focus_centroid_offset_x": focus_centroid_offset_x,
        "focus_centroid_offset_y": focus_centroid_offset_y,
        "focus_bbox_iou": bounding_box_iou(expected_focus_bounds, generated_focus_bounds),
        "focus_boundary_f1": boundary_f1(reference, generated, width, height, profile["focus"]),
        "focus_safe_area_violation": focus_safe_area_violation(generated, width, height, profile["focus"], profile["temporal"]["safe_area_margin"]),
        "reference_focus_components": expected_components,
        "generated_focus_components": generated_focus_components,
        "focus_component_delta": generated_focus_components - expected_components,
        "identified_coverage": 1.0 - totals[profile["background"]] / len(reference),
        "ious": ious,
        "reference_class_coverage": [count / len(reference) for count in expected_totals],
        "generated_class_coverage": [count / len(reference) for count in totals],
        "reference_class_components": reference_components,
        "generated_class_components": generated_components,
        "class_component_deltas": [generated_components[index] - reference_components[index] for index in range(class_count)],
        "class_centroid_distances": class_centroid_distances,
        "class_centroid_offset_x": class_centroid_offset_x,
        "class_centroid_offset_y": class_centroid_offset_y,
        "relation_drifts": relation_drifts,
    }


def percent(value):
    return "n/a" if value is None else f"{value:.2%}"


def class_metric_fields(profile):
    fields = []
    for name in profile["names"]:
        fields.extend((f"class_{name}_iou", f"reference_{name}_coverage", f"generated_{name}_coverage", f"class_{name}_centroid_distance", f"class_{name}_centroid_offset_x", f"class_{name}_centroid_offset_y", f"reference_{name}_components", f"generated_{name}_components", f"class_{name}_component_delta"))
    return fields


def relation_metric_fields(profile):
    return [f"relation_{relation['name']}_drift" for relation in profile["relations"]]


def comparison_fields(profile):
    return ["frame", "pixel_agreement", "macro_iou", "focus_iou", "focus_coverage", "focus_area_ratio", "focus_centroid_distance", "focus_centroid_offset_x", "focus_centroid_offset_y", "focus_bbox_iou", "focus_boundary_f1", "focus_safe_area_violation", "reference_focus_components", "generated_focus_components", "focus_component_delta", "identified_coverage"] + class_metric_fields(profile) + relation_metric_fields(profile)


def csv_row(row, profile):
    result = {key: value for key, value in row.items() if key not in ("ious", "reference_class_coverage", "generated_class_coverage", "reference_class_components", "generated_class_components", "class_component_deltas", "class_centroid_distances", "class_centroid_offset_x", "class_centroid_offset_y", "relation_drifts")}
    for index, name in enumerate(profile["names"]):
        result[f"class_{name}_iou"] = row["ious"][index]
        result[f"reference_{name}_coverage"] = row["reference_class_coverage"][index]
        result[f"generated_{name}_coverage"] = row["generated_class_coverage"][index]
        result[f"class_{name}_centroid_distance"] = row["class_centroid_distances"][index]
        result[f"class_{name}_centroid_offset_x"] = row["class_centroid_offset_x"][index]
        result[f"class_{name}_centroid_offset_y"] = row["class_centroid_offset_y"][index]
        result[f"reference_{name}_components"] = row["reference_class_components"][index]
        result[f"generated_{name}_components"] = row["generated_class_components"][index]
        result[f"class_{name}_component_delta"] = row["class_component_deltas"][index]
    for relation in profile["relations"]:
        result[f"relation_{relation['name']}_drift"] = row["relation_drifts"][relation["name"]]
    return result


def build_recommendations(rows, profile):
    """Convert transparent metrics into sorted, automation-friendly repair tasks."""
    recommendations = []
    focus_name = profile["names"][profile["focus"]]
    thresholds = profile["reference_thresholds"]
    for row in rows:
        frame = row["frame"]
        if row["focus_iou"] is not None and row["focus_iou"] < thresholds["min_focus_iou"]:
            recommendations.append({"code": "FOCUS_IOU_LOW", "frame": frame, "priority": 100, "target": focus_name, "observed": row["focus_iou"], "threshold": thresholds["min_focus_iou"], "action": "Repair focus visibility, framing, occlusion, or geometry before optimizing secondary classes."})
        if row["focus_centroid_distance"] is not None and row["focus_centroid_distance"] > thresholds["max_focus_centroid_distance"]:
            recommendations.append({"code": "FOCUS_CENTROID_DRIFT_HIGH", "frame": frame, "priority": 80, "target": focus_name, "observed": row["focus_centroid_distance"], "threshold": thresholds["max_focus_centroid_distance"], "generated_minus_reference_screen_offset": {"x": row["focus_centroid_offset_x"], "y": row["focus_centroid_offset_y"]}, "suggested_screen_correction": {"x": -row["focus_centroid_offset_x"], "y": -row["focus_centroid_offset_y"]}, "action": "Move the focus object or adjust camera framing by the suggested screen correction toward the reference centroid."})
        if row["focus_safe_area_violation"]:
            recommendations.append({"code": "FOCUS_ACTION_SAFE_AREA_VIOLATION", "frame": frame, "priority": 82, "target": focus_name, "observed": True, "threshold": profile["temporal"]["safe_area_margin"], "action": "Move or reframe the focus inside the profile action-safe inset, unless this edge composition is intentional."})
        if row["focus_bbox_iou"] is not None and row["focus_bbox_iou"] < thresholds["min_focus_bbox_iou"]:
            recommendations.append({"code": "FOCUS_BOUNDING_BOX_IOU_LOW", "frame": frame, "priority": 78, "target": focus_name, "observed": row["focus_bbox_iou"], "threshold": thresholds["min_focus_bbox_iou"], "action": "Match the focus object's image extent with camera framing, scale, pose, or occlusion before refining its silhouette."})
        if row["focus_boundary_f1"] is not None and row["focus_boundary_f1"] < thresholds["min_focus_boundary_f1"]:
            recommendations.append({"code": "FOCUS_BOUNDARY_F1_LOW", "frame": frame, "priority": 76, "target": focus_name, "observed": row["focus_boundary_f1"], "threshold": thresholds["min_focus_boundary_f1"], "action": "Repair the focus silhouette with mesh, pose, scale, or occlusion changes after matching its framing."})
        if row["focus_area_ratio"] is not None and (row["focus_area_ratio"] < thresholds["min_focus_area_ratio"] or row["focus_area_ratio"] > thresholds["max_focus_area_ratio"]):
            recommendations.append({"code": "FOCUS_AREA_RATIO_OUT_OF_RANGE", "frame": frame, "priority": 70, "target": focus_name, "observed": row["focus_area_ratio"], "threshold": [thresholds["min_focus_area_ratio"], thresholds["max_focus_area_ratio"]], "action": "Adjust focus scale, camera distance/FOV, or occlusion to match visible reference area."})
        if row["focus_component_delta"] != 0:
            recommendations.append({"code": "FOCUS_COMPONENT_COUNT_MISMATCH", "frame": frame, "priority": 75, "target": focus_name, "observed": row["focus_component_delta"], "threshold": 0, "action": "Inspect missing, duplicated, merged, fragmented, or occluded focus instances."})
        for index, name in enumerate(profile["names"]):
            iou = row["ious"][index]
            if index not in (profile["background"], profile["focus"]) and iou is not None and iou < thresholds["min_class_iou"]:
                recommendations.append({"code": "CLASS_IOU_LOW", "frame": frame, "priority": 60, "target": name, "observed": iou, "threshold": thresholds["min_class_iou"], "action": "Repair this class's visibility, placement, scale, or reference-mask mapping."})
            centroid_distance = row["class_centroid_distances"][index]
            if index not in (profile["background"], profile["focus"]) and centroid_distance is not None and centroid_distance > thresholds["max_class_centroid_distance"]:
                correction_x = -row["class_centroid_offset_x"][index]
                correction_y = -row["class_centroid_offset_y"][index]
                recommendations.append({"code": "CLASS_CENTROID_DRIFT_HIGH", "frame": frame, "priority": 62, "target": name, "observed": centroid_distance, "threshold": thresholds["max_class_centroid_distance"], "generated_minus_reference_screen_offset": {"x": row["class_centroid_offset_x"][index], "y": row["class_centroid_offset_y"][index]}, "suggested_screen_correction": {"x": correction_x, "y": correction_y}, "action": "Move this class or adjust camera composition by the suggested screen correction toward its reference centroid."})
            component_delta = row["class_component_deltas"][index]
            if index not in (profile["background"], profile["focus"]) and abs(component_delta) > thresholds["max_class_component_delta"]:
                recommendations.append({"code": "CLASS_COMPONENT_COUNT_MISMATCH", "frame": frame, "priority": 58, "target": name, "observed": component_delta, "threshold": thresholds["max_class_component_delta"], "action": "Repair missing, duplicated, merged, fragmented, or occluded instances of this semantic class."})
        for relation in profile["relations"]:
            drift = row["relation_drifts"][relation["name"]]
            if drift is not None and drift > thresholds["max_relation_drift"]:
                recommendations.append({"code": "RELATION_DRIFT_HIGH", "frame": frame, "priority": 65, "target": relation["name"], "observed": drift, "threshold": thresholds["max_relation_drift"], "action": "Repair relative placement or camera composition for the linked classes."})
    return sorted(recommendations, key=lambda item: (-item["priority"], -abs(item["observed"] if isinstance(item["observed"], (int, float)) else 0), item["frame"], item["code"], item["target"]))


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

    fields = comparison_fields(profile)
    csv_path = arguments.output_directory / "reference-semantic-comparison.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            flattened = csv_row(row, profile)
            writer.writerow({field: flattened[field] for field in fields})

    average_macro = sum(row["macro_iou"] for row in rows) / len(rows)
    thresholds = profile["reference_thresholds"]
    findings = []
    if average_macro < thresholds["min_macro_iou"]:
        findings.append(f"WARNING REFERENCE_SEMANTIC_MACRO_IOU_LOW: average non-background class IoU is below {thresholds['min_macro_iou']:.0%}; repair composition, class visibility, or reference class mapping.")
    if any(row["focus_iou"] is not None and row["focus_iou"] < thresholds["min_focus_iou"] for row in rows):
        findings.append(f"WARNING REFERENCE_FOCUS_IOU_LOW: at least one sampled frame has {profile['names'][profile['focus']]} IoU below {thresholds['min_focus_iou']:.0%}; repair framing, visibility, or geometry.")
    if any(row["focus_centroid_distance"] is not None and row["focus_centroid_distance"] > thresholds["max_focus_centroid_distance"] for row in rows):
        findings.append(f"WARNING REFERENCE_FOCUS_CENTROID_DRIFT_HIGH: at least one sampled frame places {profile['names'][profile['focus']]} over {thresholds['max_focus_centroid_distance']:.0%} of the image diagonal from the reference centroid; repair camera framing or object placement.")
    if any(row["focus_safe_area_violation"] for row in rows):
        findings.append(f"WARNING REFERENCE_FOCUS_ACTION_SAFE_AREA_VIOLATION: at least one sampled frame places {profile['names'][profile['focus']]} across the {profile['temporal']['safe_area_margin']:.0%} action-safe inset; repair framing or declare intentional edge composition.")
    if any(row["focus_bbox_iou"] is not None and row["focus_bbox_iou"] < thresholds["min_focus_bbox_iou"] for row in rows):
        findings.append(f"WARNING REFERENCE_FOCUS_BOUNDING_BOX_IOU_LOW: at least one sampled frame has {profile['names'][profile['focus']]} bounding-box IoU below {thresholds['min_focus_bbox_iou']:.0%}; repair image extent with camera framing, scale, pose, or occlusion.")
    if any(row["focus_boundary_f1"] is not None and row["focus_boundary_f1"] < thresholds["min_focus_boundary_f1"] for row in rows):
        findings.append(f"WARNING REFERENCE_FOCUS_BOUNDARY_F1_LOW: at least one sampled frame has {profile['names'][profile['focus']]} boundary F1 below {thresholds['min_focus_boundary_f1']:.0%}; repair silhouette, pose, or occlusion after framing.")
    if any(row["focus_component_delta"] != 0 for row in rows):
        findings.append(f"WARNING REFERENCE_FOCUS_COMPONENT_COUNT_MISMATCH: at least one sampled frame has a different visible {profile['names'][profile['focus']]} component count; inspect missing, duplicated, fragmented, or occluded objects.")
    class_iou_averages = []
    for index, name in enumerate(profile["names"]):
        values = [row["ious"][index] for row in rows if row["ious"][index] is not None]
        average = sum(values) / len(values) if values else None
        class_iou_averages.append(average)
        if index != profile["background"] and average is not None and average < thresholds["min_class_iou"]:
            findings.append(f"WARNING REFERENCE_CLASS_IOU_LOW: `{name}` average IoU is {average:.2%}; repair this category's visibility, placement, scale, or reference mapping.")
    relation_averages = {}
    for relation in profile["relations"]:
        values = [row["relation_drifts"][relation["name"]] for row in rows if row["relation_drifts"][relation["name"]] is not None]
        average = sum(values) / len(values) if values else None
        relation_averages[relation["name"]] = average
        if average is not None and average > thresholds["max_relation_drift"]:
            findings.append(f"WARNING REFERENCE_RELATION_DRIFT_HIGH: `{relation['name']}` average offset drift is {average:.2%} of the image diagonal; repair the relative placement or camera composition of `{profile['names'][relation['source']]}` and `{profile['names'][relation['target']]}`.")
    recommendations = build_recommendations(rows, profile)
    repair_path = arguments.output_directory / "reference-semantic-repair-plan.json"
    repair_path.write_text(json.dumps({"profile": profile["name"], "reference_mask": str(arguments.reference_mask), "recommendations": recommendations}, indent=2) + "\n", encoding="utf-8")
    if not findings:
        findings.append("PASS No reference-semantic threshold was exceeded.")

    markdown = ["# Reference semantic comparison", "", f"Reference: `{arguments.reference_mask}`", f"Profile: `{profile['name']}` (focus class: `{profile['names'][profile['focus']]}`)", f"Comparison grid: {width}×{height} (nearest-neighbour resize)", "", "| Frame | Pixel agreement | Macro IoU | Focus IoU | Focus coverage | Focus area ratio | Focus centroid drift | Focus offset X | Focus offset Y | Focus box IoU | Focus boundary F1 | Focus safe area | Reference components | Generated components | Component delta | Identified coverage |", "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for row in rows:
        markdown.append(f"| {row['frame']} | {percent(row['pixel_agreement'])} | {percent(row['macro_iou'])} | {percent(row['focus_iou'])} | {percent(row['focus_coverage'])} | {percent(row['focus_area_ratio'])} | {percent(row['focus_centroid_distance'])} | {percent(row['focus_centroid_offset_x'])} | {percent(row['focus_centroid_offset_y'])} | {percent(row['focus_bbox_iou'])} | {percent(row['focus_boundary_f1'])} | {row['focus_safe_area_violation']} | {row['reference_focus_components']} | {row['generated_focus_components']} | {row['focus_component_delta']:+d} | {percent(row['identified_coverage'])} |")
    markdown.extend(["", "## Class-level IoU", "", "| Class | Average IoU |", "|---|---:|"])
    for index, name in enumerate(profile["names"]):
        markdown.append(f"| {name} | {percent(class_iou_averages[index])} |")
    if profile["relations"]:
        markdown.extend(["", "## Relative-position drift", "", "| Relation | Average drift |", "|---|---:|"])
        for relation in profile["relations"]:
            markdown.append(f"| {relation['name']} | {percent(relation_averages[relation['name']])} |")
    markdown.extend(["", "## Ranked repair plan", ""])
    if recommendations:
        for recommendation in recommendations[:10]:
            markdown.append(f"- **{recommendation['code']}** frame `{recommendation['frame']}`, target `{recommendation['target']}`: {recommendation['action']}")
        markdown.append(f"\nMachine-readable full plan: `reference-semantic-repair-plan.json` ({len(recommendations)} recommendation(s)).")
    else:
        markdown.append("- PASS No deterministic repair recommendation was generated.")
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
