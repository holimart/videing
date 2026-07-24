using System;
using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;
using Videing;

namespace Videing.Editor
{
    /// <summary>Builds a colorful fairytale throne room using externally stored CC0 PBR materials.</summary>
    public static class SpiderKingThroneRoomGenerator
    {
        private const string ScenePath = "Assets/Scenes/SpiderKingThroneRoom.unity";

        /// <summary>CLI entry point: generates the scene and writes a short PNG sequence.</summary>
        public static void GenerateAndRenderWalk()
        {
            CreateScene();
            var scene = EditorSceneManager.OpenScene(ScenePath, OpenSceneMode.Single);
            var camera = Camera.main;
            var king = GameObject.Find("Spider King");
            if (camera == null || king == null)
                throw new InvalidOperationException("Scene generation did not create the video camera and spider king.");

            var outputDirectory = GetCommandLineValue("-renderOutput") ?? "../renders/spider-king-frames";
            outputDirectory = Path.GetFullPath(outputDirectory);
            Directory.CreateDirectory(outputDirectory);
            VideoSceneLinter.LintOpenScene(outputDirectory);
            const int width = 1280;
            const int height = 720;
            const int frameCount = 90;
            var renderTexture = new RenderTexture(width, height, 24, RenderTextureFormat.ARGB32);
            var pixels = new Texture2D(width, height, TextureFormat.RGB24, false);
            camera.targetTexture = renderTexture;

            for (var frame = 0; frame < frameCount; frame++)
            {
                var progress = frame / (float)(frameCount - 1);
                king.transform.position = new Vector3(0f, 1.05f, -3.5f + progress * 4f);
                AnimateLegs(king.transform, progress * Mathf.PI * 6f);
                camera.Render();
                RenderTexture.active = renderTexture;
                pixels.ReadPixels(new Rect(0, 0, width, height), 0, 0);
                pixels.Apply(false);
                File.WriteAllBytes(Path.Combine(outputDirectory, $"spider_king_{frame:D04}.png"), pixels.EncodeToPNG());
            }

            camera.targetTexture = null;
            RenderTexture.active = null;
            UnityEngine.Object.DestroyImmediate(renderTexture);
            UnityEngine.Object.DestroyImmediate(pixels);
            EditorSceneManager.SaveScene(scene, ScenePath);
            Debug.Log($"Rendered {frameCount} frames to {outputDirectory}");
        }

