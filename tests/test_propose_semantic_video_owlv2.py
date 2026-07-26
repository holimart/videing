import importlib.util
import pathlib
import unittest


SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "propose-semantic-video-owlv2.py"
SPEC = importlib.util.spec_from_file_location("owlv2_video", SCRIPT)
video = importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(video)


class OWLv2VideoProposalTests(unittest.TestCase):
    def test_module_loader_exposes_shared_temporal_metrics(self):
        shared = video.load_module("propose-semantic-video-grounding-dino.py")
        row = shared.transition_metrics([{"name": "vehicle", "box": [0, 0, 2, 2]}], [{"name": "vehicle", "box": [1, 0, 3, 2]}], ["vehicle"], 5, 3)[0]
        self.assertAlmostEqual(1 / 3, row["box_iou"])

    def test_module_loader_exposes_only_local_owl_adapter(self):
        owl = video.load_module("propose-semantic-prompts-owlv2.py")
        with self.assertRaisesRegex(ValueError, "more than one semantic class"):
            owl.build_queries({"names": ["background", "vehicle", "road"], "background": 0, "detector_review": {"query_aliases": {"vehicle": ["car"], "road": ["car"]}}})
