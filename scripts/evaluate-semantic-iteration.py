#!/usr/bin/env python3
"""Decide whether a candidate scene mutation improved semantic comparison evidence."""
import argparse
import csv
import json
import pathlib


def number(row, field):
    value = row.get(field, "")
    try:
        return float(value) if value not in (None, "", "n/a") else None
    except ValueError:
        return None


def summarize(rows):
    if not rows:
        raise ValueError("comparison CSV has no frame rows")
    def average(field):
        values = [number(row, field) for row in rows]
        values = [value for value in values if value is not None]
        return sum(values) / len(values) if values else None
    macro = average("macro_iou")
    focus = average("focus_iou")
    boundary = average("focus_boundary_f1")
    focus_values = [number(row, "focus_iou") for row in rows]
    focus_values = [value for value in focus_values if value is not None]
    if macro is None or focus is None:
        raise ValueError("comparison CSV needs numeric macro_iou and focus_iou values")
    components = [macro, focus] + ([boundary] if boundary is not None else [])
    return {"frames": len(rows), "average_macro_iou": macro, "average_focus_iou": focus, "minimum_focus_iou": min(focus_values), "average_focus_boundary_f1": boundary, "score": sum(components) / len(components)}


def summarize_appearance(rows):
    if not rows:
        raise ValueError("appearance CSV has no frame rows")
    values = [number(row, "mean_absolute_rgb_error") for row in rows]
    values = [value for value in values if value is not None]
    if not values:
        raise ValueError("appearance CSV needs numeric mean_absolute_rgb_error values")
    error = sum(values) / len(values)
    contrast = [number(row, "luminance_stddev_delta") for row in rows]
    contrast = [abs(value) for value in contrast if value is not None]
    if contrast:
        contrast_error = sum(contrast) / len(contrast)
        # Both terms are normalized [0, 1] appearance errors.  Keep RGB and
        # within-class material-detail agreement equally visible to the gate.
        combined_error = .5 * error + .5 * contrast_error
        return {"frames": len(rows), "average_mean_absolute_rgb_error": error, "average_absolute_luminance_stddev_error": contrast_error, "score": max(0.0, 1.0 - combined_error)}
    return {"frames": len(rows), "average_mean_absolute_rgb_error": error, "score": max(0.0, 1.0 - error)}


def summarize_depth(rows):
    if not rows:
        raise ValueError("depth CSV has no rows")
    values = [number(row, "relative_depth_rank_correlation") for row in rows]
    values = [value for value in values if value is not None]
    if not values:
        raise ValueError("depth CSV needs numeric relative_depth_rank_correlation values")
    rank_score = sum(values) / len(values)
    edge_values = [number(row, "relative_depth_edge_f1") for row in rows]
    edge_values = [value for value in edge_values if value is not None]
    components = [rank_score]
    result = {"frames": len(rows), "average_relative_depth_rank_correlation": rank_score}
    if edge_values:
        edge_score = sum(edge_values) / len(edge_values)
        components.append(edge_score)
        result["average_relative_depth_edge_f1"] = edge_score
    flips = [str(row.get("depth_polarity_flip", "")).strip().lower() in ("1", "true", "yes") for row in rows if row.get("depth_polarity_flip", "") not in (None, "", "n/a")]
    if flips:
        stability = 1.0 - sum(flips) / len(flips)
        components.append(stability)
        result["depth_polarity_stability"] = stability
    result["score"] = sum(components) / len(components)
    return result


def summarize_structure(rows):
    if not rows:
        raise ValueError("structure CSV has no rows")
    fields = ("luminance_correlation", "gradient_correlation", "edge_f1")
    scores = []
    for field in fields:
        values = [number(row, field) for row in rows]
        values = [value for value in values if value is not None]
        if values:
            # Correlations span [-1, 1], while edge F1 already spans [0, 1].
            scores.append((sum(values) / len(values) + 1) / 2 if field != "edge_f1" else sum(values) / len(values))
    if not scores:
        raise ValueError("structure CSV needs at least one numeric structure metric")
    return {"frames": len(rows), "score": sum(scores) / len(scores)}


def trusted_depth_model_review(report):
    return isinstance(report, dict) and not report.get("recommendations") and report.get("source_compatibility", {}).get("status") == "match"


