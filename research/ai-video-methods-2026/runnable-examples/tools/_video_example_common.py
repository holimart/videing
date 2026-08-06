#!/usr/bin/env python3
"""Small shared helpers for the source-only video examples."""

import json
import math
import shutil
import subprocess
from pathlib import Path


def load_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read JSON {path}: {exc}") from exc


def write_json(path: Path, value, overwrite: bool = False) -> None:
    if path.exists() and not overwrite:
        raise ValueError(f"refusing to overwrite {path}; pass --overwrite")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def positive_number(value, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be a finite positive number")
    return float(value)


def require_file(path: Path, name: str) -> Path:
    path = path.expanduser().resolve()
    if not path.is_file():
        raise ValueError(f"{name} is not a file: {path}")
    return path


def require_dir(path: Path, name: str) -> Path:
    path = path.expanduser().resolve()
    if not path.is_dir():
        raise ValueError(f"{name} is not a directory: {path}")
    return path


def require_executable(value: str) -> str:
    resolved = shutil.which(value)
    if resolved is None:
        candidate = Path(value).expanduser()
        if not candidate.is_file():
            raise ValueError(f"executable not found: {value}")
        resolved = str(candidate.resolve())
    return resolved


def probe_duration(path: Path, ffprobe: str = "ffprobe") -> float:
    executable = require_executable(ffprobe)
    result = subprocess.run(
        [executable, "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)],
        check=True,
        capture_output=True,
        text=True,
    )
    try:
        return positive_number(float(json.loads(result.stdout)["format"]["duration"]), "media duration")
    except (KeyError, json.JSONDecodeError, TypeError, ValueError) as exc:
        raise ValueError(f"ffprobe returned no valid duration for {path}") from exc
