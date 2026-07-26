#!/usr/bin/env python3
"""Trace profile-class Grounding DINO proposals through a local frame sequence.

This is review evidence, not canonical segmentation. It loads the local detector
once, records one best box per declared class/frame, and reports coarse temporal
box continuity before a user invests in SAM2 propagation or scene repair.
"""
import argparse
import importlib.util
import json
import pathlib


ROOT = pathlib.Path(__file__).resolve().parents[1]
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg"}


def load_adapter():
    spec = importlib.util.spec_from_file_location("grounding_prompts", ROOT / "scripts" / "propose-semantic-prompts-grounding-dino.py")
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


def source_frames(directory):
    frames = sorted(path for path in directory.iterdir() if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS)
    if not frames:
        raise ValueError(f"{directory}: no PNG/JPEG frames found")
    return frames


def box_iou(first, second):
    left, top = max(first[0], second[0]), max(first[1], second[1])
    right, bottom = min(first[2], second[2]), min(first[3], second[3])
    overlap = max(0.0, right - left) * max(0.0, bottom - top)
    first_area = max(0.0, first[2] - first[0]) * max(0.0, first[3] - first[1])
    second_area = max(0.0, second[2] - second[0]) * max(0.0, second[3] - second[1])
    union = first_area + second_area - overlap
    return overlap / union if union else None


def transition_metrics(before, after, names, width, height):
    diagonal = max(1.0, ((width - 1) ** 2 + (height - 1) ** 2) ** .5)
    previous = {entry["name"]: entry for entry in before}
    current = {entry["name"]: entry for entry in after}
    rows = []
    for name in names:
        left, right = previous.get(name), current.get(name)
        if left is None or right is None:
            rows.append({"class": name, "box_iou": None, "centroid_step": None, "area_ratio": None, "detected_before": left is not None, "detected_after": right is not None})
            continue
        first, second = left["box"], right["box"]
        first_center = ((first[0] + first[2]) / 2, (first[1] + first[3]) / 2)
        second_center = ((second[0] + second[2]) / 2, (second[1] + second[3]) / 2)
        first_area = (first[2] - first[0]) * (first[3] - first[1])
        second_area = (second[2] - second[0]) * (second[3] - second[1])
        rows.append({"class": name, "box_iou": box_iou(first, second), "centroid_step": ((first_center[0] - second_center[0]) ** 2 + (first_center[1] - second_center[1]) ** 2) ** .5 / diagonal, "area_ratio": second_area / first_area if first_area > 0 else None, "detected_before": True, "detected_after": True})
    return rows


def evidence_dropout_runs(frames, expected_classes):
    """Group consecutive weak/missing detector evidence without inferring absence."""
    runs = []
    for name in expected_classes:
        start = None
        for index, frame in enumerate(frames):
            evidence = next((item for item in frame.get("detector_review", {}).get("evidence", []) if item.get("name") == name), None)
            weak = evidence is None or not evidence.get("meets_minimum_score", False)
            if weak and start is None:
                start = index
            if start is not None and (not weak or index + 1 == len(frames)):
                end = index - 1 if not weak else index
                runs.append({"class": name, "from_frame": frames[start]["frame"], "to_frame": frames[end]["frame"], "frame_count": end - start + 1})
                start = None
    return sorted(runs, key=lambda item: (-item["frame_count"], item["class"], item["from_frame"]))


def detector_evidence(profile, traces):
    review = profile["detector_review"]
    return {"expected_classes": review["expected_classes"], "minimum_score": review["minimum_score"],
            "query_mode": review["query_mode"], "query_aliases": review["query_aliases"],
            "duplicate_box_iou": review["duplicate_box_iou"],
            "weak_or_missing_runs": evidence_dropout_runs(traces, review["expected_classes"]),
            "action": "Sustained weak or missing detector evidence is an annotation/video-review signal, not proof that a scene class disappeared."}


def main():
    adapter = load_adapter()
    parser = argparse.ArgumentParser(description="Trace local Grounding DINO profile proposals through PNG/JPEG video frames.")
    parser.add_argument("frames_directory", type=pathlib.Path)
    parser.add_argument("output", type=pathlib.Path)
    parser.add_argument("--profile", type=pathlib.Path, default=ROOT / "configs/semantic-profiles/scene-composition.json")
    parser.add_argument("--model-directory", required=True, type=pathlib.Path)
    parser.add_argument("--threshold", type=float, default=.35)
    parser.add_argument("--text-threshold", type=float, default=.25)
    parser.add_argument("--device", default="cuda")
    arguments = parser.parse_args()
    if not arguments.frames_directory.is_dir() or not arguments.profile.is_file(): parser.error("frames_directory and profile must exist")
    if arguments.output.exists(): parser.error(f"refusing to overwrite existing output: {arguments.output}")
    if not 0 <= arguments.threshold <= 1 or not 0 <= arguments.text_threshold <= 1: parser.error("thresholds must be from zero to one")
    try:
        profile = adapter.load_profile(arguments.profile)
        frames = source_frames(arguments.frames_directory)
        from PIL import Image
        with Image.open(frames[0]) as image: width, height = image.size
        detector = adapter.load_detector(arguments.model_directory, arguments.device)
        traces = []
        for index, frame in enumerate(frames):
            with Image.open(frame) as image:
                if image.size != (width, height): raise ValueError(f"{frame}: dimensions differ from the first frame")
            proposal = adapter.prompt_manifest(profile, adapter.detect_with_detector(frame, profile, arguments.threshold, arguments.text_threshold, arguments.device, detector), index)
            traces.append({"frame": index, "source_frame": str(frame), "classes": proposal["classes"], "detector_review": proposal["detector_review"]})
        transitions = [{"from_frame": traces[index - 1]["frame"], "to_frame": trace["frame"], "classes": transition_metrics(traces[index - 1]["classes"], trace["classes"], [name for offset, name in enumerate(profile["names"]) if offset != profile["background"]], width, height)} for index, trace in enumerate(traces) if index]
    except (ImportError, OSError, RuntimeError, ValueError, json.JSONDecodeError) as error:
        parser.error(str(error))
    result = {"source": "Grounding DINO local video proposal trace; review boxes before SAM2 or renderer decisions", "profile": profile["name"], "dimensions": {"width": width, "height": height}, "provenance": {"frames_directory": str(arguments.frames_directory), "model_directory": str(arguments.model_directory), "threshold": arguments.threshold, "text_threshold": arguments.text_threshold, "device": arguments.device, "local_files_only": True}, "detector_evidence": detector_evidence(profile, traces), "frames": traces, "transitions": transitions}
    arguments.output.parent.mkdir(parents=True, exist_ok=True)
    arguments.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(traces)} review-required Grounding DINO video proposal frames: {arguments.output}")


if __name__ == "__main__":
    main()
