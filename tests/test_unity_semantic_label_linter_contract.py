import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
LINTER = (ROOT / "Assets" / "Editor" / "VideoSceneLinter.cs").read_text(encoding="utf-8")


class UnitySemanticLabelLinterContractTests(unittest.TestCase):
    def test_linter_builds_independent_nodes_for_explicit_labels(self):
        self.assertIn("GetComponentsInChildren<Videing.SceneSemanticLabel>(true)", LINTER)
        self.assertIn("AddSpatialObject(objects, label.transform, scenePath, label)", LINTER)
        self.assertIn("public Videing.SceneSemanticLabel label;", LINTER)

    def test_linter_enforces_generic_support_relationships(self):
        self.assertIn("LintExplicitSupport(objects, report);", LINTER)
        self.assertIn('"PROP_SUPPORT_UNRESOLVED"', LINTER)
        self.assertIn('"PROP_UNSUPPORTED_ABOVE_SURFACE"', LINTER)
        self.assertIn('"PROP_BURIED_IN_SURFACE"', LINTER)
        self.assertIn("item.label?.support == null", LINTER)
        self.assertIn("item.label.support.IsChildOf(candidate.root)", LINTER)


if __name__ == "__main__":
    unittest.main()
