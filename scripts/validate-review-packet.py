#!/usr/bin/env python3
"""Validate a bounded, reproducible review-packet manifest."""
import argparse
import hashlib
import json
import pathlib


REQUIRED = ("shot_id", "scene_revision", "profile_path", "render_command", "reviewer")


def validate(manifest, root):
    if not isinstance(manifest, dict):
        raise ValueError("REVIEW_PACKET_INVALID: manifest must be an object")
    missing = [key for key in REQUIRED if not isinstance(manifest.get(key), str) or not manifest[key].strip()]
    if missing:
        raise ValueError("REVIEW_PACKET_REQUIRED_FIELD_MISSING: " + ", ".join(missing))
    artifacts = manifest.get("artifacts")
    if not isinstance(artifacts, list) or not artifacts or any(not isinstance(path, str) or not path for path in artifacts):
        raise ValueError("REVIEW_PACKET_ARTIFACTS_INVALID: artifacts must be a non-empty string list")
    root = root.resolve()
    hashes = manifest.get("artifact_sha256", {})
    if not isinstance(hashes, dict) or any(not isinstance(path, str) or not isinstance(digest, str) or len(digest) != 64 for path, digest in hashes.items()):
        raise ValueError("REVIEW_PACKET_HASHES_INVALID: artifact_sha256 must map paths to SHA-256 digests")
    for artifact in artifacts:
        path = pathlib.PurePosixPath(artifact)
        if path.is_absolute() or ".." in path.parts:
            raise ValueError(f"REVIEW_PACKET_ARTIFACT_PATH_UNSAFE: {artifact}")
        resolved = root.joinpath(*path.parts)
        if not resolved.is_file():
            raise ValueError(f"REVIEW_PACKET_ARTIFACT_MISSING: {artifact}")
        if artifact in hashes and hashlib.sha256(resolved.read_bytes()).hexdigest() != hashes[artifact].lower():
            raise ValueError(f"REVIEW_PACKET_ARTIFACT_HASH_MISMATCH: {artifact}")
    return {"shot_id": manifest["shot_id"], "artifact_count": len(artifacts)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=pathlib.Path)
    parser.add_argument("--root", type=pathlib.Path, default=pathlib.Path.cwd())
    arguments = parser.parse_args()
    try:
        result = validate(json.loads(arguments.manifest.read_text(encoding="utf-8")), arguments.root)
    except (OSError, ValueError, json.JSONDecodeError) as error:
        parser.error(str(error))
    print(f"PASS review packet `{result['shot_id']}`: {result['artifact_count']} artifact(s) resolved.")


if __name__ == "__main__":
    main()