        [MenuItem("Videing/Create Spider King throne room")]
        public static void CreateScene()
        {
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            // Even the renderer-validation prototype uses real CC0 texture maps.
            // Flat colours hide missing-material problems and defeat the preflight.
            var royalViolet = CreatePbrMaterial("Royal Violet Satin", "crepe_satin", 3f, new Color(0.45f, 0.16f, 0.72f));
            var gold = CreatePbrMaterial("Gold Satin", "crepe_satin", 1.8f, new Color(1f, 0.67f, 0.12f));
            var blue = CreatePbrMaterial("Sapphire Mosaic", "marble_mosaic_tiles", 2.8f, new Color(0.20f, 0.30f, 0.95f));
            var marble = CreatePbrMaterial("CC0 Ivory Marble", "marble_01", 2.4f, new Color(1f, 0.92f, 0.96f));
            var mosaic = CreatePbrMaterial("CC0 Marble Mosaic", "marble_mosaic_tiles", 4f, new Color(1f, 0.74f, 0.92f));
            var wood = CreatePbrMaterial("CC0 Dark Wood", "dark_wood", 2.5f, new Color(0.72f, 0.48f, 0.3f));
            var satin = CreatePbrMaterial("CC0 Gold Satin", "crepe_satin", 3.0f, new Color(1f, 0.71f, 0.48f));
            var cobblestone = CreatePbrMaterial("CC0 Royal Stone", "cobblestone_floor_08", 3.4f, new Color(0.72f, 0.72f, 0.84f));

            CreatePrimitive(PrimitiveType.Plane, "Marble Mosaic Floor", new Vector3(0, 0, 9), new Vector3(3, 1, 3), mosaic);
            for (var index = -4; index <= 4; index++)
                CreatePrimitive(PrimitiveType.Cube, "Royal Runner Inlay", new Vector3(index * 2, 0.025f, 6), new Vector3(0.9f, 0.03f, 4.5f), index % 2 == 0 ? satin : blue);

            // Walls span floor-to-ceiling so the prototype is a connected room, not
            // scenery floating above a plane; scale values are full cube dimensions.
            CreatePrimitive(PrimitiveType.Cube, "Left Marble Wall", new Vector3(-9f, 4f, 10f), new Vector3(0.45f, 8f, 18f), marble);
            CreatePrimitive(PrimitiveType.Cube, "Right Marble Wall", new Vector3(9f, 4f, 10f), new Vector3(0.45f, 8f, 18f), marble);
            CreatePrimitive(PrimitiveType.Cube, "Far Stone Wall", new Vector3(0f, 4f, 20f), new Vector3(18f, 8f, 0.45f), cobblestone);

            for (var side = -1; side <= 1; side += 2)
            {
                for (var column = 0; column < 4; column++)
                {
                    var x = side * 7f;
                    var z = column * 5f + 2f;
                    CreatePrimitive(PrimitiveType.Cylinder, "Dark Wood Pillar", new Vector3(x, 3.2f, z), new Vector3(0.75f, 3.2f, 0.75f), wood);
                    CreatePrimitive(PrimitiveType.Sphere, "Pillar Jewel", new Vector3(x, 6.5f, z), Vector3.one, gold);
                    CreatePrimitive(PrimitiveType.Cube, "Gold Satin Banner", new Vector3(x - side * 0.42f, 4.1f, z), new Vector3(0.08f, 2.1f, 1.3f), satin);
                }
            }

            CreateThrone(gold, satin);
            CreateSpiderKing(gold, blue, new Vector3(0, 1.05f, -3.5f));
            CreatePrimitive(PrimitiveType.Cube, "Royal Ceiling", new Vector3(0f, 7.5f, 10f), new Vector3(18f, 0.2f, 18f), royalViolet);
            CreateLighting();
            CreateCamera();

            if (!AssetDatabase.IsValidFolder("Assets/Scenes"))
                AssetDatabase.CreateFolder("Assets", "Scenes");
            EditorSceneManager.SaveScene(scene, ScenePath);
            Selection.activeObject = AssetDatabase.LoadAssetAtPath<SceneAsset>(ScenePath);
        }

        private static Material CreateMaterial(string name, Color color, float metallic = 0f)
        {
            var material = new Material(Shader.Find("Standard")) { name = name, color = color };
            material.SetFloat("_Metallic", metallic);
            material.SetFloat("_Glossiness", 0.65f);
            return material;
        }

        private static Material CreatePbrMaterial(string name, string assetId, float tiling, Color tint)
        {
            var material = CreateMaterial(name, tint, 0.05f);
            var basePath = $"Assets/External/CC0Luxury/materials/{assetId}/{assetId}";
            var diffuse = AssetDatabase.LoadAssetAtPath<Texture2D>($"{basePath}_diff_2k.jpg");
            var normal = AssetDatabase.LoadAssetAtPath<Texture2D>($"{basePath}_nor_dx_2k.jpg")
                         ?? AssetDatabase.LoadAssetAtPath<Texture2D>($"{basePath}_nor_gl_2k.jpg");
            if (diffuse == null)
            {
                Debug.LogWarning($"Missing external CC0 texture set for {assetId}; using the fallback tint.");
                return material;
            }

            material.SetTexture("_MainTex", diffuse);
            material.mainTextureScale = new Vector2(tiling, tiling);
            material.SetFloat("_Glossiness", assetId == "crepe_satin" ? 0.8f : 0.48f);
            if (normal != null)
            {
                var importer = AssetImporter.GetAtPath(AssetDatabase.GetAssetPath(normal)) as TextureImporter;
                if (importer != null && importer.textureType != TextureImporterType.NormalMap)
                {
                    importer.textureType = TextureImporterType.NormalMap;
                    importer.SaveAndReimport();
                    normal = AssetDatabase.LoadAssetAtPath<Texture2D>(AssetDatabase.GetAssetPath(normal));
                }
                material.SetTexture("_BumpMap", normal);
                material.EnableKeyword("_NORMALMAP");
            }
            return material;
        }

        private static GameObject CreatePrimitive(PrimitiveType type, string name, Vector3 position, Vector3 scale, Material material)
        {
            var created = GameObject.CreatePrimitive(type);
            created.name = name;
            created.transform.position = position;
            created.transform.localScale = scale;
            created.GetComponent<Renderer>().sharedMaterial = material;
            return created;
        }

