#!/usr/bin/env python3
"""Compare two review-only open-vocabulary detector video traces.

Independent detector disagreement is uncertainty evidence, never a proxy for a
missing object, a canonical mask, or an automatic scene change.
"""
import argparse
import csv
import json
import pathlib


CSV_FIELDS = ["frame", "class", "first_detected", "second_detected", "first_score", "second_score", "box_iou", "centroid_distance", "area_ratio"]


def box_iou(first, second):
    if first is None or second is None: return None
    left, top, right, bottom = max(first[0], second[0]), max(first[1], second[1]), min(first[2], second[2]), min(first[3], second[3])
    overlap = max(0, right - left) * max(0, bottom - top)
    first_area = max(0, first[2] - first[0]) * max(0, first[3] - first[1])
    second_area = max(0, second[2] - second[0]) * max(0, second[3] - second[1])
    union = first_area + second_area - overlap
    return overlap / union if union else None


def agreement(first, second, width, height):
    if first is None or second is None:
        return {"box_iou": None, "centroid_distance": None, "area_ratio": None}
    first_center = ((first[0] + first[2]) / 2, (first[1] + first[3]) / 2)
    second_center = ((second[0] + second[2]) / 2, (second[1] + second[3]) / 2)
    diagonal = max(1.0, ((width - 1) ** 2 + (height - 1) ** 2) ** .5)
    first_area = (first[2] - first[0]) * (first[3] - first[1])
    second_area = (second[2] - second[0]) * (second[3] - second[1])
    return {"box_iou": box_iou(first, second), "centroid_distance": ((first_center[0] - second_center[0]) ** 2 + (first_center[1] - second_center[1]) ** 2) ** .5 / diagonal, "area_ratio": second_area / first_area if first_area > 0 else None}


def validate_trace(trace, label):
    dimensions = trace.get("dimensions", {})
    width, height = dimensions.get("width"), dimensions.get("height")
    if not isinstance(width, int) or not isinstance(height, int) or width < 1 or height < 1:
        raise ValueError(f"{label}: trace needs positive dimensions")
    frames = trace.get("frames")
    if not isinstance(frames, list) or not frames:
        raise ValueError(f"{label}: trace needs at least one frame")
    indexes = [item.get("frame") for item in frames]
    if any(not isinstance(index, int) for index in indexes) or len(set(indexes)) != len(indexes):
        raise ValueError(f"{label}: frames need unique integer indexes")
    return width, height, {item["frame"]: item for item in frames}


def compare(first, second):
    first_width, first_height, first_frames = validate_trace(first, "first")
    second_width, second_height, second_frames = validate_trace(second, "second")
    if first.get("profile") != second.get("profile"): raise ValueError("traces have different profiles")
    if (first_width, first_height) != (second_width, second_height): raise ValueError("traces have different dimensions")
    if set(first_frames) != set(second_frames): raise ValueError("traces have different frame indexes")
    rows = []
    for index in sorted(first_frames):
        first_classes = {entry["name"]: entry for entry in first_frames[index].get("classes", [])}
        second_classes = {entry["name"]: entry for entry in second_frames[index].get("classes", [])}
        for name in sorted(set(first_classes) | set(second_classes)):
            left, right = first_classes.get(name), second_classes.get(name)
            rows.append({"frame": f"{index:04d}", "class": name, "first_detected": left is not None, "second_detected": right is not None, "first_score": left.get("detector_score") if left else None, "second_score": right.get("detector_score") if right else None, **agreement(left.get("box") if left else None, right.get("box") if right else None, first_width, first_height)})
    return rows


def recommendations(rows, minimum_box_iou, maximum_centroid_distance):
    result = []
    for row in rows:
        if row["first_detected"] != row["second_detected"]:
            result.append({"code": "OPEN_VOCABULARY_DETECTOR_VISIBILITY_DISAGREEMENT", "frame": row["frame"], "priority": 48, "target": row["class"], "observed": {"first_detected": row["first_detected"], "second_detected": row["second_detected"], "first_score": row["first_score"], "second_score": row["second_score"]}, "threshold": "matching detector visibility", "action": "Review the class taxonomy, query aliases, and source frame. Detector disagreement is uncertainty evidence, not proof that the class is absent or a renderer repair request."})
        elif row["box_iou"] is not None and (row["box_iou"] < minimum_box_iou or row["centroid_distance"] > maximum_centroid_distance):
            result.append({"code": "OPEN_VOCABULARY_DETECTOR_BOX_DISAGREEMENT", "frame": row["frame"], "priority": 44, "target": row["class"], "observed": {"box_iou": row["box_iou"], "centroid_distance": row["centroid_distance"], "area_ratio": row["area_ratio"]}, "threshold": {"minimum_box_iou": minimum_box_iou, "maximum_centroid_distance": maximum_centroid_distance}, "action": "Review both detector boxes before using either as a SAM2 prompt or scene-repair signal; no automatic scene action is authorized."})
    return sorted(result, key=lambda item: (-item["priority"], item["frame"], item["target"]))


