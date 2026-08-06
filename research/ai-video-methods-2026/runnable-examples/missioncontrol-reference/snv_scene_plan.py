#!/usr/bin/env python3
"""SANITIZED, NON-RUNNABLE historical reference from MissionControl.

The original prototype used hard-coded media paths and project-specific prompts.
This snapshot retains only its useful phrase-gap scene-boundary idea. Use the
argument-driven ../tools/plan-scenes.py instead.
"""

import math


def build_scenes(segments, audio_duration, clip_seconds=8, gap_threshold=0.3, window=3.0):
    gap_points = []
    for index, segment in enumerate(segments[:-1]):
        if segments[index + 1]["start"] - segment["end"] > gap_threshold:
            gap_points.append(segment["end"])
    cuts = [0.0]
    for index in range(1, math.ceil(audio_duration / clip_seconds)):
        grid = index * clip_seconds
        candidates = [point for point in gap_points if abs(point - grid) <= window]
        cut = min(candidates, key=lambda point: abs(point - grid)) if candidates else grid
        if cut > cuts[-1]:
            cuts.append(cut)
    cuts.append(audio_duration)
    return [{"start": start, "end": end} for start, end in zip(cuts, cuts[1:])]
