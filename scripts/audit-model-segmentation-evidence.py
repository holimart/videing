#!/usr/bin/env python3
"""Join Grounding DINO and SAM2 evidence into review-only class audit tasks."""
import argparse
import importlib.util
import json
import pathlib


ROOT = pathlib.Path(__file__).resolve().parents[1]


def load_profile(path):
    spec = importlib.util.spec_from_file_location("semantic_critic", ROOT / "scripts" / "compare-semantic-reference.py")
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module.load_profile(path)


def audit(proposal, review, pipeline, profile, minimum_sam2_score=.7):
    """Create explicit reviewer tasks; never infer that an undeclared class is absent."""
    if not 0 <= minimum_sam2_score <= 1:
        raise ValueError("minimum SAM2 score must be from zero to one")
    name = profile["name"]
    if proposal.get("profile") != name or review.get("profile") != name:
        raise ValueError("proposal and review profiles must match the selected profile")
    evidence = {entry.get("name"): entry for entry in proposal.get("detector_review", {}).get("evidence", []) if isinstance(entry, dict)}
    review_classes = {entry.get("name"): entry for entry in review.get("classes", []) if isinstance(entry, dict)}
    expected = profile["detector_review"]["expected_classes"]
    rows, recommendations = [], []
    for class_name in expected:
        detector = evidence.get(class_name, {})
        mask = review_classes.get(class_name, {})
        detected = detector.get("detected") is True
        meets_score = detector.get("meets_minimum_score") is True
        prompted = mask.get("prompted") is True
        pixels = mask.get("pixels") if isinstance(mask.get("pixels"), int) else None
        sam2_score = mask.get("sam2_score")
        row = {"class": class_name, "detected": detected, "detector_score": detector.get("detector_score"), "meets_minimum_detector_score": meets_score, "prompted": prompted, "pixels": pixels, "coverage": mask.get("coverage"), "sam2_score": sam2_score}
        rows.append(row)
        if not detected or not meets_score:
            recommendations.append({"code": "DETECTOR_EVIDENCE_WEAK_OR_MISSING", "target": class_name, "priority": 66, "observed": {"detected": detected, "score": detector.get("detector_score")}, "action": "Inspect the source and explicitly add, revise, or reject a prompt; detector absence is not class absence."})
        if detected and not prompted:
            recommendations.append({"code": "DETECTED_CLASS_UNPROMPTED", "target": class_name, "priority": 64, "observed": {"detector_score": detector.get("detector_score")}, "action": "Review the detector box before adding any SAM2 prompt for this declared class."})
        if prompted and pixels == 0:
            recommendations.append({"code": "PROMPTED_CLASS_EMPTY_MASK", "target": class_name, "priority": 68, "observed": {"sam2_score": sam2_score}, "action": "Review prompt placement, z-order, and occlusion; do not accept an empty prompted class automatically."})
        if prompted and isinstance(sam2_score, (int, float)) and sam2_score < minimum_sam2_score:
            recommendations.append({"code": "SAM2_MASK_SCORE_LOW", "target": class_name, "priority": 60, "observed": sam2_score, "threshold": minimum_sam2_score, "action": "Review this SAM2 mask against the source before using it as reference evidence."})
    if pipeline.get("automatic_proposals_used") is True:
        recommendations.append({"code": "EXPLORATORY_PROPOSALS_USED", "target": "segmentation_pipeline", "priority": 70, "observed": True, "action": "Do not promote this mask to canonical reference evidence until a human reviews and approves prompts."})
    recommendations.sort(key=lambda item: (-item["priority"], item["target"], item["code"]))
    return {"version": 1, "profile": name, "minimum_sam2_score": minimum_sam2_score, "pipeline": {"automatic_proposals_used": pipeline.get("automatic_proposals_used") is True, "source": pipeline.get("source")}, "classes": rows, "recommendations": recommendations}


def main():
    parser = argparse.ArgumentParser(description="Create review-only joined Grounding DINO/SAM2 segmentation evidence audit.")
    parser.add_argument("proposal", type=pathlib.Path)
    parser.add_argument("review", type=pathlib.Path)
    parser.add_argument("pipeline", type=pathlib.Path)
    parser.add_argument("output", type=pathlib.Path)
    parser.add_argument("--profile", required=True, type=pathlib.Path)
    parser.add_argument("--minimum-sam2-score", type=float, default=.7)
    arguments = parser.parse_args()
    if any(not path.is_file() for path in (arguments.proposal, arguments.review, arguments.pipeline, arguments.profile)):
        parser.error("proposal, review, pipeline, and profile must exist")
    if arguments.output.exists():
        parser.error(f"refusing to overwrite existing output: {arguments.output}")
    try:
        result = audit(json.loads(arguments.proposal.read_text(encoding="utf-8")), json.loads(arguments.review.read_text(encoding="utf-8")), json.loads(arguments.pipeline.read_text(encoding="utf-8")), load_profile(arguments.profile), arguments.minimum_sam2_score)
    except (OSError, ValueError, json.JSONDecodeError) as error:
        parser.error(str(error))
    arguments.output.parent.mkdir(parents=True, exist_ok=True)
    arguments.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {arguments.output} ({len(result['recommendations'])} review recommendation(s))")


if __name__ == "__main__":
    main()
