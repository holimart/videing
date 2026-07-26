import importlib.util
import os
import pathlib
import tempfile
import unittest


SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "segment-reference-with-models.py"
SPEC = importlib.util.spec_from_file_location("model_pipeline", SCRIPT)
pipeline = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(pipeline)


class ReferenceModelPipelineTests(unittest.TestCase):
    def test_auto_mode_and_sibling_artifacts_keep_video_destination_empty(self):
        output = pathlib.Path("/work/reference-semantic-video")
        with tempfile.TemporaryDirectory() as temporary:
            self.assertEqual("video", pipeline.infer_mode(pathlib.Path(temporary), "auto"))
        paths = pipeline.derived_paths(output, "video")
        self.assertEqual(pathlib.Path("/work/reference-semantic-video.grounding-dino-proposals.json"), paths["proposals"])
        self.assertEqual(pathlib.Path("/work/reference-semantic-video.pipeline.json"), paths["pipeline"])
        self.assertEqual(pathlib.Path("/work/reference-semantic-video.evidence-audit.json"), paths["evidence_audit"])
        self.assertEqual(output / "sam2-video-review.json", paths["review"])
        self.assertEqual(pathlib.Path("/work/reference-semantic-video.grounding-dino-video-trace.json"), paths["detector_trace"])
        self.assertEqual(pathlib.Path("/work/reference-semantic-video.detector-segmentation-agreement"), paths["detector_agreement"])
        self.assertEqual(pathlib.Path("/work/reference-semantic-video.shot-boundaries.json"), paths["shot_boundaries"])
        self.assertNotEqual(output, paths["proposals"].parent)

    def test_image_artifacts_are_named_from_the_mask(self):
        paths = pipeline.derived_paths(pathlib.Path("/work/reference.png"), "image")
        self.assertEqual(pathlib.Path("/work/reference.grounding-dino-proposals.json"), paths["proposals"])
        self.assertEqual(pathlib.Path("/work/reference.review.json"), paths["review"])
        self.assertEqual(pathlib.Path("/work/reference.pipeline.json"), paths["pipeline"])
        self.assertEqual(pathlib.Path("/work/reference.evidence-audit.json"), paths["evidence_audit"])

    def test_video_frames_are_sorted_and_limit_extensions(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = pathlib.Path(temporary)
            for name in ("0002.jpg", "0001.png", "notes.txt"):
                (directory / name).write_bytes(b"")
            self.assertEqual(["0001.png", "0002.jpg"], [path.name for path in pipeline.video_frames(directory)])

    def test_proposal_command_preserves_requested_video_keyframe(self):
        class Arguments:
            dino_python = "python3"
            profile = pathlib.Path("profile.json")
            dino_model_directory = pathlib.Path("model")
            threshold = .4
            text_threshold = .3
            keyframe = 7
            device = "cpu"
        command = pipeline.proposal_command(Arguments(), pathlib.Path("frame.png"), pathlib.Path("proposal.json"))
        self.assertEqual("7", str(command[command.index("--frame") + 1]))
        self.assertEqual("frame.png", str(command[2]))

    def test_auto_keyframe_prefers_expected_class_support_then_score_without_later_tie_bias(self):
        trace = {"frames": [
            {"frame": 0, "detector_review": {"evidence": [{"name": "focus", "detector_score": .95, "meets_minimum_score": True}], "duplicate_box_pairs": []}},
            {"frame": 1, "detector_review": {"evidence": [{"name": "focus", "detector_score": .60, "meets_minimum_score": True}, {"name": "support", "detector_score": .41, "meets_minimum_score": True}], "duplicate_box_pairs": []}},
            {"frame": 2, "detector_review": {"evidence": [{"name": "focus", "detector_score": .60, "meets_minimum_score": True}, {"name": "support", "detector_score": .41, "meets_minimum_score": True}], "duplicate_box_pairs": []}},
        ]}
        selection = pipeline.select_video_keyframe(trace)
        self.assertEqual(1, selection["selected_frame"])
        self.assertEqual(["focus", "support"], selection["selected"]["supported_classes"])
        self.assertEqual("max_expected_class_support_then_score", selection["strategy"])

    def test_auto_keyframe_proposal_preserves_selected_trace_evidence_for_review(self):
        trace = {"profile": "example", "provenance": {"frames_directory": "frames"}, "frames": [{"frame": 3, "classes": [{"name": "focus", "box": [1, 2, 3, 4]}], "detector_review": {"evidence": [], "missing_or_weak_classes": []}}]}
        selection = pipeline.select_video_keyframe(trace)
        proposal = pipeline.proposal_from_video_trace(trace, selection, pathlib.Path("trace.json"))
        self.assertEqual("example", proposal["profile"])
        self.assertEqual(3, proposal["classes"][0].get("frame", 3))
        self.assertEqual(3, proposal["provenance"]["keyframe_selection"]["selected_frame"])
        self.assertEqual("trace.json", proposal["provenance"]["detector_trace"])
        self.assertEqual([], proposal["detector_review"]["missing_or_weak_classes"])

    def test_auto_keyframes_choose_one_seed_per_boundary_delimited_shot(self):
        trace = {"profile": "example", "frames": [
            {"frame": 0, "classes": [{"name": "focus", "frame": 0}], "detector_review": {"evidence": [{"name": "focus", "detector_score": .5, "meets_minimum_score": True}], "missing_or_weak_classes": ["support"], "duplicate_box_pairs": []}},
            {"frame": 1, "classes": [{"name": "focus", "frame": 1}], "detector_review": {"evidence": [{"name": "focus", "detector_score": .8, "meets_minimum_score": True}], "missing_or_weak_classes": [], "duplicate_box_pairs": []}},
            {"frame": 2, "classes": [{"name": "focus", "frame": 2}], "detector_review": {"evidence": [{"name": "focus", "detector_score": .6, "meets_minimum_score": True}], "missing_or_weak_classes": [], "duplicate_box_pairs": []}},
            {"frame": 3, "classes": [{"name": "focus", "frame": 3}], "detector_review": {"evidence": [{"name": "focus", "detector_score": .9, "meets_minimum_score": True}], "missing_or_weak_classes": ["support"], "duplicate_box_pairs": []}},
        ]}
        selection = pipeline.select_video_keyframes(trace, 4, {(1, 2)})
        self.assertEqual([1, 3], selection["selected_frames"])
        proposal = pipeline.proposal_from_video_trace(trace, selection)
        self.assertEqual([1, 3], [entry["frame"] for entry in proposal["classes"]])
        self.assertEqual(["support"], proposal["detector_review"]["missing_or_weak_classes"])
        self.assertEqual(2, len(proposal["detector_review"]["per_shot"]))

    def test_auto_keyframe_proposal_keeps_shot_boundary_candidate_provenance(self):
        trace = {"profile": "example", "frames": [{"frame": 0, "classes": [], "detector_review": {"evidence": [], "missing_or_weak_classes": []}}]}
        selection = pipeline.select_video_keyframe(trace)
        selection["shot_boundary_source"] = "candidate-boundaries.json"
        selection["shot_boundary_candidate"] = True
        proposal = pipeline.proposal_from_video_trace(trace, selection)
        self.assertEqual("candidate-boundaries.json", proposal["provenance"]["keyframe_selection"]["shot_boundary_source"])
        self.assertTrue(proposal["provenance"]["keyframe_selection"]["shot_boundary_candidate"])

    def test_detector_trace_and_agreement_commands_keep_evidence_outside_sam2_masks(self):
        class Arguments:
            dino_python = "python3"
            source = pathlib.Path("frames")
            profile = pathlib.Path("profile.json")
            dino_model_directory = pathlib.Path("model")
            threshold = .4
            text_threshold = .3
            device = "cpu"
            output = pathlib.Path("masks")
        paths = pipeline.derived_paths(Arguments.output, "video")
        trace = pipeline.detector_trace_command(Arguments(), paths["detector_trace"])
        agreement = pipeline.detector_agreement_command(Arguments(), paths)
        self.assertIn("propose-semantic-video-grounding-dino.py", str(trace[1]))
        self.assertEqual(str(paths["detector_trace"]), str(agreement[2]))
        self.assertEqual(str(paths["detector_agreement"]), str(agreement[4]))

    def test_shot_boundary_candidate_command_uses_sibling_report_and_configured_threshold(self):
        class Arguments:
            source = pathlib.Path("frames")
            shot_boundary_histogram_distance = .42
        paths = pipeline.derived_paths(pathlib.Path("masks"), "video")
        command = pipeline.shot_boundary_command(Arguments(), paths["shot_boundaries"])
        self.assertIn("detect-video-shot-boundaries.py", str(command[1]))
        self.assertEqual(paths["shot_boundaries"], command[3])
        self.assertEqual("0.42", str(command[command.index("--minimum-histogram-distance") + 1]))

    def test_video_segmentation_command_passes_reviewed_shot_boundaries_only_for_video(self):
        class Arguments:
            sam2_python = "python3"
            output = pathlib.Path("masks")
            profile = pathlib.Path("profile.json")
            sam2_model_config = "config.yaml"
            sam2_checkpoint = pathlib.Path("checkpoint.pt")
            device = "cpu"
            shot_boundaries = pathlib.Path("boundaries.json")
        video = pipeline.segmentation_command(Arguments(), "video", pathlib.Path("frames"), pathlib.Path("prompts.json"))
        self.assertEqual("boundaries.json", str(video[video.index("--shot-boundaries") + 1]))
        image = pipeline.segmentation_command(Arguments(), "image", pathlib.Path("reference.png"), pathlib.Path("prompts.json"))
        self.assertNotIn("--shot-boundaries", image)

    def test_exploratory_image_audit_command_uses_all_review_evidence(self):
        class Arguments:
            profile = pathlib.Path("profile.json")
        paths = pipeline.derived_paths(pathlib.Path("/work/reference.png"), "image")
        command = pipeline.evidence_audit_command(Arguments(), pathlib.Path("proposal.json"), paths)
        self.assertIn("audit-model-segmentation-evidence.py", str(command[1]))
        self.assertEqual(pathlib.Path("proposal.json"), command[2])
        self.assertEqual(paths["review"], command[3])
        self.assertEqual(paths["pipeline"], command[4])
        self.assertEqual(paths["evidence_audit"], command[5])

    def test_video_audit_command_uses_trace_review_and_agreement_plan(self):
        class Arguments:
            profile = pathlib.Path("profile.json")
        paths = pipeline.derived_paths(pathlib.Path("/work/reference-semantic-video"), "video")
        command = pipeline.video_evidence_audit_command(Arguments(), paths)
        self.assertIn("audit-model-segmentation-video-evidence.py", str(command[1]))
        self.assertEqual(paths["detector_trace"], command[2])
        self.assertEqual(paths["review"], command[3])
        self.assertEqual(paths["detector_agreement"] / "detector-segmentation-review-plan.json", command[4])
        self.assertEqual(paths["pipeline"], command[5])
        self.assertEqual(paths["evidence_audit"], command[6])

    def test_proposal_evidence_warning_only_surfaces_missing_or_weak_classes(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = pathlib.Path(temporary) / "proposal.json"
            path.write_text('{"detector_review":{"missing_or_weak_classes":["support", "label"]}}', encoding="utf-8")
            self.assertEqual("REVIEW: detector evidence is missing or weak for support, label; inspect the source and add/reject prompts explicitly.", pipeline.proposal_evidence_warning(path))
            path.write_text('{"detector_review":{"missing_or_weak_classes":[]}}', encoding="utf-8")
            self.assertIsNone(pipeline.proposal_evidence_warning(path))

    def test_proposal_evidence_warning_includes_near_duplicate_class_boxes(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = pathlib.Path(temporary) / "proposal.json"
            path.write_text('{"detector_review":{"missing_or_weak_classes":[],"duplicate_box_pairs":[{"classes":["product","label"]}]}}', encoding="utf-8")
            self.assertEqual("REVIEW: detector boxes nearly duplicate across classes: product/label; inspect the source and add/reject prompts explicitly.", pipeline.proposal_evidence_warning(path))

    def test_run_isolates_inherited_pythonpath_between_model_runtimes(self):
        original = os.environ.get("PYTHONPATH")
        try:
            os.environ["PYTHONPATH"] = "/dino-only"
            captured = {}
            original_run = pipeline.subprocess.run
            pipeline.subprocess.run = lambda _command, **kwargs: captured.update(kwargs)
            pipeline.run(["python", "script.py"])
            self.assertNotIn("PYTHONPATH", captured["env"])
            pipeline.run(["python", "script.py"], "/sam2-only")
            self.assertEqual("/sam2-only", captured["env"]["PYTHONPATH"])
        finally:
            pipeline.subprocess.run = original_run
            if original is None: os.environ.pop("PYTHONPATH", None)
            else: os.environ["PYTHONPATH"] = original


if __name__ == "__main__":
    unittest.main()
