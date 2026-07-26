#!/usr/bin/env python3
"""Generate auditable local relative-depth maps for an ordered video frame set."""
import argparse
import importlib.util
import json
import pathlib


ROOT = pathlib.Path(__file__).resolve().parents[1]
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png"}


def load_adapter():
    path = ROOT / "scripts" / "predict-depth-local.py"
    spec = importlib.util.spec_from_file_location("predict_depth_local", path)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


def source_frames(directory):
    frames = sorted(path for path in directory.iterdir() if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES)
    if not frames:
        raise ValueError("frames_directory has no PNG/JPEG frames")
    return frames


def source_video_provenance(frames_directory):
    """Preserve source-video identity when frames came from the local extractor."""
    path = frames_directory / "reference-video-sampling.json"
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(data.get("source_video"), str) or not isinstance(data.get("source_sha256"), str):
        return None
    return {"path": data["source_video"], "sha256": data["source_sha256"]}


def main():
    parser = argparse.ArgumentParser(description="Generate one normalized relative-depth map and provenance sidecar per PNG/JPEG video frame using one local model load.")
    parser.add_argument("frames_directory", type=pathlib.Path); parser.add_argument("output_directory", type=pathlib.Path)
    parser.add_argument("--model-directory", required=True, type=pathlib.Path); parser.add_argument("--device", choices=("auto", "cpu", "cuda"), default="auto")
    arguments = parser.parse_args()
    if not arguments.frames_directory.is_dir(): parser.error("frames_directory must exist")
    if arguments.output_directory.exists() and any(arguments.output_directory.iterdir()): parser.error("output_directory must be empty")
    try:
        adapter = load_adapter(); frames = source_frames(arguments.frames_directory)
        import torch
        device = "cuda" if arguments.device == "auto" and torch.cuda.is_available() else "cpu" if arguments.device == "auto" else arguments.device
        if device == "cuda" and not torch.cuda.is_available(): raise ValueError("CUDA was requested but is unavailable")
        processor, model = adapter.load_predictor(arguments.model_directory, device)
        from PIL import Image
        arguments.output_directory.mkdir(parents=True, exist_ok=True)
        records = []
        dimensions = None
        for index, frame in enumerate(frames):
            with Image.open(frame) as image:
                if dimensions is None: dimensions = image.size
                elif image.size != dimensions: raise ValueError(f"{frame}: dimensions differ from the first frame")
            output = arguments.output_directory / f"depth_{index:04d}.png"
            result = adapter.predict_with_predictor(frame, processor, model, device)
            Image.fromarray(result, mode="I;16").save(output)
            sidecar = output.with_suffix(output.suffix + ".provenance.json")
            sidecar.write_text(json.dumps(adapter.provenance(frame, arguments.model_directory, output, device, result.shape[1], result.shape[0]), indent=2) + "\n", encoding="utf-8")
            records.append({"frame": index, "source_frame": str(frame), "depth_map": str(output), "provenance": str(sidecar)})
    except (ImportError, OSError, RuntimeError, ValueError) as error:
        parser.error(str(error))
    manifest = {"source": "local relative-depth video inference", "provenance": {"frames_directory": str(arguments.frames_directory), "source_video": source_video_provenance(arguments.frames_directory), "model_directory": str(arguments.model_directory), "device": device, "local_files_only": True, "depth_kind": "normalized relative depth; not metric geometry"}, "dimensions": {"width": dimensions[0], "height": dimensions[1]}, "frames": records}
    (arguments.output_directory / "relative-depth-video-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(records)} local relative-depth video frames: {arguments.output_directory}")


if __name__ == "__main__":
    main()
