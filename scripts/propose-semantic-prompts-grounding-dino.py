#!/usr/bin/env python3
"""Propose reviewed SAM2 box prompts from a local Grounding DINO checkpoint.

No checkpoint is downloaded: this is an offline bridge from open-vocabulary
detection to the repository's canonical-profile SAM2 workflow.
"""
import argparse
import importlib.util
import json
import pathlib


ROOT = pathlib.Path(__file__).resolve().parents[1]


def load_profile(path):
    spec = importlib.util.spec_from_file_location("semantic_critic", ROOT / "scripts" / "compare-semantic-reference.py")
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module.load_profile(path)


def prompt_manifest(profile, detections, frame=0, provenance=None, source="Grounding DINO local open-vocabulary proposal; review every box before SAM2"):
    """Keep only the highest-confidence box per requested class for SAM2 review."""
    entries = []
    def iou(left, right):
        x0, y0 = max(left[0], right[0]), max(left[1], right[1])
        x1, y1 = min(left[2], right[2]), min(left[3], right[3])
        overlap = max(0, x1 - x0) * max(0, y1 - y0)
        union = (left[2] - left[0]) * (left[3] - left[1]) + (right[2] - right[0]) * (right[3] - right[1]) - overlap
        return overlap / union if union > 0 else 0
    for order, name in enumerate(profile["names"]):
        if name == profile["names"][profile["background"]]:
            continue
        matches = [item for item in detections if item["name"] == name]
        if not matches:
            continue
        best = max(matches, key=lambda item: item["score"])
        if name == "other_geometry" and any(iou(best["box"], entry["box"]) >= .8 for entry in entries):
            continue
        entry = {"name": name, "box": [round(value, 2) for value in best["box"]], "z_order": order, "frame": frame, "detector_score": round(best["score"], 6)}
        if isinstance(best.get("detector_query"), str):
            entry["detector_query"] = best["detector_query"]
        entries.append(entry)
    fallback_focus = profile.get("focus", next(index for index in range(len(profile["names"])) if index != profile["background"]))
    review_contract = profile.get("detector_review", {"expected_classes": [profile["names"][fallback_focus]], "minimum_score": .35})
    evidence = []
    for name in review_contract["expected_classes"]:
        entry = next((candidate for candidate in entries if candidate["name"] == name), None)
        score = entry.get("detector_score") if entry else None
        evidence.append({"name": name, "detected": entry is not None, "detector_score": score, "meets_minimum_score": score is not None and score >= review_contract["minimum_score"]})
    missing_or_weak = [item["name"] for item in evidence if not item["meets_minimum_score"]]
    duplicate_threshold = review_contract.get("duplicate_box_iou", .85)
    duplicate_box_pairs = []
    for index, first in enumerate(entries):
        for second in entries[index + 1:]:
            overlap = iou(first["box"], second["box"])
            if overlap >= duplicate_threshold:
                duplicate_box_pairs.append({"classes": [first["name"], second["name"]], "box_iou": round(overlap, 6), "detector_queries": [first.get("detector_query"), second.get("detector_query")]})
    return {"source": source, "profile": profile["name"], "provenance": provenance or {}, "classes": entries, "detector_review": {"expected_classes": review_contract["expected_classes"], "minimum_score": review_contract["minimum_score"], "duplicate_box_iou": duplicate_threshold, "evidence": evidence, "missing_or_weak_classes": missing_or_weak, "duplicate_box_pairs": duplicate_box_pairs, "action": "Missing/weak evidence or nearly duplicate cross-class boxes are annotation-review signals, not evidence that a scene class is absent."}}


def load_detector(model_directory, device):
    if not (model_directory / "config.json").is_file():
        raise ValueError(f"{model_directory}: local model directory needs config.json")
    try:
        import torch
        from transformers import AutoModelForZeroShotObjectDetection, AutoProcessor
    except ImportError as error:
        raise RuntimeError("Grounding DINO proposals require local torch, Pillow, and transformers") from error
    processor = AutoProcessor.from_pretrained(str(model_directory), local_files_only=True)
    model = AutoModelForZeroShotObjectDetection.from_pretrained(str(model_directory), local_files_only=True).to(device).eval()
    return torch, processor, model


