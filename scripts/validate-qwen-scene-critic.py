#!/usr/bin/env python3
"""Validate Qwen visual-critic evidence before it can enter postprocess review."""
import argparse
import json
import pathlib
import re


DIMENSIONS = {"subject_motion", "geometry", "composition", "camera", "lighting", "materials", "continuity"}
STATUSES = {"observed", "suspected", "unobservable"}
SEVERITIES = {"blocking", "major", "minor", "info"}
NEXT_EVIDENCE = {"none", "single_crop", "two_frame_pair", "top_plan", "side_view", "semantic_overlay", "contact_overlay"}


def extract_json(text):
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.I)
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        raise ValueError("response contains no complete JSON object")
    return json.loads(text[start:end + 1])


def validate(raw):
    packet = raw.get("packet")
    if not isinstance(packet, dict):
        raise ValueError("raw result lacks packet provenance")
    document = extract_json(raw.get("raw_response", ""))
    allowed = packet.get("allowed_frame_ids")
    if document.get("allowed_frame_ids") != allowed or not isinstance(allowed, list):
        raise ValueError("response must repeat the exact allowed_frame_ids")
    if not isinstance(document.get("findings"), list) or not isinstance(document.get("coverage"), dict):
        raise ValueError("response needs findings and coverage")
    for finding in document["findings"]:
        if not isinstance(finding, dict) or not isinstance(finding.get("id"), str):
            raise ValueError("each finding needs a stable string id")
        if finding["id"] in {"stable_slug", "actual_issue_slug", "string"} or finding["id"].startswith(("example_", "placeholder_")):
            raise ValueError("finding id is an illustrative placeholder, not an actual issue")
        if finding.get("dimension") not in DIMENSIONS or finding.get("status") not in STATUSES or finding.get("severity") not in SEVERITIES:
            raise ValueError(f"{finding['id']}: invalid dimension, status, or severity")
        ids = finding.get("frame_ids")
        if not isinstance(ids, list) or not ids or any(value not in allowed for value in ids):
            raise ValueError(f"{finding['id']}: frame IDs must be supplied by packet")
        if finding.get("next_evidence") not in NEXT_EVIDENCE:
            raise ValueError(f"{finding['id']}: invalid next_evidence")
        regions = finding.get("evidence_regions_norm_xyxy")
        if not isinstance(regions, list) or not regions:
            raise ValueError(f"{finding['id']}: needs visible evidence region")
        for region in regions:
            if not isinstance(region, list) or len(region) != 4 or not all(isinstance(value, (int, float)) and 0 <= value <= 1 for value in region) or region[0] >= region[2] or region[1] >= region[3]:
                raise ValueError(f"{finding['id']}: invalid normalized evidence region")
        confidence = finding.get("confidence")
        if not isinstance(confidence, (int, float)) or not 0 <= confidence <= 1:
            raise ValueError(f"{finding['id']}: confidence must be 0..1")
        if finding["status"] == "observed" and (confidence < .45 or not isinstance(finding.get("evidence"), str) or not finding["evidence"].strip()):
            raise ValueError(f"{finding['id']}: observed finding needs grounded evidence and confidence >= .45")
        if finding["status"] == "unobservable" and finding["severity"] in {"blocking", "major"}:
            raise ValueError(f"{finding['id']}: unobservable finding cannot be blocking or major")
        if finding["dimension"] in {"subject_motion", "continuity"} and finding["status"] == "observed" and len(ids) < 2:
            raise ValueError(f"{finding['id']}: temporal observed finding needs two supplied frames")
    return {"version": 1, "status": "valid", "packet": packet, "critic": document}


def main():
    parser = argparse.ArgumentParser(description="Strictly validate a Qwen visual-critic response.")
    parser.add_argument("raw", type=pathlib.Path)
    parser.add_argument("output", type=pathlib.Path)
    arguments = parser.parse_args()
    try:
        raw = json.loads(arguments.raw.read_text(encoding="utf-8"))
        result = validate(raw)
    except (OSError, ValueError, json.JSONDecodeError) as error:
        result = {"version": 1, "status": "invalid", "error": str(error)}
    arguments.output.parent.mkdir(parents=True, exist_ok=True)
    arguments.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {arguments.output} ({result['status']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
