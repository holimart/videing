import argparse
import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "research" / "ai-video-methods-2026" / "runnable-examples" / "tools"
sys.path.insert(0, str(TOOLS))


def load_script(name):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), TOOLS / name)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


PLAN = load_script("plan-scenes.py")
ASSEMBLE = load_script("assemble-scenes.py")
CHARACTER = load_script("create-character-pack.py")
COMFY = load_script("submit-comfyui-workflow.py")
RUNNER = load_script("run-free-video-tool.py")
GRADIO = load_script("invoke-gradio-space.py")
SVD = load_script("run-diffusers-svd.py")


class ScenePlannerTests(unittest.TestCase):
    def test_phrase_gap_boundaries_partial_scene_and_clips_needed(self):
        segments = PLAN.validate_segments({"segments": [
            {"start": 0.0, "end": 6.0, "text": "First"},
            {"start": 7.0, "end": 15.0, "text": "Second"},
            {"start": 16.2, "end": 20.0, "text": "Third"},
        ]})
        plan = PLAN.build_plan(segments, 20.5, 8.0, 0.3, 3.0)
        self.assertEqual([(s["start"], s["end"]) for s in plan["scenes"]], [(0.0, 6.0), (6.0, 15.0), (15.0, 20.5)])
        self.assertEqual([s["clips_needed"] for s in plan["scenes"]], [1, 2, 1])
        self.assertEqual(plan["scenes"][-1]["duration"], 5.5)
        self.assertIn("Second", plan["scenes"][1]["transcript"])

    def test_malformed_whisper_input(self):
        with self.assertRaisesRegex(ValueError, "segments array"):
            PLAN.validate_segments({"text": "missing"})
        with self.assertRaisesRegex(ValueError, "start < end"):
            PLAN.validate_segments({"segments": [{"start": 2, "end": 1, "text": "bad"}]})


class AssemblyTests(unittest.TestCase):
    def test_exact_trims_multiple_clips_and_safe_argv(self):
        scenes = ASSEMBLE.validate_plan({"scenes": [
            {"id": "one", "start": 0, "end": 10, "generated_clips": ["a.mp4", "b.mp4"]},
            {"id": "two", "start": 10, "end": 13.25, "generated_clips": []},
        ]})
        durations = {"a.mp4": 6.0, "b.mp4": 8.0}
        argv, filters, allocations = ASSEMBLE.build_ffmpeg_command(
            scenes, Path("out.mp4"), Path("filters.txt"), master_audio=Path("audio.wav"),
            fallback_video=Path("fallback.mp4"), probe=lambda path: durations[path.name],
        )
        self.assertIsInstance(argv, list)
        self.assertNotIn("shell=True", " ".join(argv))
        self.assertIn("trim=start=0:duration=6.000000", filters)
        self.assertIn("trim=start=0:duration=4.000000", filters)
        self.assertIn("trim=start=0:duration=3.250000", filters)
        self.assertEqual(sum(item["duration"] for item in allocations), 13.25)
        self.assertEqual([item["source"] for item in allocations], ["generated", "generated", "fallback"])
        fallback_input = argv.index(str(Path("fallback.mp4").resolve()))
        self.assertEqual(argv[fallback_input - 5:fallback_input], ["-ss", "10.000000", "-t", "3.250000", "-i"])

    def test_missing_clip_without_fallback_is_rejected(self):
        scenes = ASSEMBLE.validate_plan({"scenes": [{"start": 0, "end": 1, "generated_clips": []}]})
        with self.assertRaisesRegex(ValueError, "no fallback"):
            ASSEMBLE.build_ffmpeg_command(scenes, Path("out"), Path("filter"))


