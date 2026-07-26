import pathlib
import unittest


SOURCE = (pathlib.Path(__file__).resolve().parents[1] / "Assets" / "Editor" / "ModelFirstCastleFeastGenerator.cs").read_text(encoding="utf-8")


class ModelFirstCastleFeastGeneratorContractTests(unittest.TestCase):
    def test_rich_tabletop_props_use_explicit_generic_semantic_labels(self):
        self.assertIn('Label(banquetTable, "table")', SOURCE)
        self.assertIn('Label(chair, "chair")', SOURCE)
        self.assertIn('Label(food, foodAssets[index] == "cocktail.fbx" ? "drink" : "food", banquetTable.transform)', SOURCE)
        self.assertIn("PlaceWithinSupportFootprint(food, banquetTable, index, foodAssets.Length);", SOURCE)
        self.assertIn("Uses rendered model bounds", SOURCE)
        self.assertIn("ReconcileArchitectureClearance(scene);", SOURCE)
        self.assertIn("Recomputes renderer-derived bounds", SOURCE)
        self.assertIn('SceneSemanticLabel', SOURCE)
    def test_imported_model_instances_remove_only_stale_missing_script_slots(self):
        self.assertIn("RemoveMissingScriptSlots(instance);", SOURCE)
        self.assertIn("GameObjectUtility.RemoveMonoBehavioursWithMissingScript(transform.gameObject);", SOURCE)
        self.assertIn("for (var pass = 0; pass < 4; pass++)", SOURCE)
        self.assertIn("project behaviors are attached later", SOURCE)

    def test_final_scene_cleanup_and_orientation_constraints_are_deterministic(self):
        self.assertIn("RemoveMissingScriptSlots(scene);", SOURCE)
        self.assertIn("source.transform.rotation = Quaternion.LookRotation(direction, Vector3.up);", SOURCE)
        self.assertIn("direction.y = 0f;", SOURCE)


if __name__ == "__main__":
    unittest.main()
