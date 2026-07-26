#!/usr/bin/env python3
"""Coordinate local Grounding DINO proposals and SAM 2 segmentation safely.

The two optional models commonly live in separate Python environments.  This
runner joins their repository adapters without importing either model itself.
It defaults to stopping after proposal generation because detector boxes must be
reviewed before they can become a canonical reference mask.
"""
import argparse
import json
import os
import pathlib
import shutil
import subprocess
import sys


ROOT = pathlib.Path(__file__).resolve().parents[1]
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg"}


def video_frames(directory):
    frames = sorted(path for path in directory.iterdir() if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS)
    if not frames:
        raise ValueError(f"{directory}: no PNG/JPEG frames found")
    return frames


def infer_mode(source, requested):
    if requested != "auto":
        return requested
    return "video" if source.is_dir() else "image"


def derived_paths(output, mode):
    """Keep proposal/pipeline records outside a video output directory.

    SAM2 rightly refuses non-empty video destinations.  Sibling records let a
    run retain provenance without weakening that guard.
    """
    if mode == "image":
        return {
            "proposals": output.with_name(f"{output.stem}.grounding-dino-proposals.json"),
            "review": output.with_suffix(".review.json"),
            "pipeline": output.with_suffix(".pipeline.json"),
            "evidence_audit": output.with_suffix(".evidence-audit.json"),
        }
    return {
        "proposals": output.parent / f"{output.name}.grounding-dino-proposals.json",
        "review": output / "sam2-video-review.json",
        "pipeline": output.parent / f"{output.name}.pipeline.json",
        "evidence_audit": output.parent / f"{output.name}.evidence-audit.json",
        "detector_trace": output.parent / f"{output.name}.grounding-dino-video-trace.json",
        "detector_agreement": output.parent / f"{output.name}.detector-segmentation-agreement",
        "shot_boundaries": output.parent / f"{output.name}.shot-boundaries.json",
    }


def executable(value, option):
    if pathlib.Path(value).is_file() or shutil.which(value):
        return value
    raise ValueError(f"{option}: executable not found: {value}")


def run(command, pythonpath=None):
    print("+", " ".join(str(part) for part in command), flush=True)
    environment = os.environ.copy()
    # Model adapters often use incompatible Python/NumPy wheels. Do not leak a
    # caller's model-specific PYTHONPATH into a second runtime; opt in per stage.
    environment.pop("PYTHONPATH", None)
    if pythonpath:
        environment["PYTHONPATH"] = pythonpath
    subprocess.run([str(part) for part in command], check=True, env=environment)


def proposal_command(arguments, source_frame, proposal_path):
    return [
        executable(arguments.dino_python, "--dino-python"),
        ROOT / "scripts" / "propose-semantic-prompts-grounding-dino.py",
        source_frame, proposal_path,
        "--profile", arguments.profile,
        "--model-directory", arguments.dino_model_directory,
        "--threshold", arguments.threshold,
        "--text-threshold", arguments.text_threshold,
        "--frame", arguments.keyframe,
        "--device", arguments.device,
    ]


def segmentation_command(arguments, mode, source, prompts):
    script = "segment-reference-with-sam2.py" if mode == "image" else "segment-video-with-sam2.py"
    command = [
        executable(arguments.sam2_python, "--sam2-python"), ROOT / "scripts" / script,
        source, prompts, arguments.output,
        "--profile", arguments.profile,
        "--model-config", arguments.sam2_model_config,
        "--checkpoint", arguments.sam2_checkpoint,
        "--device", arguments.device,
    ]
    if mode == "video" and arguments.shot_boundaries:
        command += ["--shot-boundaries", arguments.shot_boundaries]
    return command


def detector_trace_command(arguments, trace_path):
    return [executable(arguments.dino_python, "--dino-python"), ROOT / "scripts" / "propose-semantic-video-grounding-dino.py", arguments.source, trace_path, "--profile", arguments.profile, "--model-directory", arguments.dino_model_directory, "--threshold", arguments.threshold, "--text-threshold", arguments.text_threshold, "--device", arguments.device]


