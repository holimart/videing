#!/usr/bin/env python3
"""Aggregate local detector/SAM2 video evidence into review-only audit tasks."""
import argparse
import importlib.util
import json
import pathlib


ROOT = pathlib.Path(__file__).resolve().parents[1]


def load_profile(path):
    spec = importlib.util.spec_from_file_location("semantic_critic", ROOT / "scripts" / "compare-semantic-reference.py")
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module.load_profile(path)


def audit(trace, review, agreement, pipeline, profile, minimum_focus_coverage=.001, minimum_duplicate_frames=2):
    if not 0 <= minimum_focus_coverage <= 1 or not isinstance(minimum_duplicate_frames, int) or minimum_duplicate_frames < 1:
        raise ValueError("minimum focus coverage and duplicate-frame count must be valid")
    name = profile["name"]
    if any(data.get("profile") != name for data in (trace, review, agreement)):
        raise ValueError("trace, review, and agreement profiles must match the selected profile")
    trace_frames = trace.get("frames") if isinstance(trace.get("frames"), list) else []
    review_frames = review.get("frames") if isinstance(review.get("frames"), list) else []
    expected = profile["detector_review"]["expected_classes"]
    summaries, recommendations = [], []
    duplicates = {}
    for frame in trace_frames:
        if not isinstance(frame, dict): continue
        for item in frame.get("detector_review", {}).get("duplicate_box_pairs", []):
            classes = item.get("classes") if isinstance(item, dict) else None
            if not isinstance(classes, list) or len(classes) != 2 or not all(isinstance(value, str) for value in classes): continue
            key = tuple(sorted(classes))
            duplicates.setdefault(key, []).append({"frame": frame.get("frame"), "box_iou": item.get("box_iou"), "detector_queries": item.get("detector_queries")})
    for class_name in expected:
        detector_entries = [entry for frame in trace_frames if isinstance(frame, dict) for entry in frame.get("classes", []) if isinstance(entry, dict) and entry.get("name") == class_name]
        mask_entries = [entry for frame in review_frames if isinstance(frame, dict) for entry in frame.get("classes", []) if isinstance(entry, dict) and entry.get("name") == class_name]
        scores = [entry["detector_score"] for entry in detector_entries if isinstance(entry.get("detector_score"), (int, float))]
        coverages = [entry["coverage"] for entry in mask_entries if isinstance(entry.get("coverage"), (int, float))]
        summary = {"class": class_name, "detected_frames": len(detector_entries), "segmented_frames": sum(value > 0 for value in coverages), "mean_detector_score": sum(scores) / len(scores) if scores else None, "minimum_coverage": min(coverages) if coverages else None, "maximum_coverage": max(coverages) if coverages else None}
        summaries.append(summary)
        if not summary["segmented_frames"]:
            recommendations.append({"code": "EXPECTED_CLASS_NEVER_SEGMENTED", "priority": 67, "target": class_name, "observed": {"detected_frames": summary["detected_frames"]}, "action": "Review taxonomy and prompts before treating this declared class as absent from the video."})
    focus_name = profile["names"][profile["focus"]]
    focus = next(item for item in summaries if item["class"] == focus_name)
    if focus["minimum_coverage"] is None or focus["minimum_coverage"] < minimum_focus_coverage:
        recommendations.append({"code": "FOCUS_VIDEO_COVERAGE_LOW", "priority": 65, "target": focus_name, "observed": focus["minimum_coverage"], "threshold": minimum_focus_coverage, "action": "Review focus prompt, segmentation, framing, and intentional entrances/exits before using this video as semantic reference evidence."})
    if pipeline.get("automatic_proposals_used") is True:
        recommendations.append({"code": "EXPLORATORY_PROPOSALS_USED", "priority": 70, "target": "segmentation_pipeline", "observed": True, "action": "Do not promote this video mask sequence to canonical reference evidence until prompts and masks are reviewed."})
    duplicate_summary = []
    for classes, entries in sorted(duplicates.items()):
        ious = [entry["box_iou"] for entry in entries if isinstance(entry.get("box_iou"), (int, float))]
        summary = {"classes": list(classes), "frames": [entry["frame"] for entry in entries], "occurrences": len(entries), "mean_box_iou": sum(ious) / len(ious) if ious else None, "detector_queries": sorted({tuple(entry["detector_queries"]) for entry in entries if isinstance(entry.get("detector_queries"), list)})}
        duplicate_summary.append(summary)
        if len(entries) >= minimum_duplicate_frames:
            recommendations.append({"code": "DETECTOR_CROSS_CLASS_DUPLICATE_BOXES", "priority": 63, "target": "/".join(classes), "observed": {"occurrences": len(entries), "frames": summary["frames"], "mean_box_iou": summary["mean_box_iou"]}, "threshold": {"minimum_duplicate_frames": minimum_duplicate_frames}, "action": "Review class taxonomy, aliases, and combined versus per-class query policy before using these boxes to seed or judge segmentation."})
    for item in agreement.get("recommendations", []):
        if isinstance(item, dict):
            recommendations.append({**item, "source": "detector_segmentation_agreement"})
    recommendations.sort(key=lambda item: (-item.get("priority", 0), item.get("frame", ""), item.get("target", ""), item.get("code", "")))
    return {"version": 1, "profile": name, "frame_count": len(review_frames), "minimum_focus_coverage": minimum_focus_coverage, "minimum_duplicate_frames": minimum_duplicate_frames, "pipeline": {"automatic_proposals_used": pipeline.get("automatic_proposals_used") is True, "source": pipeline.get("source")}, "classes": summaries, "duplicate_box_pairs": duplicate_summary, "recommendations": recommendations}


def main():
    parser = argparse.ArgumentParser(description="Create review-only joined Grounding DINO/SAM2 video evidence audit.")
    parser.add_argument("trace", type=pathlib.Path)
    parser.add_argument("review", type=pathlib.Path)
    parser.add_argument("agreement", type=pathlib.Path)
    parser.add_argument("pipeline", type=pathlib.Path)
    parser.add_argument("output", type=pathlib.Path)
    parser.add_argument("--profile", required=True, type=pathlib.Path)
    parser.add_argument("--minimum-focus-coverage", type=float, default=.001)
    parser.add_argument("--minimum-duplicate-frames", type=int, default=2)
    arguments = parser.parse_args()
    if any(not path.is_file() for path in (arguments.trace, arguments.review, arguments.agreement, arguments.pipeline, arguments.profile)):
        parser.error("trace, review, agreement, pipeline, and profile must exist")
    if arguments.output.exists(): parser.error(f"refusing to overwrite existing output: {arguments.output}")
    try:
        result = audit(json.loads(arguments.trace.read_text(encoding="utf-8")), json.loads(arguments.review.read_text(encoding="utf-8")), json.loads(arguments.agreement.read_text(encoding="utf-8")), json.loads(arguments.pipeline.read_text(encoding="utf-8")), load_profile(arguments.profile), arguments.minimum_focus_coverage, arguments.minimum_duplicate_frames)
    except (OSError, ValueError, json.JSONDecodeError) as error:
        parser.error(str(error))
    arguments.output.parent.mkdir(parents=True, exist_ok=True)
    arguments.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {arguments.output} ({len(result['recommendations'])} review recommendation(s))")


if __name__ == "__main__":
    main()
