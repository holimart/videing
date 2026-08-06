#!/usr/bin/env python3
"""Run Stable Video Diffusion XT from an explicit local Diffusers model."""

import argparse
import json
import os
from pathlib import Path

from _video_example_common import require_dir, require_file


DIFFUSERS_REVISION = "8b33b473324423a9773d121c7caccb13601493a1"


def build_contract(model, image, output, seed, frames, fps, decode_chunk_size, variant="fp16"):
    model = require_dir(model, "local Diffusers model")
    require_file(model / "model_index.json", "Diffusers model_index.json")
    image = require_file(image, "input image")
    output = output.expanduser().resolve()
    if output.exists():
        raise ValueError(f"refusing to overwrite output {output}")
    if not output.parent.is_dir():
        raise ValueError(f"output parent does not exist: {output.parent}")
    if frames <= 0 or fps <= 0 or decode_chunk_size <= 0:
        raise ValueError("frames, fps, and decode chunk size must be positive")
    return {
        "pipeline": "StableVideoDiffusionPipeline",
        "diffusers_revision_audited": DIFFUSERS_REVISION,
        "local_files_only": True,
        "model": str(model),
        "input_image": str(image),
        "output": str(output),
        "seed": seed,
        "num_frames": frames,
        "fps": fps,
        "decode_chunk_size": decode_chunk_size,
        "variant": variant,
        "memory_mode": "model_cpu_offload",
    }


def execute(contract):
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    try:
        import torch
        from PIL import Image
        from diffusers import StableVideoDiffusionPipeline
        from diffusers.utils import export_to_video
    except ImportError as exc:
        raise ValueError("--execute requires an isolated environment with torch, diffusers, transformers, accelerate, Pillow, imageio, and imageio-ffmpeg") from exc
    if not torch.cuda.is_available():
        raise ValueError("this example requires a CUDA GPU")
    pipe = StableVideoDiffusionPipeline.from_pretrained(
        contract["model"], torch_dtype=torch.float16, variant=contract["variant"], local_files_only=True
    )
    pipe.enable_model_cpu_offload()
    image = Image.open(contract["input_image"]).convert("RGB").resize((1024, 576))
    generator = torch.Generator(device="cpu").manual_seed(contract["seed"])
    frames = pipe(
        image,
        num_frames=contract["num_frames"],
        decode_chunk_size=contract["decode_chunk_size"],
        generator=generator,
    ).frames[0]
    export_to_video(frames, contract["output"], fps=contract["fps"])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--frames", type=int, default=25)
    parser.add_argument("--fps", type=int, default=7)
    parser.add_argument("--decode-chunk-size", type=int, default=2)
    parser.add_argument("--variant", default="fp16", help="local Diffusers weight variant")
    parser.add_argument("--execute", action="store_true", help="run local inference; dry-run is the default")
    args = parser.parse_args(argv)
    try:
        contract = build_contract(args.model, args.image, args.output, args.seed, args.frames, args.fps, args.decode_chunk_size, args.variant)
        print(json.dumps(contract, indent=2))
        if args.execute:
            execute(contract)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
