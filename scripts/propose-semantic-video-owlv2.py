#!/usr/bin/env python3
"""Trace review-required OWLv2 proposals through a local frame sequence.

The trace preserves the same schema as the Grounding DINO video evidence so
downstream review tools can compare detector stability without treating either
detector as canonical segmentation or an automatic renderer control.
"""
import argparse
import importlib.util
import json
import pathlib


ROOT = pathlib.Path(__file__).resolve().parents[1]


def load_module(stem):
    path = ROOT / "scripts" / stem
    spec = importlib.util.spec_from_file_location(path.stem.replace("-", "_"), path)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


def main():
    owl = load_module("propose-semantic-prompts-owlv2.py")
    grounding = owl.grounding_adapter()
    video = load_module("propose-semantic-video-grounding-dino.py")
    parser = argparse.ArgumentParser(description="Trace local OWLv2 profile proposals through PNG/JPEG video frames.")
    parser.add_argument("frames_directory", type=pathlib.Path); parser.add_argument("output", type=pathlib.Path)
    parser.add_argument("--profile", type=pathlib.Path, default=ROOT / "configs/semantic-profiles/scene-composition.json")
    parser.add_argument("--model-directory", required=True, type=pathlib.Path); parser.add_argument("--threshold", type=float, default=.10); parser.add_argument("--device", default="cuda")
    arguments = parser.parse_args()
    if not arguments.frames_directory.is_dir() or not arguments.profile.is_file(): parser.error("frames_directory and profile must exist")
    if arguments.output.exists(): parser.error(f"refusing to overwrite existing output: {arguments.output}")
    if not 0 <= arguments.threshold <= 1: parser.error("threshold must be from zero to one")
    try:
        profile = grounding.load_profile(arguments.profile)
        frames = video.source_frames(arguments.frames_directory)
        from PIL import Image
        with Image.open(frames[0]) as image: width, height = image.size
        detector = owl.load_detector(arguments.model_directory, arguments.device)
        traces = []
        for index, frame in enumerate(frames):
            with Image.open(frame) as image:
                if image.size != (width, height): raise ValueError(f"{frame}: dimensions differ from the first frame")
            proposal = grounding.prompt_manifest(profile, owl.detect_with_detector(frame, profile, arguments.threshold, arguments.device, detector), index, source="OWLv2 local open-vocabulary proposal; review every box before SAM2")
            traces.append({"frame": index, "source_frame": str(frame), "classes": proposal["classes"], "detector_review": proposal["detector_review"]})
        names = [name for offset, name in enumerate(profile["names"]) if offset != profile["background"]]
        transitions = [{"from_frame": traces[index - 1]["frame"], "to_frame": trace["frame"], "classes": video.transition_metrics(traces[index - 1]["classes"], trace["classes"], names, width, height)} for index, trace in enumerate(traces) if index]
    except (ImportError, OSError, RuntimeError, ValueError, json.JSONDecodeError) as error:
        parser.error(str(error))
    result = {"source": "OWLv2 local video proposal trace; review boxes before SAM2 or renderer decisions", "profile": profile["name"], "dimensions": {"width": width, "height": height}, "provenance": {"frames_directory": str(arguments.frames_directory), "model_directory": str(arguments.model_directory), "threshold": arguments.threshold, "device": arguments.device, "detector": "OWLv2", "query_template": profile.get("detector_review", {}).get("owlv2_query_template", "{query}"), "local_files_only": True}, "detector_evidence": video.detector_evidence(profile, traces), "frames": traces, "transitions": transitions}
    arguments.output.parent.mkdir(parents=True, exist_ok=True); arguments.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(traces)} review-required OWLv2 video proposal frames: {arguments.output}")


if __name__ == "__main__": main()