        private static void CreateThrone(Material gold, Material magenta)
        {
            CreatePrimitive(PrimitiveType.Cube, "Throne Dais", new Vector3(0, 0.45f, 17f), new Vector3(5f, 0.9f, 2.5f), gold);
            CreatePrimitive(PrimitiveType.Cube, "Throne Seat", new Vector3(0, 1.8f, 17f), new Vector3(2.1f, 2.4f, 1.5f), magenta);
            CreatePrimitive(PrimitiveType.Cube, "Throne Back", new Vector3(0, 4f, 17.6f), new Vector3(2.6f, 3.5f, 0.6f), gold);
            CreatePrimitive(PrimitiveType.Sphere, "Throne Crown", new Vector3(0, 6.04f, 17.6f), new Vector3(1.1f, 0.6f, 0.4f), magenta);
        }

        private static void CreateSpiderKing(Material gold, Material blue, Vector3 position)
        {
            var king = new GameObject("Spider King");
            king.transform.position = position;
            CreatePrimitive(PrimitiveType.Sphere, "Royal Abdomen", position, new Vector3(2.1f, 1.1f, 2.3f), blue).transform.SetParent(king.transform, true);
            CreatePrimitive(PrimitiveType.Sphere, "Royal Head", position + new Vector3(0, 0.2f, 1.6f), new Vector3(1.25f, 0.85f, 1.1f), blue).transform.SetParent(king.transform, true);
            CreatePrimitive(PrimitiveType.Cylinder, "Gold Crown", position + new Vector3(0, 1.35f, 1.6f), new Vector3(0.65f, 0.35f, 0.65f), gold).transform.SetParent(king.transform, true);

            for (var side = -1; side <= 1; side += 2)
            {
                for (var leg = 0; leg < 4; leg++)
                {
                    var legObject = CreatePrimitive(PrimitiveType.Cylinder, $"Leg {side} {leg}", position + new Vector3(side * 1.9f, -0.25f, 0.9f - leg * 0.9f), new Vector3(0.18f, 1.35f, 0.18f), blue);
                    legObject.transform.rotation = Quaternion.Euler(35f, 0f, side * 55f);
                    legObject.transform.SetParent(king.transform, true);
                }
            }

            king.AddComponent<SpiderKingWalkCycle>();
            var subject = king.AddComponent<VideoSubject>();
            subject.movesDuringShot = true;
            subject.allowScriptedMotion = true;
            subject.expectedMaximumSize = 12f;
            subject.maximumHeightRelativeToWall = 0.7f;
        }

        private static void CreateLighting()
        {
            var sun = new GameObject("Warm Fairytale Key Light").AddComponent<Light>();
            sun.type = LightType.Directional;
            sun.color = new Color(1f, 0.7f, 0.35f);
            sun.intensity = 1.2f;
            sun.transform.rotation = Quaternion.Euler(45f, -30f, 0f);

            var fill = new GameObject("Teal Magic Fill").AddComponent<Light>();
            fill.type = LightType.Point;
            fill.color = new Color(0.1f, 0.9f, 0.85f);
            fill.intensity = 9f;
            fill.range = 18f;
            fill.transform.position = new Vector3(0, 6f, 8f);
        }

        private static void CreateCamera()
        {
            var cameraObject = new GameObject("Video Camera");
            cameraObject.tag = "MainCamera";
            var camera = cameraObject.AddComponent<Camera>();
            camera.clearFlags = CameraClearFlags.SolidColor;
            camera.backgroundColor = new Color(0.04f, 0.02f, 0.12f);
            cameraObject.transform.position = new Vector3(0, 3.2f, -13f);
            cameraObject.transform.rotation = Quaternion.Euler(9f, 0f, 0f);
        }

        private static void AnimateLegs(Transform king, float phase)
        {
            for (var index = 0; index < king.childCount; index++)
            {
                var leg = king.GetChild(index);
                if (!leg.name.StartsWith("Leg"))
                    continue;

                var side = leg.name.Contains(" -1 ") ? -1f : 1f;
                var alternating = index % 2 == 0 ? 0f : Mathf.PI;
                leg.localRotation = Quaternion.Euler(0f, Mathf.Sin(phase + alternating) * 24f, side * 55f);
            }
        }

        private static string GetCommandLineValue(string flag)
        {
            var arguments = Environment.GetCommandLineArgs();
            for (var index = 0; index < arguments.Length - 1; index++)
            {
                if (arguments[index] == flag)
                    return arguments[index + 1];
            }
            return null;
        }
    }
}
