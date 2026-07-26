import importlib.util
import pathlib
import unittest


SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "benchmark-owlv2-query-templates.py"
SPEC = importlib.util.spec_from_file_location("owlv2_benchmark", SCRIPT)
benchmark = importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(benchmark)


class OWLv2TemplateBenchmarkTests(unittest.TestCase):
    def test_summary_counts_expected_class_coverage_not_unrelated_detections(self):
        result = benchmark.summarize("{query}", ["vehicle", "road"], .5, [
            [{"name": "vehicle", "score": .8}, {"name": "tree", "score": .99}],
            [{"name": "vehicle", "score": .4}, {"name": "road", "score": .7}],
        ])
        self.assertEqual(2, result["coverage"])
        self.assertEqual(["vehicle", "road"], [item["name"] for item in result["expected_class_summary"]])

    def test_ranking_prefers_coverage_before_average_score(self):
        ranked = benchmark.rank([{"template": "low", "coverage": 2, "mean_expected_score": .9}, {"template": "wide", "coverage": 3, "mean_expected_score": .4}])
        self.assertEqual("wide", ranked[0]["template"])