def sustained_recommendations(rows, minimum_box_iou, maximum_centroid_distance, minimum_frames=2, shot_boundary_to_frames=None):
    """Collapse consecutive, same-kind detector conflicts into review events."""
    if minimum_frames < 2: raise ValueError("minimum sustained disagreement frames must be at least two")
    active, runs = {}, []
    shot_boundary_to_frames = set(shot_boundary_to_frames or [])
    for row in sorted(rows, key=lambda item: (item["class"], int(item["frame"]))):
        visibility = row["first_detected"] != row["second_detected"]
        box = not visibility and row["box_iou"] is not None and (row["box_iou"] < minimum_box_iou or row["centroid_distance"] > maximum_centroid_distance)
        kind = "visibility" if visibility else "box" if box else None
        previous = active.get(row["class"])
        if kind is not None and previous and previous["kind"] == kind and int(row["frame"]) == previous["end"] + 1 and int(row["frame"]) not in shot_boundary_to_frames:
            previous["end"] += 1; continue
        if previous: runs.append(previous)
        active[row["class"]] = {"class": row["class"], "kind": kind, "start": int(row["frame"]), "end": int(row["frame"])} if kind is not None else None
        if active[row["class"]] is None: active.pop(row["class"])
    runs.extend(active.values())
    result = []
    for run in runs:
        count = run["end"] - run["start"] + 1
        if count < minimum_frames: continue
        result.append({"code": f"OPEN_VOCABULARY_DETECTOR_SUSTAINED_{run['kind'].upper()}_DISAGREEMENT", "frame": f"{run['start']:04d}", "priority": min(62, 52 + count), "target": run["class"], "observed": {"from_frame": f"{run['start']:04d}", "to_frame": f"{run['end']:04d}", "frame_count": count, "kind": run["kind"]}, "threshold": {"minimum_consecutive_frames": minimum_frames, "minimum_box_iou": minimum_box_iou, "maximum_centroid_distance": maximum_centroid_distance}, "action": "Review the full disagreement run against the source video and semantic masks. Persistent detector conflict is uncertainty evidence, not an automatic object-removal or scene-repair instruction."})
    return sorted(result, key=lambda item: (-item["priority"], item["frame"], item["target"]))


def main():
    parser = argparse.ArgumentParser(description="Compare two open-vocabulary video detector traces as review-only evidence.")
    parser.add_argument("first_trace", type=pathlib.Path); parser.add_argument("second_trace", type=pathlib.Path); parser.add_argument("output_directory", type=pathlib.Path)
    parser.add_argument("--minimum-box-iou", type=float, default=.5); parser.add_argument("--maximum-centroid-distance", type=float, default=.15); parser.add_argument("--sustained-disagreement-frames", type=int, default=2); parser.add_argument("--shot-boundaries", type=pathlib.Path, help="optional review-required output from detect-video-shot-boundaries.py")
    arguments = parser.parse_args()
    if not arguments.first_trace.is_file() or not arguments.second_trace.is_file() or (arguments.shot_boundaries is not None and not arguments.shot_boundaries.is_file()): parser.error("both traces and optional shot boundaries must exist")
    if not 0 <= arguments.minimum_box_iou <= 1 or not 0 <= arguments.maximum_centroid_distance <= 1 or arguments.sustained_disagreement_frames < 2: parser.error("thresholds must be from zero to one and sustained disagreement frames must be at least two")
    try:
        first = json.loads(arguments.first_trace.read_text(encoding="utf-8")); second = json.loads(arguments.second_trace.read_text(encoding="utf-8"))
        rows = compare(first, second)
        boundaries = json.loads(arguments.shot_boundaries.read_text(encoding="utf-8")) if arguments.shot_boundaries else {}
        boundary_to_frames = []
        for item in boundaries.get("boundaries", []):
            to_frame = item.get("to_frame")
            if not isinstance(to_frame, int): raise ValueError("shot boundaries need integer to_frame values")
            boundary_to_frames.append(to_frame)
    except (OSError, ValueError, json.JSONDecodeError) as error:
        parser.error(str(error))
    arguments.output_directory.mkdir(parents=True, exist_ok=True)
    with (arguments.output_directory / "open-vocabulary-detector-agreement.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS); writer.writeheader(); writer.writerows(rows)
    review_items = recommendations(rows, arguments.minimum_box_iou, arguments.maximum_centroid_distance)
    review_items.extend(sustained_recommendations(rows, arguments.minimum_box_iou, arguments.maximum_centroid_distance, arguments.sustained_disagreement_frames, boundary_to_frames))
    review_items.sort(key=lambda item: (-item["priority"], item["frame"], item["target"]))
    plan = {"profile": first["profile"], "first_trace": str(arguments.first_trace), "second_trace": str(arguments.second_trace), "shot_boundaries": str(arguments.shot_boundaries) if arguments.shot_boundaries else None, "review_only": True, "recommendations": review_items}
    (arguments.output_directory / "open-vocabulary-detector-review-plan.json").write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")
    print("Wrote open-vocabulary-detector-agreement.csv and open-vocabulary-detector-review-plan.json")


if __name__ == "__main__": main()
