#!/usr/bin/env python3
"""Derive explicit local-perceptual critic thresholds from approved CSV evidence."""
import argparse
import csv
import json
import math
import pathlib


COLUMNS = {
    "maximum_feature_distance": "feature_distance",
    "maximum_adjacent_feature_distance": "adjacent_feature_distance",
    "maximum_patch_feature_distance": "patch_feature_distance_max",
}

CLASS_COLUMNS = {
    "maximum_class_patch_feature_distance": "class_patch_feature_distance",
    "maximum_class_adjacent_feature_distance": "class_adjacent_feature_distance",
    "maximum_class_anchor_feature_distance": "class_anchor_feature_distance",
}


def parsed_distance(raw):
    """Accept insignificant cosine round-off while rejecting meaningful negatives."""
    value = float(raw)
    return 0.0 if -1e-12 < value < 0 else value


def empirical_quantile(values, quantile):
    """Deterministic nearest-rank quantile for finite non-negative distances."""
    if not values or not 0 < quantile <= 1:
        raise ValueError("quantile needs non-empty values and must be in (0, 1]")
    if any(not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0 for value in values):
        raise ValueError("calibration values must be finite non-negative numbers")
    ordered = sorted(values)
    return ordered[max(0, math.ceil(quantile * len(ordered)) - 1)]


def suggested_threshold(values, quantile, safety_factor, minimum_threshold):
    if safety_factor < 1 or minimum_threshold < 0:
        raise ValueError("safety factor must be >= 1 and minimum threshold must be non-negative")
    return min(2.0, max(minimum_threshold, empirical_quantile(values, quantile) * safety_factor))


def read_values(paths):
    values = {key: [] for key in COLUMNS}
    for path in paths:
        with path.open(newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            missing = {"feature_distance", "patch_feature_distance_max"} - set(reader.fieldnames or [])
            if missing:
                raise ValueError(f"{path}: missing required perceptual columns: {', '.join(sorted(missing))}")
            for row in reader:
                for key, column in COLUMNS.items():
                    raw = row.get(column, "")
                    if raw not in (None, ""):
                        values[key].append(parsed_distance(raw))
    if not values["maximum_feature_distance"]:
        raise ValueError("approved CSVs contain no feature_distance values")
    return values


def read_class_values(paths):
    values = {key: [] for key in CLASS_COLUMNS}
    for path in paths:
        with path.open(newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            if "class_patch_feature_distance" not in set(reader.fieldnames or []):
                raise ValueError(f"{path}: missing class_patch_feature_distance column")
            for row in reader:
                for key, column in CLASS_COLUMNS.items():
                    raw = row.get(column, "")
                    if raw not in (None, ""):
                        values[key].append(parsed_distance(raw))
    return values


def calibrate(paths, quantile=.95, safety_factor=1.2, minimum_threshold=.01, class_paths=()):
    values = read_values(paths)
    class_values = read_class_values(class_paths)
    result = {"maximum_feature_distance": suggested_threshold(values["maximum_feature_distance"], quantile, safety_factor, minimum_threshold)}
    for key in ("maximum_adjacent_feature_distance", "maximum_patch_feature_distance"):
        result[key] = suggested_threshold(values[key], quantile, safety_factor, minimum_threshold) if values[key] else None
    for key, class_value in class_values.items():
        result[key] = suggested_threshold(class_value, quantile, safety_factor, minimum_threshold) if class_value else None
    return {"version": 1, "approved_csvs": [str(path) for path in paths], "approved_class_csvs": [str(path) for path in class_paths], "policy": {"quantile": quantile, "safety_factor": safety_factor, "minimum_threshold": minimum_threshold}, "sample_counts": {**{key: len(value) for key, value in values.items()}, **{key: len(value) for key, value in class_values.items()}}, "suggested": result}


def main():
    parser = argparse.ArgumentParser(description="Calibrate local DINO perceptual thresholds from approved comparison CSVs.")
    parser.add_argument("csv", nargs="+", type=pathlib.Path, help="approved reference-perceptual-comparison.csv artifact(s)")
    parser.add_argument("--output", required=True, type=pathlib.Path)
    parser.add_argument("--quantile", type=float, default=.95)
    parser.add_argument("--safety-factor", type=float, default=1.2)
    parser.add_argument("--minimum-threshold", type=float, default=.01)
    parser.add_argument("--class-csv", action="append", default=[], type=pathlib.Path, help="approved semantic-perceptual-comparison.csv artifact (repeatable)")
    arguments = parser.parse_args()
    if any(not path.is_file() for path in [*arguments.csv, *arguments.class_csv]):
        parser.error("every CSV input must exist")
    try:
        result = calibrate(arguments.csv, arguments.quantile, arguments.safety_factor, arguments.minimum_threshold, arguments.class_csv)
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))
    arguments.output.parent.mkdir(parents=True, exist_ok=True)
    arguments.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {arguments.output}")


if __name__ == "__main__":
    main()
