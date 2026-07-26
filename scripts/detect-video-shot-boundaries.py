#!/usr/bin/env python3
"""Detect review-required hard shot boundaries in a PNG/JPEG frame sequence.

This deliberately uses inexpensive, deterministic RGB distribution evidence so
it remains independent from semantic masks and local learned-model runtimes.
It does not alter frames, SAM2 prompts, or renderer controls: a detected cut is
an instruction to review temporal evidence and seed each shot separately.
"""
import argparse
import json
import pathlib


IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg"}


def source_frames(directory):
    frames = sorted(path for path in directory.iterdir() if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS)
    if len(frames) < 2:
        raise ValueError("frames directory needs at least two PNG/JPEG files")
    return frames


def rgb_distribution(path, bins=16):
    """Return independently normalized RGB histograms and mean luminance."""
    from PIL import Image
    with Image.open(path) as image:
        pixels = list(image.convert("RGB").getdata())
    if not pixels:
        raise ValueError(f"{path}: image has no pixels")
    counts = [[0] * bins for _ in range(3)]
    luminance = 0.0
    for red, green, blue in pixels:
        for channel, value in enumerate((red, green, blue)):
            counts[channel][min(bins - 1, value * bins // 256)] += 1
        luminance += (0.2126 * red + 0.7152 * green + 0.0722 * blue) / 255.0
    total = len(pixels)
    return {"histograms": [[value / total for value in channel] for channel in counts], "mean_luminance": luminance / total}


def transition_metrics(before, after):
    """Measure color-distribution and mean-light change on a 0..1 scale."""
    histogram_distance = sum(sum(abs(left - right) for left, right in zip(left_channel, right_channel)) / 2.0 for left_channel, right_channel in zip(before["histograms"], after["histograms"])) / 3.0
    return {"histogram_distance": histogram_distance, "luminance_difference": abs(before["mean_luminance"] - after["mean_luminance"])}


def boundary_report(frames, minimum_histogram_distance):
    features = [rgb_distribution(frame) for frame in frames]
    transitions = []
    for index in range(1, len(frames)):
        metrics = transition_metrics(features[index - 1], features[index])
        transitions.append({"from_frame": index - 1, "to_frame": index, "from_source_frame": str(frames[index - 1]), "to_source_frame": str(frames[index]), **{key: round(value, 6) for key, value in metrics.items()}, "shot_boundary": metrics["histogram_distance"] >= minimum_histogram_distance})
    boundaries = [transition for transition in transitions if transition["shot_boundary"]]
    return {"source": "Deterministic RGB-distribution shot-boundary evidence; review before resetting temporal segmentation or scene timing.", "frame_count": len(frames), "minimum_histogram_distance": minimum_histogram_distance, "transitions": transitions, "boundaries": boundaries, "recommendations": [{"code": "SHOT_BOUNDARY_DETECTED", "priority": 72, "target": f"{item['from_frame']:04d}->{item['to_frame']:04d}", "observed": {"histogram_distance": item["histogram_distance"], "luminance_difference": item["luminance_difference"]}, "threshold": minimum_histogram_distance, "action": "Review this transition as a possible shot cut; provide reviewed prompts per shot and do not interpret cross-boundary semantic motion as a continuous object/camera path."} for item in boundaries]}


def main():
    parser = argparse.ArgumentParser(description="Detect review-required RGB shot boundaries in a PNG/JPEG frame sequence.")
    parser.add_argument("frames_directory", type=pathlib.Path)
    parser.add_argument("output", type=pathlib.Path)
    parser.add_argument("--minimum-histogram-distance", type=float, default=.30)
    arguments = parser.parse_args()
    if arguments.output.exists():
        parser.error(f"refusing to overwrite existing output: {arguments.output}")
    if not 0 < arguments.minimum_histogram_distance <= 1:
        parser.error("--minimum-histogram-distance must be in (0, 1]")
    try:
        result = boundary_report(source_frames(arguments.frames_directory), arguments.minimum_histogram_distance)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    arguments.output.parent.mkdir(parents=True, exist_ok=True)
    arguments.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(result['boundaries'])} review-required shot boundary/boundaries: {arguments.output}")


if __name__ == "__main__":
    main()
