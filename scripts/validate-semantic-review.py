#!/usr/bin/env python3
"""Validate a SAM 2 semantic-review manifest before it influences a render loop."""
import argparse
import importlib.util
import json
import pathlib
import sys


ROOT = pathlib.Path(__file__).resolve().parents[1]


def load_critic():
    spec = importlib.util.spec_from_file_location("semantic_critic", ROOT / "scripts" / "compare-semantic-reference.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def validate_manifest(manifest, profile, minimum_focus_coverage, minimum_sam2_score):
    if not isinstance(manifest, dict) or manifest.get("profile") != profile["name"]:
        raise ValueError("review profile does not match the selected semantic profile")
    dimensions = manifest.get("dimensions")
    if not isinstance(dimensions, dict) or not all(isinstance(dimensions.get(key), int) and dimensions[key] > 0 for key in ("width", "height")):
        raise ValueError("review needs positive integer dimensions.width and dimensions.height")
    entries = manifest.get("classes")
    if not isinstance(entries, list):
        raise ValueError("review needs a classes list")
    by_name = {}
    for entry in entries:
        if not isinstance(entry, dict) or entry.get("name") not in profile["names"] or entry["name"] in by_name:
            raise ValueError("review classes must have unique profile-declared names")
        pixels, coverage = entry.get("pixels"), entry.get("coverage")
        if not isinstance(pixels, int) or pixels < 0 or not isinstance(coverage, (int, float)) or not 0 <= coverage <= 1:
            raise ValueError(f"review class {entry['name']} needs non-negative pixels and coverage from zero to one")
        score = entry.get("sam2_score")
        if score is not None and (not isinstance(score, (int, float)) or not 0 <= score <= 1):
            raise ValueError(f"review class {entry['name']} has an invalid sam2_score")
        by_name[entry["name"]] = entry
    if set(by_name) != set(profile["names"]):
        raise ValueError("review must describe every profile class")
    if abs(sum(entry["coverage"] for entry in by_name.values()) - 1.0) > 1e-6:
        raise ValueError("review class coverage must sum to one after canonical composition")
    focus_name = profile["names"][profile["focus"]]
    focus = by_name[focus_name]
    if focus["coverage"] < minimum_focus_coverage:
        raise ValueError(f"focus class {focus_name} coverage {focus['coverage']:.2%} is below required {minimum_focus_coverage:.2%}")
    low_scores = [entry["name"] for entry in by_name.values() if entry.get("sam2_score") is not None and entry["sam2_score"] < minimum_sam2_score]
    if low_scores:
        raise ValueError(f"SAM 2 score is below {minimum_sam2_score:.2f} for: {', '.join(sorted(low_scores))}")
    return {"focus": focus_name, "focus_coverage": focus["coverage"], "scored_classes": sum(entry.get("sam2_score") is not None for entry in by_name.values())}


def main():
    critic = load_critic()
    parser = argparse.ArgumentParser(description="Validate a canonical SAM 2 image review manifest before using it as reference evidence.")
    parser.add_argument("review", type=pathlib.Path)
    parser.add_argument("--profile", type=pathlib.Path, default=critic.DEFAULT_PROFILE)
    parser.add_argument("--minimum-focus-coverage", type=float, default=0.001)
    parser.add_argument("--minimum-sam2-score", type=float, default=0.0)
    arguments = parser.parse_args()
    if not arguments.review.is_file():
        parser.error(f"review does not exist: {arguments.review}")
    if not 0 <= arguments.minimum_focus_coverage <= 1 or not 0 <= arguments.minimum_sam2_score <= 1:
        parser.error("minimum thresholds must be numbers from zero to one")
    try:
        profile = critic.load_profile(arguments.profile)
        result = validate_manifest(json.loads(arguments.review.read_text(encoding="utf-8")), profile, arguments.minimum_focus_coverage, arguments.minimum_sam2_score)
    except (OSError, ValueError, json.JSONDecodeError) as error:
        parser.error(str(error))
    print(f"PASS semantic review: focus `{result['focus']}` coverage {result['focus_coverage']:.2%}; {result['scored_classes']} class(es) have SAM 2 scores.")


if __name__ == "__main__":
    try:
        main()
    except ValueError as error:
        print(f"semantic review validation failed: {error}", file=sys.stderr)
        sys.exit(1)
