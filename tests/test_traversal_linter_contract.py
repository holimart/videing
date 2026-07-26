import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
LINTER = (ROOT / "Assets" / "Editor" / "VideoSceneLinter.cs").read_text(encoding="utf-8")
MARKERS = (ROOT / "Assets" / "Scripts" / "VideoValidationMarkers.cs").read_text(encoding="utf-8")
SPIDER = (ROOT / "Assets" / "Editor" / "SpiderCastleWalkthroughGenerator.cs").read_text(encoding="utf-8")


class TraversalLinterContractTests(unittest.TestCase):
    def test_visible_forward_axis_is_checked_separately_from_root_forward(self):
        self.assertIn("visibleForwardLocalAxis", MARKERS)
        self.assertIn('"SUBJECT_VISIBLE_FORWARD_MISMATCH"', LINTER)
        self.assertIn("TransformDirection(subject.visibleForwardLocalAxis)", LINTER)
        self.assertIn('Add(report, "ERROR", "SUBJECT_VISIBLE_FORWARD_MISMATCH"', LINTER)

    def test_declared_traversal_sweeps_subject_against_obstacles(self):
        self.assertIn("class VideoTraversalContract", MARKERS)
        self.assertIn("LintTraversalContracts(roots, spatialObjects, scenePath, report);", LINTER)
        self.assertIn('"TRAVERSAL_OBSTACLE_COLLISION"', LINTER)
        self.assertIn("swept.Intersects(obstacle.bounds)", LINTER)
        self.assertIn('Add(report, "ERROR", "TRAVERSAL_OBSTACLE_COLLISION"', LINTER)
        self.assertIn("Spider Walk Traversal Contract", SPIDER)
        self.assertIn('new[] { "stair", "steps", "table" }', SPIDER)
        self.assertIn("private const float WalkEndZ = 8.5f;", SPIDER)
        self.assertIn("subject.visibleForwardLocalAxis = Vector3.forward;", SPIDER)


if __name__ == "__main__":
    unittest.main()
