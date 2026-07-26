using System;
using System.Linq;
using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;

namespace Videing.Editor
{
    /// <summary>CC0 model-only fairytale market courtyard, compositionally inspired by colorful castle-market references.</summary>
    public static class ModelFirstFairytaleMarketGenerator
    {
        private const string ScenePath = "Assets/Scenes/ModelFirstFairytaleMarket.unity";
        private const string Castle = "Assets/External/KenneyCastle/";
        private const string Furniture = "Assets/External/KenneyFurniture/";
        private const string Food = "Assets/External/KenneyFood/";

        [MenuItem("Videing/Create Model-First Fairytale Market")]
        public static void CreateScene()
        {
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            var stone = Material("Market Marble", "marble_01", new Color(.92f, .88f, .79f), 3f);
            var plazaStone = Material("Market Cobblestone", "cobblestone_floor_08", new Color(.92f, .83f, .70f), 15f);
            var wood = Material("Market Wood", "dark_wood", new Color(.80f, .42f, .20f), 2f);
            var violet = Material("Royal Violet", "crepe_satin", new Color(.62f, .18f, .88f), 2f);
            var gold = Material("Warm Market Accent", "marble_mosaic_tiles", new Color(1f, .66f, .24f), 2f);
            Spawn(Castle + "ground.fbx", "Market Plaza Ground", Vector3.zero, Vector3.zero, new Vector3(30f, 1f, 30f), plazaStone);
            Spawn(Castle + "gate.fbx", "Sunlit Market Gate", new Vector3(0, 0, 12), new Vector3(0, 180, 0), new Vector3(2.4f, 2.4f, 2.4f), stone);
            var rearWall = Spawn(Castle + "wall.fbx", "Market Rear Wall", new Vector3(0, 0, 14), new Vector3(0, 180, 0), new Vector3(6, 4, 1), stone);
            Spawn(Castle + "tower-square-mid-windows.fbx", "Market Tower Left", new Vector3(-6, 0, 12), Vector3.zero, Vector3.one * 2.2f, stone);
            Spawn(Castle + "tower-square-mid-windows.fbx", "Market Tower Right", new Vector3(6, 0, 12), Vector3.zero, Vector3.one * 2.2f, stone);
            Spawn(Castle + "wall.fbx", "Market Left Wall", new Vector3(-8, 0, 6), new Vector3(0, 90, 0), new Vector3(4, 3, 1), stone);
            Spawn(Castle + "wall.fbx", "Market Right Wall", new Vector3(8, 0, 6), new Vector3(0, -90, 0), new Vector3(4, 3, 1), stone);
            for (var x = -5; x <= 5; x += 5)
            {
                Spawn(Castle + "flag-banner-long.fbx", "Festival Banner " + x, new Vector3(x, 3.4f, 13.5f), new Vector3(0, x < 0 ? 90 : -90, 0), Vector3.one * .85f, violet, rearWall.transform);
                Spawn(Castle + "flag-pennant.fbx", "Pennant " + x, new Vector3(x, 3.6f, 9), new Vector3(0, 180, 0), Vector3.one * .75f, gold, rearWall.transform);
            }
            // Two asymmetric market stalls create foreground and middle-ground depth without procedural visual meshes.
            Stall("Fruit Stall", new Vector3(-3.8f, 0, 6.5f), wood, gold, new[] { "apple.fbx", "grapes.fbx", "carrot.fbx", "cabbage.fbx", "bread.fbx" });
            Stall("Sweet Stall", new Vector3(3.8f, 0, 9.5f), wood, violet, new[] { "cupcake.fbx", "cake.fbx", "cherries.fbx", "honey.fbx", "croissant.fbx" });
            Spawn(Furniture + "benchCushion.fbx", "Market Bench Left", new Vector3(-4.8f, 0, 10.5f), Vector3.zero, Vector3.one * .42f, wood);
            Spawn(Furniture + "benchCushion.fbx", "Market Bench Right", new Vector3(4.8f, 0, 5.2f), new Vector3(0, 180, 0), Vector3.one * .42f, wood);
            Spawn(Castle + "tree-large.fbx", "Plaza Tree Left", new Vector3(-6.1f, 0, 3.2f), Vector3.zero, Vector3.one * 1.35f);
            Spawn(Castle + "tree-small.fbx", "Plaza Tree Right", new Vector3(6.0f, 0, 12f), Vector3.zero, Vector3.one * 1.25f);
            LightAndCamera();
            var contract = Camera.main.gameObject.AddComponent<Videing.VideoShotContract>();
            contract.intent = Videing.VideoShotContract.Intent.Environment;
            contract.rationale = "Intentional open-air fairytale market establishing shot; the indigo sky frames the castle silhouette and festival banners.";
            if (!AssetDatabase.IsValidFolder("Assets/Scenes")) AssetDatabase.CreateFolder("Assets", "Scenes");
            EditorSceneManager.SaveScene(scene, ScenePath);
            Selection.activeObject = AssetDatabase.LoadAssetAtPath<SceneAsset>(ScenePath);
        }