def detect_with_detector(image_path, profile, threshold, text_threshold, device, detector):
    torch, processor, model = detector
    try:
        from PIL import Image
    except ImportError as error:
        raise RuntimeError("Grounding DINO proposals require Pillow") from error
    review = profile.get("detector_review", {})
    aliases = review.get("query_aliases", {})
    query_mode = review.get("query_mode", "combined")
    queries_by_class = {}
    for index, name in enumerate(profile["names"]):
        if index == profile["background"]:
            continue
        queries_by_class[name] = []
        for query in [name.replace("_", " "), *aliases.get(name, [])]:
            normalized = query.strip().lower()
            if any(normalized in queries and owner != name for owner, queries in queries_by_class.items()):
                raise ValueError(f"detector query {query!r} maps to more than one semantic class")
            queries_by_class[name].append(normalized)
    image = Image.open(image_path).convert("RGB")
    batches = [(name, queries) for name, queries in queries_by_class.items()] if query_mode == "per_class" else [(None, [query for queries in queries_by_class.values() for query in queries])]
    detections = []
    for isolated_class, queries in batches:
        query_to_class = {query: isolated_class for query in queries} if isolated_class else {query: name for name, class_queries in queries_by_class.items() for query in class_queries}
        # Grounding DINO uses period-separated categories; this form is compatible
        # with both current and older Transformers processor releases.
        inputs = processor(images=image, text=". ".join(queries) + ".", return_tensors="pt").to(device)
        with torch.no_grad(): outputs = model(**inputs)
        try:
            result = processor.post_process_grounded_object_detection(outputs, inputs.input_ids, threshold=threshold, text_threshold=text_threshold, target_sizes=[image.size[::-1]])[0]
        except TypeError:
            # Transformers 4.46 calls this argument box_threshold; newer releases
            # renamed it to threshold.
            result = processor.post_process_grounded_object_detection(outputs, inputs.input_ids, box_threshold=threshold, text_threshold=text_threshold, target_sizes=[image.size[::-1]])[0]
        for box, score, label in zip(result["boxes"], result["scores"], result["labels"]):
            query = str(label).strip().lower()
            canonical_class = query_to_class.get(query)
            if canonical_class is not None:
                detections.append({"name": canonical_class, "detector_query": query, "score": float(score), "box": [float(value) for value in box.tolist()]})
    return detections


def detect(image_path, model_directory, profile, threshold, text_threshold, device):
    return detect_with_detector(image_path, profile, threshold, text_threshold, device, load_detector(model_directory, device))


def main():
    parser = argparse.ArgumentParser(description="Propose profile-class SAM2 boxes using an offline Grounding DINO checkpoint.")
    parser.add_argument("image", type=pathlib.Path); parser.add_argument("output", type=pathlib.Path)
    parser.add_argument("--profile", type=pathlib.Path, default=ROOT / "configs/semantic-profiles/scene-composition.json")
    parser.add_argument("--model-directory", required=True, type=pathlib.Path); parser.add_argument("--threshold", type=float, default=.35); parser.add_argument("--text-threshold", type=float, default=.25); parser.add_argument("--frame", type=int, default=0, help="source frame index when this image belongs to a video") ; parser.add_argument("--device", default="cuda")
    args = parser.parse_args()
    if not args.image.is_file(): parser.error("image must exist")
    if args.output.exists(): parser.error(f"refusing to overwrite existing output: {args.output}")
    if not 0 <= args.threshold <= 1 or not 0 <= args.text_threshold <= 1 or args.frame < 0: parser.error("thresholds must be from 0 to 1 and frame must be non-negative")
    try:
        profile = load_profile(args.profile)
        result = prompt_manifest(profile, detect(args.image, args.model_directory, profile, args.threshold, args.text_threshold, args.device), args.frame, {"image": str(args.image), "model_directory": str(args.model_directory), "threshold": args.threshold, "text_threshold": args.text_threshold, "device": args.device, "local_files_only": True})
    except (OSError, ValueError, RuntimeError, json.JSONDecodeError) as error: parser.error(str(error))
    args.output.parent.mkdir(parents=True, exist_ok=True); args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote review-required SAM2 prompt proposals: {args.output}")


if __name__ == "__main__": main()
