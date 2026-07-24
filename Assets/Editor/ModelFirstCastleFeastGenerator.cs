using System;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace Videing.Editor
{
    /// <summary>Creates a model-only fairytale feast hall from imported CC0 Kenney FBX assets.</summary>
    public static class ModelFirstCastleFeastGenerator
    {
        private const string ScenePath = "Assets/Scenes/ModelFirstCastleFeast.unity";
        private const string Castle = "Assets/External/KenneyCastle/";
        private const string Furniture = "Assets/External/KenneyFurniture/";
        private const string Food = "Assets/External/KenneyFood/";

        [MenuItem("Videing/Create Model-First Castle Feast")]
        public static void CreateScene()
        {
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);

            // Architecture: all imported CC0 Castle Kit models, no generated mesh geometry.
            var stone = CreatePbrMaterial("Feast Hall Stone", "cobblestone_floor_08", 3f, new Color(0.70f, 0.70f, 0.82f));
            var wood = CreatePbrMaterial("Feast Hall Wood", "dark_wood", 2.5f, new Color(0.70f, 0.45f, 0.28f));
            var satin = CreatePbrMaterial("Feast Hall Satin", "crepe_satin", 2.2f, new Color(0.64f, 0.24f, 0.88f));
            var marble = CreatePbrMaterial("Feast Hall Marble", "marble_mosaic_tiles", 3f, new Color(0.92f, 0.72f, 1f));

            Spawn(Castle + "ground.fbx", "Great Hall Floor", new Vector3(0f, 0f, 10f), Vector3.zero, new Vector3(12f, 1f, 12f), stone);
            Spawn(Castle + "wall.fbx", "Rear Castle Wall", new Vector3(0f, 0f, 15.5f), new Vector3(0f, 180f, 0f), new Vector3(6f, 5f, 1f), stone);
            var leftWall = Spawn(Castle + "wall.fbx", "Left Castle Wall", new Vector3(-5.5f, 0f, 10f), new Vector3(0f, 90f, 0f), new Vector3(6f, 5f, 1f), stone);
            var rightWall = Spawn(Castle + "wall.fbx", "Right Castle Wall", new Vector3(5.5f, 0f, 10f), new Vector3(0f, -90f, 0f), new Vector3(6f, 5f, 1f), stone);
            var leftTower = Spawn(Castle + "tower-square-mid-windows.fbx", "Left Royal Tower", new Vector3(-4.8f, 0f, 14.8f), Vector3.zero, new Vector3(2.5f, 2.5f, 2.5f));
            var rightTower = Spawn(Castle + "tower-square-mid-windows.fbx", "Right Royal Tower", new Vector3(4.8f, 0f, 14.8f), Vector3.zero, new Vector3(2.5f, 2.5f, 2.5f));
            Spawn(Castle + "tower-square-arch.fbx", "Grand Royal Arch", new Vector3(0f, 0f, 14f), Vector3.zero, new Vector3(3f, 3f, 3f));
            Spawn(Castle + "stairs-stone-square.fbx", "Dais Steps", new Vector3(0f, 0f, 12f), new Vector3(0f, 180f, 0f), new Vector3(3f, 2f, 3f));
            var bannerLeft = Spawn(Castle + "flag-banner-long.fbx", "Banner Left", new Vector3(-4.5f, 3f, 14f), new Vector3(0f, 90f, 0f), new Vector3(2f, 2f, 2f));
            var bannerRight = Spawn(Castle + "flag-banner-long.fbx", "Banner Right", new Vector3(4.5f, 3f, 14f), new Vector3(0f, -90f, 0f), new Vector3(2f, 2f, 2f));
            TouchAnchor(bannerLeft, leftTower);
            TouchAnchor(bannerRight, rightTower);

            // Feast furniture and decoration: imported Furniture Kit models only.
            // This FBX has a corner pivot: place/scale it from that authored corner,
            // not as though its Transform sat at the rug centre.
            Spawn(Furniture + "rugRectangle.fbx", "Royal Feast Rug", new Vector3(-5.7f, 0.03f, 5.2f), Vector3.zero, new Vector3(0.18f, 1f, 0.7f), satin);
            // Kenney furniture FBX is authored in a much larger unit than this hall.
            // Keep unit correction at the instance root and use real-world proportions.
            var banquetTable = Spawn(Furniture + "tableCrossCloth.fbx", "Banquet Table", new Vector3(3f, 0f, 13f), Vector3.zero, Vector3.one * 0.12f, wood);
            for (var side = -1; side <= 1; side += 2)
            {
                for (var row = 0; row < 4; row++)
                {
                    var chairX = side < 0 ? -2.9f : 5f;
                    Spawn(Furniture + "chairCushion.fbx", $"Feast Chair {side} {row}", new Vector3(chairX, 0f, 5.8f + row * 1.45f), new Vector3(0f, side < 0 ? 90f : -90f, 0f), Vector3.one * 0.25f, wood);
                }
            }
            Spawn(Furniture + "loungeChair.fbx", "Royal Chair", new Vector3(0f, 0f, 14.2f), new Vector3(0f, 180f, 0f), Vector3.one * 0.3f, satin);
            var libraryLeft = Spawn(Furniture + "bookcaseOpen.fbx", "Wizard Library Left", new Vector3(-8.6f, 0f, 13f), new Vector3(0f, 90f, 0f), Vector3.one * 0.38f, wood);
            var libraryRight = Spawn(Furniture + "bookcaseOpen.fbx", "Wizard Library Right", new Vector3(8.6f, 0f, 13f), new Vector3(0f, -90f, 0f), Vector3.one * 0.38f, wood);
            TouchAnchor(libraryLeft, leftWall);
            TouchAnchor(libraryRight, rightWall);
            var lanternA = Spawn(Furniture + "lampSquareCeiling.fbx", "Hall Lantern A", new Vector3(-4f, 5.7f, 8f), Vector3.zero, Vector3.one * 0.45f, satin);
            var lanternB = Spawn(Furniture + "lampSquareCeiling.fbx", "Hall Lantern B", new Vector3(4f, 5.7f, 8f), Vector3.zero, Vector3.one * 0.45f, satin);
            TouchAnchor(lanternA, leftWall);
            TouchAnchor(lanternB, rightWall);
            Spawn(Furniture + "pottedPlant.fbx", "Royal Plant Left", new Vector3(-5.1f, 0f, 14.7f), Vector3.zero, Vector3.one * 0.5f, wood);
            Spawn(Furniture + "pottedPlant.fbx", "Royal Plant Right", new Vector3(5.1f, 0f, 14.7f), Vector3.zero, Vector3.one * 0.5f, wood);

            // The tabletop is set with actual Food Kit props, not placeholder cubes/spheres.
            var foodPositions = new[]
            {
                new Vector3(1.2f, 1.7f, 12f), new Vector3(2.3f, 1.7f, 13f), new Vector3(3.6f, 1.7f, 12f), new Vector3(4.8f, 1.7f, 13f),
                new Vector3(1.8f, 1.7f, 14f), new Vector3(3f, 1.7f, 14.3f), new Vector3(4.2f, 1.7f, 14f)
            };
            var foodAssets = new[] { "cake.fbx", "bread.fbx", "cocktail.fbx", "cheese.fbx", "cherries.fbx", "bowl-soup.fbx", "cupcake.fbx" };
            for (var index = 0; index < foodAssets.Length; index++)
            {
                var food = Spawn(Food + foodAssets[index], $"Banquet {foodAssets[index]}", foodPositions[index], new Vector3(0f, index * 35f, 0f), Vector3.one * 0.22f, marble);
                RestOnTop(food, banquetTable);
                TouchAnchor(food, banquetTable);
            }

            CreateLighting();
            CreateCamera();
            if (!AssetDatabase.IsValidFolder("Assets/Scenes"))
                AssetDatabase.CreateFolder("Assets", "Scenes");
            EditorSceneManager.SaveScene(scene, ScenePath);
            Selection.activeObject = AssetDatabase.LoadAssetAtPath<SceneAsset>(ScenePath);
        }

        private static GameObject Spawn(string assetPath, string instanceName, Vector3 position, Vector3 eulerAngles, Vector3 scale, Material materialOverride = null)
        {
            var model = AssetDatabase.LoadAssetAtPath<GameObject>(assetPath);
            if (model == null)
                throw new InvalidOperationException($"Required model is missing: {assetPath}. Run the CC0 model import step.");
            var instance = PrefabUtility.InstantiatePrefab(model) as GameObject;
            if (instance == null)
                throw new InvalidOperationException($"Unable to instantiate model: {assetPath}");
            instance.name = instanceName;
            instance.transform.SetPositionAndRotation(position, Quaternion.Euler(eulerAngles));
            instance.transform.localScale = scale;
            if (materialOverride != null)
                foreach (var renderer in instance.GetComponentsInChildren<Renderer>(true))
                    renderer.sharedMaterials = Enumerable.Repeat(materialOverride, renderer.sharedMaterials.Length).ToArray();
            return instance;
        }

        private static Material CreatePbrMaterial(string name, string assetId, float tiling, Color tint)
        {
            var material = new Material(Shader.Find("Standard")) { name = name, color = tint };
            var basePath = $"Assets/External/CC0Luxury/materials/{assetId}/{assetId}";
            var diffuse = AssetDatabase.LoadAssetAtPath<Texture2D>($"{basePath}_diff_2k.jpg");
            if (diffuse == null)
                throw new InvalidOperationException($"Required CC0 texture is missing: {basePath}_diff_2k.jpg");
            material.SetTexture("_MainTex", diffuse);
            material.mainTextureScale = Vector2.one * tiling;
            material.SetFloat("_Glossiness", assetId == "crepe_satin" ? 0.8f : 0.45f);
            return material;
        }

        private static void TouchAnchor(GameObject movable, GameObject anchor)
        {
            movable.transform.position += SceneGeometry.ContactCorrection(RendererBounds(movable), RendererBounds(anchor));
        }

        private static void RestOnTop(GameObject movable, GameObject surface)
        {
            movable.transform.position += Vector3.up * SceneGeometry.RestOnTopDelta(RendererBounds(movable), RendererBounds(surface));
        }

        private static Bounds RendererBounds(GameObject gameObject)
        {
            var renderers = gameObject.GetComponentsInChildren<Renderer>(true).Where(renderer => renderer.enabled).ToArray();
            if (renderers.Length == 0) throw new InvalidOperationException($"{gameObject.name} has no enabled renderer for bounds placement.");
            var bounds = renderers[0].bounds;
            foreach (var renderer in renderers.Skip(1)) bounds.Encapsulate(renderer.bounds);
            return bounds;
        }

        private static void CreateLighting()
        {
            RenderSettings.ambientMode = UnityEngine.Rendering.AmbientMode.Flat;
            RenderSettings.ambientLight = new Color(0.16f, 0.08f, 0.28f);
            var key = new GameObject("Golden Feast Key Light").AddComponent<Light>();
            key.type = LightType.Directional;
            key.color = new Color(1f, 0.62f, 0.30f);
            key.intensity = 1.3f;
            key.transform.rotation = Quaternion.Euler(48f, -25f, 0f);
            var magic = new GameObject("Royal Violet Fill").AddComponent<Light>();
            magic.type = LightType.Point;
            magic.color = new Color(0.55f, 0.18f, 1f);
            magic.intensity = 8f;
            magic.range = 24f;
            magic.transform.position = new Vector3(0f, 5f, 12f);
        }

        private static void CreateCamera()
        {
            var cameraObject = new GameObject("Castle Feast Camera");
            cameraObject.tag = "MainCamera";
            var camera = cameraObject.AddComponent<Camera>();
            camera.clearFlags = CameraClearFlags.SolidColor;
            camera.backgroundColor = new Color(0.025f, 0.008f, 0.06f);
            cameraObject.transform.position = new Vector3(0f, 4.3f, -12f);
            cameraObject.transform.rotation = Quaternion.Euler(12f, 0f, 0f);
        }
    }
}
