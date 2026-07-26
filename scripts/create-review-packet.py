#!/usr/bin/env python3
"""Create a hash-pinned review-packet manifest from named render artifacts."""
import argparse
import hashlib
import json
import pathlib


def create(root, shot_id, scene_revision, profile_path, render_command, reviewer, artifacts):
    root = root.resolve()
    hashes = {}
    for artifact in artifacts:
        path = pathlib.PurePosixPath(artifact)
        if path.is_absolute() or ".." in path.parts or not root.joinpath(*path.parts).is_file():
            raise ValueError(f"REVIEW_PACKET_ARTIFACT_INVALID: {artifact}")
        hashes[artifact] = hashlib.sha256(root.joinpath(*path.parts).read_bytes()).hexdigest()
    return {"shot_id": shot_id, "scene_revision": scene_revision, "profile_path": profile_path, "render_command": render_command, "reviewer": reviewer, "artifacts": artifacts, "artifact_sha256": hashes}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=pathlib.Path); parser.add_argument("--root", type=pathlib.Path, required=True)
    parser.add_argument("--shot-id", required=True); parser.add_argument("--scene-revision", required=True)
    parser.add_argument("--profile-path", required=True); parser.add_argument("--render-command", required=True); parser.add_argument("--reviewer", required=True)
    parser.add_argument("artifacts", nargs="+")
    args = parser.parse_args()
    try: packet = create(args.root, args.shot_id, args.scene_revision, args.profile_path, args.render_command, args.reviewer, args.artifacts)
    except ValueError as error: parser.error(str(error))
    args.output.write_text(json.dumps(packet, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote review packet {args.output}")


if __name__ == "__main__": main()
