import importlib.util
import pathlib
import tempfile
import unittest


SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "convert-video-depth-anything-output.py"
SPEC = importlib.util.spec_from_file_location("video_depth_convert", SCRIPT)
converter = importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(converter)


class VideoDepthAnythingConversionTests(unittest.TestCase):
    def test_sequence_normalization_uses_one_range_across_all_frames(self):
        maps, low, high = converter.normalize_sequence([[[1, 2]], [[3, 5]]])
        self.assertEqual((2, 1, 2), maps.shape)
        self.assertEqual(1.0, low); self.assertEqual(5.0, high)
        self.assertEqual(0, int(maps[0, 0, 0]))
        self.assertEqual(65535, int(maps[1, 0, 1]))
        self.assertGreater(int(maps[1, 0, 0]), int(maps[0, 0, 1]))

    def test_sequence_normalization_rejects_flat_depth(self):
        with self.assertRaisesRegex(ValueError, "flat"):
            converter.normalize_sequence([[[1]], [[1]]])

    def test_checkpoint_provenance_binds_exact_weight_bytes(self):
        with tempfile.TemporaryDirectory() as temporary:
            checkpoint = pathlib.Path(temporary) / "model.pth"; checkpoint.write_bytes(b"local-video-depth-weight")
            provenance = converter.checkpoint_provenance(checkpoint)
            expected_hash = converter.sha256(checkpoint)
        self.assertEqual(str(checkpoint), provenance["path"])
        self.assertEqual(expected_hash, provenance["sha256"])
