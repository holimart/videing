#!/usr/bin/env python3
"""Select temporally stable, two-detector consensus boxes for SAM2 review."""
import argparse
import importlib.util
import json
import pathlib


ROOT = pathlib.Path(__file__).resolve().parents[1]


def load_module(name):
    path = ROOT / "scripts" / name
    spec = importlib.util.spec_from_file_location(path.stem.replace("-", "_"), path)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


def load_profile(path):
    adapter = load_module("propose-semantic-prompts-grounding-dino.py")
    return adapter.load_profile(path)


def candidates(first_trace, second_trace, minimum_box_iou):
    """Return per-class/frame midpoint boxes where independent detectors agree."""
    if first_trace.get("profile") != second_trace.get("profile"): raise ValueError("traces have different profiles")
    first_frames = {frame["frame"]: frame for frame in first_trace.get("frames", [])}
    second_frames = {frame["frame"]: frame for frame in second_trace.get("frames", [])}
    if not first_frames or set(first_frames) != set(second_frames): raise ValueError("traces need matching non-empty frame indexes")
    consensus = load_module("propose-consensus-sam2-prompts.py")
    result = []
    for frame in sorted(first_frames):
        first = {entry["name"]: entry for entry in first_frames[frame].get("classes", [])}
        second = {entry["name"]: entry for entry in second_frames[frame].get("classes", [])}
        for name in sorted(set(first) & set(second)):
            overlap = consensus.box_iou(first[name]["box"], second[name]["box"])
            if overlap >= minimum_box_iou:
                result.append({"name": name, "frame": frame, "box": [(a + b) / 2 for a, b in zip(first[name]["box"], second[name]["box"])], "detector_score": min(first[name].get("detector_score", 0), second[name].get("detector_score", 0)), "detector_consensus": {"box_iou": round(overlap, 6), "first_detector_query": first[name].get("detector_query"), "second_detector_query": second[name].get("detector_query")}})
    return result


def select_stable(candidates, shot_boundary_to_frames=None):
    """Pick one candidate/class, prioritizing adjacent consensus-box stability."""
    consensus = load_module("propose-consensus-sam2-prompts.py")
    shot_boundary_to_frames = set(shot_boundary_to_frames or [])
    selected = []
    for name in sorted({candidate["name"] for candidate in candidates}):
        class_candidates = [candidate for candidate in candidates if candidate["name"] == name]
        spans = {}
        for candidate in class_candidates:
            span = sum(candidate["frame"] >= boundary for boundary in shot_boundary_to_frames)
            spans.setdefault(span, []).append(candidate)
        for span, group in sorted(spans.items()):
            for candidate in group:
                neighbors = [other for other in group if abs(other["frame"] - candidate["frame"]) == 1]
                candidate["detector_consensus"]["shot_span"] = span
                candidate["detector_consensus"]["adjacent_temporal_support"] = len(neighbors)
                candidate["detector_consensus"]["adjacent_temporal_box_consistency"] = round(sum(consensus.box_iou(candidate["box"], other["box"]) for other in neighbors) / len(neighbors), 6) if neighbors else None
            selected.append(max(group, key=lambda item: (item["detector_consensus"]["adjacent_temporal_support"], (item["detector_consensus"]["adjacent_temporal_box_consistency"] if item["detector_consensus"]["adjacent_temporal_box_consistency"] is not None else -1), item["detector_score"], -item["frame"])))
    return selected


def manifest(profile, first_trace, second_trace, minimum_box_iou, accepted, shot_boundaries=None):
    return {"source": "Two-detector temporal consensus proposal; review every box before SAM2", "profile": profile, "provenance": {"first_trace": str(first_trace), "second_trace": str(second_trace), "minimum_box_iou": minimum_box_iou, "shot_boundaries": str(shot_boundaries) if shot_boundaries else None, "review_required": True}, "classes": accepted, "detector_consensus": {}, "action": "These are only stable agreeing detector boxes. Review every frame-indexed prompt before SAM2 video propagation; no canonical mask or renderer change follows automatically."}


