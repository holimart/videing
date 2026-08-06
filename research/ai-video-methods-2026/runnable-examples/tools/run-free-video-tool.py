#!/usr/bin/env python3
"""Validate and dry-run selected external open video/speech tools."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

from _video_example_common import require_dir, require_executable, require_file, write_json


PROFILES = {
    "facefusion": {"revision": "3f81a8a78454089d720b8f318a12ae1702c4633b", "checkout": True, "entrypoint": "facefusion.py", "model": False, "inputs": 2, "output": "file", "build": lambda a: [a.python, str(a.checkout / "facefusion.py"), "headless-run", "--source-paths", str(a.input[0]), "--target-path", str(a.input[1]), "--output-path", str(a.output)]},
    "musetalk": {"revision": "0a89dec45a0192b824e3cf4daf96c239440c5ed8", "checkout": True, "entrypoint": "scripts/inference.py", "model": False, "inputs": 1, "output": "directory", "build": lambda a: [a.python, "-m", "scripts.inference", "--inference_config", str(a.input[0]), "--result_dir", str(a.output), "--version", "v15"]},
    "framepack": {"revision": "97fe5dbe06ac1f337ece08935b1076a35eefeeb9", "checkout": True, "entrypoint": "demo_gradio.py", "model": False, "inputs": 0, "output": None, "build": lambda a: [a.python, "demo_gradio.py"]},
    "wan22-t2v": {"revision": "42bf4cfaa384bc21833865abc2f9e6c0e67233dc", "checkout": True, "entrypoint": "generate.py", "model": "directory", "inputs": 0, "output": "file", "prompt": True, "build": lambda a: [a.python, "generate.py", "--task", "t2v-A14B", "--ckpt_dir", str(a.model), "--prompt", a.prompt, "--save_file", str(a.output)]},
    "wan22-i2v": {"revision": "42bf4cfaa384bc21833865abc2f9e6c0e67233dc", "checkout": True, "entrypoint": "generate.py", "model": "directory", "inputs": 1, "output": "file", "prompt": True, "build": lambda a: [a.python, "generate.py", "--task", "i2v-A14B", "--ckpt_dir", str(a.model), "--image", str(a.input[0]), "--prompt", a.prompt, "--save_file", str(a.output)]},
    "wan22-animate": {"revision": "42bf4cfaa384bc21833865abc2f9e6c0e67233dc", "checkout": True, "entrypoint": "generate.py", "model": "directory", "inputs": 1, "input_dirs": True, "output": "file", "build": lambda a: [a.python, "generate.py", "--task", "animate-14B", "--ckpt_dir", str(a.model), "--src_root_path", str(a.input[0]), "--refert_num", "1"] + (["--replace_flag", "--use_relighting_lora"] if a.animate_mode == "replacement" else []) + ["--save_file", str(a.output)]},
    "vace": {"revision": "48eb44f1c4be87cc65a98bff985a26976841e9f3", "checkout": True, "entrypoint": "vace/vace_wan_inference.py", "model": "directory", "inputs": 1, "output": "file", "prompt": True, "build": lambda a: [a.python, "vace/vace_wan_inference.py", "--ckpt_dir", str(a.model), "--src_video", str(a.input[0]), "--prompt", a.prompt, "--save_file", str(a.output)]},
    "piper": {"revision": "dc0003c468ea17c9601c77c89a8d86fc9b11248d", "checkout": False, "model": "file", "inputs": 1, "output": "file", "executable": True, "build": lambda a: [a.executable, "--model", str(a.model), "--input-file", str(a.input[0]), "--output-file", str(a.output)]},
}


def prepare(profile_name, args):
    profile = PROFILES[profile_name]
    if len(args.input) != profile["inputs"]:
        raise ValueError(f"{profile_name} requires exactly {profile['inputs']} --input value(s)")
    if profile.get("checkout"):
        if args.checkout is None:
            raise ValueError(f"{profile_name} requires --checkout")
        args.checkout = require_dir(args.checkout, "checkout")
        require_file(args.checkout / profile["entrypoint"], "upstream entrypoint")
        args.python = require_executable(args.python)
    if profile.get("executable"):
        args.executable = require_executable(args.executable)
    if profile.get("model"):
        if args.model is None:
            raise ValueError(f"{profile_name} requires --model")
        validator = require_dir if profile["model"] == "directory" else require_file
        args.model = validator(args.model, "model")
    if profile.get("prompt") and not args.prompt:
        raise ValueError(f"{profile_name} requires --prompt")
    validator = require_dir if profile.get("input_dirs") else require_file
    args.input = [validator(path, "input") for path in args.input]
    if profile["output"] and args.output is None:
        raise ValueError(f"{profile_name} requires --output")
    if args.output is not None:
        args.output = args.output.expanduser().resolve()
        if args.output.exists():
            raise ValueError(f"refusing to overwrite output {args.output}")
        if not args.output.parent.is_dir():
            raise ValueError(f"output parent does not exist: {args.output.parent}")
    command = profile["build"](args)
    if profile["output"] == "file":
        expected = {"kind": "exact_file", "path": str(args.output)}
    elif profile["output"] == "directory":
        expected = {"kind": "upstream_managed_directory", "path": str(args.output / "v15"), "pattern": "*.mp4"}
    else:
        expected = {"kind": "upstream_managed_directory", "path": str(args.checkout / "outputs"), "pattern": "*.mp4"}
    return command, expected


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=sorted(PROFILES))
    parser.add_argument("--checkout", type=Path)
    parser.add_argument("--executable", default="piper")
    parser.add_argument("--python", default=sys.executable)
    parser.add_argument("--model", type=Path)
    parser.add_argument("--input", type=Path, action="append", default=[])
    parser.add_argument("--output", type=Path)
    parser.add_argument("--prompt")
    parser.add_argument("--animate-mode", choices=("animation", "replacement"), default="animation")
    parser.add_argument("--manifest", type=Path, help="optional JSON command/output contract")
    parser.add_argument("--execute", action="store_true", help="execute; dry-run is the default")
    args = parser.parse_args(argv)
    try:
        command, expected = prepare(args.profile, args)
        record = {"profile": args.profile, "upstream_revision": PROFILES[args.profile]["revision"],
                  "argv": command, "cwd": str(args.checkout) if PROFILES[args.profile].get("checkout") else None,
                  "expected_output": expected, "executed": args.execute}
        print(json.dumps(record, indent=2))
        if args.execute:
            kwargs = {"check": True, "cwd": str(args.checkout)} if PROFILES[args.profile].get("checkout") else {"check": True}
            subprocess.run(command, **kwargs)
        if args.manifest:
            write_json(args.manifest, record)
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
