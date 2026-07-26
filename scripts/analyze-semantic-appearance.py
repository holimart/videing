#!/usr/bin/env python3
"""Check whether a semantic focus class separates from visible rendered context."""
import argparse
import csv
import importlib.util
import json
import math
import pathlib


ROOT = pathlib.Path(__file__).resolve().parents[1]


def load_critic():
    spec = importlib.util.spec_from_file_location("semantic_critic", ROOT / "scripts" / "compare-semantic-reference.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def rendered_rgb(path, width, height, critic):
    raw = critic.run(["ffmpeg", "-v", "error", "-i", str(path), "-vf", f"scale={width}:{height}:flags=bilinear", "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"])
    if len(raw) != width * height * 3:
        raise ValueError(f"{path}: expected {width * height * 3} RGB bytes, read {len(raw)}")
    return raw


def luminance(red, green, blue):
    return (.2126 * red + .7152 * green + .0722 * blue) / 255.0


def metrics(labels, rgb, profile):
    """Mean focus/context appearance; absent classes return None rather than a fake score."""
    focus = profile["focus"]
    background = profile["background"]
    subject_rgb = [0.0, 0.0, 0.0]
    context_rgb = [0.0, 0.0, 0.0]
    subject_luminances = []
    subject_count = context_count = 0
    for index, category in enumerate(labels):
        offset = index * 3
        target = subject_rgb if category == focus else context_rgb if category != background else None
        if target is None:
            continue
        target[0] += rgb[offset] / 255.0
        target[1] += rgb[offset + 1] / 255.0
        target[2] += rgb[offset + 2] / 255.0
        if category == focus:
            subject_count += 1
            subject_luminances.append(luminance(rgb[offset], rgb[offset + 1], rgb[offset + 2]))
        else:
            context_count += 1
    if not subject_count or not context_count:
        return {"subject_pixels": subject_count, "context_pixels": context_count, "subject_luminance": None, "subject_luminance_stddev": None, "context_luminance": None, "luminance_delta": None, "mean_color_distance": None}
    subject_rgb = [value / subject_count for value in subject_rgb]
    context_rgb = [value / context_count for value in context_rgb]
    subject_luminance = luminance(*(value * 255.0 for value in subject_rgb))
    context_luminance = luminance(*(value * 255.0 for value in context_rgb))
    subject_stddev = (sum((value - subject_luminance) ** 2 for value in subject_luminances) / len(subject_luminances)) ** .5
    return {"subject_pixels": subject_count, "context_pixels": context_count, "subject_luminance": subject_luminance, "subject_luminance_stddev": subject_stddev, "context_luminance": context_luminance, "luminance_delta": abs(subject_luminance - context_luminance), "mean_color_distance": math.sqrt(sum((left - right) ** 2 for left, right in zip(subject_rgb, context_rgb)) / 3.0)}


def frame_for_mask(frames_directory, mask, frame_template=None):
    """Find a rendered frame for a semantic sample without imposing a scene name.

    The conventional ``render_0000.png`` naming is inferred from the semantic
    frame suffix.  Use ``--frame-template`` for renderers whose names do not
    end in ``_<frame>`` (for example a timestamped capture sequence).
    """
    frame_id = mask.stem[len("semantic_"):]
    if frame_template is not None:
        try:
            frame = frames_directory / frame_template.format(frame=frame_id)
        except (KeyError, ValueError) as error:
            raise ValueError("frame_template must use only the {frame} placeholder") from error
        if not frame.is_file():
            raise ValueError(f"{mask}: expected matching rendered frame {frame}")
        return frame
    candidates = sorted(path for path in frames_directory.glob("*.png") if path.stem == frame_id or path.stem.endswith(f"_{frame_id}"))
    if len(candidates) != 1:
        description = "no" if not candidates else f"{len(candidates)} ambiguous"
        raise ValueError(f"{mask}: {description} rendered PNG frame(s) match semantic suffix {frame_id}; use --frame-template '{{frame}}.png' or another explicit template")
    return candidates[0]


def recommendations(rows, profile):
    """Turn focus/context readability measurements into generic scene repairs."""
    temporal = profile["temporal"]
    result = []
    for row in rows:
        if row["luminance_delta"] is None:
            continue
        if row["luminance_delta"] < temporal["min_focus_context_luminance_delta"] and row["mean_color_distance"] < temporal["min_focus_context_color_distance"]:
            result.append({
                "code": "FOCUS_CONTEXT_SEPARATION_LOW",
                "frame": row["frame"],
                "priority": 52,
                "target": profile["names"][profile["focus"]],
                "observed": {"luminance_delta": row["luminance_delta"], "mean_color_distance": row["mean_color_distance"]},
                "threshold": {"min_luminance_delta": temporal["min_focus_context_luminance_delta"], "min_color_distance": temporal["min_focus_context_color_distance"]},
                "action": "Increase visible focus/context separation with lighting, material color/value, rim light, or framing; preserve semantic visibility while changing appearance.",
            })
        maximum_contrast_step = temporal.get("max_focus_material_contrast_step", .08)
        if row.get("subject_luminance_stddev_step") is not None and row["subject_luminance_stddev_step"] > maximum_contrast_step:
            result.append({"code": "FOCUS_MATERIAL_CONTRAST_FLICKER", "frame": row["frame"], "priority": 51, "target": profile["names"][profile["focus"]], "observed": row["subject_luminance_stddev_step"], "threshold": maximum_contrast_step, "action": "Reduce abrupt within-focus material/detail contrast changes; inspect texture streaming, emission, local lighting, post-process, and visibility before altering intended animation."})
    return result


def appearance_steps(rows, shot_boundary_to_frames=None):
    """Attach separation-signal deltas to each ordered semantic sample."""
    shot_boundary_to_frames = set(shot_boundary_to_frames or [])
    previous = None
    for row in rows:
        frame = row.get("frame")
        boundary = isinstance(frame, str) and frame.isdigit() and int(frame) in shot_boundary_to_frames or isinstance(frame, int) and frame in shot_boundary_to_frames
        if previous is None or boundary or row["luminance_delta"] is None or previous["luminance_delta"] is None:
            row["luminance_delta_step"] = None
            row["mean_color_distance_step"] = None
            row["subject_luminance_stddev_step"] = None
        else:
            row["luminance_delta_step"] = abs(row["luminance_delta"] - previous["luminance_delta"])
            row["mean_color_distance_step"] = abs(row["mean_color_distance"] - previous["mean_color_distance"])
            current_stddev, previous_stddev = row.get("subject_luminance_stddev"), previous.get("subject_luminance_stddev")
            row["subject_luminance_stddev_step"] = abs(current_stddev - previous_stddev) if isinstance(current_stddev, (int, float)) and isinstance(previous_stddev, (int, float)) else None
        previous = row
    return rows


def shot_boundary_to_frames(path):
    if path is None:
        return set()
    data = json.loads(path.read_text(encoding="utf-8"))
    boundaries = data.get("boundaries")
    if not isinstance(boundaries, list):
        raise ValueError("shot-boundaries JSON needs a boundaries array")
    result = set()
    for boundary in boundaries:
        if not isinstance(boundary, dict) or not isinstance(boundary.get("from_frame"), int) or not isinstance(boundary.get("to_frame"), int) or boundary["to_frame"] != boundary["from_frame"] + 1:
            raise ValueError("shot boundaries need adjacent integer frame transitions")
        result.add(boundary["to_frame"])
    return result


def main():
    critic = load_critic()
    parser = argparse.ArgumentParser(description="Measure semantic subject/context rendered appearance separation.")
    parser.add_argument("frames_directory", type=pathlib.Path)
    parser.add_argument("mask_directory", type=pathlib.Path)
    parser.add_argument("output_directory", type=pathlib.Path)
    parser.add_argument("--profile", type=pathlib.Path, default=critic.DEFAULT_PROFILE)
    parser.add_argument("--frame-template", help="optional rendered-frame path template relative to frames_directory, e.g. render_{frame}.png")
    parser.add_argument("--shot-boundaries", type=pathlib.Path, help="optional reviewed output from detect-video-shot-boundaries.py")
    arguments = parser.parse_args()
    masks = sorted(arguments.mask_directory.glob("semantic_*.png"))
    if not masks or (arguments.shot_boundaries is not None and not arguments.shot_boundaries.is_file()):
        parser.error("mask_directory needs semantic_*.png masks")
    try:
        profile = critic.load_profile(arguments.profile); boundaries = shot_boundary_to_frames(arguments.shot_boundaries)
        width, height = critic.dimensions(masks[0])
        rows = []
        for mask in masks:
            if critic.dimensions(mask) != (width, height):
                raise ValueError(f"{mask}: dimensions differ from the first semantic mask")
            row = {"frame": mask.stem[len("semantic_"):], **metrics(critic.labels(mask, width, height, profile), rendered_rgb(frame_for_mask(arguments.frames_directory, mask, arguments.frame_template), width, height, critic), profile)}
            rows.append(row)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    arguments.output_directory.mkdir(parents=True, exist_ok=True)
    appearance_steps(rows, boundaries)
    fields = ["frame", "subject_pixels", "context_pixels", "subject_luminance", "subject_luminance_stddev", "context_luminance", "luminance_delta", "mean_color_distance", "luminance_delta_step", "mean_color_distance_step", "subject_luminance_stddev_step"]
    with (arguments.output_directory / "semantic-appearance-quality.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader(); writer.writerows(rows)
    temporal = profile["temporal"]
    plan = recommendations(rows, profile)
    findings = []
    for row in rows:
        if row["luminance_delta"] is None:
            findings.append(f"WARNING FOCUS_CONTEXT_APPEARANCE_UNAVAILABLE {row['frame']}: focus or non-background context is absent from the semantic mask.")
        elif row["luminance_delta"] < temporal["min_focus_context_luminance_delta"] and row["mean_color_distance"] < temporal["min_focus_context_color_distance"]:
            findings.append(f"WARNING FOCUS_CONTEXT_SEPARATION_LOW {row['frame']}: luminance delta {row['luminance_delta']:.3f} and mean RGB distance {row['mean_color_distance']:.3f} are below profile minima {temporal['min_focus_context_luminance_delta']:.3f}/{temporal['min_focus_context_color_distance']:.3f}; repair subject/background lighting, color, or framing.")
        if row["luminance_delta_step"] is not None and (row["luminance_delta_step"] > temporal["max_focus_context_luminance_delta_step"] or row["mean_color_distance_step"] > temporal["max_focus_context_color_distance_step"]):
            findings.append(f"WARNING FOCUS_CONTEXT_SEPARATION_FLICKER {row['frame']}: separation changed by luminance {row['luminance_delta_step']:.3f} / RGB {row['mean_color_distance_step']:.3f}, exceeding profile step maxima {temporal['max_focus_context_luminance_delta_step']:.3f}/{temporal['max_focus_context_color_distance_step']:.3f}; inspect light, emission, material, post-process, or visibility pop.")
        if row["subject_luminance_stddev_step"] is not None and row["subject_luminance_stddev_step"] > temporal.get("max_focus_material_contrast_step", .08):
            findings.append(f"WARNING FOCUS_MATERIAL_CONTRAST_FLICKER {row['frame']}: focus material/detail contrast changed by {row['subject_luminance_stddev_step']:.3f}, exceeding profile maximum {temporal.get('max_focus_material_contrast_step', .08):.3f}; inspect texture, emission, local lighting, post-process, or visibility pop.")
    available = [row for row in rows if row["luminance_delta"] is not None]
    average_luma = sum(row["luminance_delta"] for row in available) / max(1, len(available))
    average_color = sum(row["mean_color_distance"] for row in available) / max(1, len(available))
    luma_steps = [row["luminance_delta_step"] for row in rows if row["luminance_delta_step"] is not None]
    color_steps = [row["mean_color_distance_step"] for row in rows if row["mean_color_distance_step"] is not None]
    report = ["# Semantic appearance quality", "", f"Profile: `{profile['name']}`", f"Samples: {len(rows)}", f"Average subject/context luminance delta: {average_luma:.3f}", f"Average subject/context mean RGB distance: {average_color:.3f}", f"Maximum separation-signal step: luminance {max(luma_steps, default=0):.3f}/{temporal['max_focus_context_luminance_delta_step']:.3f}, RGB {max(color_steps, default=0):.3f}/{temporal['max_focus_context_color_distance_step']:.3f}", "", "## Findings", ""]
    report.extend(f"- {finding}" for finding in findings) if findings else report.append("- PASS Every visible focus sample differs from visible context in luminance or mean RGB by the configured minimum.")
    (arguments.output_directory / "semantic-appearance-quality.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    (arguments.output_directory / "semantic-appearance-repair-plan.json").write_text(json.dumps({"profile": profile["name"], "recommendations": plan}, indent=2) + "\n", encoding="utf-8")
    print("Wrote semantic-appearance-quality.csv, semantic-appearance-quality.md, and semantic-appearance-repair-plan.json")


if __name__ == "__main__":
    main()
