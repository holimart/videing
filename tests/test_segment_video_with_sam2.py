import importlib.util
import json
import pathlib
import tempfile
import unittest


SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "segment-video-with-sam2.py"
SPEC = importlib.util.spec_from_file_location("sam2_video_adapter", SCRIPT)
adapter = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(adapter)
image_adapter = adapter.load_image_adapter()
critic = image_adapter.load_critic()


class Sam2VideoAdapterTests(unittest.TestCase):
    def test_source_frames_accepts_png_and_jpeg_in_global_name_order(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = pathlib.Path(temporary)
            for name in ("frame_0002.png", "frame_0001.jpg", "frame_0003.jpeg"):
                (directory / name).touch()
            self.assertEqual(["frame_0001.jpg", "frame_0002.png", "frame_0003.jpeg"], [path.name for path in adapter.source_frames(directory)])

    def test_prepare_jpegs_uses_sam2_numeric_frame_stems(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as temporary:
            directory = pathlib.Path(temporary)
            source = directory / "source.png"; destination = directory / "jpegs"; destination.mkdir()
            Image.new("RGB", (2, 2), (1, 2, 3)).save(source)
            adapter.prepare_jpegs([source], destination)
            self.assertTrue((destination / "000000.jpg").is_file())

    def test_prompt_frame_is_preserved_for_video_tracking(self):
        profile = critic.load_profile(critic.DEFAULT_PROFILE)
        with tempfile.TemporaryDirectory() as temporary:
            path = pathlib.Path(temporary) / "prompts.json"
            path.write_text(json.dumps({"classes": [{"name": "subject", "frame": 12, "points": [[10, 20, 1]]}]}), encoding="utf-8")
            prompts = image_adapter.load_prompts(path, profile)
        self.assertEqual(12, prompts[0]["frame"])

    def test_video_prompts_allow_same_class_on_distinct_shot_frames_only(self):
        profile = critic.load_profile(critic.DEFAULT_PROFILE)
        with tempfile.TemporaryDirectory() as temporary:
            path = pathlib.Path(temporary) / "prompts.json"
            path.write_text(json.dumps({"classes": [{"name": "subject", "frame": 0, "points": [[10, 20, 1]]}, {"name": "subject", "frame": 3, "points": [[12, 20, 1]]}]}), encoding="utf-8")
            self.assertEqual([0, 3], [prompt["frame"] for prompt in image_adapter.load_prompts(path, profile, allow_repeated_class_frames=True)])
            with self.assertRaises(ValueError): image_adapter.load_prompts(path, profile)
            path.write_text(json.dumps({"classes": [{"name": "subject", "frame": 0, "points": [[10, 20, 1]]}, {"name": "subject", "frame": 0, "points": [[12, 20, 1]]}]}), encoding="utf-8")
            with self.assertRaises(ValueError): image_adapter.load_prompts(path, profile, allow_repeated_class_frames=True)

    def test_prompts_are_submitted_in_frame_order_before_z_order(self):
        prompts = [
            {"name": "label", "frame": 0, "z_order": 3},
            {"name": "support", "frame": 1, "z_order": 2},
            {"name": "product", "frame": 0, "z_order": 1},
        ]
        self.assertEqual(["product", "label", "support"], [prompt["name"] for prompt in adapter.chronological_prompts(prompts)])

    def test_late_prompt_requests_forward_and_reverse_propagation(self):
        passes = adapter.propagation_passes([{"frame": 3}, {"frame": 3}])
        self.assertEqual([{"start_frame_idx": 3, "reverse": False}, {"start_frame_idx": 3, "reverse": True}], passes)

    def test_first_frame_prompt_keeps_single_forward_propagation(self):
        self.assertEqual([{"start_frame_idx": 0, "reverse": False}], adapter.propagation_passes([{"frame": 0}, {"frame": 2}]))

    def test_shot_boundaries_partition_frames_and_bound_late_prompt_tracking(self):
        self.assertEqual([(0, 1), (2, 4)], adapter.shot_spans(5, {(1, 2)}))
        self.assertEqual(
            [{"start_frame_idx": 3, "reverse": False, "max_frame_num_to_track": 1}, {"start_frame_idx": 3, "reverse": True, "max_frame_num_to_track": 1}],
            adapter.propagation_passes([{"frame": 3}], 2, 4),
        )

    def test_shot_boundary_json_rejects_nonadjacent_or_out_of_range_pairs(self):
        import json
        with tempfile.TemporaryDirectory() as temporary:
            path = pathlib.Path(temporary) / "boundaries.json"
            path.write_text(json.dumps({"boundaries": [{"from_frame": 1, "to_frame": 2}]}), encoding="utf-8")
            self.assertEqual({(1, 2)}, adapter.shot_boundary_pairs(path, 4))
            path.write_text(json.dumps({"boundaries": [{"from_frame": 1, "to_frame": 4}]}), encoding="utf-8")
            with self.assertRaises(ValueError): adapter.shot_boundary_pairs(path, 4)

    def test_cuda_inference_uses_sam2_bfloat16_autocast(self):
        calls = []

        class FakeTorch:
            bfloat16 = "bf16"

            @staticmethod
            def autocast(**kwargs):
                calls.append(kwargs)
                return object()

        adapter.inference_context(FakeTorch, "cuda:0")
        self.assertEqual([{"device_type": "cuda", "dtype": "bf16"}], calls)

    def test_cpu_inference_context_does_not_request_cuda_autocast(self):
        class FakeTorch:
            def autocast(self, **kwargs):
                self.fail("CPU should not request CUDA autocast")

        with adapter.inference_context(FakeTorch(), "cpu"):
            pass

    def test_cpu_boolean_mask_converts_per_object_logits(self):
        self.assertEqual([[True, False], [False, True]], adapter.cpu_boolean_mask([[[1.0, -1.0], [0.0, 2.0]]]))


if __name__ == "__main__":
    unittest.main()