        /// <summary>One-frame composition probe before a longer market capture.</summary>
        public static void RenderCompositionProbe()
        {
            CreateScene();
            var output = Path.GetFullPath(CommandLineValue("-renderOutput") ?? "../renders/fairytale-market-probe");
            Directory.CreateDirectory(output);
            VideoSceneLinter.LintOpenScene(output);
            var camera = Camera.main;
            if (camera == null) throw new InvalidOperationException("Fairytale market needs a MainCamera.");
            var width = PositiveInt("-renderWidth", 640); var height = PositiveInt("-renderHeight", 360);
            var target = new RenderTexture(width, height, 24, RenderTextureFormat.ARGB32);
            var pixels = new Texture2D(width, height, TextureFormat.RGB24, false);
            // Outdoors legitimately include sky. This is deliberately local to the declared environment shot;
            // hero/interior generators retain the strict 30% default.
            var quality = new RenderedFrameQuality(camera.backgroundColor, width, height, .60d, "Intentional open-air indigo sky; declared by VideoShotContract.");
            camera.targetTexture = target; camera.Render(); RenderTexture.active = target;
            pixels.ReadPixels(new Rect(0, 0, width, height), 0, 0); pixels.Apply(false);
            quality.Sample(0, pixels.GetPixels32()); quality.WriteReports(output);
            File.WriteAllBytes(Path.Combine(output, "fairytale_market_0000.png"), pixels.EncodeToPNG());
            camera.targetTexture = null; RenderTexture.active = null; UnityEngine.Object.DestroyImmediate(target); UnityEngine.Object.DestroyImmediate(pixels);
        }

        private static string CommandLineValue(string flag)
        {
            var args = Environment.GetCommandLineArgs();
            for (var index = 0; index < args.Length - 1; index++) if (args[index] == flag) return args[index + 1];
            return null;
        }

        private static int PositiveInt(string flag, int fallback)
        {
            var raw = CommandLineValue(flag);
            if (string.IsNullOrWhiteSpace(raw)) return fallback;
            if (!int.TryParse(raw, out var value) || value < 1) throw new InvalidOperationException(flag + " must be positive.");
            return value;
        }

        private static void Stall(string name, Vector3 position, Material wood, Material cloth, string[] foods)
        {
            var assembly = new GameObject(name);
            Spawn(Furniture + "tableCloth.fbx", name + " Table", position, Vector3.zero, Vector3.one * .24f, wood, assembly.transform);
            Spawn(Castle + "flag-wide.fbx", name + " Canopy", position + new Vector3(0, 1.8f, 0), new Vector3(0, 180, 0), Vector3.one * 1.05f, cloth, assembly.transform);
            for (var index = 0; index < foods.Length; index++)
                Spawn(Food + foods[index], name + " Goods " + index, position + new Vector3(-.7f + (index % 3) * .65f, .95f, -.3f + (index / 3) * .55f), new Vector3(0, index * 41, 0), Vector3.one * .42f, null, assembly.transform);
            Spawn(Food + "barrel.fbx", name + " Barrel", position + new Vector3(1.15f, 0, .35f), Vector3.zero, Vector3.one * .35f, wood, assembly.transform);
        }

        private static GameObject Spawn(string path, string name, Vector3 position, Vector3 rotation, Vector3 scale, Material overrideMaterial = null, Transform parent = null)
        {
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(path);
            if (prefab == null) throw new InvalidOperationException("Missing approved model: " + path);
            var instance = PrefabUtility.InstantiatePrefab(prefab) as GameObject;
            instance.name = name; instance.transform.SetPositionAndRotation(position, Quaternion.Euler(rotation)); instance.transform.localScale = scale;
            if (parent != null) instance.transform.SetParent(parent, true);
            if (overrideMaterial != null) foreach (var renderer in instance.GetComponentsInChildren<Renderer>(true)) renderer.sharedMaterials = Enumerable.Repeat(overrideMaterial, renderer.sharedMaterials.Length).ToArray();
            return instance;
        }

        private static Material Material(string name, string textureName, Color tint, float tiling)
        {
            var path = "Assets/External/CC0Luxury/materials/" + textureName + "/" + textureName + "_diff_2k.jpg";
            var texture = AssetDatabase.LoadAssetAtPath<Texture2D>(path);
            if (texture == null) throw new InvalidOperationException("Missing CC0 texture: " + path);
            var material = new Material(Shader.Find("Standard")) { name = name, color = tint, mainTexture = texture };
            material.mainTextureScale = Vector2.one * tiling; material.SetFloat("_Glossiness", .45f); return material;
        }

        private static void LightAndCamera()
        {
            RenderSettings.ambientMode = AmbientMode.Flat; RenderSettings.ambientLight = new Color(.28f, .20f, .36f);
            var sun = new GameObject("Fairytale Sun").AddComponent<Light>(); sun.type = LightType.Directional; sun.color = new Color(1f, .76f, .48f); sun.intensity = 1.45f; sun.transform.rotation = Quaternion.Euler(48, -28, 0);
            var fill = new GameObject("Festival Violet Fill").AddComponent<Light>(); fill.type = LightType.Point; fill.color = new Color(.56f, .25f, 1f); fill.intensity = .55f; fill.range = 16; fill.transform.position = new Vector3(0, 5, 9);
            var cameraObject = new GameObject("Fairytale Market Camera"); cameraObject.tag = "MainCamera"; var camera = cameraObject.AddComponent<Camera>(); camera.clearFlags = CameraClearFlags.SolidColor; camera.backgroundColor = new Color(.16f, .20f, .38f); camera.fieldOfView = 48; cameraObject.transform.position = new Vector3(0, 3.3f, -5.8f); cameraObject.transform.LookAt(new Vector3(0, 1.6f, 7.5f));
        }
    }
}
