#!/usr/bin/env python3
"""Create a canonical semantic reference PNG with an optional local SAM 2 install.

This adapter is intentionally separate from rendering: it consumes reviewed point/
box prompts and writes the exact profile palette that compare-semantic-reference.py
expects. Model checkpoints are never downloaded implicitly.
"""
import argparse
import importlib.util
import json
import pathlib
import sys


ROOT = pathlib.Path(__file__).resolve().parents[1]


def load_critic():
    spec = importlib.util.spec_from_file_location("semantic_critic", ROOT / "scripts" / "compare-semantic-reference.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_prompts(path, profile, allow_repeated_class_frames=False):
    data = json.loads(path.read_text(encoding="utf-8"))
    entries = data.get("classes")
    if not isinstance(entries, list) or not entries:
        raise ValueError(f"{path}: classes must be a non-empty list")
    prompts, seen = [], set()
    for order, entry in enumerate(entries):
        if not isinstance(entry, dict) or entry.get("name") not in profile["names"]:
            raise ValueError(f"{path}: each prompt needs a class name declared by the profile")
        name = entry["name"]
        points = entry.get("points", [])
        if not isinstance(points, list) or any(not isinstance(point, list) or len(point) != 3 or not isinstance(point[0], (int, float)) or not isinstance(point[1], (int, float)) or point[2] not in (0, 1) for point in points):
            raise ValueError(f"{path}: {name}.points must contain [x, y, label] with label 0 or 1")
        box = entry.get("box")
        if box is not None and (not isinstance(box, list) or len(box) != 4 or any(not isinstance(value, (int, float)) for value in box)):
            raise ValueError(f"{path}: {name}.box must be [x0, y0, x1, y1]")
        if not points and box is None:
            raise ValueError(f"{path}: {name} needs at least one point or a box")
        z_order = entry.get("z_order", order)
        if not isinstance(z_order, int):
            raise ValueError(f"{path}: {name}.z_order must be an integer")
        frame = entry.get("frame", 0)
        if not isinstance(frame, int) or frame < 0:
            raise ValueError(f"{path}: {name}.frame must be a non-negative integer")
        key = (name, frame) if allow_repeated_class_frames else name
        if key in seen:
            qualifier = f" on frame {frame}" if allow_repeated_class_frames else ""
            raise ValueError(f"{path}: class {name} has more than one prompt entry{qualifier}; merge its points/box")
        seen.add(key)
        prompts.append({"name": name, "class_index": profile["names"].index(name), "points": points, "box": box, "z_order": z_order, "frame": frame})
    return prompts


def compose_mask_bytes(width, height, predictions, profile):
    """Compose boolean masks in z-order without NumPy/Pillow, for testability."""
    background = bytes(profile["colours"][profile["background"]])
    output = bytearray(background * (width * height))
    for prediction in sorted(predictions, key=lambda item: item["z_order"]):
        mask = prediction["mask"]
        if len(mask) != height or any(len(row) != width for row in mask):
            raise ValueError("SAM 2 mask dimensions do not match the reference image")
        colour = bytes(profile["colours"][prediction["class_index"]])
        for y, row in enumerate(mask):
            for x, visible in enumerate(row):
                if visible:
                    offset = (y * width + x) * 3
                    output[offset:offset + 3] = colour
    return bytes(output)


def visible_class_coverage(width, height, mask_bytes, profile):
    """Summarize the final z-composed palette mask, not overlapping raw masks."""
    counts = [0] * len(profile["names"])
    for offset in range(0, len(mask_bytes), 3):
        colour = (mask_bytes[offset], mask_bytes[offset + 1], mask_bytes[offset + 2])
        counts[profile["palette"][colour]] += 1
    pixel_count = width * height
    return [{"name": name, "pixels": counts[index], "coverage": counts[index] / pixel_count} for index, name in enumerate(profile["names"])]


def review_manifest(width, height, mask_bytes, predictions, prompts, profile, frame_index=None, eligible_prompt_frames=None):
    """Return reviewable provenance without embedding model tensors or images."""
    prompts_by_class = {}
    for prompt in prompts:
        prompts_by_class.setdefault(prompt["class_index"], []).append(prompt)
    prediction_by_class = {prediction["class_index"]: prediction for prediction in predictions}
    classes = []
    for entry in visible_class_coverage(width, height, mask_bytes, profile):
        class_index = profile["names"].index(entry["name"])
        all_class_prompts = prompts_by_class.get(class_index, [])
        class_prompts = [prompt for prompt in all_class_prompts if eligible_prompt_frames is None or prompt["frame"] in eligible_prompt_frames]
        prompt = min(class_prompts, key=lambda candidate: (abs(candidate["frame"] - frame_index), candidate["frame"], candidate["z_order"])) if class_prompts and frame_index is not None else (class_prompts[-1] if class_prompts else None)
        prediction = prediction_by_class.get(class_index)
        item = {**entry, "prompted": prompt is not None}
        if prompt is not None:
            item.update({"point_count": len(prompt["points"]), "has_box": prompt["box"] is not None, "prompt_frame": prompt["frame"], "prompt_frames": sorted({candidate["frame"] for candidate in class_prompts}), "all_prompt_frames": sorted({candidate["frame"] for candidate in all_class_prompts}), "z_order": prompt["z_order"]})
        if prediction is not None and prediction.get("score") is not None:
            item["sam2_score"] = float(prediction["score"])
        classes.append(item)
    return {"profile": profile["name"], "dimensions": {"width": width, "height": height}, "classes": classes}


def run_sam2(image_path, prompts, config, checkpoint, device):
    try:
        import numpy as np
        import torch
        from PIL import Image
        from sam2.build_sam import build_sam2
        from sam2.sam2_image_predictor import SAM2ImagePredictor
    except ImportError as error:
        raise RuntimeError("SAM 2 inference requires the local SAM 2 package, torch, numpy, and Pillow; see docs/reference-semantic-critic.md") from error
    image = Image.open(image_path).convert("RGB")
    model = build_sam2(config, checkpoint, device=device)
    predictor = SAM2ImagePredictor(model)
    predictor.set_image(np.asarray(image))
    predictions = []
    for prompt in prompts:
        point_coords = np.asarray([[point[0], point[1]] for point in prompt["points"]], dtype=np.float32) if prompt["points"] else None
        point_labels = np.asarray([point[2] for point in prompt["points"]], dtype=np.int32) if prompt["points"] else None
        box = np.asarray(prompt["box"], dtype=np.float32) if prompt["box"] is not None else None
        masks, scores, _ = predictor.predict(point_coords=point_coords, point_labels=point_labels, box=box, multimask_output=False)
        predictions.append({"class_index": prompt["class_index"], "z_order": prompt["z_order"], "mask": masks[0], "score": scores[0]})
    return image.size, predictions


def main():
    critic = load_critic()
    parser = argparse.ArgumentParser(description="Use local SAM 2 prompts to export a canonical semantic reference mask.")
    parser.add_argument("image", type=pathlib.Path)
    parser.add_argument("prompts", type=pathlib.Path, help="JSON point/box prompts mapped to profile class names")
    parser.add_argument("output", type=pathlib.Path)
    parser.add_argument("--profile", type=pathlib.Path, default=critic.DEFAULT_PROFILE)
    parser.add_argument("--model-config", required=True, help="local SAM 2 model config path/name")
    parser.add_argument("--checkpoint", required=True, type=pathlib.Path, help="local SAM 2 checkpoint")
    parser.add_argument("--device", default="cuda", help="torch device, such as cuda or cpu")
    arguments = parser.parse_args()
    if not arguments.image.is_file() or not arguments.prompts.is_file() or not arguments.checkpoint.is_file():
        parser.error("image, prompts, and checkpoint must be existing files")
    if arguments.output.exists():
        parser.error(f"refusing to overwrite existing output: {arguments.output}")
    try:
        profile = critic.load_profile(arguments.profile)
        prompts = load_prompts(arguments.prompts, profile)
        (width, height), predictions = run_sam2(arguments.image, prompts, arguments.model_config, arguments.checkpoint, arguments.device)
        from PIL import Image
        arguments.output.parent.mkdir(parents=True, exist_ok=True)
        mask_bytes = compose_mask_bytes(width, height, predictions, profile)
        Image.frombytes("RGB", (width, height), mask_bytes).save(arguments.output)
        review_path = arguments.output.with_suffix(".review.json")
        review_path.write_text(json.dumps(review_manifest(width, height, mask_bytes, predictions, prompts, profile), indent=2) + "\n", encoding="utf-8")
    except (OSError, ValueError, RuntimeError, json.JSONDecodeError) as error:
        parser.error(str(error))
    print(f"Wrote canonical semantic reference mask: {arguments.output} and {arguments.output.with_suffix('.review.json')}")


if __name__ == "__main__":
    main()
