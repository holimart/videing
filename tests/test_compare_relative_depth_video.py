import importlib.util
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest


SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "compare-relative-depth-video.py"
SPEC = importlib.util.spec_from_file_location("relative_depth_video", SCRIPT)
video = importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(video)


class RelativeDepthVideoTests(unittest.TestCase):
    def test_pairs_maps_by_identical_stem_in_deterministic_order(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary); reference, generated = root / "reference", root / "generated"; reference.mkdir(); generated.mkdir()
            for directory in (reference, generated):
                for name in ("depth_0010.png", "depth_0002.png"):
                    (directory / name).write_bytes(b"x")
            self.assertEqual(["depth_0002", "depth_0010"], [name for name, _, _ in video.paired_maps(reference, generated)])

    def test_pairs_reject_missing_frame_evidence(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary); reference, generated = root / "reference", root / "generated"; reference.mkdir(); generated.mkdir()
            (reference / "depth_0000.png").write_bytes(b"x"); (generated / "depth_0001.png").write_bytes(b"x")
            with self.assertRaisesRegex(ValueError, "stems differ"):
                video.paired_maps(reference, generated)

    def test_normalized_alignment_maps_sparse_generated_endpoints_to_reference_endpoints(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary); reference, generated = root / "reference", root / "generated"; reference.mkdir(); generated.mkdir()
            for name in ("depth_0000.png", "depth_0001.png", "depth_0002.png", "depth_0003.png"):
                (reference / name).write_bytes(b"x")
            for name in ("depth_0000.png", "depth_0003.png"):
                (generated / name).write_bytes(b"x")
            pairs = video.paired_maps(reference, generated, "normalized")
        self.assertEqual([("depth_0000", "depth_0000.png", "depth_0000.png"), ("depth_0003", "depth_0003.png", "depth_0003.png")], [(name, reference.name, generated.name) for name, reference, generated in pairs])

    def test_semantic_map_accepts_conventional_depth_and_semantic_stems(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = pathlib.Path(temporary); expected = directory / "semantic_0003.png"; expected.write_bytes(b"x")
            self.assertEqual(expected, video.semantic_map("depth_0003", directory))

    def test_video_adapter_uses_shared_depth_decoder_that_rescales_generated_maps(self):
        source = SCRIPT.read_text(encoding="utf-8")
        self.assertIn("critic.depth(generated, width, height)", source)
        self.assertNotIn("reference/generated dimensions differ", source)

    def test_summary_and_temporal_recommendation_identify_agreement_flicker(self):
        rows = [{"frame": "depth_0000", "relative_depth_rank_correlation": .95}, {"frame": "depth_0001", "relative_depth_rank_correlation": .40}]
        summary = video.summarize(rows, .25)
        self.assertAlmostEqual(.675, summary["mean_rank_correlation"])
        self.assertAlmostEqual(.55, summary["maximum_rank_correlation_step"])
        self.assertEqual("DEPTH_AGREEMENT_TEMPORAL_STEP_HIGH", video.temporal_recommendations(rows, .25)[0]["code"])

    def test_summary_suppresses_only_a_reviewed_cross_cut_step(self):
        rows = [{"frame": "depth_0000", "relative_depth_rank_correlation": .95}, {"frame": "depth_0001", "relative_depth_rank_correlation": .40}]
        summary = video.summarize(rows, .25, {1})
        self.assertIsNone(rows[1]["depth_agreement_step"])
        self.assertTrue(rows[1]["shot_boundary"])
        self.assertIsNone(summary["maximum_rank_correlation_step"])

    def test_polarity_flip_is_actionable_but_suppressed_at_a_reviewed_cut(self):
        rows = [
            {"frame": "depth_0000", "relative_depth_rank_correlation": .9, "polarity": "same"},
            {"frame": "depth_0001", "relative_depth_rank_correlation": .9, "polarity": "inverted"},
        ]
        summary = video.summarize(rows, .25)
        self.assertEqual(1, summary["polarity_flip_count"])
        self.assertIn("DEPTH_POLARITY_FLIP", [item["code"] for item in video.temporal_recommendations(rows, .25)])
        cut_rows = [dict(row) for row in rows]
        cut_summary = video.summarize(cut_rows, .25, {1})
        self.assertEqual(0, cut_summary["polarity_flip_count"])
        self.assertNotIn("DEPTH_POLARITY_FLIP", [item["code"] for item in video.temporal_recommendations(cut_rows, .25)])

    def test_shot_boundary_indexes_validate_review_schema(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = pathlib.Path(temporary) / "cuts.json"
            path.write_text('{"boundaries": [{"from_frame": 0, "to_frame": 1}]}', encoding="utf-8")
            self.assertEqual({1}, video.shot_boundary_indexes(path, 2))
            path.write_text('{"boundaries": [{"from_frame": 0, "to_frame": 2}]}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "adjacent"):
                video.shot_boundary_indexes(path, 3)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "ffmpeg and ffprobe are required")
    def test_cli_emits_frame_and_temporal_repairs_for_bad_video_frame(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary); reference, generated, output = root / "reference", root / "generated", root / "output"; reference.mkdir(); generated.mkdir()
            for name, pixels in (("depth_0000.pgm", [0, 85, 170, 255]), ("depth_0001.pgm", [0, 85, 170, 255])):
                (reference / name).write_bytes(b"P5\n2 2\n255\n" + bytes(pixels))
            (generated / "depth_0000.pgm").write_bytes(b"P5\n2 2\n255\n" + bytes([0, 85, 170, 255]))
            (generated / "depth_0001.pgm").write_bytes(b"P5\n2 2\n255\n" + bytes([0, 255, 85, 170]))
            completed = subprocess.run([sys.executable, str(SCRIPT), str(reference), str(generated), str(output), "--minimum-rank-correlation", ".75", "--maximum-rank-correlation-step", ".25"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=False)
            self.assertEqual(0, completed.returncode, completed.stderr)
            plan = json.loads((output / "relative-depth-video-repair-plan.json").read_text(encoding="utf-8"))
        self.assertIn("DEPTH_ORDER_CORRELATION_LOW", [item["code"] for item in plan["recommendations"]])
        self.assertIn("DEPTH_AGREEMENT_TEMPORAL_STEP_HIGH", [item["code"] for item in plan["recommendations"]])
