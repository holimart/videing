#!/usr/bin/env python3
"""Build a phrase-gap-aligned JSON scene plan from Whisper JSON."""

import argparse
import math
from pathlib import Path

from _video_example_common import load_json, positive_number, probe_duration, write_json


def validate_segments(data):
    if not isinstance(data, dict) or not isinstance(data.get("segments"), list):
        raise ValueError("Whisper JSON must contain a segments array")
    result = []
    previous_start = -1.0
    for index, segment in enumerate(data["segments"]):
        if not isinstance(segment, dict):
            raise ValueError(f"segment {index} must be an object")
        try:
            start = float(segment["start"])
            end = float(segment["end"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"segment {index} has invalid start/end") from exc
        text = segment.get("text")
        if not math.isfinite(start) or not math.isfinite(end) or start < 0 or end <= start:
            raise ValueError(f"segment {index} must have finite 0 <= start < end")
        if start < previous_start:
            raise ValueError("segments must be ordered by start time")
        if not isinstance(text, str):
            raise ValueError(f"segment {index} text must be a string")
        result.append({"start": start, "end": end, "text": text.strip()})
        previous_start = start
    return result


def build_plan(segments, duration, nominal_clip_duration=8.0, gap_threshold=0.3, gap_window=3.0):
    duration = positive_number(duration, "duration")
    nominal = positive_number(nominal_clip_duration, "nominal clip duration")
    if gap_threshold < 0 or gap_window < 0:
        raise ValueError("gap threshold and window must be non-negative")
    gaps = []
    for index, segment in enumerate(segments[:-1]):
        if segments[index + 1]["start"] - segment["end"] >= gap_threshold:
            gaps.append(segment["end"])
    cuts = [0.0]
    for grid_index in range(1, math.ceil(duration / nominal)):
        grid = grid_index * nominal
        candidates = [gap for gap in gaps if cuts[-1] < gap < duration and abs(gap - grid) <= gap_window]
        cut = min(candidates, key=lambda value: (abs(value - grid), value)) if candidates else min(grid, duration)
        if cut > cuts[-1]:
            cuts.append(cut)
    if cuts[-1] < duration:
        cuts.append(duration)
    scenes = []
    for index, (start, end) in enumerate(zip(cuts, cuts[1:]), 1):
        transcript = " ".join(s["text"] for s in segments if s["end"] > start and s["start"] < end).strip()
        scene_duration = end - start
        scenes.append({
            "id": f"scene-{index:03d}",
            "start": round(start, 6),
            "end": round(end, 6),
            "duration": round(scene_duration, 6),
            "clips_needed": math.ceil(scene_duration / nominal),
            "transcript": transcript,
            "prompt": "",
            "generated_clips": [],
        })
    return {"schema_version": 1, "duration": duration, "nominal_clip_duration": nominal, "scenes": scenes}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("whisper_json", type=Path)
    parser.add_argument("output", type=Path)
    duration = parser.add_mutually_exclusive_group(required=True)
    duration.add_argument("--audio-duration", type=float)
    duration.add_argument("--media", type=Path)
    parser.add_argument("--nominal-clip-duration", type=float, default=8.0)
    parser.add_argument("--gap-threshold", type=float, default=0.3)
    parser.add_argument("--gap-window", type=float, default=3.0)
    parser.add_argument("--ffprobe", default="ffprobe")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)
    try:
        segments = validate_segments(load_json(args.whisper_json))
        media_duration = probe_duration(args.media, args.ffprobe) if args.media else args.audio_duration
        plan = build_plan(segments, media_duration, args.nominal_clip_duration, args.gap_threshold, args.gap_window)
        write_json(args.output, plan, args.overwrite)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
