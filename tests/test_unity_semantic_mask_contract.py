import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
AUDIT = (ROOT / "Assets" / "Editor" / "VisualStructuralAudit.cs").read_text(encoding="utf-8")
SHADER = (ROOT / "Assets" / "Shaders" / "SemanticMask.shader").read_text(encoding="utf-8")
DEPTH_SHADER = (ROOT / "Assets" / "Shaders" / "RelativeDepth.shader").read_text(encoding="utf-8")
WALKTHROUGH = (ROOT / "Assets" / "Editor" / "SpiderCastleWalkthroughGenerator.cs").read_text(encoding="utf-8")


class UnitySemanticMaskContractTests(unittest.TestCase):
    def test_semantic_capture_uses_single_occlusion_correct_camera_render(self):
        self.assertNotIn("camera.RenderWithShader", AUDIT)
        self.assertIn("renderer.sharedMaterials = Enumerable.Repeat(material, materials.Length).ToArray();", AUDIT)
        self.assertIn("camera.Render();", AUDIT)
        self.assertIn("renderer.sharedMaterials = priorMaterials[renderer];", AUDIT)
        self.assertIn("renderTexture.antiAliasing = 1;", AUDIT)
        self.assertIn("camera.allowMSAA = false;", AUDIT)

    def test_semantic_shader_writes_depth(self):
        self.assertIn("ZWrite On", SHADER)
        self.assertIn("ZTest LEqual", SHADER)

    def test_explicit_rich_prop_labels_have_distinct_semantic_ids(self):
        self.assertIn('new SemanticClass("food", \'F\'', AUDIT)
        self.assertIn('new SemanticClass("drink", \'D\'', AUDIT)
        self.assertIn('new SemanticClass("plate", \'P\'', AUDIT)
        self.assertIn('new SemanticClass("cutlery", \'U\'', AUDIT)
        self.assertIn('transform.GetComponentInParent<Videing.SceneSemanticLabel>()', AUDIT)
        self.assertIn('case "food": return \'F\';', AUDIT)
        self.assertIn('case "cutlery": return \'U\';', AUDIT)

    def test_relative_depth_capture_is_occlusion_correct_and_sampled_with_semantics(self):
        self.assertIn('Shader "Videing/RelativeDepth"', DEPTH_SHADER)
        self.assertIn("ZWrite On", DEPTH_SHADER)
        self.assertIn("ZTest LEqual", DEPTH_SHADER)
        self.assertIn("UnityObjectToViewPos", DEPTH_SHADER)
        self.assertIn('CaptureRelativeDepth(Path.Combine(depthDirectory, $"depth_{frame:D04}.png"), camera);', WALKTHROUGH)
        depth_capture = AUDIT.split('var shader = Shader.Find("Videing/RelativeDepth");', 1)[1].split('private static SemanticMaskSample CaptureSemanticMask', 1)[0]
        self.assertIn("camera.backgroundColor = Color.white;", depth_capture)


if __name__ == "__main__":
    unittest.main()
