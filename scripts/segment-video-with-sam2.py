#!/usr/bin/env python3
"""Track reviewed semantic prompts through a frame sequence with local SAM 2."""
import argparse
import contextlib
import importlib.util
import json
import pathlib
import tempfile


ROOT = pathlib.Path(__file__).resolve().parents[1]


def load_image_adapter():
    spec = importlib.util.spec_from_file_location("sam2_image_adapter", ROOT / "scripts" / "segment-reference-with-sam2.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def source_frames(directory):
    frames = sorted(path for extension in ("*.png", "*.jpg", "*.jpeg") for path in directory.glob(extension))
    if not frames:
        raise ValueError(f"{directory}: no PNG/JPEG frames found")
    return frames


def prepare_jpegs(frames, destination):
    """SAM 2's video API consumes an ordered JPEG directory; keep inputs intact."""
    from PIL import Image
    for index, frame in enumerate(frames):
        with Image.open(frame) as image:
            # Current SAM2 video loaders parse the JPEG stem as an integer.
            image.convert("RGB").save(destination / f"{index:06d}.jpg", quality=95)


def cpu_boolean_mask(mask_logits):
    """Move SAM 2's per-object [1,H,W] logits off GPU before palette composition."""
    mask = mask_logits[0]
    if hasattr(mask, "detach"):
        return mask.detach().cpu().numpy() > 0.0
    return [[value > 0.0 for value in row] for row in mask]


def chronological_prompts(prompts):
    """SAM2 video state must receive later-frame prompts after earlier ones."""
    return sorted(prompts, key=lambda prompt: (prompt["frame"], prompt["z_order"], prompt["name"]))


def shot_boundary_pairs(path, frame_count):
    """Read adjacent RGB-critic boundaries and validate their video range."""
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
    """Return inclusive frame spans that never cross a declared shot cut."""
    spans, start = [], 0
    for index in range(1, frame_count):
        if (index - 1, index) in boundaries:
            spans.append((start, index - 1)); start = index
    spans.append((start, frame_count - 1))
    return spans


def propagation_passes(prompts, span_start=None, span_end=None):
    """Cover both sides of a late prompt without changing frame-zero behavior."""
    seed_frame = min(prompt["frame"] for prompt in prompts)
    forward = {"start_frame_idx": seed_frame, "reverse": False}
    if span_end is not None:
        forward["max_frame_num_to_track"] = span_end - seed_frame
    passes = [forward]
    if seed_frame > 0:
        backward = {"start_frame_idx": seed_frame, "reverse": True}
        if span_start is not None:
            backward["max_frame_num_to_track"] = seed_frame - span_start
        passes.append(backward)
    return passes


def labelled_masks(object_ids, masks, object_classes, object_orders):
    return [(object_classes[int(object_id)], object_orders[int(object_id)], mask) for object_id, mask in zip(object_ids, masks) if int(object_id) in object_classes]


def inference_context(torch, device):
    """Match SAM2's CUDA inference dtype for model setup and video propagation."""
    if str(device).startswith("cuda"):
        return torch.autocast(device_type="cuda", dtype=torch.bfloat16)
    return contextlib.nullcontext()


def main():
    adapter = load_image_adapter()
    critic = adapter.load_critic()
    parser = argparse.ArgumentParser(description="Use local SAM 2 to propagate profile-mapped prompts through PNG/JPEG video frames.")
    parser.add_argument("frames_directory", type=pathlib.Path)
    parser.add_argument("prompts", type=pathlib.Path)
    parser.add_argument("output_directory", type=pathlib.Path)
    parser.add_argument("--profile", type=pathlib.Path, default=critic.DEFAULT_PROFILE)
    parser.add_argument("--model-config", required=True)
    parser.add_argument("--checkpoint", required=True, type=pathlib.Path)
    parser.add_argument("--device", default="cuda")
    parser.add_argument("--shot-boundaries", type=pathlib.Path, help="review-required JSON from detect-video-shot-boundaries.py; each resulting shot needs at least one reviewed prompt")
    arguments = parser.parse_args()
    if not arguments.frames_directory.is_dir() or not arguments.prompts.is_file() or not arguments.checkpoint.is_file():
        parser.error("frames_directory, prompts, and checkpoint must exist")
    if arguments.output_directory.exists() and any(arguments.output_directory.iterdir()):
        parser.error(f"refusing to write into non-empty output directory: {arguments.output_directory}")
    try:
        profile = critic.load_profile(arguments.profile)
        prompts = adapter.load_prompts(arguments.prompts, profile, allow_repeated_class_frames=True)
        frames = source_frames(arguments.frames_directory)
        if any(prompt["frame"] >= len(frames) for prompt in prompts):
            raise ValueError("a prompt frame is outside the source frame sequence")
        boundaries = shot_boundary_pairs(arguments.shot_boundaries, len(frames)) if arguments.shot_boundaries else set()
        spans = shot_spans(len(frames), boundaries)
        for start, end in spans:
            if not any(start <= prompt["frame"] <= end for prompt in prompts):
                raise ValueError(f"shot frames {start}–{end} have no reviewed prompt; add one before bounded propagation")
        import numpy as np
        from PIL import Image
        from sam2.build_sam import build_sam2_video_predictor
        import torch

        arguments.output_directory.mkdir(parents=True, exist_ok=True)
        frame_reviews = []
        with tempfile.TemporaryDirectory(prefix="videing-sam2-frames-") as temporary:
            jpeg_directory = pathlib.Path(temporary)
            prepare_jpegs(frames, jpeg_directory)
            with torch.inference_mode(), inference_context(torch, arguments.device):
                predictor = build_sam2_video_predictor(arguments.model_config, str(arguments.checkpoint), device=arguments.device)
                by_frame = {}
                prompt_frames_by_output_frame = {}
                for span_start, span_end in spans:
                    span_prompts = [prompt for prompt in chronological_prompts(prompts) if span_start <= prompt["frame"] <= span_end]
                    for frame_index in range(span_start, span_end + 1):
                        prompt_frames_by_output_frame[frame_index] = {prompt["frame"] for prompt in span_prompts}
                    state = predictor.init_state(video_path=str(jpeg_directory))
                    object_classes, object_orders = {}, {}
                    for object_id, prompt in enumerate(span_prompts, start=1):
                        object_classes[object_id] = prompt["class_index"]
                        object_orders[object_id] = prompt["z_order"]
                        _, object_ids, masks = predictor.add_new_points_or_box(
                            inference_state=state, frame_idx=prompt["frame"], obj_id=object_id,
                            points=np.asarray([[point[0], point[1]] for point in prompt["points"]], dtype=np.float32) if prompt["points"] else None,
                            labels=np.asarray([point[2] for point in prompt["points"]], dtype=np.int32) if prompt["points"] else None,
                            box=np.asarray(prompt["box"], dtype=np.float32) if prompt["box"] is not None else None)
                        by_frame[prompt["frame"]] = labelled_masks(object_ids, masks, object_classes, object_orders)
                    # SAM2 propagates forward by default. A later reviewed seed
                    # needs reverse tracking, while each pass is bounded to its
                    # declared shot so no memory crosses a cut.
                    for pass_options in propagation_passes(span_prompts, span_start if boundaries else None, span_end if boundaries else None):
                        for frame_index, object_ids, masks in predictor.propagate_in_video(state, **pass_options):
                            by_frame.setdefault(frame_index, labelled_masks(object_ids, masks, object_classes, object_orders))
            for frame_index, frame in enumerate(frames):
                with Image.open(frame) as image:
                    width, height = image.size
                predictions = []
                for class_index, z_order, mask_logits in by_frame.get(frame_index, []):
                    predictions.append({"class_index": class_index, "z_order": z_order, "mask": cpu_boolean_mask(mask_logits)})
                output = adapter.compose_mask_bytes(width, height, predictions, profile)
                Image.frombytes("RGB", (width, height), output).save(arguments.output_directory / f"semantic_{frame_index:04d}.png")
                review = adapter.review_manifest(width, height, output, predictions, prompts, profile, frame_index, prompt_frames_by_output_frame[frame_index])
                review["frame"] = frame_index
                frame_reviews.append(review)
        review_path = arguments.output_directory / "sam2-video-review.json"
        review_path.write_text(json.dumps({"profile": profile["name"], "source_frame_count": len(frames), "shot_boundaries": [{"from_frame": start, "to_frame": end} for start, end in sorted(boundaries)], "shot_boundaries_source": str(arguments.shot_boundaries) if arguments.shot_boundaries else None, "frames": frame_reviews}, indent=2) + "\n", encoding="utf-8")
    except (ImportError, OSError, ValueError, RuntimeError) as error:
        parser.error(str(error))
    print(f"Wrote {len(frames)} canonical SAM 2 video masks and sam2-video-review.json to {arguments.output_directory}")


if __name__ == "__main__":
    main()
