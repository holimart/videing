#!/usr/bin/env python3
"""Review agreement between Grounding DINO proposal boxes and canonical masks."""
import argparse
import csv
import importlib.util
import json
import pathlib


ROOT = pathlib.Path(__file__).resolve().parents[1]
CSV_FIELDS = ["frame", "class", "detected", "segmented", "detector_query", "detector_score", "box_iou", "centroid_distance", "area_ratio"]


def load_critic():
    spec = importlib.util.spec_from_file_location("semantic_critic", ROOT / "scripts" / "compare-semantic-reference.py")
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


def box_iou(first, second):
    if first is None or second is None: return None
    left, top, right, bottom = max(first[0], second[0]), max(first[1], second[1]), min(first[2], second[2]), min(first[3], second[3])
    overlap = max(0, right - left) * max(0, bottom - top)
    first_area = max(0, first[2] - first[0]) * max(0, first[3] - first[1])
    second_area = max(0, second[2] - second[0]) * max(0, second[3] - second[1])
    union = first_area + second_area - overlap
    return overlap / union if union else None


def mask_box(labels, width, category):
    left = top = right = bottom = None
    for index, value in enumerate(labels):
        if value != category: continue
        x, y = index % width, index // width
        left = x if left is None else min(left, x); top = y if top is None else min(top, y)
        right = x if right is None else max(right, x); bottom = y if bottom is None else max(bottom, y)
    return None if left is None else [left, top, right + 1, bottom + 1]


def agreement(detector_box, semantic_box, width, height):
    if detector_box is None or semantic_box is None:
        return {"box_iou": None, "centroid_distance": None, "area_ratio": None}
    first_center = ((detector_box[0] + detector_box[2]) / 2, (detector_box[1] + detector_box[3]) / 2)
    second_center = ((semantic_box[0] + semantic_box[2]) / 2, (semantic_box[1] + semantic_box[3]) / 2)
    diagonal = max(1.0, ((width - 1) ** 2 + (height - 1) ** 2) ** .5)
    first_area = (detector_box[2] - detector_box[0]) * (detector_box[3] - detector_box[1])
    second_area = (semantic_box[2] - semantic_box[0]) * (semantic_box[3] - semantic_box[1])
    return {"box_iou": box_iou(detector_box, semantic_box), "centroid_distance": ((first_center[0] - second_center[0]) ** 2 + (first_center[1] - second_center[1]) ** 2) ** .5 / diagonal, "area_ratio": second_area / first_area if first_area > 0 else None}


def recommendations(rows, minimum_box_iou, maximum_centroid_distance):
    result = []
    for row in rows:
        detected, segmented = row.get("detected"), row.get("segmented")
        if detected is not None and segmented is not None and detected != segmented:
            result.append({"code": "DETECTOR_SEGMENTATION_VISIBILITY_DISAGREEMENT", "frame": row["frame"], "priority": 46, "target": row["class"], "observed": {"detected": detected, "segmented": segmented}, "threshold": "matching class visibility", "action": "Review class taxonomy, detector prompt, and SAM2 prompt/mask before treating the class as visible or absent scene evidence."})
            continue
        if row["box_iou"] is None:
            continue
        if row["box_iou"] < minimum_box_iou or row["centroid_distance"] > maximum_centroid_distance:
            result.append({"code": "DETECTOR_SEGMENTATION_BOX_DISAGREEMENT", "frame": row["frame"], "priority": 42, "target": row["class"], "observed": {"box_iou": row["box_iou"], "centroid_distance": row["centroid_distance"]}, "threshold": {"minimum_box_iou": minimum_box_iou, "maximum_centroid_distance": maximum_centroid_distance}, "action": "Review class taxonomy, detector prompt, and SAM2 prompt/mask before treating either model result as scene-repair evidence."})
    return sorted(result, key=lambda item: (-item["priority"], item["frame"], item["target"]))


