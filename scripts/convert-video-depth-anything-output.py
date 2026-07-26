#!/usr/bin/env python3
"""Convert official Video Depth Anything NPZ output to globally scaled PNG maps."""
import argparse
import hashlib
import json
import pathlib


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def normalize_sequence(depths):
    import numpy
    values = numpy.asarray(depths, dtype=numpy.float32)
    if values.ndim != 3 or not numpy.isfinite(values).all(): raise ValueError("depths must be a finite frame-height-width array")
    low, high = float(values.min()), float(values.max())
    if low == high: raise ValueError("video depth is flat; relative depth is unavailable")
    return numpy.rint((values - low) * 65535.0 / (high - low)).astype(numpy.uint16), low, high


def checkpoint_provenance(checkpoint):
    if checkpoint is None:
        return None
    return {"path": str(checkpoint), "sha256": sha256(checkpoint)}


def main():
    parser = argparse.ArgumentParser(description="Convert Video Depth Anything NPZ output to globally normalized 16-bit PNG video maps.")
    parser.add_argument("input_npz", type=pathlib.Path); parser.add_argument("output_directory", type=pathlib.Path)
    parser.add_argument("--model-directory", type=pathlib.Path, required=True)
    parser.add_argument("--checkpoint", type=pathlib.Path, help="optional exact official checkpoint used to create the NPZ")
    parser.add_argument("--source-video", type=pathlib.Path, help="optional source video from which the NPZ was inferred")
    arguments = parser.parse_args()
    if not arguments.input_npz.is_file() or not arguments.model_directory.is_dir() or (arguments.checkpoint is not None and not arguments.checkpoint.is_file()) or (arguments.source_video is not None and not arguments.source_video.is_file()): parser.error("input_npz, model_directory, and optional checkpoint/source_video must exist")
    if arguments.output_directory.exists() and any(arguments.output_directory.iterdir()): parser.error("output_directory must be empty")
    try:
        import numpy
        data = numpy.load(arguments.input_npz); maps, low, high = normalize_sequence(data["depths"])
    except (KeyError, OSError, ValueError) as error:
        parser.error(str(error))
    from PIL import Image
    arguments.output_directory.mkdir(parents=True, exist_ok=True)
    frames = []
    for index, values in enumerate(maps):
        output = arguments.output_directory / f"depth_{index:04d}.png"; Image.fromarray(values, mode="I;16").save(output)
        frames.append({"frame": index, "depth_map": str(output), "sha256": sha256(output)})
    source_video = None if arguments.source_video is None else {"path": str(arguments.source_video), "sha256": sha256(arguments.source_video)}
    manifest = {"source": "official Video Depth Anything output converted with one global sequence normalization", "input_npz": str(arguments.input_npz), "input_npz_sha256": sha256(arguments.input_npz), "source_video": source_video, "model_directory": str(arguments.model_directory), "checkpoint": checkpoint_provenance(arguments.checkpoint), "frame_count": len(frames), "dimensions": {"width": int(maps.shape[2]), "height": int(maps.shape[1])}, "global_raw_depth_range": {"min": low, "max": high}, "depth_kind": "normalized relative depth; one scale shared by all video frames; not metric geometry", "frames": frames}
    (arguments.output_directory / "video-depth-anything-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(frames)} globally normalized Video Depth Anything maps: {arguments.output_directory}")


if __name__ == "__main__": main()
