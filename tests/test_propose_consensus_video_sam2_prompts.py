import importlib.util
import json
import pathlib
import tempfile
import unittest


SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "propose-consensus-video-sam2-prompts.py"
SPEC = importlib.util.spec_from_file_location("consensus_video_prompts", SCRIPT)
prompts = importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(prompts)


def trace(frames): return {"profile": "traffic", "frames": frames}


class ConsensusVideoPromptTests(unittest.TestCase):
    def test_candidates_fuse_only_agreeing_boxes_at_matching_frames(self):
        first = trace([{"frame": 0, "classes": [{"name": "vehicle", "box": [0, 0, 10, 10], "detector_score": .8}]}])
        second = trace([{"frame": 0, "classes": [{"name": "vehicle", "box": [2, 0, 12, 10], "detector_score": .7}]}])
        result = prompts.candidates(first, second, .5)
        self.assertEqual([1.0, 0.0, 11.0, 10.0], result[0]["box"])
        self.assertEqual(.7, result[0]["detector_score"])

    def test_selection_prefers_adjacent_box_consistency_over_score(self):
        rows = [{"name": "vehicle", "frame": 0, "box": [0, 0, 10, 10], "detector_score": .99, "detector_consensus": {}}, {"name": "vehicle", "frame": 1, "box": [0, 0, 10, 10], "detector_score": .7, "detector_consensus": {}}, {"name": "vehicle", "frame": 2, "box": [1, 0, 11, 10], "detector_score": .7, "detector_consensus": {}}]
        selected = prompts.select_stable(rows)[0]
        self.assertEqual(1, selected["frame"])
        self.assertGreater(selected["detector_consensus"]["adjacent_temporal_box_consistency"], .8)

    def test_mismatched_trace_frames_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "frame indexes"):
            prompts.candidates(trace([{"frame": 0, "classes": []}]), trace([{"frame": 1, "classes": []}]), .5)

    def test_shot_boundary_removes_cross_cut_temporal_support(self):
        rows = [{"name": "vehicle", "frame": 0, "box": [0, 0, 10, 10], "detector_score": .8, "detector_consensus": {}}, {"name": "vehicle", "frame": 1, "box": [0, 0, 10, 10], "detector_score": .7, "detector_consensus": {}}]
        selected = prompts.select_stable(rows, {1})[0]
        self.assertEqual(0, selected["detector_consensus"]["adjacent_temporal_support"])

    def test_shot_boundary_selects_one_seed_for_each_class_in_each_shot(self):
        rows = [{"name": "vehicle", "frame": 0, "box": [0, 0, 10, 10], "detector_score": .8, "detector_consensus": {}}, {"name": "vehicle", "frame": 1, "box": [0, 0, 10, 10], "detector_score": .7, "detector_consensus": {}}]
        selected = prompts.select_stable(rows, {1})
        self.assertEqual([0, 1], [entry["frame"] for entry in selected])
        self.assertEqual([0, 1], [entry["detector_consensus"]["shot_span"] for entry in selected])

    def test_shot_seed_coverage_reports_unseeded_span_for_review(self):
        coverage = prompts.shot_seed_coverage([0, 1, 2, 3], [{"name": "vehicle", "frame": 0}], {2}, ["vehicle", "road"])
        self.assertEqual([True, False], [item["seeded"] for item in coverage])
        self.assertEqual({"shot_span": 1, "from_frame": 2, "to_frame": 3, "prompt_count": 0, "classes": [], "seeded": False, "unseeded_expected_classes": ["road", "vehicle"]}, coverage[1])

    def test_manifest_is_accepted_by_sam2_video_prompt_loader(self):
        root = SCRIPT.parents[1]
        adapter_spec = importlib.util.spec_from_file_location("sam2_adapter", root / "scripts" / "segment-reference-with-sam2.py")
        adapter = importlib.util.module_from_spec(adapter_spec); adapter_spec.loader.exec_module(adapter)
        profile = adapter.load_critic().load_profile(root / "configs" / "semantic-profiles" / "product-composition.example.json")
        entry = {"name": "product", "frame": 2, "box": [1, 2, 30, 40], "detector_score": .8, "detector_consensus": {"box_iou": .9}}
        result = prompts.manifest(profile["name"], "first.json", "second.json", .5, [entry])
        with tempfile.TemporaryDirectory() as temporary:
            path = pathlib.Path(temporary) / "consensus.json"; path.write_text(json.dumps(result), encoding="utf-8")
            loaded = adapter.load_prompts(path, profile, allow_repeated_class_frames=True)
        self.assertEqual(2, loaded[0]["frame"])
        self.assertEqual([1, 2, 30, 40], loaded[0]["box"])

    def test_selected_entry_can_carry_profile_defined_mask_order(self):
        entries = prompts.apply_profile_order([{"name": "product"}, {"name": "label"}], {"names": ["background", "product", "support", "label"]})
        self.assertEqual([1, 3], [entry["z_order"] for entry in entries])
