#!/usr/bin/env python3
"""Run a locally installed Transformers depth model without network access.

Designed for Depth Anything V2 checkpoints that Transformers can load through
``AutoModelForDepthEstimation``.  The resulting 16-bit normalized map is a
relative-depth input for ``compare-relative-depth.py``, not metric geometry.
"""
import argparse
import hashlib
import json
import pathlib


def normalize_depth(values):
    """Normalize a finite 2-D prediction to uint16 while retaining rank order."""
    import numpy
    array = numpy.asarray(values, dtype=numpy.float32)
    if array.ndim != 2 or not numpy.isfinite(array).all():
        raise ValueError("depth prediction must be a finite two-dimensional array")
    low, high = float(array.min()), float(array.max())
    if low == high:
        raise ValueError("depth prediction is flat; relative depth is unavailable")
    return numpy.rint((array - low) * 65535.0 / (high - low)).astype(numpy.uint16)


def model_directory(path):
    if not path.is_dir() or not (path / "config.json").is_file():
        raise ValueError(f"local model directory needs config.json: {path}")
    return path


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def provenance(image_path, model_path, output_path, device, width, height):
    """Make a generated relative-depth map independently auditable."""
    return {
        "source": "local Transformers relative-depth inference",
        "source_image": str(image_path),
        "source_image_sha256": sha256(image_path),
        "model_directory": str(model_path),
        "model_config_sha256": sha256(model_path / "config.json"),
        "output_depth": str(output_path),
        "output_depth_sha256": sha256(output_path),
        "width": width,
        "height": height,
        "device": device,
        "local_files_only": True,
        "depth_kind": "normalized relative depth; not metric geometry"
    }


def load_predictor(local_model_directory, device):
    import torch
    from transformers import AutoImageProcessor, AutoModelForDepthEstimation

    model_directory(local_model_directory)
    processor = AutoImageProcessor.from_pretrained(str(local_model_directory), local_files_only=True)
    model = AutoModelForDepthEstimation.from_pretrained(str(local_model_directory), local_files_only=True).to(device).eval()
    return processor, model


def predict_with_predictor(image_path, processor, model, device):
    from PIL import Image
    import torch

    image = Image.open(image_path).convert("RGB")
    inputs = {key: value.to(device) for key, value in processor(images=image, return_tensors="pt").items()}
    with torch.no_grad():
        prediction = model(**inputs).predicted_depth
    prediction = torch.nn.functional.interpolate(prediction.unsqueeze(1), size=(image.height, image.width), mode="bicubic", align_corners=False).squeeze().cpu().numpy()
    return normalize_depth(prediction)


def predict(image_path, local_model_directory, device):
    processor, model = load_predictor(local_model_directory, device)
    return predict_with_predictor(image_path, processor, model, device)


def main():
    parser = argparse.ArgumentParser(description="Generate a normalized 16-bit relative-depth map from a local Transformers checkpoint.")
    parser.add_argument("image", type=pathlib.Path)
    parser.add_argument("output_depth", type=pathlib.Path)
    parser.add_argument("--model-directory", type=pathlib.Path, required=True, help="pre-downloaded local checkpoint directory; network access is never used")
    parser.add_argument("--device", choices=("auto", "cpu", "cuda"), default="auto")
    arguments = parser.parse_args()
    if not arguments.image.is_file():
        parser.error(f"image does not exist: {arguments.image}")
    try:
        import torch
        device = "cuda" if arguments.device == "auto" and torch.cuda.is_available() else "cpu" if arguments.device == "auto" else arguments.device
        if device == "cuda" and not torch.cuda.is_available():
            raise ValueError("CUDA was requested but is unavailable")
        result = predict(arguments.image, arguments.model_directory, device)
    except (ImportError, OSError, RuntimeError, ValueError) as error:
        parser.error(str(error))
    arguments.output_depth.parent.mkdir(parents=True, exist_ok=True)
    from PIL import Image
    Image.fromarray(result, mode="I;16").save(arguments.output_depth)
    sidecar = arguments.output_depth.with_suffix(arguments.output_depth.suffix + ".provenance.json")
    sidecar.write_text(json.dumps(provenance(arguments.image, arguments.model_directory, arguments.output_depth, device, result.shape[1], result.shape[0]), indent=2) + "\n", encoding="utf-8")
    print(f"Wrote normalized relative depth map {arguments.output_depth} ({result.shape[1]}x{result.shape[0]}, {device}); provenance: {sidecar}")


if __name__ == "__main__":
    main()
