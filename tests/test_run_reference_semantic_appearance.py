import importlib.util
import pathlib
import unittest
from types import SimpleNamespace


SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "run-reference-semantic-appearance.py"
SPEC = importlib.util.spec_from_file_location("semantic_appearance_runner", SCRIPT)
runner = importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(runner)


class SemanticAppearanceRunnerTests(unittest.TestCase):
    def test_chain_forwards_profile_and_calibrated_texture_threshold(self):
        arguments = SimpleNamespace(reference_image=pathlib.Path("ref.png"), reference_semantic_mask=pathlib.Path("ref-mask.png"), rendered_frame_directory=pathlib.Path("frames"), generated_semantic_directory=pathlib.Path("masks"), output_directory=pathlib.Path("output"), profile=pathlib.Path("profile.json"), texture_contrast_threshold=.12)
        commands, comparison = runner.commands(arguments)
        self.assertIn("--texture-contrast-threshold", commands[0])
        self.assertIn("0.12", commands[0])
        self.assertIn("profile.json", commands[0])
        self.assertEqual(pathlib.Path("output/semantic-reference-appearance-comparison.csv"), comparison)
        self.assertEqual(3, len(commands))
