import importlib.util
import pathlib
import tempfile
import unittest


SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "predict-depth-local.py"
SPEC = importlib.util.spec_from_file_location("predict_depth_local", SCRIPT)
adapter = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(adapter)


class LocalDepthAdapterTests(unittest.TestCase):
    def test_normalization_preserves_relative_order_in_uint16_range(self):
        result = adapter.normalize_depth([[2.0, 4.0], [3.0, 6.0]])
        self.assertEqual("uint16", str(result.dtype))
        self.assertEqual(0, int(result[0, 0]))
        self.assertEqual(65535, int(result[1, 1]))
        self.assertLess(int(result[1, 0]), int(result[0, 1]))

    def test_flat_or_nonfinite_depth_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "flat"):
            adapter.normalize_depth([[1.0, 1.0]])
        with self.assertRaisesRegex(ValueError, "finite"):
            adapter.normalize_depth([[float("nan"), 1.0]])

    def test_model_directory_requires_local_config_before_model_import(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            with self.assertRaisesRegex(ValueError, "config.json"):
                adapter.model_directory(root)
            (root / "config.json").write_text("{}", encoding="utf-8")
            self.assertEqual(root, adapter.model_directory(root))

    def test_provenance_binds_depth_output_to_local_source_and_model_config(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = pathlib.Path(temporary)
            image, model, output = directory / "input.png", directory / "model", directory / "depth.png"
            image.write_bytes(b"source-image")
            model.mkdir(); (model / "config.json").write_text("{}", encoding="utf-8")
            output.write_bytes(b"depth-map")
            result = adapter.provenance(image, model, output, "cuda", 4, 3)
        self.assertEqual("local Transformers relative-depth inference", result["source"])
        self.assertEqual(64, len(result["source_image_sha256"]))
        self.assertEqual(64, len(result["model_config_sha256"]))
        self.assertEqual(64, len(result["output_depth_sha256"]))
        self.assertTrue(result["local_files_only"])
        self.assertEqual("normalized relative depth; not metric geometry", result["depth_kind"])


if __name__ == "__main__":
    unittest.main()
