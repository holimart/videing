#!/usr/bin/env python3
"""Validate SAM 2 video-review provenance and focus continuity."""
import argparse
import importlib.util
import json
import pathlib
import sys


ROOT = pathlib.Path(__file__).resolve().parents[1]


def load_image_review_validator():
    spec = importlib.util.spec_from_file_location("semantic_review_validator", ROOT / "scripts" / "validate-semantic-review.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def shot_boundaries(manifest, frame_count):
    boundaries = manifest.get("shot_boundaries", [])
    if not isinstance(boundaries, list):
        raise ValueError("shot_boundaries must be an array when present")
    pairs = set()
    for boundary in boundaries:
        if not isinstance(boundary, dict) or not isinstance(boundary.get("from_frame"), int) or not isinstance(boundary.get("to_frame"), int):
            raise ValueError("shot_boundaries contains an invalid frame transition")
        start, end = boundary["from_frame"], boundary["to_frame"]
        if end != start + 1 or start < 0 or end >= frame_count:
            raise ValueError("shot boundary must join adjacent in-range frames")
        pairs.add((start, end))
    return pairs


def shot_span_by_frame(frame_count, boundaries):
    result, start = {}, 0
    for index in range(1, frame_count + 1):
        if index == frame_count or (index - 1, index) in boundaries:
            for frame in range(start, index): result[frame] = (start, index - 1)
            start = index
    return result


def validate_prompt_provenance(frames, boundaries):
    """Ensure multi-shot review metadata never attributes a seed across a cut."""
    if not boundaries:
        return 1
    spans = shot_span_by_frame(len(frames), boundaries)
    prompted_shots = set()
    for frame_index, frame in enumerate(frames):
        start, end = spans[frame_index]
        for entry in frame.get("classes", []):
            if not entry.get("prompted"):
                continue
            prompt_frame, prompt_frames, all_prompt_frames = entry.get("prompt_frame"), entry.get("prompt_frames"), entry.get("all_prompt_frames")
            if not isinstance(prompt_frame, int) or not isinstance(prompt_frames, list) or not prompt_frames or not all(isinstance(value, int) for value in prompt_frames):
                raise ValueError(f"frame {frame_index}: prompted class needs integer prompt_frame and non-empty prompt_frames for bounded-shot review")
            if prompt_frame not in prompt_frames or any(value < start or value > end for value in prompt_frames):
                raise ValueError(f"frame {frame_index}: prompted class attributes a seed outside its declared shot")
            if all_prompt_frames is not None and (not isinstance(all_prompt_frames, list) or not all(isinstance(value, int) for value in all_prompt_frames) or not set(prompt_frames).issubset(all_prompt_frames)):
                raise ValueError(f"frame {frame_index}: all_prompt_frames must contain the local prompt_frames")
            prompted_shots.add((start, end))
    missing = sorted(set(spans.values()) - prompted_shots)
    if missing:
        raise ValueError("every declared shot needs reviewed prompt provenance")
    return len(set(spans.values()))


def validate_video_manifest(manifest, profile, maximum_interior_focus_dropouts):
    if not isinstance(manifest, dict) or manifest.get("profile") != profile["name"]:
        raise ValueError("video review profile does not match the selected semantic profile")
    frames = manifest.get("frames")
    if not isinstance(frames, list) or not frames:
        raise ValueError("video review needs a non-empty frames list")
    if manifest.get("source_frame_count") != len(frames):
        raise ValueError("source_frame_count must match the number of reviewed frames")
    boundaries = shot_boundaries(manifest, len(frames))
    image_validator = load_image_review_validator()
    focus_coverages = []
    for index, frame in enumerate(frames):
        if not isinstance(frame, dict) or frame.get("frame") != index:
            raise ValueError("video review frames must be ordered consecutive zero-based frame indexes")
        result = image_validator.validate_manifest(frame, profile, 0.0, 0.0)
        focus_coverages.append(result["focus_coverage"])
    visible = [index for index, coverage in enumerate(focus_coverages) if coverage > 0]
    if not visible:
        raise ValueError(f"focus class {profile['names'][profile['focus']]} is absent from every reviewed video frame")
    first_visible, last_visible = visible[0], visible[-1]
    interior_dropouts = sum(coverage == 0 for coverage in focus_coverages[first_visible:last_visible + 1])
    if interior_dropouts > maximum_interior_focus_dropouts:
        raise ValueError(f"focus class has {interior_dropouts} interior propagation dropout(s), exceeding allowed {maximum_interior_focus_dropouts}")
    return {"frames": len(frames), "first_visible_frame": first_visible, "last_visible_frame": last_visible, "interior_focus_dropouts": interior_dropouts, "shots": validate_prompt_provenance(frames, boundaries), "shot_boundaries": len(boundaries)}


def main():
    validator = load_image_review_validator()
    critic = validator.load_critic()
    parser = argparse.ArgumentParser(description="Validate a canonical SAM 2 video review before using it as reference evidence.")
    parser.add_argument("review", type=pathlib.Path)
    parser.add_argument("--profile", type=pathlib.Path, default=critic.DEFAULT_PROFILE)
    parser.add_argument("--maximum-interior-focus-dropouts", type=int, default=0)
    arguments = parser.parse_args()
    if not arguments.review.is_file():
        parser.error(f"review does not exist: {arguments.review}")
    if arguments.maximum_interior_focus_dropouts < 0:
        parser.error("maximum interior focus dropouts must be non-negative")
    try:
        profile = critic.load_profile(arguments.profile)
        result = validate_video_manifest(json.loads(arguments.review.read_text(encoding="utf-8")), profile, arguments.maximum_interior_focus_dropouts)
    except (OSError, ValueError, json.JSONDecodeError) as error:
        parser.error(str(error))
    print(f"PASS semantic video review: {result['frames']} frames, {result['shots']} shot(s), focus visible {result['first_visible_frame']}–{result['last_visible_frame']}, {result['interior_focus_dropouts']} interior dropout(s).")


if __name__ == "__main__":
    try:
        main()
    except ValueError as error:
        print(f"semantic video review validation failed: {error}", file=sys.stderr)
        sys.exit(1)