def shot_boundary_command(arguments, boundaries_path):
    return [sys.executable, ROOT / "scripts" / "detect-video-shot-boundaries.py", arguments.source, boundaries_path, "--minimum-histogram-distance", arguments.shot_boundary_histogram_distance]


def detector_agreement_command(arguments, paths):
    return [sys.executable, ROOT / "scripts" / "compare-detector-segmentation-video.py", paths["detector_trace"], arguments.output, paths["detector_agreement"], "--profile", arguments.profile]


def evidence_audit_command(arguments, proposal_path, paths):
    return [sys.executable, ROOT / "scripts" / "audit-model-segmentation-evidence.py", proposal_path, paths["review"], paths["pipeline"], paths["evidence_audit"], "--profile", arguments.profile]


def video_evidence_audit_command(arguments, paths):
    agreement = paths["detector_agreement"] / "detector-segmentation-review-plan.json"
    return [sys.executable, ROOT / "scripts" / "audit-model-segmentation-video-evidence.py", paths["detector_trace"], paths["review"], agreement, paths["pipeline"], paths["evidence_audit"], "--profile", arguments.profile]


def proposal_evidence_warning(path):
    """Return a concise review reminder from the detector proposal manifest."""
    data = json.loads(path.read_text(encoding="utf-8"))
    review = data.get("detector_review", {})
    names = review.get("missing_or_weak_classes", [])
    if not isinstance(names, list) or not all(isinstance(name, str) for name in names):
        return None
    messages = []
    if names:
        messages.append(f"detector evidence is missing or weak for {', '.join(names)}")
    pairs = review.get("duplicate_box_pairs", [])
    if isinstance(pairs, list):
        labels = ["/".join(pair["classes"]) for pair in pairs if isinstance(pair, dict) and isinstance(pair.get("classes"), list) and len(pair["classes"]) == 2 and all(isinstance(name, str) for name in pair["classes"])]
        if labels:
            messages.append(f"detector boxes nearly duplicate across classes: {', '.join(labels)}")
    return "REVIEW: " + "; ".join(messages) + "; inspect the source and add/reject prompts explicitly." if messages else None


def select_video_keyframe(trace, allowed_frames=None):
    """Choose the earliest frame with the strongest independent detector support.

    This selects a *proposal seed*, never an accepted mask.  Detector evidence
    is ranked by how many profile-expected classes clear their stated score,
    then by their combined score.  The stable low-frame tie break makes the
    choice reproducible and avoids silently preferring a later shot.
    """
    frames = trace.get("frames")
    if not isinstance(frames, list) or not frames:
        raise ValueError("video detector trace needs at least one frame")
    candidates = []
    for entry in frames:
        if not isinstance(entry, dict) or not isinstance(entry.get("frame"), int):
            raise ValueError("video detector trace contains an invalid frame")
        if allowed_frames is not None and entry["frame"] not in allowed_frames:
            continue
        review = entry.get("detector_review", {})
        evidence = review.get("evidence", []) if isinstance(review, dict) else []
        supported = [item for item in evidence if isinstance(item, dict) and item.get("meets_minimum_score") is True and isinstance(item.get("name"), str)]
        score_sum = sum(float(item["detector_score"]) for item in supported if isinstance(item.get("detector_score"), (int, float)))
        duplicates = review.get("duplicate_box_pairs", []) if isinstance(review, dict) else []
        candidates.append({"frame": entry["frame"], "supported_classes": sorted(item["name"] for item in supported), "supported_class_count": len(supported), "supported_score_sum": round(score_sum, 6), "duplicate_box_pair_count": len(duplicates) if isinstance(duplicates, list) else 0})
    if not candidates:
        raise ValueError("video detector trace has no frames in the requested shot")
    selected = max(candidates, key=lambda item: (item["supported_class_count"], item["supported_score_sum"], -item["duplicate_box_pair_count"], -item["frame"]))
    return {"strategy": "max_expected_class_support_then_score", "selected_frame": selected["frame"], "candidates": candidates, "selected": selected}


