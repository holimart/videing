#!/usr/bin/env python3
"""Compare rendered RGB frames to a reference image without model dependencies."""
import argparse
import csv
import json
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


def metrics(reference, generated):
    count = len(reference) // 3
    channel_delta = [0.0, 0.0, 0.0]
    absolute_error = 0.0
    for offset in range(0, len(reference), 3):
        for channel in range(3):
            delta = (generated[offset + channel] - reference[offset + channel]) / 255.0
            channel_delta[channel] += delta
            absolute_error += abs(delta)
    channel_delta = [value / count for value in channel_delta]
    luminance_delta = 0.2126 * channel_delta[0] + 0.7152 * channel_delta[1] + 0.0722 * channel_delta[2]
    return {"mean_absolute_rgb_error": absolute_error / (count * 3), "mean_red_delta": channel_delta[0], "mean_green_delta": channel_delta[1], "mean_blue_delta": channel_delta[2], "mean_luminance_delta": luminance_delta}


def recommendations(rows, luminance_threshold=0.08, color_balance_threshold=0.08):
    result = []
    for row in rows:
        if abs(row["mean_luminance_delta"]) > luminance_threshold:
            result.append({"code": "APPEARANCE_LUMINANCE_DRIFT", "frame": row["frame"], "priority": 50, "target": "scene_lighting", "observed": row["mean_luminance_delta"], "threshold": luminance_threshold, "suggested_luminance_correction": -row["mean_luminance_delta"], "action": "Adjust exposure, key/fill intensity, or material brightness toward the reference luminance."})
        chroma_drift = max(row["mean_red_delta"], row["mean_green_delta"], row["mean_blue_delta"]) - min(row["mean_red_delta"], row["mean_green_delta"], row["mean_blue_delta"])
        if chroma_drift > color_balance_threshold:
            result.append({"code": "APPEARANCE_COLOR_BALANCE_DRIFT", "frame": row["frame"], "priority": 45, "target": "scene_color_balance", "observed": chroma_drift, "threshold": color_balance_threshold, "suggested_rgb_correction": {"r": -row["mean_red_delta"], "g": -row["mean_green_delta"], "b": -row["mean_blue_delta"]}, "action": "Adjust light color, white balance, or dominant material palette toward the reference RGB balance."})
    return sorted(result, key=lambda item: (-item["priority"], -abs(item["observed"]), item["frame"], item["code"]))


def main():
    parser = argparse.ArgumentParser(description="Compare rendered RGB frames to a reference appearance image.")
    parser.add_argument("reference_image", type=pathlib.Path)
    parser.add_argument("rendered_frame_directory", type=pathlib.Path)
    parser.add_argument("output_directory", type=pathlib.Path)
    parser.add_argument("--frame-glob", default="*.png", help="glob for rendered frames inside rendered_frame_directory (default: *.png)")
    parser.add_argument("--luminance-threshold", type=float, default=0.08)
    parser.add_argument("--color-balance-threshold", type=float, default=0.08)
    arguments = parser.parse_args()
    if not arguments.reference_image.is_file():
        parser.error(f"reference image does not exist: {arguments.reference_image}")
    if not 0 <= arguments.luminance_threshold <= 1 or not 0 <= arguments.color_balance_threshold <= 1:
        parser.error("appearance thresholds must be numbers from zero to one")
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        parser.error("ffmpeg and ffprobe are required")
    frames = sorted(path for path in arguments.rendered_frame_directory.glob(arguments.frame_glob) if path.is_file())
    if not frames:
        parser.error(f"no {arguments.frame_glob} frames in {arguments.rendered_frame_directory}")
    try:
        width, height = dimensions(arguments.reference_image)
        reference = rgb(arguments.reference_image, width, height)
        rows = [{"frame": frame.stem, **metrics(reference, rgb(frame, width, height))} for frame in frames]
    except (OSError, RuntimeError, ValueError) as error:
        parser.error(str(error))
    arguments.output_directory.mkdir(parents=True, exist_ok=True)
    fields = ["frame", "mean_absolute_rgb_error", "mean_red_delta", "mean_green_delta", "mean_blue_delta", "mean_luminance_delta"]
    with (arguments.output_directory / "reference-appearance-comparison.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader(); writer.writerows(rows)
    plan = recommendations(rows, arguments.luminance_threshold, arguments.color_balance_threshold)
    (arguments.output_directory / "reference-appearance-repair-plan.json").write_text(json.dumps({"reference_image": str(arguments.reference_image), "recommendations": plan}, indent=2) + "\n", encoding="utf-8")
    average_error = sum(row["mean_absolute_rgb_error"] for row in rows) / len(rows)
    report = ["# Reference appearance comparison", "", f"Reference: `{arguments.reference_image}`", f"Frames: {len(rows)}", f"Average RGB absolute error: {average_error:.2%}", "", "## Repair plan", ""]
    report.extend(f"- **{item['code']}** frame `{item['frame']}`: {item['action']}" for item in plan) if plan else report.append("- PASS No appearance threshold was exceeded.")
    (arguments.output_directory / "reference-appearance-comparison.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    print(f"Wrote reference-appearance-comparison.csv and reference-appearance-comparison.md")


if __name__ == "__main__":
    main()
