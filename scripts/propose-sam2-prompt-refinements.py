#!/usr/bin/env python3
"""Create review-required SAM2 prompt candidates from model-evidence disagreement."""
import argparse
import importlib.util
import json
import pathlib


ROOT = pathlib.Path(__file__).resolve().parents[1]


def box_iou(first, second):
    left, top = max(first[0], second[0]), max(first[1], second[1])
    right, bottom = min(first[2], second[2]), min(first[3], second[3])
    intersection = max(0, right - left) * max(0, bottom - top)
    first_area = max(0, first[2] - first[0]) * max(0, first[3] - first[1])
    second_area = max(0, second[2] - second[0]) * max(0, second[3] - second[1])
    union = first_area + second_area - intersection
    return intersection / union if union else 0.0


def load_profile(path):
    spec = importlib.util.spec_from_file_location("semantic_critic", ROOT / "scripts" / "compare-semantic-reference.py")
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module.load_profile(path)


def refine(base, trace, agreement_plan, profile):
    """Add missing detector boxes per class/frame; never overwrite reviewed prompts.

    A class can legitimately need a later prompt after occlusion, reveal, or a
    cut.  SAM2's video adapter accepts repeated classes at distinct frames, so
    deduplicate only the exact class/frame seed rather than suppressing a useful
    correction because an earlier reviewed prompt exists.
    """
    if not isinstance(base, dict) or not isinstance(base.get("classes"), list):
        raise ValueError("base prompts need a classes list")
    if trace.get("profile") != profile["name"] or agreement_plan.get("profile") != profile["name"]:
        raise ValueError("trace, agreement plan, and selected profile must match")
    detector_name = trace.get("provenance", {}).get("detector")
    if not isinstance(detector_name, str) or not detector_name:
        detector_name = str(trace.get("source", "detector")).split(" local ", 1)[0] or "detector"
    classes = [dict(entry) for entry in base["classes"]]
    existing = {(entry.get("name"), entry.get("frame", 0)) for entry in classes if isinstance(entry, dict) and isinstance(entry.get("name"), str) and isinstance(entry.get("frame", 0), int)}
    by_frame = {frame.get("frame"): {entry.get("name"): entry for entry in frame.get("classes", []) if isinstance(entry, dict)} for frame in trace.get("frames", []) if isinstance(frame, dict)}
    added = []
    def add_candidate(name, frame_index, reason, temporal_box_consistency=None):
        if (name, frame_index) in existing:
            return
        detector_entry = by_frame.get(frame_index, {}).get(name)
        if detector_entry is None or not isinstance(detector_entry.get("box"), list):
            return
        candidate = {"name": name, "box": detector_entry["box"], "z_order": profile["names"].index(name), "frame": frame_index, "detector_score": detector_entry.get("detector_score"), "detector_temporal_box_consistency": temporal_box_consistency, "review_reason": reason}
        classes.append(candidate); existing.add((name, frame_index)); added.append(candidate)

    recommendations = agreement_plan.get("recommendations", [])
    sustained_ranges = []
    for recommendation in recommendations:
        observed, name = recommendation.get("observed", {}), recommendation.get("target")
        if recommendation.get("code") != "DETECTOR_SEGMENTATION_SUSTAINED_VISIBILITY_DISAGREEMENT" or observed.get("detected") is not True or observed.get("segmented") is not False or name not in profile["names"]:
            continue
        start, end = observed.get("from_frame"), observed.get("to_frame")
        if not all(isinstance(value, str) and value.isdigit() for value in (start, end)):
            continue
        sustained_ranges.append((name, int(start), int(end)))
    covered = {(name, frame) for name, start, end in sustained_ranges for frame in range(start, end + 1)}
    for name, start, end in sorted(sustained_ranges):
        options = []
        for frame_index in range(start, end + 1):
            entry = by_frame.get(frame_index, {}).get(name)
            if entry is not None and isinstance(entry.get("box"), list) and (name, frame_index) not in existing:
                options.append({"frame": frame_index, "box": entry["box"], "score": float(entry["detector_score"]) if isinstance(entry.get("detector_score"), (int, float)) else float("-inf")})
        if options:
            for option in options:
                peers = [box_iou(option["box"], peer["box"]) for peer in options if peer is not option]
                option["consistency"] = sum(peers) / len(peers) if peers else 1.0
            selected = max(options, key=lambda option: (option["consistency"], option["score"], -option["frame"]))
            add_candidate(name, selected["frame"], f"{detector_name} repeatedly detected this declared class while SAM2 omitted it; this box has the strongest temporal box consistency in the sustained disagreement run. Review before rerunning SAM2.", round(selected["consistency"], 6))
    for recommendation in recommendations:
        if recommendation.get("code") != "DETECTOR_SEGMENTATION_VISIBILITY_DISAGREEMENT":
            continue
        observed, name, frame = recommendation.get("observed", {}), recommendation.get("target"), recommendation.get("frame")
        if observed.get("detected") is not True or observed.get("segmented") is not False or name not in profile["names"] or not isinstance(frame, str) or not frame.isdigit():
            continue
        frame_index = int(frame)
        if (name, frame_index) not in covered:
            add_candidate(name, frame_index, f"{detector_name} detected this declared class while SAM2 omitted it at this frame; review the box before rerunning SAM2.")
    classes.sort(key=lambda entry: (entry.get("z_order", profile["names"].index(entry.get("name")) if entry.get("name") in profile["names"] else len(profile["names"])), entry.get("name", ""), entry.get("frame", 0)))
    return {"source": "review-required SAM2 prompt refinement from detector/segmentation disagreement", "profile": profile["name"], "base_prompts": base.get("source"), "evidence": {"proposal_trace": agreement_plan.get("proposal_trace"), "agreement_plan": "provided input", "sustained_disagreement_runs": [{"class": name, "from_frame": start, "to_frame": end} for name, start, end in sorted(sustained_ranges)]}, "classes": classes, "added_review_candidates": added}


def main():
    parser = argparse.ArgumentParser(description="Propose review-required later-frame SAM2 box prompts from detector/SAM visibility disagreement.")
    parser.add_argument("base_prompts", type=pathlib.Path)
    parser.add_argument("proposal_trace", type=pathlib.Path)
    parser.add_argument("agreement_plan", type=pathlib.Path)
    parser.add_argument("output", type=pathlib.Path)
    parser.add_argument("--profile", type=pathlib.Path, default=ROOT / "configs/semantic-profiles/scene-composition.json")
    arguments = parser.parse_args()
    if any(not path.is_file() for path in (arguments.base_prompts, arguments.proposal_trace, arguments.agreement_plan, arguments.profile)):
        parser.error("base_prompts, proposal_trace, agreement_plan, and profile must exist")
    if arguments.output.exists(): parser.error(f"refusing to overwrite existing output: {arguments.output}")
    try:
        result = refine(json.loads(arguments.base_prompts.read_text(encoding="utf-8")), json.loads(arguments.proposal_trace.read_text(encoding="utf-8")), json.loads(arguments.agreement_plan.read_text(encoding="utf-8")), load_profile(arguments.profile))
    except (OSError, ValueError, json.JSONDecodeError) as error:
        parser.error(str(error))
    arguments.output.parent.mkdir(parents=True, exist_ok=True)
    arguments.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(result['added_review_candidates'])} review-required SAM2 prompt refinement candidate(s): {arguments.output}")


if __name__ == "__main__":
    main()