def decide(previous, candidate, minimum_improvement, maximum_focus_regression, previous_appearance=None, candidate_appearance=None, previous_semantic_appearance=None, candidate_semantic_appearance=None, previous_depth=None, candidate_depth=None, previous_structure=None, candidate_structure=None):
    if (previous_appearance is None) != (candidate_appearance is None) or (previous_semantic_appearance is None) != (candidate_semantic_appearance is None) or (previous_depth is None) != (candidate_depth is None) or (previous_structure is None) != (candidate_structure is None):
        raise ValueError("previous and candidate optional summaries must be provided together")
    semantic_score_delta = candidate["score"] - previous["score"]
    optional_pairs = [(previous_appearance, candidate_appearance), (previous_semantic_appearance, candidate_semantic_appearance), (previous_depth, candidate_depth), (previous_structure, candidate_structure)]
    optional_pairs = [pair for pair in optional_pairs if pair[0] is not None]
    if optional_pairs:
        optional_weight = 0.2 / len(optional_pairs)
        previous_score = 0.8 * previous["score"] + sum(optional_weight * pair[0]["score"] for pair in optional_pairs)
        candidate_score = 0.8 * candidate["score"] + sum(optional_weight * pair[1]["score"] for pair in optional_pairs)
    else:
        previous_score, candidate_score = previous["score"], candidate["score"]
    score_delta = candidate_score - previous_score
    focus_delta = candidate["minimum_focus_iou"] - previous["minimum_focus_iou"]
    if focus_delta < -maximum_focus_regression:
        decision, reason = "reject", "focus_regression"
    elif score_delta >= minimum_improvement:
        decision, reason = "accept", "score_improved"
    elif score_delta <= -minimum_improvement:
        decision, reason = "reject", "score_regressed"
    else:
        decision, reason = "inconclusive", "change_below_minimum_improvement"
    result = {"decision": decision, "reason": reason, "score_delta": score_delta, "semantic_score_delta": semantic_score_delta, "minimum_focus_iou_delta": focus_delta, "previous": previous, "candidate": candidate}
    if previous_appearance is not None:
        result["previous_appearance"] = previous_appearance
        result["candidate_appearance"] = candidate_appearance
        result["appearance_weight"] = optional_weight
    if previous_semantic_appearance is not None:
        result["previous_semantic_appearance"] = previous_semantic_appearance
        result["candidate_semantic_appearance"] = candidate_semantic_appearance
        result["semantic_appearance_weight"] = optional_weight
    if previous_depth is not None:
        result["previous_depth"] = previous_depth
        result["candidate_depth"] = candidate_depth
        result["depth_weight"] = optional_weight
    if previous_structure is not None:
        result["previous_structure"] = previous_structure
        result["candidate_structure"] = candidate_structure
        result["structure_weight"] = optional_weight
    return result