def apply_profile_order(accepted, profile):
    for entry in accepted:
        entry["z_order"] = profile["names"].index(entry["name"])
    return accepted


def shot_seed_coverage(frame_indexes, accepted, shot_boundary_to_frames=None, expected_classes=None):
    """Report whether every reviewed shot has at least one candidate seed."""
    boundaries = set(shot_boundary_to_frames or [])
    spans, current = [], []
    for frame in sorted(frame_indexes):
        if current and frame in boundaries:
            spans.append(current); current = []
        current.append(frame)
    if current: spans.append(current)
    result = []
    for index, span in enumerate(spans):
        prompts = [entry for entry in accepted if entry["frame"] in span]
        classes = sorted({entry["name"] for entry in prompts})
        missing = sorted(set(expected_classes or []) - set(classes))
        result.append({"shot_span": index, "from_frame": span[0], "to_frame": span[-1], "prompt_count": len(prompts), "classes": classes, "seeded": bool(prompts), "unseeded_expected_classes": missing})
    return result


def main():
    parser = argparse.ArgumentParser(description="Create review-required video SAM2 prompts from two temporally stable detector traces.")
    parser.add_argument("first_trace", type=pathlib.Path); parser.add_argument("second_trace", type=pathlib.Path); parser.add_argument("output", type=pathlib.Path)
    parser.add_argument("--profile", type=pathlib.Path, default=ROOT / "configs/semantic-profiles/scene-composition.json"); parser.add_argument("--minimum-box-iou", type=float, default=.5); parser.add_argument("--shot-boundaries", type=pathlib.Path, help="optional review-required output from detect-video-shot-boundaries.py")
    arguments = parser.parse_args()
    if not arguments.first_trace.is_file() or not arguments.second_trace.is_file() or not arguments.profile.is_file() or (arguments.shot_boundaries is not None and not arguments.shot_boundaries.is_file()): parser.error("both traces, profile, and optional shot boundaries must exist")
    if arguments.output.exists(): parser.error(f"refusing to overwrite existing output: {arguments.output}")
    if not 0 <= arguments.minimum_box_iou <= 1: parser.error("minimum box IoU must be from zero to one")
    try:
        profile = load_profile(arguments.profile)
        first = json.loads(arguments.first_trace.read_text(encoding="utf-8")); second = json.loads(arguments.second_trace.read_text(encoding="utf-8"))
        if first.get("profile") != profile["name"] or second.get("profile") != profile["name"]: raise ValueError("both trace profiles must match selected profile")
        boundaries = json.loads(arguments.shot_boundaries.read_text(encoding="utf-8")) if arguments.shot_boundaries else {}
        boundary_to_frames = []
        for item in boundaries.get("boundaries", []):
            if not isinstance(item.get("to_frame"), int): raise ValueError("shot boundaries need integer to_frame values")
            boundary_to_frames.append(item["to_frame"])
        accepted = apply_profile_order(select_stable(candidates(first, second, arguments.minimum_box_iou), boundary_to_frames), profile)
    except (OSError, ValueError, json.JSONDecodeError) as error: parser.error(str(error))
    result = manifest(first["profile"], arguments.first_trace, arguments.second_trace, arguments.minimum_box_iou, accepted, arguments.shot_boundaries)
    result["detector_consensus"]["seed_policy"] = "one_temporally_stable agreeing box per class per reviewed shot span"
    coverage = shot_seed_coverage([frame["frame"] for frame in first["frames"]], accepted, boundary_to_frames, profile["detector_review"]["expected_classes"])
    result["detector_consensus"]["shot_seed_coverage"] = coverage
    result["detector_consensus"]["unseeded_shot_spans"] = [item for item in coverage if not item["seeded"]]
    arguments.output.parent.mkdir(parents=True, exist_ok=True); arguments.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(accepted)} review-required consensus video SAM2 prompt proposals: {arguments.output}")


if __name__ == "__main__": main()
