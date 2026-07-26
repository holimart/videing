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
            var daisSteps = Spawn(Castle + "stairs-stone-square.fbx", "Dais Steps", new Vector3(0f, 0f, 12f), Vector3.zero, new Vector3(3f, 2f, 3f));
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
            Label(banquetTable, "table");
            for (var side = -1; side <= 1; side += 2)
            {
                for (var row = 0; row < 4; row++)
                {
                    var chairX = side < 0 ? -2.9f : 5f;
                    var chair = Spawn(Furniture + "chairCushion.fbx", $"Feast Chair {side} {row}", new Vector3(chairX, 0f, 5.8f + row * 1.45f), new Vector3(0f, side < 0 ? 90f : -90f, 0f), Vector3.one * 0.25f, wood);
                    Label(chair, "chair");
                    FaceTarget(chair, banquetTable);
                }
            }
            var royalChair = Spawn(Furniture + "loungeChair.fbx", "Royal Chair", new Vector3(0f, 0f, 14.2f), new Vector3(0f, 180f, 0f), Vector3.one * 0.3f, satin);
            FaceTarget(daisSteps, royalChair);
            FaceTarget(royalChair, banquetTable);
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
            var foodAssets = new[] { "cake.fbx", "bread.fbx", "cocktail.fbx", "cheese.fbx", "cherries.fbx", "bowl-soup.fbx", "cupcake.fbx" };
            for (var index = 0; index < foodAssets.Length; index++)
            {
                var food = Spawn(Food + foodAssets[index], $"Banquet {foodAssets[index]}", banquetTable.transform.position, new Vector3(0f, index * 35f, 0f), Vector3.one * 0.22f, marble);
                PlaceWithinSupportFootprint(food, banquetTable, index, foodAssets.Length);
                RestOnTop(food, banquetTable);
                Label(food, foodAssets[index] == "cocktail.fbx" ? "drink" : "food", banquetTable.transform);
            }

            ReconcileArchitectureClearance(scene);
            var supportedProps = scene.GetRootGameObjects().Select(root => root.GetComponent<Videing.SceneSemanticLabel>())
                .Where(label => label != null && label.support != null).ToArray();
            for (var index = 0; index < supportedProps.Length; index++)
            {
                PlaceWithinSupportFootprint(supportedProps[index].gameObject, supportedProps[index].support.gameObject, index, supportedProps.Length);
                RestOnTop(supportedProps[index].gameObject, supportedProps[index].support.gameObject);
            }

            CreateLighting();
            CreateCamera();
            RemoveMissingScriptSlots(scene);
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
            RemoveMissingScriptSlots(instance);
            instance.name = instanceName;
            instance.transform.SetPositionAndRotation(position, Quaternion.Euler(eulerAngles));
            instance.transform.localScale = scale;
            if (materialOverride != null)
                foreach (var renderer in instance.GetComponentsInChildren<Renderer>(true))
                    renderer.sharedMaterials = Enumerable.Repeat(materialOverride, renderer.sharedMaterials.Length).ToArray();
            return instance;
        }

        // Imported model hierarchies can retain stale MonoBehaviour slots from
        // authoring tools. Remove only null script references on this fresh
        // instance; project behaviors are attached later by this generator.
        private static void RemoveMissingScriptSlots(GameObject instance)
        {
            // Some imported FBX hierarchies reveal nested stale slots only after
            // an earlier removal. The bounded passes keep this deterministic
            // without touching valid project components.
            for (var pass = 0; pass < 4; pass++)
                foreach (var transform in instance.GetComponentsInChildren<Transform>(true))
                    GameObjectUtility.RemoveMonoBehavioursWithMissingScript(transform.gameObject);
        }

        private static void RemoveMissingScriptSlots(Scene scene)
        {
            foreach (var root in scene.GetRootGameObjects())
                RemoveMissingScriptSlots(root);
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

        /// <summary>Uses rendered model bounds, rather than imported pivots or guessed coordinates, to lay props out on a support.</summary>
        private static void PlaceWithinSupportFootprint(GameObject movable, GameObject support, int index, int count)
        {
            var supportBounds = RendererBounds(support);
            var movableBounds = RendererBounds(movable);
            const int columns = 4;
            var rows = Mathf.CeilToInt(count / (float)columns);
            var column = index % columns;
            var row = index / columns;
            var halfX = movableBounds.extents.x + .03f;
            var halfZ = movableBounds.extents.z + .03f;
            var minX = supportBounds.min.x + halfX;
            var maxX = supportBounds.max.x - halfX;
            var minZ = supportBounds.min.z + halfZ;
            var maxZ = supportBounds.max.z - halfZ;
            var x = minX <= maxX ? Mathf.Lerp(minX, maxX, (column + .5f) / columns) : supportBounds.center.x;
            var z = minZ <= maxZ ? Mathf.Lerp(minZ, maxZ, (row + .5f) / rows) : supportBounds.center.z;
            movable.transform.position = new Vector3(x, movable.transform.position.y, z);
        }

        /// <summary>
        /// Recomputes renderer-derived bounds after every authored rotation and
        /// keeps movable set dressing inside the room rather than trusting FBX
        /// pivots or unrotated import bounds. The correction always moves toward
        /// the floor centre, so wall/tower clearance cannot push props outdoors.
        /// </summary>
        private static void ReconcileArchitectureClearance(Scene scene)
        {
            var roots = scene.GetRootGameObjects();
            var floor = roots.Where(root => root.name.IndexOf("floor", StringComparison.OrdinalIgnoreCase) >= 0 || root.name.IndexOf("ground", StringComparison.OrdinalIgnoreCase) >= 0)
                .OrderByDescending(root => RendererBounds(root).size.x * RendererBounds(root).size.z).FirstOrDefault();
            if (floor == null) return;
            var floorCentre = RendererBounds(floor).center;
            var architecture = roots.Where(root => HasAny(root.name, "wall", "tower", "arch")).ToArray();
            var movable = roots.Where(root => !architecture.Contains(root) &&
                (root.GetComponent<Videing.SceneSemanticLabel>() != null || HasAny(root.name, "chair", "table", "bookcase", "plant", "lantern", "rug"))).ToArray();
            for (var pass = 0; pass < 6; pass++)
            {
                var moved = false;
                foreach (var item in movable)
                foreach (var blocker in architecture)
                {
                    var itemBounds = RendererBounds(item);
                    var blockerBounds = RendererBounds(blocker);
                    if (!itemBounds.Intersects(blockerBounds)) continue;
                    var overlapX = Mathf.Min(itemBounds.max.x, blockerBounds.max.x) - Mathf.Max(itemBounds.min.x, blockerBounds.min.x);
                    var overlapZ = Mathf.Min(itemBounds.max.z, blockerBounds.max.z) - Mathf.Max(itemBounds.min.z, blockerBounds.min.z);
                    if (overlapX <= 0f || overlapZ <= 0f) continue;
                    var towardCentre = floorCentre - itemBounds.center;
                    if (overlapX < overlapZ)
                        item.transform.position += Vector3.right * Mathf.Sign(Mathf.Abs(towardCentre.x) < .001f ? -blockerBounds.center.x : towardCentre.x) * (overlapX + .04f);
                    else
                        item.transform.position += Vector3.forward * Mathf.Sign(Mathf.Abs(towardCentre.z) < .001f ? -blockerBounds.center.z : towardCentre.z) * (overlapZ + .04f);
                    moved = true;
                }
                if (!moved) break;
            }
        }

        private static bool HasAny(string value, params string[] keywords)
        {
            return keywords.Any(keyword => value.IndexOf(keyword, StringComparison.OrdinalIgnoreCase) >= 0);
        }

        private static void Label(GameObject gameObject, string category, Transform support = null)
        {
            var label = gameObject.GetComponent<Videing.SceneSemanticLabel>() ?? gameObject.AddComponent<Videing.SceneSemanticLabel>();
            label.category = category;
            label.support = support;
        }

        private static void FaceTarget(GameObject source, GameObject target)
        {
            var direction = target.transform.position - source.transform.position;
            direction.y = 0f;
            if (direction.sqrMagnitude > 0.0001f)
                source.transform.rotation = Quaternion.LookRotation(direction, Vector3.up);
            var constraint = source.AddComponent<Videing.SceneOrientationConstraint>();
            constraint.target = target.transform;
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
            RenderSettings.ambientLight = new Color(0.12f, 0.10f, 0.16f);
            var key = new GameObject("Golden Feast Key Light").AddComponent<Light>();
            key.type = LightType.Directional;
            key.color = new Color(1f, 0.62f, 0.30f);
            key.intensity = 1.3f;
            key.transform.rotation = Quaternion.Euler(48f, -25f, 0f);
            var magic = new GameObject("Royal Violet Fill").AddComponent<Light>();
            magic.type = LightType.Point;
            magic.color = new Color(0.40f, 0.25f, 0.75f);
            magic.intensity = 2.5f;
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
