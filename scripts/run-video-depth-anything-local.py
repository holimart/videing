#!/usr/bin/env python3
"""Run an installed official Video Depth Anything checkout and canonicalize output."""
import argparse
import os
import pathlib
import subprocess
import sys


ROOT = pathlib.Path(__file__).resolve().parents[1]


def commands(python, repository, input_video, raw_directory, output_directory, model_directory, encoder, target_fps, max_res, checkpoint=None):
    run = [str(python), str(repository / "run.py"), "--input_video", str(input_video), "--output_dir", str(raw_directory), "--encoder", encoder, "--max_res", str(max_res), "--save_npz", "--grayscale"]
    if target_fps is not None: run += ["--target_fps", str(target_fps)]
    raw_npz = raw_directory / f"{input_video.stem}_depths.npz"
    convert = [sys.executable, str(ROOT / "scripts" / "convert-video-depth-anything-output.py"), str(raw_npz), str(output_directory), "--model-directory", str(model_directory)]
    if checkpoint is not None: convert += ["--checkpoint", str(checkpoint)]
    convert += ["--source-video", str(input_video)]
    return run, convert


def runner_environment(repository, raw_directory, inherited=None):
    """Keep imports and Matplotlib cache local to this reproducible invocation."""
    environment = dict(os.environ if inherited is None else inherited)
    existing_pythonpath = environment.get("PYTHONPATH", "")
    environment["PYTHONPATH"] = os.pathsep.join(
        part for part in (str(repository), existing_pythonpath) if part
    )
    environment["MPLCONFIGDIR"] = str(raw_directory / ".matplotlib")
    return environment


def main():
    parser = argparse.ArgumentParser(description="Run local official Video Depth Anything and write canonical globally normalized depth maps.")
    parser.add_argument("input_video", type=pathlib.Path); parser.add_argument("output_directory", type=pathlib.Path)
    parser.add_argument("--python", required=True, type=pathlib.Path); parser.add_argument("--repository", required=True, type=pathlib.Path); parser.add_argument("--model-directory", required=True, type=pathlib.Path)
    parser.add_argument("--encoder", choices=("vits", "vitb", "vitl"), default="vits"); parser.add_argument("--target-fps", type=int); parser.add_argument("--max-res", type=int, default=1280)
    args = parser.parse_args()
    checkpoint = args.repository / "checkpoints" / f"video_depth_anything_{args.encoder}.pth"
    if not args.input_video.is_file() or not args.python.is_file() or not (args.repository / "run.py").is_file() or not args.model_directory.is_dir(): parser.error("input video, Python, repository/run.py, and model directory must exist")
    if not checkpoint.is_file(): parser.error(f"official runner requires checkpoint at {checkpoint}; install or link the selected local checkpoint before running")
    if args.output_directory.exists(): parser.error("output_directory must not already exist")
    raw = args.output_directory.parent / f".{args.output_directory.name}-video-depth-anything-raw"
    if raw.exists(): parser.error("temporary raw output directory already exists")
    run, convert = commands(args.python, args.repository, args.input_video, raw, args.output_directory, args.model_directory, args.encoder, args.target_fps, args.max_res, checkpoint)
    try:
        subprocess.run(run, cwd=args.repository, env=runner_environment(args.repository, raw), check=True)
        subprocess.run(convert, check=True)
    except subprocess.CalledProcessError as error:
        parser.error(f"Video Depth Anything command failed: {error}")
    print(f"Wrote canonical Video Depth Anything maps: {args.output_directory}")


if __name__ == "__main__": main()