class CharacterPackTests(unittest.TestCase):
    def test_hash_and_validation(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            image = base / "reference.bin"
            image.write_bytes(b"source-only-test-reference")
            spec = {
                "character_id": "fictional-1",
                "references": [{"path": image.name, "role": "front"}],
                "immutable_traits": ["short hair"],
                "mutable_wardrobe": ["coat"],
                "voice": {"model_id": None},
                "consent": {"confirmed": True, "scope": "unit test fixture"},
            }
            pack = CHARACTER.build_pack(spec, base)
            self.assertEqual(pack["references"][0]["sha256"], hashlib.sha256(image.read_bytes()).hexdigest())
            self.assertIn("no biometric", pack["notice"])
            spec["consent"]["confirmed"] = False
            with self.assertRaisesRegex(ValueError, "consent"):
                CHARACTER.build_pack(spec, base)


class AdapterTests(unittest.TestCase):
    def test_comfy_allowlist_and_dry_run_do_not_use_network(self):
        workflow = {"6": {"inputs": {"text": "old"}}, "7": {"inputs": {"seed": 1}}}
        changed = COMFY.apply_overrides(workflow, {"allowlist": ["6.inputs.text"], "values": {"6.inputs.text": "new"}})
        self.assertEqual(changed["6"]["inputs"]["text"], "new")
        self.assertEqual(workflow["6"]["inputs"]["text"], "old")
        with self.assertRaisesRegex(ValueError, "not allowlisted"):
            COMFY.apply_overrides(workflow, {"allowlist": [], "values": {"6.inputs.text": "new"}})
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            source = base / "workflow.json"
            manifest = base / "manifest.json"
            source.write_text(json.dumps(workflow), encoding="utf-8")
            with mock.patch.object(COMFY, "request_json", side_effect=AssertionError("network called")):
                self.assertEqual(COMFY.main([str(source), "--manifest", str(manifest), "--dry-run"]), 0)
            self.assertTrue(json.loads(manifest.read_text())["dry_run"])

    def test_profile_dry_run_argv_and_no_subprocess(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            checkout = base / "FaceFusion"
            checkout.mkdir()
            (checkout / "facefusion.py").write_text("", encoding="utf-8")
            source = base / "face.png"
            target = base / "video.mp4"
            source.write_bytes(b"x")
            target.write_bytes(b"y")
            with mock.patch.object(RUNNER.subprocess, "run", side_effect=AssertionError("process called")):
                manifest = base / "run.json"
                result = RUNNER.main(["facefusion", "--checkout", str(checkout), "--python", sys.executable,
                                      "--input", str(source), "--input", str(target), "--output", str(base / "out.mp4"),
                                      "--manifest", str(manifest)])
            self.assertEqual(result, 0)
            record = json.loads(manifest.read_text())
            self.assertEqual(record["upstream_revision"], RUNNER.PROFILES["facefusion"]["revision"])
            self.assertIn("--source-paths", record["argv"])
            self.assertNotIn("--source-path", record["argv"])

    def test_all_profile_argv_match_audited_interfaces(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            python = shutil.which(sys.executable)
            source = base / "source.png"
            video = base / "video.mp4"
            config = base / "job.yaml"
            text = base / "text.txt"
            for path in (source, video, config, text):
                path.write_text("fixture", encoding="utf-8")
            model_dir = base / "model"
            model_dir.mkdir()
            model_file = base / "voice.onnx"
            model_file.write_bytes(b"model")
            processed = base / "processed"
            processed.mkdir()
            checkouts = {}
            for profile_name, entrypoint in {
                "facefusion": "facefusion.py",
                "musetalk": "scripts/inference.py",
                "framepack": "demo_gradio.py",
                "wan": "generate.py",
                "vace": "vace/vace_wan_inference.py",
            }.items():
                checkout = base / profile_name
                path = checkout / entrypoint
                path.parent.mkdir(parents=True)
                path.write_text("", encoding="utf-8")
                checkouts[profile_name] = checkout.resolve()

            def arguments(profile, checkout=None, model=None, inputs=None, output=None, prompt=None, mode="animation"):
                return argparse.Namespace(
                    checkout=checkout, executable=python, python=python, model=model,
                    input=inputs or [], output=output, prompt=prompt, animate_mode=mode,
                )

            output = (base / "out.mp4").resolve()
            face, _ = RUNNER.prepare("facefusion", arguments(
                "facefusion", checkouts["facefusion"], inputs=[source, video], output=output))
            self.assertEqual(face, [python, str(checkouts["facefusion"] / "facefusion.py"), "headless-run",
                                    "--source-paths", str(source.resolve()), "--target-path", str(video.resolve()),
                                    "--output-path", str(output)])

            muse_output = (base / "muse-output").resolve()
            muse, muse_expected = RUNNER.prepare("musetalk", arguments(
                "musetalk", checkouts["musetalk"], inputs=[config], output=muse_output))
            self.assertEqual(muse, [python, "-m", "scripts.inference", "--inference_config", str(config.resolve()),
                                    "--result_dir", str(muse_output), "--version", "v15"])
            self.assertEqual(muse_expected["path"], str(muse_output / "v15"))

            framepack, framepack_expected = RUNNER.prepare("framepack", arguments(
                "framepack", checkouts["framepack"]))
            self.assertEqual(framepack, [python, "demo_gradio.py"])
            self.assertEqual(framepack_expected["path"], str(checkouts["framepack"] / "outputs"))

            t2v, _ = RUNNER.prepare("wan22-t2v", arguments(
                "wan22-t2v", checkouts["wan"], model=model_dir, output=output, prompt="test prompt"))
            self.assertEqual(t2v, [python, "generate.py", "--task", "t2v-A14B", "--ckpt_dir", str(model_dir.resolve()),
                                   "--prompt", "test prompt", "--save_file", str(output)])

            i2v, _ = RUNNER.prepare("wan22-i2v", arguments(
                "wan22-i2v", checkouts["wan"], model=model_dir, inputs=[source], output=output, prompt="move"))
            self.assertEqual(i2v, [python, "generate.py", "--task", "i2v-A14B", "--ckpt_dir", str(model_dir.resolve()),
                                   "--image", str(source.resolve()), "--prompt", "move", "--save_file", str(output)])

            animate, _ = RUNNER.prepare("wan22-animate", arguments(
                "wan22-animate", checkouts["wan"], model=model_dir, inputs=[processed], output=output,
                mode="replacement"))
            self.assertEqual(animate, [python, "generate.py", "--task", "animate-14B", "--ckpt_dir",
                                       str(model_dir.resolve()), "--src_root_path", str(processed.resolve()),
                                       "--refert_num", "1", "--replace_flag", "--use_relighting_lora",
                                       "--save_file", str(output)])

            vace, _ = RUNNER.prepare("vace", arguments(
                "vace", checkouts["vace"], model=model_dir, inputs=[video], output=output, prompt="edit"))
            self.assertEqual(vace, [python, "vace/vace_wan_inference.py", "--ckpt_dir", str(model_dir.resolve()),
                                    "--src_video", str(video.resolve()), "--prompt", "edit", "--save_file", str(output)])

            piper, _ = RUNNER.prepare("piper", arguments(
                "piper", model=model_file, inputs=[text], output=(base / "voice.wav").resolve()))
            self.assertEqual(piper, [python, "--model", str(model_file.resolve()), "--input-file", str(text.resolve()),
                                     "--output-file", str((base / "voice.wav").resolve())])

    def test_svd_dry_run_is_local_and_does_not_import_ml_packages(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            model = base / "svd"
            model.mkdir()
            (model / "model_index.json").write_text("{}", encoding="utf-8")
            image = base / "image.png"
            image.write_bytes(b"not-decoded-during-dry-run")
            output = base / "output.mp4"
            with mock.patch.dict(sys.modules, {"torch": None, "diffusers": None, "PIL": None, "transformers": None}):
                with mock.patch("urllib.request.urlopen", side_effect=AssertionError("network called")):
                    self.assertEqual(SVD.main(["--model", str(model), "--image", str(image),
                                               "--output", str(output)]), 0)
            contract = SVD.build_contract(model, image, output, 42, 25, 7, 2)
            self.assertTrue(contract["local_files_only"])
            self.assertEqual(contract["variant"], "fp16")

    def test_gradio_dry_run_has_no_optional_import_or_network(self):
        with mock.patch.dict(sys.modules, {"gradio_client": None}):
            self.assertEqual(GRADIO.main(["owner/user-selected-space", "--api-name", "/predict"]), 0)


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "ffmpeg/ffprobe unavailable")
class FfmpegSmokeTest(unittest.TestCase):
    def test_safe_command_renders_exact_short_timeline(self):
        common = load_script("_video_example_common.py")
        ffmpeg = common.require_executable("ffmpeg")
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            source = base / "source.mp4"
            output = base / "output.mp4"
            script = base / "filter.txt"
            subprocess.run([ffmpeg, "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i",
                            "color=c=black:s=32x32:r=10", "-frames:v", "5", "-c:v", "libx264", str(source)], check=True)
            scenes = ASSEMBLE.validate_plan({"scenes": [
                {"start": 0, "end": 0.3, "generated_clips": [str(source)]},
            ]})
            argv, filters, _ = ASSEMBLE.build_ffmpeg_command(
                scenes, output, script, ffmpeg=ffmpeg,
                probe=lambda path: common.probe_duration(path), width=32, height=32, fps=10,
            )
            script.write_text(filters, encoding="utf-8")
            subprocess.run(argv, check=True, capture_output=True)
            self.assertAlmostEqual(common.probe_duration(output), 0.3, delta=0.11)


if __name__ == "__main__":
    unittest.main()
