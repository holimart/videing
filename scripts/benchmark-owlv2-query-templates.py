#!/usr/bin/env python3
"""Benchmark OWLv2 query wording as review evidence across a local image set."""
import argparse
import copy
import importlib.util
import json
import pathlib


ROOT = pathlib.Path(__file__).resolve().parents[1]
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg"}


def load_adapter():
    spec = importlib.util.spec_from_file_location("owlv2_prompts", ROOT / "scripts" / "propose-semantic-prompts-owlv2.py")
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


def images(source):
    if source.is_file(): return [source]
    if source.is_dir():
        result = sorted(path for path in source.iterdir() if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS)
        if result: return result
    raise ValueError(f"{source}: expected an image or a directory containing PNG/JPEG images")


def summarize(template, expected_classes, minimum_score, per_image):
    scores = {name: [] for name in expected_classes}
    for detections in per_image:
        best = {entry["name"]: entry["score"] for entry in detections}
        for name in expected_classes: scores[name].append(float(best.get(name, 0)))
    class_summary = [{"name": name, "mean_score": sum(values) / len(values) if values else 0, "above_minimum_frames": sum(value >= minimum_score for value in values), "frame_count": len(values)} for name, values in scores.items()]
    coverage = sum(item["above_minimum_frames"] for item in class_summary)
    return {"template": template, "expected_class_summary": class_summary, "coverage": coverage, "mean_expected_score": sum(item["mean_score"] for item in class_summary) / len(class_summary) if class_summary else 0}


def rank(summaries):
    return sorted(summaries, key=lambda item: (-item["coverage"], -item["mean_expected_score"], item["template"]))


def main():
    adapter = load_adapter(); grounding = adapter.grounding_adapter()
    parser = argparse.ArgumentParser(description="Benchmark local OWLv2 query templates across profile-declared expected classes.")
    parser.add_argument("images", type=pathlib.Path); parser.add_argument("output", type=pathlib.Path)
    parser.add_argument("--profile", type=pathlib.Path, default=ROOT / "configs/semantic-profiles/scene-composition.json")
    parser.add_argument("--model-directory", required=True, type=pathlib.Path); parser.add_argument("--threshold", type=float, default=.10); parser.add_argument("--device", default="cuda")
    parser.add_argument("--template", action="append", dest="templates", help="model query template containing {query}; repeat to benchmark multiple templates")
    arguments = parser.parse_args()
    if not arguments.profile.is_file(): parser.error("profile must exist")
    if arguments.output.exists(): parser.error(f"refusing to overwrite existing output: {arguments.output}")
    if not 0 <= arguments.threshold <= 1: parser.error("threshold must be from zero to one")
    templates = arguments.templates or ["{query}", "a photo of {query}"]
    try:
        if len(set(templates)) != len(templates): raise ValueError("query templates must be unique")
        profile = grounding.load_profile(arguments.profile); source_images = images(arguments.images)
        expected = profile["detector_review"]["expected_classes"]; minimum_score = profile["detector_review"]["minimum_score"]
        detector = adapter.load_detector(arguments.model_directory, arguments.device)
        summaries = []
        for template in templates:
            # Validate early, including before expensive model inference.
            adapter.format_queries({"example": "example"}, template)
            templated_profile = copy.deepcopy(profile); templated_profile.setdefault("detector_review", {})["owlv2_query_template"] = template
            results = [adapter.detect_with_detector(image, templated_profile, arguments.threshold, arguments.device, detector) for image in source_images]
            summaries.append(summarize(template, expected, minimum_score, results))
    except (OSError, ValueError, RuntimeError, json.JSONDecodeError) as error:
        parser.error(str(error))
    ranked = rank(summaries)
    result = {"source": "OWLv2 query-template benchmark; review recommendation before editing profile", "profile": profile["name"], "images": [str(path) for path in source_images], "provenance": {"model_directory": str(arguments.model_directory), "threshold": arguments.threshold, "device": arguments.device, "local_files_only": True}, "minimum_score": minimum_score, "ranking": ranked, "recommended_template": ranked[0]["template"], "action": "This ranking is detector evidence only. Review representative boxes and semantic masks before changing a profile query template or using detections as SAM2 prompts."}
    arguments.output.parent.mkdir(parents=True, exist_ok=True); arguments.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote OWLv2 query-template benchmark: {arguments.output}")


if __name__ == "__main__": main()
