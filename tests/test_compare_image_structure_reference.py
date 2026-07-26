import importlib.util
import pathlib
import unittest


SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "compare-image-structure-reference.py"
SPEC = importlib.util.spec_from_file_location("structure_critic", SCRIPT)
critic = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(critic)


def grayscale(values):
    return bytes(channel for value in values for channel in (value, value, value))


class StructureComparisonTests(unittest.TestCase):
    def test_identical_images_have_full_structure_agreement(self):
        image = grayscale([0, 0, 0, 0, 0, 0, 0, 0, 255, 255, 255, 255, 255, 255, 255, 255])
        result = critic.metrics(image, image, 4, 4)
        self.assertAlmostEqual(1.0, result["luminance_correlation"])
        self.assertAlmostEqual(1.0, result["gradient_correlation"])
        self.assertAlmostEqual(1.0, result["edge_f1"])

    def test_shifted_structure_emits_geometry_repair(self):
        reference = grayscale([0, 0, 0, 0, 0, 0, 0, 0, 255, 255, 255, 255, 255, 255, 255, 255])
        generated = grayscale([0, 0, 0, 0, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255])
        result = critic.metrics(reference, generated, 4, 4)
        result["frame"] = "0000"
        codes = {item["code"] for item in critic.recommendations([result], luminance_correlation_threshold=0.9, gradient_correlation_threshold=0.9, edge_f1_threshold=0.9)}
        self.assertIn("STRUCTURE_LUMINANCE_CORRELATION_LOW", codes)
        self.assertIn("STRUCTURE_GRADIENT_CORRELATION_LOW", codes)

    def test_flat_images_are_reported_as_unavailable_correlation(self):
        result = critic.metrics(grayscale([30] * 16), grayscale([90] * 16), 4, 4)
        self.assertIsNone(result["luminance_correlation"])
        self.assertIsNone(result["gradient_correlation"])
        self.assertEqual(1.0, result["edge_f1"])


if __name__ == "__main__":
    unittest.main()
