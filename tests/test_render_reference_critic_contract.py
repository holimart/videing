import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
RENDER = (ROOT / "docker" / "render-spider-castle-walkthrough.sh").read_text(encoding="utf-8")


class RenderReferenceCriticContractTests(unittest.TestCase):
    def test_temporal_analysis_synthesizes_its_own_repair_plan(self):
        self.assertIn("semantic-temporal/semantic-temporal-repair-plan.json", RENDER)
        self.assertIn("semantic-temporal/scene-repair-candidates.json", RENDER)

    def test_perceptual_critic_is_explicitly_opt_in_and_local_only(self):
        self.assertIn('REFERENCE_PERCEPTUAL_MODEL_DIRECTORY requires REFERENCE_APPEARANCE_IMAGE', RENDER)
        self.assertIn('REFERENCE_PERCEPTUAL_MODEL_DIRECTORY must contain config.json', RENDER)
        self.assertIn('compare-perceptual-reference-local.py', RENDER)
        self.assertIn('reference-perceptual/reference-perceptual-repair-plan.json', RENDER)

    def test_env_template_documents_isolated_perceptual_runtime(self):
        template = (ROOT / ".env.example").read_text(encoding="utf-8")
        for name in ("REFERENCE_PERCEPTUAL_MODEL_DIRECTORY", "REFERENCE_PERCEPTUAL_PYTHONPATH", "REFERENCE_PERCEPTUAL_CALIBRATION", "REFERENCE_PERCEPTUAL_MAXIMUM_FEATURE_DISTANCE"):
            self.assertIn(name, template)

    def test_render_hook_passes_existing_calibration_to_local_critic(self):
        self.assertIn('REFERENCE_PERCEPTUAL_CALIBRATION does not exist', RENDER)
        self.assertIn('--threshold-calibration "$REFERENCE_PERCEPTUAL_CALIBRATION"', RENDER)

    def test_render_hook_wires_reviewed_semantics_to_the_class_perceptual_critic(self):
        self.assertIn('REFERENCE_PERCEPTUAL_MAXIMUM_CLASS_PATCH_FEATURE_DISTANCE', RENDER)
        self.assertIn('--minimum-class-patch-iou', RENDER)
        self.assertIn('REFERENCE_PERCEPTUAL_MAXIMUM_CLASS_ADJACENT_FEATURE_DISTANCE', RENDER)
        self.assertIn('REFERENCE_PERCEPTUAL_MAXIMUM_CLASS_ANCHOR_FEATURE_DISTANCE', RENDER)
        self.assertIn('--minimum-class-temporal-patch-iou', RENDER)
        self.assertIn('--reference-semantic-mask "$REFERENCE_SEMANTIC_MASK"', RENDER)
        self.assertIn('--generated-semantic-directory "$OUTPUT_DIR/frames/semantic-video"', RENDER)
        self.assertIn('--profile "$PERCEPTUAL_SEMANTIC_PROFILE"', RENDER)

    def test_render_hook_forwards_paired_reviewed_shot_boundaries_to_video_comparison(self):
        self.assertIn("REFERENCE_SEMANTIC_VIDEO_SHOT_BOUNDARIES and GENERATED_SEMANTIC_VIDEO_SHOT_BOUNDARIES must be set together", RENDER)
        self.assertIn('--reference-shot-boundaries "$REFERENCE_SEMANTIC_VIDEO_SHOT_BOUNDARIES"', RENDER)
        self.assertIn('--generated-shot-boundaries "$GENERATED_SEMANTIC_VIDEO_SHOT_BOUNDARIES"', RENDER)
        template = (ROOT / ".env.example").read_text(encoding="utf-8")
        self.assertIn("REFERENCE_SEMANTIC_VIDEO_SHOT_BOUNDARIES", template)
        self.assertIn("GENERATED_SEMANTIC_VIDEO_SHOT_BOUNDARIES", template)

    def test_render_hook_runs_opt_in_cut_aware_relative_depth_video_critic(self):
        self.assertIn('REFERENCE_RELATIVE_DEPTH_VIDEO_DIR does not exist', RENDER)
        self.assertIn('compare-relative-depth-video.py', RENDER)
        self.assertIn('--alignment normalized', RENDER)
        self.assertIn('--maximum-rank-correlation-step', RENDER)
        self.assertIn('--reference-semantic-directory "$REFERENCE_SEMANTIC_VIDEO_DIR"', RENDER)
        self.assertIn('reference-relative-depth-video/relative-depth-video-repair-plan.json', RENDER)
        template = (ROOT / ".env.example").read_text(encoding="utf-8")
        self.assertIn('--minimum-depth-edge-f1 "${REFERENCE_DEPTH_VIDEO_MINIMUM_EDGE_F1:-0.50}"', RENDER)
        for name in ("REFERENCE_RELATIVE_DEPTH_VIDEO_DIR", "REFERENCE_DEPTH_VIDEO_SHOT_BOUNDARIES", "REFERENCE_DEPTH_VIDEO_MAXIMUM_RANK_CORRELATION_STEP", "REFERENCE_DEPTH_VIDEO_MINIMUM_EDGE_F1"):
            self.assertIn(name, template)

    def test_render_hook_forwards_static_depth_edge_threshold(self):
        self.assertIn('--minimum-depth-edge-f1 "${REFERENCE_DEPTH_MINIMUM_EDGE_F1:-0.50}"', RENDER)
        self.assertIn("REFERENCE_DEPTH_MINIMUM_EDGE_F1", (ROOT / ".env.example").read_text(encoding="utf-8"))

    def test_render_hook_can_derive_reference_depth_from_local_video(self):
        self.assertIn('REFERENCE_RELATIVE_DEPTH_VIDEO', RENDER)
        self.assertIn('Set only one of REFERENCE_RELATIVE_DEPTH_VIDEO_DIR or REFERENCE_RELATIVE_DEPTH_VIDEO.', RENDER)
        self.assertIn('run-video-depth-anything-local.py', RENDER)
        self.assertIn('REFERENCE_VIDEO_DEPTH_MODEL_DIRECTORY', RENDER)
        template = (ROOT / ".env.example").read_text(encoding="utf-8")
        for name in ("REFERENCE_VIDEO_DEPTH_PYTHON", "REFERENCE_VIDEO_DEPTH_REPOSITORY", "REFERENCE_VIDEO_DEPTH_MODEL_DIRECTORY"):
            self.assertIn(name, template)

    def test_render_hook_records_optional_review_only_depth_model_agreement(self):
        self.assertIn('REFERENCE_DEPTH_MODEL_AGREEMENT_DIRECTORY does not exist', RENDER)
        self.assertIn('compare-depth-model-video-traces.py', RENDER)
        self.assertIn('frames/reference-depth-model-agreement', RENDER)
        template = (ROOT / ".env.example").read_text(encoding="utf-8")
        self.assertIn("REFERENCE_DEPTH_MODEL_AGREEMENT_DIRECTORY", template)
        self.assertIn("REFERENCE_DEPTH_MODEL_AGREEMENT_MINIMUM_RANK_CORRELATION", template)

    def test_render_hook_can_withhold_depth_directives_on_model_uncertainty(self):
        self.assertIn("REFERENCE_DEPTH_REQUIRE_MODEL_AGREEMENT must be 0 or 1.", RENDER)
        self.assertIn("REFERENCE_DEPTH_REQUIRE_MODEL_AGREEMENT=1 requires REFERENCE_DEPTH_MODEL_AGREEMENT_DIRECTORY.", RENDER)
        self.assertIn("matching source provenance", RENDER)
        self.assertIn('get("source_compatibility", {}).get("status") == "match"', RENDER)
        self.assertIn("DEPTH_MODEL_REPAIR_ALLOWED", RENDER)
        self.assertIn("REFERENCE_DEPTH_REQUIRE_MODEL_AGREEMENT", (ROOT / ".env.example").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
