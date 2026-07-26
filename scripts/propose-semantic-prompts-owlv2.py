#!/usr/bin/env python3
"""Propose review-required SAM2 boxes with a local OWLv2 checkpoint.

This is deliberately a second detector, not an automatic replacement for
Grounding DINO or reviewed masks.  It makes independent open-vocabulary
evidence available for difficult scenes while retaining the same profile and
human-review contract before SAM2 can consume a box.
"""
import argparse
import importlib.util
import json
import pathlib


ROOT = pathlib.Path(__file__).resolve().parents[1]


def grounding_adapter():
    spec = importlib.util.spec_from_file_location("grounding_prompts", ROOT / "scripts" / "propose-semantic-prompts-grounding-dino.py")
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


def build_queries(profile):
    """Return canonical query ownership, rejecting ambiguous aliases."""
    review = profile.get("detector_review", {})
    aliases = review.get("query_aliases", {})
    query_to_class = {}
    for index, name in enumerate(profile["names"]):
        if index == profile["background"]:
            continue
        for query in [name.replace("_", " "), *aliases.get(name, [])]:
            normalized = query.strip().lower()
            owner = query_to_class.get(normalized)
            if owner is not None and owner != name:
                raise ValueError(f"detector query {query!r} maps to more than one semantic class")
            query_to_class[normalized] = name
    return query_to_class


def format_queries(query_to_class, template):
    """Format model-facing natural-language queries while retaining raw aliases."""
    if not isinstance(template, str) or "{query}" not in template:
        raise ValueError("owlv2 query template must contain {query}")
    return [template.format(query=query) for query in query_to_class]


def load_detector(model_directory, device):
    if not (model_directory / "config.json").is_file():
        raise ValueError(f"{model_directory}: local model directory needs config.json")
    try:
        import torch
        from transformers import AutoModelForZeroShotObjectDetection, AutoProcessor
    except ImportError as error:
        raise RuntimeError("OWLv2 proposals require local torch, Pillow, and transformers") from error
    processor = AutoProcessor.from_pretrained(str(model_directory), local_files_only=True)
    model = AutoModelForZeroShotObjectDetection.from_pretrained(str(model_directory), local_files_only=True).to(device).eval()
    return torch, processor, model


def detect_with_detector(image_path, profile, threshold, device, detector):
    torch, processor, model = detector
    try:
        from PIL import Image
    except ImportError as error:
        raise RuntimeError("OWLv2 proposals require Pillow") from error
    query_to_class = build_queries(profile)
    queries = list(query_to_class)
    model_queries = format_queries(query_to_class, profile.get("detector_review", {}).get("owlv2_query_template", "{query}"))
    image = Image.open(image_path).convert("RGB")
    # OWLv2 uses one image with its ordered text-query list.  Labels returned
    # by post-processing are those query indexes, preserving profile aliases.
    inputs = processor(text=[model_queries], images=image, return_tensors="pt").to(device)
    with torch.no_grad():
        outputs = model(**inputs)
    target_sizes = torch.tensor([image.size[::-1]])
    result = processor.post_process_object_detection(outputs=outputs, target_sizes=target_sizes, threshold=threshold)[0]
    detections = []
    for box, score, label in zip(result["boxes"], result["scores"], result["labels"]):
        label_index = int(label)
        if not 0 <= label_index < len(queries):
            continue
        query = queries[label_index]
        detections.append({"name": query_to_class[query], "detector_query": query, "score": float(score), "box": [float(value) for value in box.tolist()]})
    return detections


def detect(image_path, model_directory, profile, threshold, device):
    return detect_with_detector(image_path, profile, threshold, device, load_detector(model_directory, device))


def main():
    parser = argparse.ArgumentParser(description="Propose profile-class SAM2 boxes using an offline OWLv2 checkpoint.")
    parser.add_argument("image", type=pathlib.Path); parser.add_argument("output", type=pathlib.Path)
    parser.add_argument("--profile", type=pathlib.Path, default=ROOT / "configs/semantic-profiles/scene-composition.json")
    parser.add_argument("--model-directory", required=True, type=pathlib.Path); parser.add_argument("--threshold", type=float, default=.10); parser.add_argument("--frame", type=int, default=0, help="source frame index when this image belongs to a video"); parser.add_argument("--device", default="cuda")
    arguments = parser.parse_args()
    if not arguments.image.is_file(): parser.error("image must exist")
    if arguments.output.exists(): parser.error(f"refusing to overwrite existing output: {arguments.output}")
    if not 0 <= arguments.threshold <= 1 or arguments.frame < 0: parser.error("threshold must be from 0 to 1 and frame must be non-negative")
    adapter = grounding_adapter()
    try:
        profile = adapter.load_profile(arguments.profile)
        detections = detect(arguments.image, arguments.model_directory, profile, arguments.threshold, arguments.device)
        result = adapter.prompt_manifest(profile, detections, arguments.frame, {"image": str(arguments.image), "model_directory": str(arguments.model_directory), "threshold": arguments.threshold, "device": arguments.device, "detector": "OWLv2", "query_template": profile.get("detector_review", {}).get("owlv2_query_template", "{query}"), "local_files_only": True}, source="OWLv2 local open-vocabulary proposal; review every box before SAM2")
    except (OSError, ValueError, RuntimeError, json.JSONDecodeError) as error:
        parser.error(str(error))
    arguments.output.parent.mkdir(parents=True, exist_ok=True); arguments.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote review-required OWLv2 SAM2 prompt proposals: {arguments.output}")


if __name__ == "__main__": main()
