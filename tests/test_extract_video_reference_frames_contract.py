import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = (ROOT / "scripts" / "extract-video-reference-frames.sh").read_text(encoding="utf-8")


class ExtractVideoReferenceFramesContractTests(unittest.TestCase):
    def test_extractor_refuses_overwrite_and_records_reproducible_provenance(self):
        self.assertIn("Refusing to overwrite existing output directory", SCRIPT)
        self.assertIn("source_sha256", SCRIPT)
        self.assertIn("sample_fps", SCRIPT)
        self.assertIn("requested_frame_count", SCRIPT)
        self.assertIn("frame_count", SCRIPT)

    def test_extractor_uses_numbered_pngs_accepted_by_video_segmentation(self):
        self.assertIn('"$OUTPUT/%04d.png"', SCRIPT)
        self.assertIn("-start_number 0", SCRIPT)
        self.assertIn("ffprobe", SCRIPT)

    def test_extractor_supports_exact_even_frame_counts_without_conflicting_fps(self):
        self.assertIn("--frame-count", SCRIPT)
        self.assertIn("--fps and --frame-count are mutually exclusive", SCRIPT)
        self.assertIn("count/duration", SCRIPT)


if __name__ == "__main__":
    unittest.main()
