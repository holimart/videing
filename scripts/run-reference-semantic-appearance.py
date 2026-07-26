#!/usr/bin/env python3
"""Run the generic class-conditioned reference-appearance repair chain."""
import argparse
import pathlib
import subprocess
import sys


ROOT = pathlib.Path(__file__).resolve().parents[1]


def commands(arguments):
    comparison = arguments.output_directory / "semantic-reference-appearance-comparison.csv"
    plan = arguments.output_directory / "semantic-reference-appearance-repair-plan.json"
    directives = arguments.output_directory / "scene-repair-directives.json"
    return [
        [sys.executable, str(ROOT / "scripts" / "compare-semantic-appearance-reference.py"), str(arguments.reference_image), str(arguments.reference_semantic_mask), str(arguments.rendered_frame_directory), str(arguments.generated_semantic_directory), str(arguments.output_directory), "--profile", str(arguments.profile), "--texture-contrast-threshold", str(arguments.texture_contrast_threshold)],
        [sys.executable, str(ROOT / "scripts" / "synthesize-scene-repair-directives.py"), str(plan), str(directives)],
        [sys.executable, str(ROOT / "scripts" / "aggregate-scene-repair-directives.py"), str(directives), str(arguments.output_directory / "scene-repair-candidates.json")],
    ], comparison


def main():
    parser = argparse.ArgumentParser(description="Run generic semantic class-appearance comparison and repair-directive synthesis.")
    parser.add_argument("reference_image", type=pathlib.Path); parser.add_argument("reference_semantic_mask", type=pathlib.Path)
    parser.add_argument("rendered_frame_directory", type=pathlib.Path); parser.add_argument("generated_semantic_directory", type=pathlib.Path); parser.add_argument("output_directory", type=pathlib.Path)
    parser.add_argument("--profile", required=True, type=pathlib.Path); parser.add_argument("--texture-contrast-threshold", type=float, default=.08)
    arguments = parser.parse_args()
    if not arguments.reference_image.is_file() or not arguments.reference_semantic_mask.is_file() or not arguments.rendered_frame_directory.is_dir() or not arguments.generated_semantic_directory.is_dir() or not arguments.profile.is_file(): parser.error("reference image/mask, rendered frames, generated masks, and profile must exist")
    if not 0 <= arguments.texture_contrast_threshold <= 1: parser.error("texture contrast threshold must be from zero to one")
    arguments.output_directory.mkdir(parents=True, exist_ok=True)
    steps, comparison = commands(arguments)
    for command in steps: subprocess.run(command, check=True)
    print(f"Wrote semantic appearance comparison and repair artifacts: {comparison}")


if __name__ == "__main__": main()