def read_shot_boundaries(path, frame_count):
    if path is None:
        return set()
    data = json.loads(path.read_text(encoding="utf-8"))
    boundaries = data.get("boundaries")
    if not isinstance(boundaries, list):
        raise ValueError("shot-boundaries JSON needs a boundaries array")
    pairs = set()
    for boundary in boundaries:
        if not isinstance(boundary, dict) or not isinstance(boundary.get("from_frame"), int) or not isinstance(boundary.get("to_frame"), int):
            raise ValueError("shot-boundaries JSON has an invalid frame transition")
        start, end = boundary["from_frame"], boundary["to_frame"]
        if end != start + 1 or start < 0 or end >= frame_count:
            raise ValueError("shot boundary must join adjacent in-range frames")
        pairs.add((start, end))
    return pairs


def shot_spans(frame_count, boundaries):
    spans, start = [], 0
    for index in range(1, frame_count):
        if (index - 1, index) in boundaries:
            spans.append((start, index - 1)); start = index
    return [*spans, (start, frame_count - 1)]


def select_video_keyframes(trace, frame_count, boundaries):
    """Select one independent detector seed per declared shot span."""
    selections = []
    for start, end in shot_spans(frame_count, boundaries):
        selection = select_video_keyframe(trace, set(range(start, end + 1)))
        selections.append({"start_frame": start, "end_frame": end, "selection": selection})
    return {"strategy": "per_shot_max_expected_class_support_then_score", "shot_selections": selections, "selected_frames": [item["selection"]["selected_frame"] for item in selections]}


def proposal_from_video_trace(trace, selection, trace_path=None):
    """Make the selected trace frame a normal review-required SAM2 proposal."""
    selected_frames = selection.get("selected_frames", [selection.get("selected_frame")])
    entries = []
    for selected_frame in selected_frames:
        entry = next((item for item in trace["frames"] if item.get("frame") == selected_frame), None)
        if entry is None or not isinstance(entry.get("classes"), list) or not isinstance(entry.get("detector_review"), dict):
            raise ValueError("selected video detector frame is malformed")
        entries.append(entry)
    first_review = entries[0]["detector_review"]
    missing = sorted({name for entry in entries for name in entry["detector_review"].get("missing_or_weak_classes", []) if isinstance(name, str)})
    combined_review = {**first_review, "missing_or_weak_classes": missing, "per_shot": [{"frame": entry["frame"], "detector_review": entry["detector_review"]} for entry in entries]}
    return {
        "source": "Grounding DINO local video proposal selected from full trace; review every box before SAM2",
        "profile": trace.get("profile"),
        "provenance": {**trace.get("provenance", {}), "detector_trace": str(trace_path) if trace_path else None, "keyframe_selection": selection},
        "classes": [candidate for entry in entries for candidate in entry["classes"]],
        "detector_review": combined_review,
    }


