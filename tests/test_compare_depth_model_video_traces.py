import importlib.util
import pathlib
import tempfile
import unittest


SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "compare-depth-model-video-traces.py"
SPEC = importlib.util.spec_from_file_location("depth_model_agreement", SCRIPT)
agreement = importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(agreement)


class DepthModelAgreementTests(unittest.TestCase):
    def test_low_agreement_is_review_only_model_uncertainty(self):
        result = agreement.recommendations([{"frame": "depth_0001", "relative_depth_rank_correlation": .4}], .75)[0]
        self.assertEqual("DEPTH_MODEL_DISAGREEMENT", result["code"])
        self.assertEqual("depth_model_evidence", result["target"])
        self.assertIn("not an automatic renderer defect", result["action"])

    def test_strong_agreement_has_no_recommendation(self):
        self.assertEqual([], agreement.recommendations([{"frame": "depth_0001", "relative_depth_rank_correlation": .95}], .75))

    def test_source_provenance_marks_matching_and_mismatched_video_hashes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary); first, second = root / "first", root / "second"; first.mkdir(); second.mkdir()
            for directory, digest in ((first, "same"), (second, "same")):
                (directory / "video-depth-anything-manifest.json").write_text('{"source_video": {"path": "/source.mp4", "sha256": "' + digest + '"}}', encoding="utf-8")
            self.assertEqual("match", agreement.source_compatibility(agreement.source_provenance(first), agreement.source_provenance(second))["status"])
            (second / "video-depth-anything-manifest.json").write_text('{"source_video": {"path": "/other.mp4", "sha256": "different"}}', encoding="utf-8")
            self.assertEqual("mismatch", agreement.source_compatibility(agreement.source_provenance(first), agreement.source_provenance(second))["status"])

    def test_source_provenance_accepts_transformers_video_manifest(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = pathlib.Path(temporary)
            (directory / "relative-depth-video-manifest.json").write_text('{"provenance": {"source_video": {"path": "/source.mp4", "sha256": "abc"}}}', encoding="utf-8")
            self.assertEqual("abc", agreement.source_provenance(directory)["sha256"])
