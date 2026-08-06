#!/usr/bin/env python3
"""Create a small, provenance-bound frame packet for a local Qwen VL critic."""
import argparse
import hashlib
import json
import pathlib
import re


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def frame_id(path):
    match = re.search(r"(\d+)$", path.stem)
    if not match:
        raise ValueError(f"frame filename needs a numeric suffix: {path.name}")
    return int(match.group(1))


def choose_frames(directory, requested):
    frames = sorted(directory.glob("*.png"), key=frame_id)
    if not frames:
        raise ValueError(f"no PNG frames in {directory}")
    indexed = {frame_id(path): path for path in frames}
    if requested:
        ids = [int(value) for value in requested.split(",")]
    else:
        ids = [frame_id(frames[0]), frame_id(frames[-1])]
    if len(ids) > 2:
        raise ValueError("Qwen local packet accepts at most two source frames on the configured GPU")
    if len(set(ids)) != len(ids) or any(value not in indexed for value in ids):
        raise ValueError(f"requested frames must be unique rendered frame ids: {sorted(indexed)}")
    return [indexed[value] for value in ids]


def main():
    parser = argparse.ArgumentParser(description="Create a provenance-bound Qwen visual-critic packet.")
    parser.add_argument("frames_directory", type=pathlib.Path)
    parser.add_argument("output", type=pathlib.Path)
    parser.add_argument("--config", type=pathlib.Path, required=True)
    parser.add_argument("--module", required=True)
    parser.add_argument("--frame-ids", help="comma-separated numeric IDs; defaults to first,last")
    arguments = parser.parse_args()
    try:
        config = json.loads(arguments.config.read_text(encoding="utf-8"))
        if arguments.module not in config.get("modules", []):
            raise ValueError(f"module is not declared by config: {arguments.module}")
        frames = choose_frames(arguments.frames_directory, arguments.frame_ids)
    except (OSError, ValueError, json.JSONDecodeError) as error:
        parser.error(str(error))
    packet = {
        "version": 1,
        "critic": "qwen-scene-critic",
        "module": arguments.module,
        "scene_brief": config["scene_brief"],
        "allowed_dimensions": config["allowed_dimensions"],
        "allowed_frame_ids": [frame_id(path) for path in frames],
        "frames": [{"frame_id": frame_id(path), "path": str(path.resolve()), "sha256": sha256(path)} for path in frames],
        "config": {"path": str(arguments.config.resolve()), "sha256": sha256(arguments.config)},
    }
    arguments.output.parent.mkdir(parents=True, exist_ok=True)
    arguments.output.write_text(json.dumps(packet, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {arguments.output} ({len(frames)} frame(s))")


if __name__ == "__main__":
    main()
