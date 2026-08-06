#!/usr/bin/env python3
"""Build or execute a safe ffmpeg scene assembly command."""

import argparse
import json
import math
import subprocess
from pathlib import Path

from _video_example_common import load_json, positive_number, probe_duration, require_executable, require_file, write_json


def validate_plan(plan):
    if not isinstance(plan, dict) or not isinstance(plan.get("scenes"), list) or not plan["scenes"]:
        raise ValueError("plan must contain a non-empty scenes array")
    previous_end = 0.0
    result = []
    for index, scene in enumerate(plan["scenes"]):
        if not isinstance(scene, dict):
            raise ValueError(f"scene {index} must be an object")
        start = float(scene.get("start", -1))
        end = float(scene.get("end", -1))
        if not math.isfinite(start) or not math.isfinite(end) or abs(start - previous_end) > 1e-5 or end <= start:
            raise ValueError("scenes must form a contiguous, positive timeline starting at zero")
        clips = scene.get("generated_clips", [])
        if not isinstance(clips, list) or not all(isinstance(item, str) for item in clips):
            raise ValueError(f"scene {index} generated_clips must be a string array")
        result.append({"id": scene.get("id", f"scene-{index + 1:03d}"), "start": start, "end": end, "clips": clips})
        previous_end = end
    return result


def build_ffmpeg_command(scenes, output, filter_script, master_audio=None, fallback_video=None,
                         width=1280, height=720, fps=24.0, ffmpeg="ffmpeg", probe=None):
    if width <= 0 or height <= 0 or fps <= 0:
        raise ValueError("width, height, and fps must be positive")
    argv = [ffmpeg, "-hide_banner", "-nostdin", "-n"]
    filters = []
    labels = []
    allocations = []
    input_index = 0
    for scene in scenes:
        cursor = scene["start"]
        paths = [Path(value).expanduser().resolve() for value in scene["clips"]]
        clip_index = 0
        while cursor < scene["end"] - 1e-8:
            remaining = scene["end"] - cursor
            if clip_index < len(paths):
                path = paths[clip_index]
                available = probe(path) if probe else remaining
                allocation = min(remaining, positive_number(available, f"duration of {path}"))
                argv += ["-i", str(path)]
                source = "generated"
                clip_index += 1
            elif fallback_video:
                path = Path(fallback_video).expanduser().resolve()
                allocation = remaining
                argv += ["-ss", f"{cursor:.6f}", "-t", f"{allocation:.6f}", "-i", str(path)]
                source = "fallback"
            else:
                raise ValueError(f"{scene['id']} has insufficient generated clips and no fallback video")
            if allocation <= 1e-8:
                raise ValueError(f"{scene['id']} contains a zero-length allocation")
            label = f"v{len(labels)}"
            filters.append(
                f"[{input_index}:v:0]trim=start=0:duration={allocation:.6f},setpts=PTS-STARTPTS,"
                f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
                f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={fps:g}[{label}]"
            )
            labels.append(label)
            allocations.append({"scene_id": scene["id"], "source": source, "path": str(path),
                                "timeline_start": round(cursor, 6), "duration": round(allocation, 6)})
            cursor += allocation
            input_index += 1
    filters.append("".join(f"[{label}]" for label in labels) + f"concat=n={len(labels)}:v=1:a=0[vout]")
    total = scenes[-1]["end"]
    if master_audio:
        argv += ["-i", str(Path(master_audio).expanduser().resolve())]
        filters.append(f"[{input_index}:a:0]atrim=start=0:duration={total:.6f},asetpts=PTS-STARTPTS[aout]")
    argv += ["-filter_complex_script", str(filter_script), "-map", "[vout]"]
    if master_audio:
        argv += ["-map", "[aout]", "-c:a", "aac", "-b:a", "192k"]
    argv += ["-t", f"{total:.6f}", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(output)]
    return argv, ";\n".join(filters) + "\n", allocations


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--fallback-video", type=Path)
    parser.add_argument("--master-audio", type=Path)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--filter-script", type=Path, required=True)
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--height", type=int, default=720)
    parser.add_argument("--fps", type=float, default=24)
    parser.add_argument("--ffmpeg", default="ffmpeg")
    parser.add_argument("--ffprobe", default="ffprobe")
    parser.add_argument("--execute", action="store_true", help="execute; default only writes command manifest")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.output.exists():
            raise ValueError(f"refusing to overwrite output {args.output}")
        if not args.output.resolve().parent.is_dir():
            raise ValueError(f"output parent does not exist: {args.output.resolve().parent}")
        if args.manifest.exists() and not args.overwrite:
            raise ValueError(f"refusing to overwrite {args.manifest}; pass --overwrite")
        if args.filter_script.exists() and not args.overwrite:
            raise ValueError(f"refusing to overwrite {args.filter_script}; pass --overwrite")
        scenes = validate_plan(load_json(args.plan))
        for scene in scenes:
            scene["clips"] = [str((args.plan.resolve().parent / path).resolve()) if not Path(path).is_absolute() else path
                              for path in scene["clips"]]
        all_media = [Path(item) for scene in scenes for item in scene["clips"]]
        if args.fallback_video:
            all_media.append(args.fallback_video)
        if args.master_audio:
            all_media.append(args.master_audio)
        durations = {}
        for media in all_media:
            require_file(media, "media input")
            durations[str(media.expanduser().resolve())] = probe_duration(media, args.ffprobe)
        timeline_duration = scenes[-1]["end"]
        if args.fallback_video and durations[str(args.fallback_video.expanduser().resolve())] + 1e-5 < timeline_duration:
            raise ValueError("fallback video is shorter than the planned timeline")
        if args.master_audio and durations[str(args.master_audio.expanduser().resolve())] + 1e-5 < timeline_duration:
            raise ValueError("master audio is shorter than the planned timeline")
        ffmpeg = require_executable(args.ffmpeg)
        require_executable(args.ffprobe)
        command, filter_text, allocations = build_ffmpeg_command(
            scenes, args.output.resolve(), args.filter_script.resolve(), args.master_audio,
            args.fallback_video, args.width, args.height, args.fps, ffmpeg,
            lambda path: durations[str(path.expanduser().resolve())],
        )
        args.filter_script.parent.mkdir(parents=True, exist_ok=True)
        args.filter_script.write_text(filter_text, encoding="utf-8")
        write_json(args.manifest, {"argv": command, "allocations": allocations, "executed": args.execute}, args.overwrite)
        if args.execute:
            subprocess.run(command, check=True)
        else:
            print(json.dumps(command))
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
