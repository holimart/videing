import importlib.util
import pathlib
import tempfile
import json
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "propose-semantic-prompts-grounding-dino.py"
SPEC = importlib.util.spec_from_file_location("grounding_prompts", SCRIPT)
prompts = importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(prompts)

class GroundingPromptTests(unittest.TestCase):
    def test_manifest_keeps_best_profile_class_box_and_omits_background(self):
        profile = {"name": "product", "names": ["background", "product", "label"], "background": 0}
        result = prompts.prompt_manifest(profile, [{"name": "product", "score": .2, "box": [0, 0, 1, 1]}, {"name": "product", "score": .8, "box": [1.234, 2, 3, 4]}, {"name": "background", "score": .99, "box": [0, 0, 5, 5]}], frame=12)
        self.assertEqual(["product"], [item["name"] for item in result["classes"]])
        self.assertEqual([1.23, 2, 3, 4], result["classes"][0]["box"])
        self.assertEqual(12, result["classes"][0]["frame"])

    def test_manifest_preserves_detector_provenance_for_review(self):
        profile = {"name": "product", "names": ["background", "product"], "background": 0}
        result = prompts.prompt_manifest(profile, [], provenance={"model_directory": "/models/dino", "local_files_only": True})
        self.assertTrue(result["provenance"]["local_files_only"])
        self.assertEqual("/models/dino", result["provenance"]["model_directory"])

    def test_manifest_marks_expected_missing_or_low_confidence_classes_for_review(self):
        profile = {"name": "product", "names": ["background", "product", "support", "label"], "background": 0, "focus": 1,
                   "detector_review": {"expected_classes": ["product", "support", "label"], "minimum_score": .5}}
        result = prompts.prompt_manifest(profile, [{"name": "product", "score": .7, "box": [0, 0, 10, 10]}, {"name": "support", "score": .4, "box": [0, 10, 10, 20]}])
        review = result["detector_review"]
        self.assertEqual(["support", "label"], review["missing_or_weak_classes"])
        self.assertEqual([True, True, False], [item["detected"] for item in review["evidence"]])
        self.assertIn("not evidence that a scene class is absent", review["action"])

    def test_redundant_other_geometry_box_does_not_overwrite_specific_detection(self):
        profile = {"name": "scene", "names": ["background", "product", "other_geometry"], "background": 0}
        result = prompts.prompt_manifest(profile, [{"name": "product", "score": .8, "box": [0, 0, 100, 100]}, {"name": "other_geometry", "score": .7, "box": [1, 1, 99, 99]}])
        self.assertEqual(["product"], [entry["name"] for entry in result["classes"]])

    def test_detector_requires_local_config_before_optional_model_imports(self):
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(ValueError, "config.json"):
                prompts.detect(pathlib.Path("reference.png"), pathlib.Path(temporary), {"names": ["background", "product"], "background": 0}, .35, .25, "cpu")

    def test_alias_detection_maps_open_vocabulary_query_back_to_profile_class(self):
        class Box(list):
            def tolist(self): return self
        class NoGrad:
            def __enter__(self): return self
            def __exit__(self, *_): return False
        class Torch:
            @staticmethod
            def no_grad(): return NoGrad()
        class Inputs(dict):
            input_ids = "ids"
            def to(self, _device): return self
        class Processor:
            def __call__(self, **_kwargs): return Inputs()
            def post_process_grounded_object_detection(self, *_args, **_kwargs):
                return [{"boxes": [Box([1, 2, 3, 4])], "scores": [.8], "labels": ["plate"]}]
        class Model:
            def __call__(self, **_kwargs): return object()
        with tempfile.TemporaryDirectory() as temporary:
            image = pathlib.Path(temporary) / "reference.png"
            from PIL import Image
            Image.new("RGB", (8, 8)).save(image)
            result = prompts.detect_with_detector(image, {"names": ["background", "product", "support"], "background": 0, "detector_review": {"query_aliases": {"support": ["plate"]}}}, .35, .25, "cpu", (Torch(), Processor(), Model()))
        self.assertEqual(["support"], [item["name"] for item in result])
        self.assertEqual("plate", result[0]["detector_query"])

    def test_per_class_query_mode_prevents_cross_class_query_competition(self):
        class Box(list):
            def tolist(self): return self
        class NoGrad:
            def __enter__(self): return self
            def __exit__(self, *_): return False
        class Torch:
            @staticmethod
            def no_grad(): return NoGrad()
        class Inputs(dict):
            def __init__(self, query): super().__init__(); self.input_ids = query
            def to(self, _device): return self
        class Processor:
            def __init__(self): self.queries = []
            def __call__(self, **kwargs): self.queries.append(kwargs["text"]); return Inputs(kwargs["text"].split(".")[0])
            def post_process_grounded_object_detection(self, _outputs, query, **_kwargs):
                return [{"boxes": [Box([1, 2, 3, 4])], "scores": [.8], "labels": [query]}]
        class Model:
            def __init__(self): self.calls = 0
            def __call__(self, **_kwargs): self.calls += 1; return object()
        processor, model = Processor(), Model()
        with tempfile.TemporaryDirectory() as temporary:
            image = pathlib.Path(temporary) / "reference.png"
            from PIL import Image
            Image.new("RGB", (8, 8)).save(image)
            result = prompts.detect_with_detector(image, {"names": ["background", "product", "support"], "background": 0, "detector_review": {"query_mode": "per_class", "query_aliases": {"support": ["plate"]}}}, .35, .25, "cpu", (Torch(), processor, model))
        self.assertEqual(["product", "support"], [item["name"] for item in result])
        self.assertEqual(["product.", "support. plate."], processor.queries)
        self.assertEqual(2, model.calls)

    def test_manifest_keeps_query_provenance_for_alias_review(self):
        profile = {"name": "product", "names": ["background", "support"], "background": 0}
        result = prompts.prompt_manifest(profile, [{"name": "support", "detector_query": "plate", "score": .8, "box": [1, 2, 3, 4]}])
        self.assertEqual("plate", result["classes"][0]["detector_query"])

    def test_manifest_flags_nearly_identical_boxes_across_semantic_classes(self):
        profile = {"name": "product", "names": ["background", "product", "label"], "background": 0, "focus": 1,
                   "detector_review": {"expected_classes": ["product", "label"], "minimum_score": .35, "duplicate_box_iou": .85}}
        result = prompts.prompt_manifest(profile, [
            {"name": "product", "detector_query": "product", "score": .8, "box": [0, 0, 100, 100]},
            {"name": "label", "detector_query": "label", "score": .7, "box": [1, 1, 99, 99]},
        ])
        self.assertEqual([{"classes": ["product", "label"], "box_iou": .9604, "detector_queries": ["product", "label"]}], result["detector_review"]["duplicate_box_pairs"])

    def test_frame_indexed_proposal_is_accepted_by_the_sam2_prompt_contract(self):
        root = SCRIPT.parents[1]
        profile = prompts.load_profile(root / "configs" / "semantic-profiles" / "product-composition.example.json")
        proposal = prompts.prompt_manifest(profile, [{"name": "product", "score": .8, "box": [1, 2, 30, 40]}], frame=3)
        adapter_spec = importlib.util.spec_from_file_location("sam2_adapter", root / "scripts" / "segment-reference-with-sam2.py")
        adapter = importlib.util.module_from_spec(adapter_spec); adapter_spec.loader.exec_module(adapter)
        with tempfile.TemporaryDirectory() as temporary:
            path = pathlib.Path(temporary) / "proposal.json"; path.write_text(json.dumps(proposal), encoding="utf-8")
            loaded = adapter.load_prompts(path, profile)
        self.assertEqual(3, loaded[0]["frame"])
        self.assertEqual([1, 2, 30, 40], loaded[0]["box"])
