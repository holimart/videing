import pathlib
import unittest


SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "docker" / "render-spider-castle-walkthrough.sh"


class RenderReferenceSemanticAppearanceHookTests(unittest.TestCase):
    def test_texture_contrast_threshold_is_forwarded_to_class_appearance_critic(self):
        content = SCRIPT.read_text(encoding="utf-8")
        self.assertIn('REFERENCE_SEMANTIC_APPEARANCE_TEXTURE_CONTRAST_THRESHOLD:-0.08', content)
        self.assertIn('--texture-contrast-threshold', content)
        self.assertIn('run-reference-semantic-appearance.py', content)

    def test_semantic_appearance_forwards_optional_reviewed_shot_boundaries(self):
        content = SCRIPT.read_text(encoding="utf-8")
        self.assertIn('SEMANTIC_APPEARANCE_SHOT_BOUNDARIES', content)
        self.assertIn('SEMANTIC_APPEARANCE_SHOT_ARGS=(--shot-boundaries', content)
