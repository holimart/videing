import hashlib
import importlib.util
import pathlib
import subprocess
import sys
import tempfile
import unittest


SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "validate-review-packet.py"
SPEC = importlib.util.spec_from_file_location("review_packet", SCRIPT)
validator = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(validator)
CREATE_SPEC = importlib.util.spec_from_file_location("review_packet_create", SCRIPT.with_name("create-review-packet.py"))
creator = importlib.util.module_from_spec(CREATE_SPEC)
CREATE_SPEC.loader.exec_module(creator)


class ReviewPacketTests(unittest.TestCase):
    def test_valid_packet_resolves_relative_artifacts(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary); (root / "report.md").write_text("ok")
            packet = {"shot_id": "scene-a", "scene_revision": "abc", "profile_path": "profile.json", "render_command": "render", "artifacts": ["report.md"], "artifact_sha256": {"report.md": hashlib.sha256(b"ok").hexdigest()}, "reviewer": "human"}
            self.assertEqual({"shot_id": "scene-a", "artifact_count": 1}, validator.validate(packet, root))

    def test_packet_rejects_missing_or_unsafe_artifacts(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            packet = {"shot_id": "scene-a", "scene_revision": "abc", "profile_path": "profile.json", "render_command": "render", "artifacts": ["../secret"], "reviewer": "human"}
            with self.assertRaisesRegex(ValueError, "ARTIFACT_PATH_UNSAFE"):
                validator.validate(packet, root)
            packet.pop("reviewer")
            with self.assertRaisesRegex(ValueError, "REQUIRED_FIELD_MISSING"):
                validator.validate(packet, root)

    def test_packet_rejects_stale_artifact_hash(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary); (root / "report.md").write_text("new")
            packet = {"shot_id": "scene-a", "scene_revision": "abc", "profile_path": "profile.json", "render_command": "render", "artifacts": ["report.md"], "artifact_sha256": {"report.md": "0" * 64}, "reviewer": "human"}
            with self.assertRaisesRegex(ValueError, "ARTIFACT_HASH_MISMATCH"):
                validator.validate(packet, root)

    def test_generator_hashes_artifact_into_a_valid_packet(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary); (root / "report.md").write_text("ok")
            packet = creator.create(root, "scene-a", "abc", "profile.json", "render", "human", ["report.md"])
            self.assertEqual(64, len(packet["artifact_sha256"]["report.md"]))
            validator.validate(packet, root)

    def test_generator_cli_writes_a_packet_accepted_by_validator(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary); (root / "report.md").write_text("ok")
            output = root / "packet.json"
            completed = subprocess.run([sys.executable, str(SCRIPT.with_name("create-review-packet.py")), str(output), "--root", str(root), "--shot-id", "scene-a", "--scene-revision", "abc", "--profile-path", "profile.json", "--render-command", "render", "--reviewer", "human", "report.md"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=False)
            self.assertEqual(0, completed.returncode, completed.stderr)
            validator.validate(__import__("json").loads(output.read_text()), root)
