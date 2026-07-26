import pathlib
import unittest


SOURCE = (pathlib.Path(__file__).resolve().parents[1] / "Assets" / "Editor" / "VideoSceneLinter.cs").read_text(encoding="utf-8")


class UnityMissingScriptLinterContractTests(unittest.TestCase):
    def test_missing_script_rule_uses_unitys_explicit_monobehaviour_api(self):
        self.assertIn("GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(gameObject) > 0", SOURCE)
        self.assertIn("transient null native", SOURCE)


if __name__ == "__main__":
    unittest.main()