def read_rows(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def main():
    parser = argparse.ArgumentParser(description="Accept, reject, or mark inconclusive a rerender using semantic comparison CSV evidence.")
    parser.add_argument("previous_csv", type=pathlib.Path)
    parser.add_argument("candidate_csv", type=pathlib.Path)
    parser.add_argument("output", type=pathlib.Path)
    parser.add_argument("--previous-appearance-csv", type=pathlib.Path)
    parser.add_argument("--candidate-appearance-csv", type=pathlib.Path)
    parser.add_argument("--previous-semantic-appearance-csv", type=pathlib.Path, help="class-conditioned appearance CSV from compare-semantic-appearance-reference.py")
    parser.add_argument("--candidate-semantic-appearance-csv", type=pathlib.Path)
    parser.add_argument("--previous-depth-csv", type=pathlib.Path, help="relative-depth-comparison.csv from compare-relative-depth.py")
    parser.add_argument("--candidate-depth-csv", type=pathlib.Path)
    parser.add_argument("--previous-depth-model-review", type=pathlib.Path, help="review-only depth-model-agreement-review.json paired with previous depth CSV")
    parser.add_argument("--candidate-depth-model-review", type=pathlib.Path)
    parser.add_argument("--previous-structure-csv", type=pathlib.Path, help="reference-structure-comparison.csv from compare-image-structure-reference.py")
    parser.add_argument("--candidate-structure-csv", type=pathlib.Path)
    parser.add_argument("--minimum-improvement", type=float, default=0.005)
    parser.add_argument("--maximum-focus-regression", type=float, default=0.01)
    arguments = parser.parse_args()
    if not arguments.previous_csv.is_file() or not arguments.candidate_csv.is_file(): parser.error("previous_csv and candidate_csv must exist")
    if (arguments.previous_appearance_csv is None) != (arguments.candidate_appearance_csv is None): parser.error("previous and candidate appearance CSVs must be set together")
    if (arguments.previous_semantic_appearance_csv is None) != (arguments.candidate_semantic_appearance_csv is None): parser.error("previous and candidate semantic appearance CSVs must be set together")
    if (arguments.previous_depth_csv is None) != (arguments.candidate_depth_csv is None): parser.error("previous and candidate depth CSVs must be set together")
    if (arguments.previous_depth_model_review is None) != (arguments.candidate_depth_model_review is None): parser.error("previous and candidate depth-model reviews must be set together")
    if arguments.previous_depth_model_review is not None and arguments.previous_depth_csv is None: parser.error("depth-model reviews require paired depth CSVs")
    if (arguments.previous_structure_csv is None) != (arguments.candidate_structure_csv is None): parser.error("previous and candidate structure CSVs must be set together")
    if arguments.previous_appearance_csv is not None and (not arguments.previous_appearance_csv.is_file() or not arguments.candidate_appearance_csv.is_file()): parser.error("appearance CSVs must exist")
    if arguments.previous_semantic_appearance_csv is not None and (not arguments.previous_semantic_appearance_csv.is_file() or not arguments.candidate_semantic_appearance_csv.is_file()): parser.error("semantic appearance CSVs must exist")
    if arguments.previous_depth_csv is not None and (not arguments.previous_depth_csv.is_file() or not arguments.candidate_depth_csv.is_file()): parser.error("depth CSVs must exist")
    if arguments.previous_depth_model_review is not None and (not arguments.previous_depth_model_review.is_file() or not arguments.candidate_depth_model_review.is_file()): parser.error("depth-model reviews must exist")
    if arguments.previous_structure_csv is not None and (not arguments.previous_structure_csv.is_file() or not arguments.candidate_structure_csv.is_file()): parser.error("structure CSVs must exist")
    if arguments.minimum_improvement < 0 or arguments.maximum_focus_regression < 0:
        parser.error("decision tolerances must be non-negative")
    try:
        previous_appearance = summarize_appearance(read_rows(arguments.previous_appearance_csv)) if arguments.previous_appearance_csv else None
        candidate_appearance = summarize_appearance(read_rows(arguments.candidate_appearance_csv)) if arguments.candidate_appearance_csv else None
        previous_semantic_appearance = summarize_appearance(read_rows(arguments.previous_semantic_appearance_csv)) if arguments.previous_semantic_appearance_csv else None
        candidate_semantic_appearance = summarize_appearance(read_rows(arguments.candidate_semantic_appearance_csv)) if arguments.candidate_semantic_appearance_csv else None
        previous_depth = summarize_depth(read_rows(arguments.previous_depth_csv)) if arguments.previous_depth_csv else None
        candidate_depth = summarize_depth(read_rows(arguments.candidate_depth_csv)) if arguments.candidate_depth_csv else None
        previous_structure = summarize_structure(read_rows(arguments.previous_structure_csv)) if arguments.previous_structure_csv else None
        candidate_structure = summarize_structure(read_rows(arguments.candidate_structure_csv)) if arguments.candidate_structure_csv else None
        result = decide(summarize(read_rows(arguments.previous_csv)), summarize(read_rows(arguments.candidate_csv)), arguments.minimum_improvement, arguments.maximum_focus_regression, previous_appearance, candidate_appearance, previous_semantic_appearance, candidate_semantic_appearance, previous_depth, candidate_depth, previous_structure, candidate_structure)
        previous_depth_model_review = json.loads(arguments.previous_depth_model_review.read_text(encoding="utf-8")) if arguments.previous_depth_model_review else None
        candidate_depth_model_review = json.loads(arguments.candidate_depth_model_review.read_text(encoding="utf-8")) if arguments.candidate_depth_model_review else None
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))
    result.update({"previous_csv": str(arguments.previous_csv), "candidate_csv": str(arguments.candidate_csv), "minimum_improvement": arguments.minimum_improvement, "maximum_focus_regression": arguments.maximum_focus_regression})
    if previous_depth_model_review is not None:
        result["previous_depth_model_review"] = str(arguments.previous_depth_model_review)
        result["candidate_depth_model_review"] = str(arguments.candidate_depth_model_review)
        result["depth_model_evidence_trusted"] = trusted_depth_model_review(previous_depth_model_review) and trusted_depth_model_review(candidate_depth_model_review)
        if not result["depth_model_evidence_trusted"] and result["decision"] == "accept":
            result["decision"] = "inconclusive"; result["reason"] = "depth_model_evidence_untrusted"
    if arguments.previous_appearance_csv:
        result["previous_appearance_csv"] = str(arguments.previous_appearance_csv)
        result["candidate_appearance_csv"] = str(arguments.candidate_appearance_csv)
    if arguments.previous_semantic_appearance_csv:
        result["previous_semantic_appearance_csv"] = str(arguments.previous_semantic_appearance_csv)
        result["candidate_semantic_appearance_csv"] = str(arguments.candidate_semantic_appearance_csv)
    if arguments.previous_depth_csv:
        result["previous_depth_csv"] = str(arguments.previous_depth_csv)
        result["candidate_depth_csv"] = str(arguments.candidate_depth_csv)
    if arguments.previous_structure_csv:
        result["previous_structure_csv"] = str(arguments.previous_structure_csv)
        result["candidate_structure_csv"] = str(arguments.candidate_structure_csv)
    arguments.output.parent.mkdir(parents=True, exist_ok=True)
    arguments.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"{result['decision'].upper()} {result['reason']}: score Δ {result['score_delta']:+.2%}, minimum focus IoU Δ {result['minimum_focus_iou_delta']:+.2%}")


if __name__ == "__main__":
    main()
