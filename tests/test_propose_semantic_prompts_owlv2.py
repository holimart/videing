import importlib.util
import pathlib
import tempfile
import unittest


SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "propose-semantic-prompts-owlv2.py"
SPEC = importlib.util.spec_from_file_location("owlv2_prompts", SCRIPT)
prompts = importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(prompts)


class OWLv2PromptTests(unittest.TestCase):
    def test_queries_preserve_alias_ownership(self):
        queries = prompts.build_queries({"names": ["background", "product", "support"], "background": 0, "detector_review": {"query_aliases": {"support": ["plate"]}}})
        self.assertEqual({"product": "product", "support": "support", "plate": "support"}, queries)

    def test_queries_reject_cross_class_alias_collision(self):
        profile = {"names": ["background", "product", "support"], "background": 0, "detector_review": {"query_aliases": {"product": ["object"], "support": ["object"]}}}
        with self.assertRaisesRegex(ValueError, "more than one semantic class"):
            prompts.build_queries(profile)

    def test_model_queries_use_profile_natural_language_template(self):
        self.assertEqual(["a studio photo of red car", "a studio photo of road"], prompts.format_queries({"red car": "vehicle", "road": "road"}, "a studio photo of {query}"))
        with self.assertRaisesRegex(ValueError, "{query}"):
            prompts.format_queries({"car": "vehicle"}, "a photo")

    def test_detector_label_indexes_map_back_to_canonical_profile_class(self):
        class Box(list):
            def tolist(self): return self
        class NoGrad:
            def __enter__(self): return self
            def __exit__(self, *_): return False
        class Tensor:
            def __init__(self, value): self.value = value
        class Torch:
            @staticmethod
            def no_grad(): return NoGrad()
            @staticmethod
            def tensor(value): return Tensor(value)
        class Inputs(dict):
            def to(self, _device): return self
        class Processor:
            def __call__(self, **kwargs): self.queries = kwargs["text"]; return Inputs()
            def post_process_object_detection(self, **_kwargs):
                return [{"boxes": [Box([1, 2, 3, 4])], "scores": [.8], "labels": [2]}]
        class Model:
            def __call__(self, **_kwargs): return object()
        with tempfile.TemporaryDirectory() as temporary:
            image = pathlib.Path(temporary) / "reference.png"
            from PIL import Image
            Image.new("RGB", (8, 8)).save(image)
            result = prompts.detect_with_detector(image, {"names": ["background", "product", "support"], "background": 0, "detector_review": {"query_aliases": {"support": ["plate"]}}}, .1, "cpu", (Torch(), Processor(), Model()))
        self.assertEqual([{"name": "support", "detector_query": "plate", "score": .8, "box": [1.0, 2.0, 3.0, 4.0]}], result)

    def test_detector_requires_local_config_before_optional_model_imports(self):
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(ValueError, "config.json"):
                prompts.detect(pathlib.Path("reference.png"), pathlib.Path(temporary), {"names": ["background", "product"], "background": 0}, .1, "cpu")
