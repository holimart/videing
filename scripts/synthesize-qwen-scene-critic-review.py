#!/usr/bin/env python3
"""Convert validated Qwen findings to review-only, non-mutating postprocess work."""
import argparse
import json
import pathlib


CONTROLS = {
    "subject_motion": ["subject.root_yaw", "visible_forward", "route", "gait_phase", "foot_contact"],
    "geometry": ["prop.position", "prop.rotation", "prop.support", "prop.spacing", "architecture.clearance"],
    "composition": ["camera.position", "look_at", "fov", "path_smoothing"],
    "camera": ["camera.position", "look_at", "fov", "speed"],
    "lighting": ["key.intensity", "fill.intensity", "rim.intensity", "shadow_bias", "exposure"],
    "materials": ["material.roughness", "material.tiling", "normal_strength", "tone_mapping"],
    "continuity": ["camera.path_smoothing", "animation.interpolation", "lighting.stability", "material.stability"],
}


def main():
    parser = argparse.ArgumentParser(description="Write advisory review tasks from a validated Qwen critic result.")
    parser.add_argument("validation", type=pathlib.Path)
    parser.add_argument("output", type=pathlib.Path)
    arguments = parser.parse_args()
    data = json.loads(arguments.validation.read_text(encoding="utf-8"))
    tasks = []
    if data.get("status") == "valid":
        for finding in data["critic"]["findings"]:
            if finding["status"] not in {"observed", "suspected"}:
                continue
            tasks.append({"kind": "review_only_qwen_finding", "id": finding["id"], "severity": finding["severity"], "frame_ids": finding["frame_ids"], "evidence": finding.get("evidence"), "regions": finding["evidence_regions_norm_xyxy"], "confidence": finding["confidence"], "testable_hypothesis": finding.get("testable_hypothesis"), "next_evidence": finding["next_evidence"], "candidate_controls": CONTROLS[finding["dimension"]], "requires": "deterministic lint or a separately reviewed corroborating packet before any repair directive"})
    result = {"version": 1, "status": data.get("status", "invalid"), "source_validation": str(arguments.validation), "review_tasks": tasks}
    arguments.output.parent.mkdir(parents=True, exist_ok=True)
    arguments.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {arguments.output} ({len(tasks)} review-only task(s))")


if __name__ == "__main__":
    main()