def sustained_visibility_recommendations(rows, minimum_frames=2):
    """Collapse consecutive detector/SAM visibility conflicts into one review event."""
    if minimum_frames < 2:
        raise ValueError("minimum_frames must be at least two")
    runs, active = [], {}
    for row in sorted(rows, key=lambda item: (item["class"], int(item["frame"]))):
        detected, segmented = row.get("detected"), row.get("segmented")
        key = (row["class"], detected, segmented)
        frame = int(row["frame"])
        if detected is None or segmented is None or detected == segmented:
            previous = active.pop(row["class"], None)
            if previous:
                runs.append(previous)
            continue
        previous = active.get(row["class"])
        if previous and previous["key"] == key and frame == previous["end"] + 1:
            previous["end"] = frame
            continue
        if previous:
            runs.append(previous)
        active[row["class"]] = {"key": key, "start": frame, "end": frame}
    runs.extend(active.values())
    result = []
    for run in runs:
        count = run["end"] - run["start"] + 1
        if count < minimum_frames:
            continue
        name, detected, segmented = run["key"]
        result.append({"code": "DETECTOR_SEGMENTATION_SUSTAINED_VISIBILITY_DISAGREEMENT", "frame": f"{run['start']:04d}", "priority": min(60, 48 + count), "target": name, "observed": {"detected": detected, "segmented": segmented, "from_frame": f"{run['start']:04d}", "to_frame": f"{run['end']:04d}", "frame_count": count}, "threshold": {"minimum_consecutive_frames": minimum_frames}, "action": "Review the class taxonomy, detector prompt, and SAM2 propagation over the full conflicting run; this is model-evidence uncertainty, not an automatic scene repair."})
    return sorted(result, key=lambda item: (-item["priority"], item["frame"], item["target"]))


def main():
    critic = load_critic()
    parser = argparse.ArgumentParser(description="Compare a Grounding DINO video proposal trace with canonical semantic video masks.")
    parser.add_argument("proposal_trace", type=pathlib.Path)
    parser.add_argument("semantic_mask_directory", type=pathlib.Path)
    parser.add_argument("output_directory", type=pathlib.Path)
    parser.add_argument("--profile", type=pathlib.Path, default=critic.DEFAULT_PROFILE)
    parser.add_argument("--minimum-box-iou", type=float, default=.5)
    parser.add_argument("--maximum-centroid-distance", type=float, default=.15)
    arguments = parser.parse_args()
    if not arguments.proposal_trace.is_file() or not arguments.semantic_mask_directory.is_dir(): parser.error("proposal_trace and semantic_mask_directory must exist")
    if not 0 <= arguments.minimum_box_iou <= 1 or not 0 <= arguments.maximum_centroid_distance <= 1: parser.error("agreement thresholds must be from zero to one")
    try:
        profile = critic.load_profile(arguments.profile)
        trace = json.loads(arguments.proposal_trace.read_text(encoding="utf-8"))
        if trace.get("profile") != profile["name"]: raise ValueError("proposal trace profile does not match selected profile")
        dimensions = trace.get("dimensions", {})
        width, height = dimensions.get("width"), dimensions.get("height")
        if not isinstance(width, int) or not isinstance(height, int) or width < 1 or height < 1: raise ValueError("proposal trace needs positive dimensions")
        rows = []
        for frame in trace.get("frames", []):
            index = frame.get("frame")
            if not isinstance(index, int): raise ValueError("proposal trace frame needs an integer frame index")
            mask_path = arguments.semantic_mask_directory / f"semantic_{index:04d}.png"
            if not mask_path.is_file(): raise ValueError(f"missing semantic mask for proposal frame {index}: {mask_path}")
            if critic.dimensions(mask_path) != (width, height): raise ValueError(f"{mask_path}: dimensions differ from proposal trace")
            labels = critic.labels(mask_path, width, height, profile)
            detected = {entry["name"]: entry for entry in frame.get("classes", [])}
            for category, name in enumerate(profile["names"]):
                if category == profile["background"]: continue
                proposal = detected.get(name)
                detector_box = proposal.get("box") if proposal else None
                semantic_box = mask_box(labels, width, category)
                rows.append({"frame": f"{index:04d}", "class": name, "detected": proposal is not None, "segmented": semantic_box is not None, "detector_query": proposal.get("detector_query") if proposal else None, "detector_score": proposal.get("detector_score") if proposal else None, **agreement(detector_box, semantic_box, width, height)})
    except (OSError, RuntimeError, ValueError, json.JSONDecodeError) as error:
        parser.error(str(error))
    arguments.output_directory.mkdir(parents=True, exist_ok=True)
    with (arguments.output_directory / "detector-segmentation-agreement.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS); writer.writeheader(); writer.writerows(rows)
    plan = recommendations(rows, arguments.minimum_box_iou, arguments.maximum_centroid_distance)
    plan.extend(sustained_visibility_recommendations(rows))
    plan.sort(key=lambda item: (-item["priority"], item["frame"], item["target"]))
    (arguments.output_directory / "detector-segmentation-review-plan.json").write_text(json.dumps({"profile": profile["name"], "proposal_trace": str(arguments.proposal_trace), "semantic_mask_directory": str(arguments.semantic_mask_directory), "recommendations": plan}, indent=2) + "\n", encoding="utf-8")
    print("Wrote detector-segmentation-agreement.csv and detector-segmentation-review-plan.json")


if __name__ == "__main__":
    main()
