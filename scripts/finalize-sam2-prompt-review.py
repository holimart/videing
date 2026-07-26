#!/usr/bin/env python3
"""Apply explicit human review decisions to SAM2 prompt refinement candidates."""
import argparse
import json
import pathlib


def key(text):
    try:
        name, frame = text.rsplit("@", 1)
        frame = int(frame)
    except ValueError as error:
        raise ValueError("review decisions must use class@frame, for example plant@2") from error
    if not name or frame < 0: raise ValueError("review decisions need a non-empty class and non-negative frame")
    return name, frame


def finalize(refinement, accepted, rejected):
    if not isinstance(refinement, dict) or not isinstance(refinement.get("classes"), list) or not isinstance(refinement.get("added_review_candidates"), list):
        raise ValueError("refinement manifest needs classes and added_review_candidates")
    accepted, rejected = set(accepted), set(rejected)
    if accepted & rejected: raise ValueError("a candidate cannot be both accepted and rejected")
    candidates = {(entry.get("name"), entry.get("frame", 0)): entry for entry in refinement["added_review_candidates"] if isinstance(entry, dict)}
    if set(candidates) != accepted | rejected: raise ValueError("every added review candidate must receive exactly one accept or reject decision")
    reviewed = []
    for entry in refinement["classes"]:
        candidate_key = entry.get("name"), entry.get("frame", 0)
        if candidate_key in candidates and candidate_key in rejected: continue
        reviewed.append(entry)
    return {"source": "explicitly reviewed SAM2 prompt manifest", "profile": refinement.get("profile"), "base_prompts": refinement.get("base_prompts"), "review": {"accepted_candidates": [{"name": name, "frame": frame} for name, frame in sorted(accepted)], "rejected_candidates": [{"name": name, "frame": frame} for name, frame in sorted(rejected)], "action": "Only accepted candidates may be used as SAM2 prompts; rejected candidates are retained here as review provenance and excluded from classes."}, "classes": reviewed}


def main():
    parser = argparse.ArgumentParser(description="Finalize review-required SAM2 refinement candidates using explicit accept/reject decisions.")
    parser.add_argument("refinement", type=pathlib.Path); parser.add_argument("output", type=pathlib.Path)
    parser.add_argument("--accept", action="append", default=[], metavar="CLASS@FRAME"); parser.add_argument("--reject", action="append", default=[], metavar="CLASS@FRAME")
    arguments = parser.parse_args()
    if not arguments.refinement.is_file(): parser.error("refinement must exist")
    if arguments.output.exists(): parser.error(f"refusing to overwrite existing output: {arguments.output}")
    try:
        result = finalize(json.loads(arguments.refinement.read_text(encoding="utf-8")), [key(item) for item in arguments.accept], [key(item) for item in arguments.reject])
    except (OSError, ValueError, json.JSONDecodeError) as error: parser.error(str(error))
    arguments.output.parent.mkdir(parents=True, exist_ok=True); arguments.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote explicitly reviewed SAM2 prompts: {arguments.output}")


if __name__ == "__main__": main()
