#!/usr/bin/env python3
"""Compare illumination-normalized image structure between a reference and renders.

This deliberately has no learned-model dependency: it complements semantic masks
and relative depth with stable image evidence for architectural lines, internal
material boundaries, and broad light/shadow layout.
"""
import argparse
import csv
import json
import math
import pathlib
import shutil
import subprocess


def run(arguments):
    completed = subprocess.run(arguments, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
    if completed.returncode:
        raise RuntimeError(completed.stderr.decode("utf-8", "replace").strip())
    return completed.stdout


def dimensions(path):
    width, height = run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", str(path)]).decode("ascii").strip().split(",")
    return int(width), int(height)


def rgb(path, width, height):
    result = run(["ffmpeg", "-v", "error", "-i", str(path), "-vf", f"scale={width}:{height}:flags=lanczos", "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"])
    if len(result) != width * height * 3:
        raise ValueError(f"{path}: expected {width * height * 3} RGB bytes, read {len(result)}")
    return result


def luminance(pixels):
    return [0.2126 * pixels[index] + 0.7152 * pixels[index + 1] + 0.0722 * pixels[index + 2] for index in range(0, len(pixels), 3)]


def correlation(left, right):
    if len(left) != len(right) or not left:
        raise ValueError("correlation needs equal non-empty samples")
    left_mean = sum(left) / len(left)
    right_mean = sum(right) / len(right)
    numerator = sum((a - left_mean) * (b - right_mean) for a, b in zip(left, right))
    left_energy = sum((value - left_mean) ** 2 for value in left)
    right_energy = sum((value - right_mean) ** 2 for value in right)
    if left_energy <= 1e-12 or right_energy <= 1e-12:
        return None
    return numerator / math.sqrt(left_energy * right_energy)


def gradients(values, width, height):
    result = [0.0] * (width * height)
    for y in range(1, height - 1):
        for x in range(1, width - 1):
            at = y * width + x
            horizontal = values[at + 1] - values[at - 1]
            vertical = values[at + width] - values[at - width]
            result[at] = math.hypot(horizontal, vertical)
    return result


def edge_map(magnitudes):
    # A relative cutoff makes the check insensitive to a global exposure change.
    average = sum(magnitudes) / len(magnitudes)
    threshold = max(4.0, average * 1.8)
    return [value >= threshold for value in magnitudes]


def dilate(edges, width, height):
    result = [False] * len(edges)
    for y in range(height):
        for x in range(width):
            if not edges[y * width + x]:
                continue
            for delta_y in (-1, 0, 1):
                for delta_x in (-1, 0, 1):
                    target_x, target_y = x + delta_x, y + delta_y
                    if 0 <= target_x < width and 0 <= target_y < height:
                        result[target_y * width + target_x] = True
    return result


def edge_f1(reference, generated, width, height):
    reference_count, generated_count = sum(reference), sum(generated)
    if not reference_count and not generated_count:
        return 1.0
    if not reference_count or not generated_count:
        return 0.0
    reference_near = dilate(reference, width, height)
    generated_near = dilate(generated, width, height)
    precision = sum(edge and reference_near[index] for index, edge in enumerate(generated)) / generated_count
    recall = sum(edge and generated_near[index] for index, edge in enumerate(reference)) / reference_count
    return 2 * precision * recall / (precision + recall) if precision + recall else 0.0


def metrics(reference_rgb, generated_rgb, width, height):
    reference = luminance(reference_rgb)
    generated = luminance(generated_rgb)
    reference_gradient = gradients(reference, width, height)
    generated_gradient = gradients(generated, width, height)
    return {
        "luminance_correlation": correlation(reference, generated),
        "gradient_correlation": correlation(reference_gradient, generated_gradient),
        "edge_f1": edge_f1(edge_map(reference_gradient), edge_map(generated_gradient), width, height),
    }


def recommendations(rows, luminance_correlation_threshold=0.70, gradient_correlation_threshold=0.50, edge_f1_threshold=0.50):
    result = []
    for row in rows:
        for metric, threshold, code, action in (
            ("luminance_correlation", luminance_correlation_threshold, "STRUCTURE_LUMINANCE_CORRELATION_LOW", "Align broad image-space lighting, major surfaces, and camera framing with the reference."),
            ("gradient_correlation", gradient_correlation_threshold, "STRUCTURE_GRADIENT_CORRELATION_LOW", "Align visible interior boundaries, material transitions, geometry, and camera pose with the reference."),
            ("edge_f1", edge_f1_threshold, "STRUCTURE_EDGE_F1_LOW", "Align visible line and silhouette placement after semantic framing is matched."),
        ):
            observed = row[metric]
            if observed is not None and observed < threshold:
                result.append({"code": code, "frame": row["frame"], "priority": 52, "target": "scene_structure", "observed": observed, "threshold": threshold, "action": action})
    return sorted(result, key=lambda item: (-item["priority"], item["observed"], item["frame"], item["code"]))


def main():
    parser = argparse.ArgumentParser(description="Compare rendered-frame structural image evidence to a reference image.")
    parser.add_argument("reference_image", type=pathlib.Path)
    parser.add_argument("rendered_frame_directory", type=pathlib.Path)
    parser.add_argument("output_directory", type=pathlib.Path)
    parser.add_argument("--frame-glob", default="*.png")
    parser.add_argument("--luminance-correlation-threshold", type=float, default=0.70)
    parser.add_argument("--gradient-correlation-threshold", type=float, default=0.50)
    parser.add_argument("--edge-f1-threshold", type=float, default=0.50)
    arguments = parser.parse_args()
    if not arguments.reference_image.is_file():
        parser.error(f"reference image does not exist: {arguments.reference_image}")
    if any(not -1 <= value <= 1 for value in (arguments.luminance_correlation_threshold, arguments.gradient_correlation_threshold)) or not 0 <= arguments.edge_f1_threshold <= 1:
        parser.error("correlation thresholds must be from -1 to 1 and edge F1 threshold must be from 0 to 1")
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        parser.error("ffmpeg and ffprobe are required")
    frames = sorted(path for path in arguments.rendered_frame_directory.glob(arguments.frame_glob) if path.is_file())
    if not frames:
        parser.error(f"no {arguments.frame_glob} frames in {arguments.rendered_frame_directory}")
    try:
        width, height = dimensions(arguments.reference_image)
        reference = rgb(arguments.reference_image, width, height)
        rows = [{"frame": frame.stem, **metrics(reference, rgb(frame, width, height), width, height)} for frame in frames]
    except (OSError, RuntimeError, ValueError) as error:
        parser.error(str(error))
    arguments.output_directory.mkdir(parents=True, exist_ok=True)
    fields = ["frame", "luminance_correlation", "gradient_correlation", "edge_f1"]
    with (arguments.output_directory / "reference-structure-comparison.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields); writer.writeheader(); writer.writerows(rows)
    plan = recommendations(rows, arguments.luminance_correlation_threshold, arguments.gradient_correlation_threshold, arguments.edge_f1_threshold)
    (arguments.output_directory / "reference-structure-repair-plan.json").write_text(json.dumps({"reference_image": str(arguments.reference_image), "recommendations": plan}, indent=2) + "\n", encoding="utf-8")
    report = ["# Reference structural image comparison", "", f"Reference: `{arguments.reference_image}`", f"Frames: {len(rows)}", "", "## Repair plan", ""]
    report.extend(f"- **{item['code']}** frame `{item['frame']}`: {item['action']}" for item in plan) if plan else report.append("- PASS No structural threshold was exceeded.")
    (arguments.output_directory / "reference-structure-comparison.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    print("Wrote reference-structure-comparison.csv and reference-structure-comparison.md")


if __name__ == "__main__":
    main()
