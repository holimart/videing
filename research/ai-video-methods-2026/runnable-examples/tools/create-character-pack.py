#!/usr/bin/env python3
"""Build a consent/provenance manifest without biometric inference."""

import argparse
import hashlib
from pathlib import Path

from _video_example_common import load_json, write_json


ALLOWED_ROLES = {"front", "three-quarter", "profile", "rear", "full-body", "expression", "wardrobe", "other"}


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def build_pack(specification, base_dir):
    if not isinstance(specification, dict) or not isinstance(specification.get("character_id"), str) or not specification["character_id"].strip():
        raise ValueError("character_id must be a non-empty string")
    references = specification.get("references")
    consent = specification.get("consent")
    if not isinstance(references, list) or not references:
        raise ValueError("references must be a non-empty array")
    if not isinstance(consent, dict) or consent.get("confirmed") is not True or not isinstance(consent.get("scope"), str) or not consent["scope"].strip():
        raise ValueError("consent.confirmed must be true and consent.scope must be recorded")
    result_references = []
    for index, reference in enumerate(references):
        if not isinstance(reference, dict) or reference.get("role") not in ALLOWED_ROLES or not isinstance(reference.get("path"), str):
            raise ValueError(f"reference {index} needs a path and allowed role")
        path = (base_dir / reference["path"]).resolve()
        if not path.is_file():
            raise ValueError(f"reference file does not exist: {path}")
        result_references.append({"path": str(path), "role": reference["role"], "sha256": sha256_file(path)})
    for field in ("immutable_traits", "mutable_wardrobe"):
        if not isinstance(specification.get(field, []), list) or not all(isinstance(v, str) for v in specification.get(field, [])):
            raise ValueError(f"{field} must be a string array")
    if not isinstance(specification.get("voice", {}), dict):
        raise ValueError("voice must be an object")
    return {
        "schema_version": 1,
        "character_id": specification["character_id"],
        "references": result_references,
        "immutable_traits": specification.get("immutable_traits", []),
        "mutable_wardrobe": specification.get("mutable_wardrobe", []),
        "voice": specification.get("voice", {}),
        "consent": consent,
        "notice": "Hashes record supplied files only; no biometric identity inference was performed.",
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)
    try:
        write_json(args.output, build_pack(load_json(args.input), args.input.resolve().parent), args.overwrite)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