def write_pipeline_manifest(path, arguments, mode, source_frame, keyframe, prompts, auto_proposals, review_path, detector_evidence=None, evidence_audit=None, keyframe_selection=None):
    data = {
        "source": str(arguments.source),
        "mode": mode,
        "profile": str(arguments.profile),
        "keyframe": keyframe if mode == "video" else 0,
        "keyframes": keyframe_selection.get("selected_frames", [keyframe]) if mode == "video" and keyframe_selection else [keyframe if mode == "video" else 0],
        "proposal_source_frame": str(source_frame),
        "keyframe_selection": keyframe_selection,
        "prompts": str(prompts),
        "automatic_proposals_used": auto_proposals,
        "shot_boundaries": str(arguments.shot_boundaries) if mode == "video" and arguments.shot_boundaries else None,
        "automatic_shot_boundary_candidate_used": bool(getattr(arguments, "detect_shot_boundaries", False)),
        "review": str(review_path),
        "detector_evidence": detector_evidence,
        "evidence_audit": str(evidence_audit) if evidence_audit else None,
        "models": {
            "grounding_dino_directory": str(arguments.dino_model_directory) if arguments.dino_model_directory else None,
            "sam2_config": arguments.sam2_model_config,
            "sam2_checkpoint": str(arguments.sam2_checkpoint),
            "device": arguments.device,
        },
    }
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(
        description="Create reviewed SAM2 semantic masks from local Grounding DINO and SAM2 runtimes. By default, stop after proposals for human review."
    )
    parser.add_argument("source", type=pathlib.Path, help="reference image or directory of PNG/JPEG video frames")
    parser.add_argument("output", type=pathlib.Path, help="semantic PNG (image) or empty/new mask directory (video)")
    parser.add_argument("--mode", choices=("auto", "image", "video"), default="auto")
    parser.add_argument("--profile", type=pathlib.Path, required=True)
    parser.add_argument("--dino-python", help="Python executable with local Grounding DINO dependencies")
    parser.add_argument("--dino-pythonpath", help="optional isolated PYTHONPATH for the Grounding DINO runtime")
    parser.add_argument("--dino-model-directory", type=pathlib.Path)
    parser.add_argument("--threshold", type=float, default=.35)
    parser.add_argument("--text-threshold", type=float, default=.25)
    parser.add_argument("--keyframe", type=int, default=0, help="video frame to detect and prompt")
    parser.add_argument("--auto-keyframe", action="store_true", help="for a new video proposal, trace all frames and select the strongest detector-supported seed frame")
    parser.add_argument("--shot-boundaries", type=pathlib.Path, help="review-required JSON from detect-video-shot-boundaries.py; bounds SAM2 to individually prompted shots")
    parser.add_argument("--detect-shot-boundaries", action="store_true", help="with --auto-keyframe, write a review-required RGB hard-cut candidate and select one detector seed per candidate shot")
    parser.add_argument("--shot-boundary-histogram-distance", type=float, default=.30, help="hard-cut candidate threshold for --detect-shot-boundaries (0 to 1)")
    parser.add_argument("--prompts", type=pathlib.Path, help="reviewed prompt JSON; skips detector proposal")
    parser.add_argument("--proposal-output", type=pathlib.Path, help="where to write a new detector proposal JSON")
    parser.add_argument("--use-proposed-prompts", action="store_true", help="explicitly use fresh, unreviewed boxes for exploratory SAM2 segmentation")
    parser.add_argument("--trace-detector-video", action="store_true", help="after SAM2 video segmentation, trace every frame with Grounding DINO and review detector/mask agreement")
    parser.add_argument("--sam2-python", help="Python executable with local SAM2 dependencies")
    parser.add_argument("--sam2-pythonpath", help="optional isolated PYTHONPATH for the SAM2 runtime")
    parser.add_argument("--sam2-model-config", help="local SAM2 config name/path")
    parser.add_argument("--sam2-checkpoint", type=pathlib.Path, help="local SAM2 checkpoint")
    parser.add_argument("--device", default="cuda")
    arguments = parser.parse_args()

    try:
        mode = infer_mode(arguments.source, arguments.mode)
        if not arguments.source.exists() or not arguments.profile.is_file():
            raise ValueError("source and profile must exist")
        if mode == "image" and (not arguments.source.is_file() or arguments.source.suffix.lower() not in IMAGE_EXTENSIONS):
            raise ValueError("image mode requires a PNG/JPEG source file")
        if mode == "video" and not arguments.source.is_dir():
            raise ValueError("video mode requires a directory of PNG/JPEG frames")
        if arguments.trace_detector_video and mode != "video":
            raise ValueError("--trace-detector-video requires video mode")
        if arguments.auto_keyframe and mode != "video":
            raise ValueError("--auto-keyframe requires video mode")
        if arguments.detect_shot_boundaries and not arguments.auto_keyframe:
            raise ValueError("--detect-shot-boundaries requires --auto-keyframe")
        if arguments.detect_shot_boundaries and arguments.shot_boundaries is not None:
            raise ValueError("--detect-shot-boundaries and --shot-boundaries are mutually exclusive; review the candidate then pass it explicitly")
        if arguments.shot_boundaries is not None and (mode != "video" or not arguments.shot_boundaries.is_file()):
            raise ValueError("--shot-boundaries requires video mode and an existing JSON file")
        if arguments.auto_keyframe and arguments.prompts is not None:
            raise ValueError("--auto-keyframe only applies when creating a new detector proposal")
        if arguments.trace_detector_video and (not arguments.dino_python or arguments.dino_model_directory is None or not (arguments.dino_model_directory / "config.json").is_file()):
            raise ValueError("--trace-detector-video requires --dino-python and a --dino-model-directory containing config.json")
        if not 0 <= arguments.threshold <= 1 or not 0 <= arguments.text_threshold <= 1 or not 0 <= arguments.shot_boundary_histogram_distance <= 1 or arguments.keyframe < 0:
            raise ValueError("thresholds must be from 0 to 1 and keyframe must be non-negative")
        paths = derived_paths(arguments.output, mode)
        proposal_path = arguments.proposal_output or paths["proposals"]
        if arguments.prompts is not None and not arguments.prompts.is_file():
            raise ValueError("--prompts must be an existing reviewed JSON file")
        if arguments.prompts is not None and arguments.use_proposed_prompts:
            raise ValueError("--prompts and --use-proposed-prompts are mutually exclusive")
        if arguments.prompts is None and proposal_path.exists():
            raise ValueError(f"refusing to overwrite existing proposal output: {proposal_path}")
        if arguments.output.exists() or paths["pipeline"].exists():
            raise ValueError("refusing to overwrite an existing semantic output or pipeline manifest")
        if (arguments.trace_detector_video or arguments.auto_keyframe) and paths["detector_trace"].exists():
            raise ValueError("refusing to overwrite existing detector trace output")
        if arguments.detect_shot_boundaries and paths["shot_boundaries"].exists():
            raise ValueError("refusing to overwrite existing shot-boundary candidate output")
        if arguments.trace_detector_video and paths["detector_agreement"].exists():
            raise ValueError("refusing to overwrite existing detector trace or detector/segmentation agreement output")
        frames = video_frames(arguments.source) if mode == "video" else [arguments.source]
        if arguments.keyframe >= len(frames):
            raise ValueError("keyframe is outside the source frame sequence")
        source_frame = frames[arguments.keyframe]
        proposal_keyframe = arguments.keyframe
        keyframe_selection = None
        if arguments.detect_shot_boundaries:
            run(shot_boundary_command(arguments, paths["shot_boundaries"]))
            if not paths["shot_boundaries"].is_file():
                raise RuntimeError("shot-boundary detector completed without expected candidate report")
            arguments.shot_boundaries = paths["shot_boundaries"]
            print(f"Wrote review-required shot-boundary candidate: {arguments.shot_boundaries}")
        boundaries = read_shot_boundaries(arguments.shot_boundaries, len(frames)) if arguments.shot_boundaries else set()

        prompts = arguments.prompts
        auto_proposals = False
        if prompts is None:
            if not arguments.dino_python or arguments.dino_model_directory is None:
                raise ValueError("new detector proposals require --dino-python and --dino-model-directory")
            if not arguments.dino_model_directory.is_dir() or not (arguments.dino_model_directory / "config.json").is_file():
                raise ValueError("--dino-model-directory must be a local model directory containing config.json")
            if arguments.auto_keyframe:
                run(detector_trace_command(arguments, paths["detector_trace"]), arguments.dino_pythonpath)
                trace = json.loads(paths["detector_trace"].read_text(encoding="utf-8"))
                keyframe_selection = select_video_keyframes(trace, len(frames), boundaries) if boundaries else select_video_keyframe(trace)
                if arguments.shot_boundaries:
                    keyframe_selection["shot_boundary_source"] = str(arguments.shot_boundaries)
                    keyframe_selection["shot_boundary_candidate"] = bool(arguments.detect_shot_boundaries)
                selected_frames = keyframe_selection["selected_frames"] if "selected_frames" in keyframe_selection else [keyframe_selection["selected_frame"]]
                proposal_keyframe = selected_frames[0]
                if proposal_keyframe >= len(frames):
                    raise RuntimeError("detector trace selected a frame outside the source sequence")
                source_frame = frames[proposal_keyframe]
                proposal_path.write_text(json.dumps(proposal_from_video_trace(trace, keyframe_selection, paths["detector_trace"]), indent=2) + "\n", encoding="utf-8")
            else:
                run(proposal_command(arguments, source_frame, proposal_path), arguments.dino_pythonpath)
            prompts = proposal_path
            warning = proposal_evidence_warning(proposal_path)
            if warning:
                print(warning, file=sys.stderr)
            if not arguments.use_proposed_prompts:
                print(f"Wrote review-required proposal: {proposal_path}")
                print("Review/edit that JSON, then rerun with --prompts REVIEWED.json to invoke SAM2.")
                return
            auto_proposals = True
            print("WARNING: using unreviewed detector boxes for exploratory segmentation; do not accept the output as canonical without review.", file=sys.stderr)

        missing_sam2 = [name for name, value in (("--sam2-python", arguments.sam2_python), ("--sam2-model-config", arguments.sam2_model_config), ("--sam2-checkpoint", arguments.sam2_checkpoint)) if not value]
        if missing_sam2:
            raise ValueError("SAM2 segmentation requires " + ", ".join(missing_sam2))
        if not arguments.sam2_checkpoint.is_file():
            raise ValueError("--sam2-checkpoint must be an existing file")
        run(segmentation_command(arguments, mode, arguments.source, prompts), arguments.sam2_pythonpath)
        if not paths["review"].is_file():
            raise RuntimeError(f"SAM2 completed without expected review artifact: {paths['review']}")
        detector_evidence = None
        if arguments.trace_detector_video:
            if not arguments.auto_keyframe:
                run(detector_trace_command(arguments, paths["detector_trace"]), arguments.dino_pythonpath)
            run(detector_agreement_command(arguments, paths))
            agreement_plan = paths["detector_agreement"] / "detector-segmentation-review-plan.json"
            if not paths["detector_trace"].is_file() or not agreement_plan.is_file():
                raise RuntimeError("detector trace completed without expected agreement review artifacts")
            detector_evidence = {"trace": str(paths["detector_trace"]), "agreement_review": str(agreement_plan)}
        write_pipeline_manifest(paths["pipeline"], arguments, mode, source_frame, proposal_keyframe, prompts, auto_proposals, paths["review"], detector_evidence, keyframe_selection=keyframe_selection)
        if auto_proposals and mode == "image":
            run(evidence_audit_command(arguments, proposal_path, paths))
            if not paths["evidence_audit"].is_file():
                raise RuntimeError("exploratory image segmentation completed without evidence audit")
            write_pipeline_manifest(paths["pipeline"], arguments, mode, source_frame, proposal_keyframe, prompts, auto_proposals, paths["review"], detector_evidence, paths["evidence_audit"], keyframe_selection)
        if mode == "video" and detector_evidence is not None:
            run(video_evidence_audit_command(arguments, paths))
            if not paths["evidence_audit"].is_file():
                raise RuntimeError("video detector/segmentation evidence completed without evidence audit")
            write_pipeline_manifest(paths["pipeline"], arguments, mode, source_frame, proposal_keyframe, prompts, auto_proposals, paths["review"], detector_evidence, paths["evidence_audit"], keyframe_selection)
        print(f"Wrote pipeline provenance: {paths['pipeline']}")
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
