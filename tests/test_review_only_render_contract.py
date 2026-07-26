import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
SPIDER = (ROOT / "Assets" / "Editor" / "SpiderCastleWalkthroughGenerator.cs").read_text(encoding="utf-8")
SCRIPT = (ROOT / "docker" / "render-spider-castle-walkthrough.sh").read_text(encoding="utf-8")


class ReviewOnlyRenderContractTests(unittest.TestCase):
    def test_lint_failures_need_explicit_review_only_opt_in(self):
        self.assertIn('GetCommandLineValue("-allowLintErrorsForReview") == "1"', SPIDER)
        self.assertIn("REVIEW_ONLY_LINT_FAILURE", SPIDER)
        self.assertIn("WALKTHROUGH_ALLOW_LINT_ERRORS_FOR_REVIEW", SCRIPT)
        self.assertIn("-allowLintErrorsForReview 1", SCRIPT)


if __name__ == "__main__":
    unittest.main()
