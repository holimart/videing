#!/usr/bin/env python3
"""SANITIZED, NON-RUNNABLE historical assembly sketch.

The original emitted a shell command and optionally used shell=True. Both were
removed. Use ../tools/assemble-scenes.py, which builds an argv list instead.
"""


NORMALIZE = (
    "scale=1280:720:force_original_aspect_ratio=decrease,"
    "pad=1280:720:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=24"
)


def allocation_duration(scene):
    return scene["end"] - scene["start"]
