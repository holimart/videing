#!/usr/bin/env python3
"""Create review-required SAM2 prompts only from agreeing detector proposals."""
import argparse
import importlib.util
import json
import pathlib


ROOT = pathlib.Path(__file__).resolve().parents[1]


def load_adapter():
    spec = importlib.util.spec_from_file_location("grounding_prompts", ROOT / "scripts" / "propose-semantic-prompts-grounding-dino.py")
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


def box_iou(first, second):
    left, top, right, bottom = max(first[0], second[0]), max(first[1], second[1]), min(first[2], second[2]), min(first[3], second[3])
    overlap = max(0, right - left) * max(0, bottom - top)
    first_area = max(0, first[2] - first[0]) * max(0, first[3] - first[1])
    second_area = max(0, second[2] - second[0]) * max(0, second[3] - second[1])
    union = first_area + second_area - overlap
    return overlap / union if union else 0


def consensus_candidates(first, second, minimum_box_iou):
    """Return midpoint boxes only for classes present in both proposal manifests."""
    first_classes = {entry["name"]: entry for entry in first.get("classes", [])}
    second_classes = {entry["name"]: entry for entry in second.get("classes", [])}
    candidates, rejected = [], []
    for name in sorted(set(first_classes) | set(second_classes)):
        left, right = first_classes.get(name), second_classes.get(name)
        if left is None or right is None:
            rejected.append({"name": name, "reason": "missing_from_one_detector"}); continue
        overlap = box_iou(left["box"], right["box"])
        if overlap < minimum_box_iou:
            rejected.append({"name": name, "reason": "box_iou_below_threshold", "box_iou": round(overlap, 6)}); continue
        candidates.append({"name": name, "box": [(float(a) + float(b)) / 2 for a, b in zip(left["box"], right["box"])], "score": min(float(left.get("detector_score", 0)), float(right.get("detector_score", 0))), "detector_query": left.get("detector_query"), "consensus": {"box_iou": round(overlap, 6), "first_detector_query": left.get("detector_query"), "second_detector_query": right.get("detector_query"), "first_detector_score": left.get("detector_score"), "second_detector_score": right.get("detector_score"), "box_fusion": "coordinate_midpoint"}})
    return candidates, rejected


def main():
    adapter = load_adapter()
    parser = argparse.ArgumentParser(description="Propose review-required SAM2 boxes from two agreeing detector proposals.")
    parser.add_argument("first_proposal", type=pathlib.Path); parser.add_argument("second_proposal", type=pathlib.Path); parser.add_argument("output", type=pathlib.Path)
    parser.add_argument("--profile", type=pathlib.Path, default=ROOT / "configs/semantic-profiles/scene-composition.json")
    parser.add_argument("--minimum-box-iou", type=float, default=.5)
    arguments = parser.parse_args()
    if not arguments.first_proposal.is_file() or not arguments.second_proposal.is_file() or not arguments.profile.is_file(): parser.error("both proposals and profile must exist")
    if arguments.output.exists(): parser.error(f"refusing to overwrite existing output: {arguments.output}")
    if not 0 <= arguments.minimum_box_iou <= 1: parser.error("minimum box IoU must be from zero to one")
    try:
        profile = adapter.load_profile(arguments.profile)
        first = json.loads(arguments.first_proposal.read_text(encoding="utf-8")); second = json.loads(arguments.second_proposal.read_text(encoding="utf-8"))
        if first.get("profile") != profile["name"] or second.get("profile") != profile["name"]: raise ValueError("both proposal profiles must match selected profile")
        first_frames = {entry.get("frame", 0) for entry in first.get("classes", [])}; second_frames = {entry.get("frame", 0) for entry in second.get("classes", [])}
        if len(first_frames) > 1 or len(second_frames) > 1 or first_frames != second_frames: raise ValueError("proposal classes must share one matching frame index")
        frame = next(iter(first_frames), 0)
        candidates, rejected = consensus_candidates(first, second, arguments.minimum_box_iou)
        result = adapter.prompt_manifest(profile, candidates, frame, {"first_proposal": str(arguments.first_proposal), "second_proposal": str(arguments.second_proposal), "minimum_box_iou": arguments.minimum_box_iou, "review_required": True}, source="Two-detector consensus proposal; review every fused box before SAM2")
        consensus = {item["name"]: item["consensus"] for item in candidates}
        for entry in result["classes"]: entry["detector_consensus"] = consensus[entry["name"]]
        result["detector_consensus"] = {"accepted_classes": [item["name"] for item in candidates], "rejected_classes": rejected, "action": "Consensus boxes are annotation accelerators only. Review each fused box before SAM2; agreement does not create a canonical mask or authorize a renderer change."}
    except (OSError, ValueError, RuntimeError, json.JSONDecodeError) as error:
        parser.error(str(error))
    arguments.output.parent.mkdir(parents=True, exist_ok=True); arguments.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote review-required consensus SAM2 prompt proposals: {arguments.output}")


if __name__ == "__main__": main()
