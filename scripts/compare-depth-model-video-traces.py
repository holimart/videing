#!/usr/bin/env python3
"""Review-only agreement report for two independently inferred depth-video traces."""
import argparse
import csv
import importlib.util
import json
import pathlib


ROOT = pathlib.Path(__file__).resolve().parents[1]


def load(stem):
    path = ROOT / "scripts" / stem
    spec = importlib.util.spec_from_file_location(path.stem.replace("-", "_"), path)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


def recommendations(rows, minimum_correlation):
    return [{"code": "DEPTH_MODEL_DISAGREEMENT", "frame": row["frame"], "priority": 45, "target": "depth_model_evidence", "observed": row["relative_depth_rank_correlation"], "threshold": minimum_correlation, "action": "Review the source frame, depth-model provenance, and semantic correspondence before using either depth trace for a scene repair; this is model-evidence uncertainty, not an automatic renderer defect."} for row in rows if row["relative_depth_rank_correlation"] is None or row["relative_depth_rank_correlation"] < minimum_correlation]


def source_provenance(directory):
    for name, keys in (("video-depth-anything-manifest.json", ("source_video",)), ("relative-depth-video-manifest.json", ("provenance", "source_video"))):
        path = directory / name
        if not path.is_file():
            continue
        try:
            source = json.loads(path.read_text(encoding="utf-8"))
            for key in keys:
                source = source.get(key) if isinstance(source, dict) else None
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(source, dict) and isinstance(source.get("sha256"), str):
            return source
    return None


def source_compatibility(first, second):
    if first is None or second is None:
        return {"status": "unavailable", "reason": "at least one trace has no source-video hash"}
    return {"status": "match" if first["sha256"] == second["sha256"] else "mismatch", "first_source_video": first, "second_source_video": second}


def main():
    parser = argparse.ArgumentParser(description="Compare two inferred relative-depth video traces as review-only model-consensus evidence.")
    parser.add_argument("first_directory", type=pathlib.Path); parser.add_argument("second_directory", type=pathlib.Path); parser.add_argument("output_directory", type=pathlib.Path)
    parser.add_argument("--minimum-rank-correlation", type=float, default=.75)
    arguments = parser.parse_args()
    if not arguments.first_directory.is_dir() or not arguments.second_directory.is_dir(): parser.error("both depth directories must exist")
    if not 0 <= arguments.minimum_rank_correlation <= 1: parser.error("minimum-rank-correlation must be from zero to one")
    try:
        depth, video = load("compare-relative-depth.py"), load("compare-relative-depth-video.py")
        rows = []
        for frame, first, second in video.paired_maps(arguments.first_directory, arguments.second_directory):
            width, height = depth.dimensions(first)
            row = depth.metrics(depth.depth(first, width, height), depth.depth(second, width, height))
            row.update({"frame": frame, "first_depth": str(first), "second_depth": str(second), "width": width, "height": height}); rows.append(row)
    except (OSError, RuntimeError, ValueError) as error:
        parser.error(str(error))
    values = [row["relative_depth_rank_correlation"] for row in rows if row["relative_depth_rank_correlation"] is not None]
    compatibility = source_compatibility(source_provenance(arguments.first_directory), source_provenance(arguments.second_directory))
    report = {"source": "two-model relative-depth video agreement; review-only evidence", "minimum_rank_correlation": arguments.minimum_rank_correlation, "source_compatibility": compatibility, "frame_count": len(rows), "available_frame_count": len(values), "mean_rank_correlation": sum(values) / len(values) if values else None, "recommendations": recommendations(rows, arguments.minimum_rank_correlation)}
    if compatibility["status"] == "mismatch": report["recommendations"].append({"code": "DEPTH_MODEL_SOURCE_PROVENANCE_MISMATCH", "priority": 50, "target": "depth_model_evidence", "observed": compatibility, "action": "Do not treat this cross-model comparison as consensus: the traces identify different source videos. Recreate both traces from the same reviewed source; this is evidence provenance, not a renderer defect."})
    arguments.output_directory.mkdir(parents=True, exist_ok=True)
    with (arguments.output_directory / "depth-model-agreement.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)
    (arguments.output_directory / "depth-model-agreement-review.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(rows)} review-only depth-model comparisons: {arguments.output_directory}")


if __name__ == "__main__": main()
