#!/usr/bin/env python3
"""Submit a workflow to local ComfyUI with allowlisted overrides."""

import argparse
import copy
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from _video_example_common import load_json, write_json


def apply_overrides(workflow, specification):
    if not isinstance(workflow, dict):
        raise ValueError("workflow JSON must be an object")
    if not isinstance(specification, dict) or not isinstance(specification.get("allowlist"), list) or not isinstance(specification.get("values"), dict):
        raise ValueError("overrides must contain allowlist and values")
    allowed = set(specification["allowlist"])
    if not all(isinstance(item, str) for item in allowed):
        raise ValueError("override allowlist entries must be strings")
    unknown = set(specification["values"]) - allowed
    if unknown:
        raise ValueError(f"overrides are not allowlisted: {', '.join(sorted(unknown))}")
    result = copy.deepcopy(workflow)
    for dotted_path, value in specification["values"].items():
        parts = dotted_path.split(".")
        if not parts or any(not part for part in parts):
            raise ValueError(f"invalid override path: {dotted_path}")
        target = result
        for part in parts[:-1]:
            if not isinstance(target, dict) or part not in target:
                raise ValueError(f"override path does not exist: {dotted_path}")
            target = target[part]
        if not isinstance(target, dict) or parts[-1] not in target:
            raise ValueError(f"override path does not exist: {dotted_path}")
        target[parts[-1]] = value
    return result


def request_json(url, method="GET", payload=None, timeout=30):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def output_entries(history):
    entries = []
    for node_id, node in history.get("outputs", {}).items():
        for kind in ("images", "gifs", "audio"):
            for item in node.get(kind, []):
                if isinstance(item, dict):
                    entries.append({"node_id": node_id, "kind": kind, **item})
    return entries


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workflow", type=Path, help="ComfyUI API-format workflow JSON")
    parser.add_argument("--overrides", type=Path)
    parser.add_argument("--base-url", default="http://127.0.0.1:8188")
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--poll-interval", type=float, default=2.0)
    parser.add_argument("--timeout", type=float, default=600.0)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)
    try:
        workflow = load_json(args.workflow)
        if args.overrides:
            workflow = apply_overrides(workflow, load_json(args.overrides))
        base = args.base_url.rstrip("/")
        if urllib.parse.urlparse(base).hostname not in ("127.0.0.1", "localhost", "::1"):
            raise ValueError("only a loopback ComfyUI URL is allowed")
        if args.dry_run:
            write_json(args.manifest, {"dry_run": True, "url": base + "/prompt", "workflow": workflow}, args.overwrite)
            return 0
        submitted = request_json(base + "/prompt", "POST", {"prompt": workflow})
        prompt_id = submitted.get("prompt_id")
        if not prompt_id:
            raise ValueError("ComfyUI response did not contain prompt_id")
        deadline = time.monotonic() + args.timeout
        history = None
        while time.monotonic() < deadline:
            response = request_json(base + "/history/" + urllib.parse.quote(prompt_id))
            if prompt_id in response:
                history = response[prompt_id]
                break
            time.sleep(args.poll_interval)
        if history is None:
            raise ValueError(f"timed out waiting for prompt {prompt_id}")
        write_json(args.manifest, {"dry_run": False, "prompt_id": prompt_id, "outputs": output_entries(history)}, args.overwrite)
    except (ValueError, OSError, urllib.error.URLError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
