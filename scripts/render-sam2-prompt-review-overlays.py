#!/usr/bin/env python3
"""Render labelled, review-only SAM2 prompt boxes over their source frames."""
import argparse
import importlib.util
import json
import pathlib


ROOT = pathlib.Path(__file__).resolve().parents[1]
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg"}


def load_profile(path):
    spec = importlib.util.spec_from_file_location("semantic_critic", ROOT / "scripts" / "compare-semantic-reference.py")
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module.load_profile(path)


def source_frames(directory):
    result = sorted(path for path in directory.iterdir() if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS)
    if not result: raise ValueError(f"{directory}: no PNG/JPEG frames found")
    return result


def prompts_by_frame(manifest, profile, frame_count):
    if manifest.get("profile") != profile["name"]: raise ValueError("prompt manifest profile does not match selected profile")
    result = {}
    for entry in manifest.get("classes", []):
        if not isinstance(entry, dict) or entry.get("name") not in profile["names"]: raise ValueError("prompt manifest needs profile class names")
        frame, box = entry.get("frame", 0), entry.get("box")
        if not isinstance(frame, int) or not 0 <= frame < frame_count or not isinstance(box, list) or len(box) != 4 or not all(isinstance(value, (int, float)) for value in box): raise ValueError("prompt manifest needs in-range frame indexes and numeric four-value boxes")
        result.setdefault(frame, []).append(entry)
    return result


def draw_overlay(frame_path, entries, profile, output):
    from PIL import Image, ImageDraw
    image = Image.open(frame_path).convert("RGB"); draw = ImageDraw.Draw(image)
    for entry in sorted(entries, key=lambda item: (item.get("z_order", profile["names"].index(item["name"])), item["name"])):
        index = profile["names"].index(entry["name"])
        color = tuple(profile.get("colours", profile["palette"])[index])
        box = [round(value) for value in entry["box"]]
        draw.rectangle(box, outline=color, width=max(2, image.width // 320))
        text = f"{entry['name']}  f{entry.get('frame', 0)}"
        draw.text((box[0] + 2, max(0, box[1] - 12)), text, fill=color, stroke_width=1, stroke_fill=(0, 0, 0))
    image.save(output)


def main():
    parser = argparse.ArgumentParser(description="Render review-only SAM2 prompt boxes over their exact source video frames.")
    parser.add_argument("frames_directory", type=pathlib.Path); parser.add_argument("prompts", type=pathlib.Path); parser.add_argument("output_directory", type=pathlib.Path)
    parser.add_argument("--profile", type=pathlib.Path, default=ROOT / "configs/semantic-profiles/scene-composition.json")
    arguments = parser.parse_args()
    if not arguments.frames_directory.is_dir() or not arguments.prompts.is_file() or not arguments.profile.is_file(): parser.error("frames_directory, prompts, and profile must exist")
    if arguments.output_directory.exists() and any(arguments.output_directory.iterdir()): parser.error("refusing to write into non-empty output_directory")
    try:
        profile = load_profile(arguments.profile); frames = source_frames(arguments.frames_directory)
        by_frame = prompts_by_frame(json.loads(arguments.prompts.read_text(encoding="utf-8")), profile, len(frames))
    except (OSError, ValueError, json.JSONDecodeError) as error: parser.error(str(error))
    arguments.output_directory.mkdir(parents=True, exist_ok=True)
    for frame, entries in sorted(by_frame.items()): draw_overlay(frames[frame], entries, profile, arguments.output_directory / f"prompt-review_{frame:04d}.png")
    (arguments.output_directory / "prompt-review-manifest.json").write_text(json.dumps({"source_prompts": str(arguments.prompts), "profile": profile["name"], "frames": [{"frame": frame, "classes": [entry["name"] for entry in entries]} for frame, entries in sorted(by_frame.items())], "review_required": True}, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(by_frame)} review overlay frame(s): {arguments.output_directory}")


if __name__ == "__main__": main()
