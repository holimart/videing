#!/usr/bin/env python3
"""Rank reviewed detector query policies against canonical semantic masks.

This compares detector traces only; it never rewrites a profile or prompts.
Use it to decide whether a combined or per-class open-vocabulary query policy
produces more trustworthy review evidence for any semantic taxonomy.
"""
import argparse
import importlib.util
import json
import pathlib


ROOT = pathlib.Path(__file__).resolve().parents[1]


def load_module(name, filename):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def summarize(rows, frame_count):
    """Summarize detector evidence on the profile's explicitly expected classes."""
    if frame_count < 1:
        raise ValueError("frame_count must be positive")
    if not rows:
        raise ValueError("rows must not be empty")
    visibility_matches = sum(row["detected"] == row["segmented"] for row in rows)
    ious = [row["box_iou"] for row in rows if row["box_iou"] is not None]
    duplicates = sum(row.get("duplicate_box_pairs", 0) for row in rows)
    visibility_agreement = visibility_matches / len(rows)
    mean_box_iou = sum(ious) / len(ious) if ious else 0.0
    duplicate_pairs_per_frame = duplicates / frame_count
    # Visibility and localization are equally important. A duplicate-class box
    # is a false independent object claim, so it subtracts evidence confidence.
    score = max(0.0, .5 * visibility_agreement + .5 * mean_box_iou - .25 * duplicate_pairs_per_frame)
    return {"expected_class_samples": len(rows), "visibility_agreement": visibility_agreement,
            "mean_box_iou_when_both_visible": mean_box_iou, "duplicate_box_pairs": duplicates,
            "duplicate_pairs_per_frame": duplicate_pairs_per_frame, "evidence_score": score}


def trace_summary(trace_path, semantic_directory, profile, critic, agreement):
    trace = json.loads(trace_path.read_text(encoding="utf-8"))
    if trace.get("profile") != profile["name"]:
        raise ValueError(f"{trace_path}: profile does not match selected profile")
    dimensions = trace.get("dimensions", {})
    width, height = dimensions.get("width"), dimensions.get("height")
    if not isinstance(width, int) or not isinstance(height, int) or width < 1 or height < 1:
        raise ValueError(f"{trace_path}: needs positive dimensions")
    expected = profile["detector_review"]["expected_classes"]
    categories = {name: profile["names"].index(name) for name in expected}
    rows = []
    frames = trace.get("frames")
    if not isinstance(frames, list) or not frames:
        raise ValueError(f"{trace_path}: needs non-empty frames")
    for frame in frames:
        index = frame.get("frame")
        if not isinstance(index, int):
            raise ValueError(f"{trace_path}: frame needs integer index")
        mask_path = semantic_directory / f"semantic_{index:04d}.png"
        if not mask_path.is_file() or critic.dimensions(mask_path) != (width, height):
            raise ValueError(f"{trace_path}: canonical mask dimensions missing or mismatched at frame {index}")
        labels = critic.labels(mask_path, width, height, profile)
        detected = {entry.get("name"): entry for entry in frame.get("classes", []) if isinstance(entry, dict)}
        duplicate_count = len(frame.get("detector_review", {}).get("duplicate_box_pairs", []))
        for name, category in categories.items():
            proposal = detected.get(name)
            semantic_box = agreement.mask_box(labels, width, category)
            detector_box = proposal.get("box") if proposal else None
            rows.append({"class": name, "detected": proposal is not None, "segmented": semantic_box is not None,
                         "duplicate_box_pairs": duplicate_count / len(expected),
                         **agreement.agreement(detector_box, semantic_box, width, height)})
    evidence = trace.get("detector_evidence", {})
    return {"trace": str(trace_path), "query_mode": evidence.get("query_mode"), "query_aliases": evidence.get("query_aliases"), **summarize(rows, len(frames))}


def recommendation(candidates):
    ordered = sorted(candidates, key=lambda item: (-item["evidence_score"], -item["visibility_agreement"], -item["mean_box_iou_when_both_visible"], item["duplicate_box_pairs"], item["trace"]))
    winner = ordered[0]
    return {"code": "DETECTOR_QUERY_POLICY_REVIEW", "priority": 45, "target": "detector_review.query_mode",
            "observed": {"candidates": candidates, "recommended_trace": winner["trace"]},
            "threshold": "highest detector evidence score after duplicate-box penalty",
            "action": "Review the winning trace and its boxes before changing detector_review.query_mode; this ranks annotation evidence and never mutates a scene or profile automatically."}


def main():
    critic = load_module("semantic_critic", "compare-semantic-reference.py")
    agreement = load_module("detector_agreement", "compare-detector-segmentation-video.py")
    parser = argparse.ArgumentParser(description="Compare local detector query-policy traces against canonical semantic masks.")
    parser.add_argument("semantic_mask_directory", type=pathlib.Path)
    parser.add_argument("output", type=pathlib.Path)
    parser.add_argument("traces", nargs="+", type=pathlib.Path)
    parser.add_argument("--profile", type=pathlib.Path, default=critic.DEFAULT_PROFILE)
    arguments = parser.parse_args()
    if len(arguments.traces) < 2 or not arguments.semantic_mask_directory.is_dir() or not arguments.profile.is_file() or any(not path.is_file() for path in arguments.traces):
        parser.error("provide at least two existing traces, a semantic-mask directory, and a profile")
    if arguments.output.exists():
        parser.error(f"refusing to overwrite existing output: {arguments.output}")
    try:
        profile = critic.load_profile(arguments.profile)
        candidates = [trace_summary(path, arguments.semantic_mask_directory, profile, critic, agreement) for path in arguments.traces]
        result = {"profile": profile["name"], "semantic_mask_directory": str(arguments.semantic_mask_directory), "candidates": candidates, "recommendations": [recommendation(candidates)]}
    except (OSError, RuntimeError, ValueError, json.JSONDecodeError) as error:
        parser.error(str(error))
    arguments.output.parent.mkdir(parents=True, exist_ok=True)
    arguments.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote detector query-policy comparison: {arguments.output}")


if __name__ == "__main__":
    main()
