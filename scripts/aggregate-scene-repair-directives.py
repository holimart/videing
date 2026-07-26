#!/usr/bin/env python3
"""Aggregate per-frame semantic repair directives into stable control candidates."""
import argparse
import json
import pathlib


def weighted_median(values):
    """Return a deterministic weighted median of (numeric value, positive weight)."""
    ordered = sorted(values, key=lambda item: item[0])
    total = sum(weight for _, weight in ordered)
    cumulative = 0
    for value, weight in ordered:
        cumulative += weight
        if cumulative * 2 >= total:
            return value
    return ordered[-1][0]


def numeric_vector_keys(values):
    """Return stable keys when every value is the same numeric-vector shape."""
    if not values or not all(isinstance(value, dict) and value for value in values):
        return None
    keys = set(values[0])
    if any(set(value) != keys for value in values):
        return None
    if not all(isinstance(value[key], (int, float)) and not isinstance(value[key], bool) for value in values for key in keys):
        return None
    return sorted(keys)


def aggregate(directive_document):
    if not isinstance(directive_document, dict) or not isinstance(directive_document.get("directives"), list):
        raise ValueError("directive document needs a directives list")
    groups = {}
    for directive in directive_document["directives"]:
        if not isinstance(directive, dict) or not all(isinstance(directive.get(field), str) for field in ("control", "operation", "target")):
            continue
        key = (directive["control"], directive["operation"], directive["target"])
        groups.setdefault(key, []).append(directive)
    candidates = []
    for (control, operation, target), directives in groups.items():
        ranked = sorted(directives, key=lambda item: (-item.get("priority", 0), item.get("frame", ""), item.get("code", "")))
        priorities = [max(1, item.get("priority", 0)) if isinstance(item.get("priority", 0), (int, float)) else 1 for item in directives]
        values = [item.get("value") for item in directives]
        candidate_value = None
        if all(isinstance(value, (int, float)) and not isinstance(value, bool) for value in values):
            candidate_value = weighted_median(list(zip(values, priorities)))
        else:
            keys = numeric_vector_keys(values)
            if keys is not None:
                candidate_value = {key: weighted_median([(value[key], weight) for value, weight in zip(values, priorities)]) for key in keys}
        lead = ranked[0]
        candidates.append({"control": control, "operation": operation, "target": target, "value": candidate_value, "support": len(directives), "max_priority": lead.get("priority", 0), "source_frames": sorted(str(item.get("frame", "")) for item in directives), "alternatives": lead.get("alternatives", []), "reason": lead.get("reason", "")})
    candidates.sort(key=lambda item: (-item["max_priority"], -item["support"], item["control"], item["operation"], item["target"]))
    return {"version": 1, "profile": directive_document.get("profile"), "candidates": candidates}


def main():
    parser = argparse.ArgumentParser(description="Aggregate frame-level scene-repair directives into stable control candidates.")
    parser.add_argument("directives", type=pathlib.Path)
    parser.add_argument("output", type=pathlib.Path)
    arguments = parser.parse_args()
    if not arguments.directives.is_file():
        parser.error(f"directives do not exist: {arguments.directives}")
    try:
        result = aggregate(json.loads(arguments.directives.read_text(encoding="utf-8")))
    except (OSError, ValueError, json.JSONDecodeError) as error:
        parser.error(str(error))
    result["source_directives"] = str(arguments.directives)
    arguments.output.parent.mkdir(parents=True, exist_ok=True)
    arguments.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {arguments.output} ({len(result['candidates'])} stable candidate(s))")


if __name__ == "__main__":
    main()
