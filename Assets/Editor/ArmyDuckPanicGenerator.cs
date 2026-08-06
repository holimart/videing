using System;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace Videing.Editor
{
    /// <summary>Adversarial story-beat fixture: an army advances downhill, spots a duck, and retreats in panic.</summary>
    public static class ArmyDuckPanicGenerator
    {
        private const string ScenePath = "Assets/Scenes/ArmyDuckPanic.unity";
        private static readonly Color ArmyColor = new Color(.23f, .28f, .42f);
        private static readonly Color DuckColor = new Color(.95f, .88f, .28f);
        private static Texture2D proceduralSwatch;

        public static void GenerateAndRender()
        {
            var scene = BuildScene(out var army, out var duck, out var camera, out var hill);
            Debug.Log("ARMY_DUCK_STAGE scene-built");
            var output = Path.GetFullPath(CommandLineValue("-renderOutput") ?? "../renders/army-duck-panic");
            Directory.CreateDirectory(output);
            var frameCount = PositiveInt("-frameCount", 90);
            var width = PositiveInt("-renderWidth", 960);
            var height = PositiveInt("-renderHeight", 540);
            AnimateArmy(army.transform, 0f, hill, duck.transform.position);
            Debug.Log("ARMY_DUCK_STAGE army-grounded");
            AnimateDuck(duck.transform, 0f);
            PositionCamera(camera, army.transform.position, duck.transform.position, 0f);
            Debug.Log("ARMY_DUCK_STAGE preflight-start");
            VisualStructuralAudit.WriteAudit(output, camera, army.transform);
            VideoSceneLinter.LintOpenScene(output);

            var renderTexture = new RenderTexture(width, height, 24, RenderTextureFormat.ARGB32);
            var pixels = new Texture2D(width, height, TextureFormat.RGB24, false);
            var quality = new RenderedFrameQuality(camera.backgroundColor, width, height);
            var cameraMotion = new CameraMotionQuality();
            var armyPacing = new ShotPacingQuality("army advance, turn, and panic retreat");
            var cameraPacing = new ShotPacingQuality("battlefield camera");
            camera.targetTexture = renderTexture;
            for (var frame = 0; frame < frameCount; frame++)
            {
                var progress = frame / (float)(frameCount - 1);
                AnimateArmy(army.transform, progress, hill, duck.transform.position);
                AnimateDuck(duck.transform, progress);
                PositionCamera(camera, army.transform.position, duck.transform.position, progress);
                cameraMotion.Sample(camera.transform.position, camera.transform.rotation);
                armyPacing.Sample(army.transform.position);
                cameraPacing.Sample(camera.transform.position);
                camera.Render();
                RenderTexture.active = renderTexture;
                pixels.ReadPixels(new Rect(0, 0, width, height), 0, 0);
                pixels.Apply(false);
                quality.Sample(frame, pixels.GetPixels32());
                File.WriteAllBytes(Path.Combine(output, $"army_duck_{frame:D04}.png"), pixels.EncodeToPNG());
            }
            quality.WriteReports(output);
            cameraMotion.WriteReport(output);
            ShotPacingQuality.WriteReport(output, armyPacing, cameraPacing);
            File.WriteAllText(Path.Combine(output, "story-beat-contract.md"), "# Army / duck panic beat\n\n- 0–45%: formation runs downhill toward battle.\n- 45–56%: yellow duck is revealed; formation brakes and performs a 180-degree turn.\n- 56–100%: formation retreats uphill in panic.\n\nThe duck remains laterally clear of the troop route; no collision is intentional.\n");
            camera.targetTexture = null;
            RenderTexture.active = null;
            UnityEngine.Object.DestroyImmediate(renderTexture);
            UnityEngine.Object.DestroyImmediate(pixels);
            EditorSceneManager.SaveScene(scene, ScenePath);
            Debug.Log($"Rendered {frameCount} army-duck panic frames to {output}");
        }

        private static Scene BuildScene(out GameObject army, out GameObject duck, out Camera camera, out Collider hill)
        {
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            var sky = new GameObject("Battlefield Sky");
            camera = sky.AddComponent<Camera>();
            camera.tag = "MainCamera";
            camera.clearFlags = CameraClearFlags.SolidColor;
            camera.backgroundColor = new Color(.25f, .32f, .45f);
            camera.fieldOfView = 52f;
            var sun = new GameObject("Motivated Sun").AddComponent<Light>();
            sun.type = LightType.Directional; sun.intensity = 1.35f; sun.shadows = LightShadows.Soft;
            sun.transform.rotation = Quaternion.Euler(42f, -28f, 0f);
            var fill = new GameObject("Cold Sky Fill").AddComponent<Light>();
            fill.type = LightType.Directional; fill.intensity = .35f; fill.color = new Color(.55f, .68f, 1f);
            fill.transform.rotation = Quaternion.Euler(55f, 145f, 0f);
            RenderSettings.ambientLight = new Color(.32f, .37f, .48f);

            var ground = Primitive("Hill Ground", PrimitiveType.Cube, new Vector3(0f, -1.8f, -3f), new Vector3(34f, 1.4f, 48f), new Color(.19f, .35f, .17f));
            // The formation starts at this ramp's highest point and travels toward
            // lower Z, so its advance is physically downhill while the linter's
            // global floor top still matches the initial contact point.
            ground.transform.rotation = Quaternion.Euler(-10f, 0f, 0f);
            hill = ground.GetComponent<Collider>();
            Primitive("Distant Ridge", PrimitiveType.Cube, new Vector3(0f, 4f, 16f), new Vector3(40f, 8f, 6f), new Color(.12f, .23f, .16f));
            for (var index = -4; index <= 4; index++)
                Primitive("Rock Outcrop", PrimitiveType.Sphere, new Vector3(index * 3.4f, .4f, 5f + Mathf.Abs(index % 3)), new Vector3(1.1f, .8f, .9f), new Color(.20f, .25f, .20f));

            army = new GameObject("Panic Army Formation");
            var subject = army.AddComponent<Videing.VideoSubject>();
            subject.movesDuringShot = true; subject.allowScriptedMotion = true; subject.expectedMaximumSize = 18f;
            subject.expectedTravelDirection = Vector3.forward; subject.visibleForwardLocalAxis = Vector3.forward;
            subject.requirePlausibleDirectLight = true; subject.requireShadowCaster = true;
            for (var row = 0; row < 3; row++)
                for (var column = 0; column < 5; column++)
                    CreateSoldier(army.transform, new Vector3((column - 2) * 2.15f, 0f, row * 2.4f), row * 5 + column);
            duck = CreateDuck(new Vector3(5.0f, 0f, -1.2f));
            GroundOnHill(army.transform, hill);
            GroundOnHill(duck.transform, hill);
            return scene;
        }

        private static void AnimateArmy(Transform army, float progress, Collider hill, Vector3 duckPosition)
        {
            float z; float yaw;
            if (progress < .45f) { z = Mathf.Lerp(-17f, -4.5f, Ease(progress / .45f)); yaw = 0f; }
            else if (progress < .56f) { z = Mathf.Lerp(-4.5f, -3.9f, Ease((progress - .45f) / .11f)); yaw = Mathf.Lerp(0f, 180f, Ease((progress - .45f) / .11f)); }
            else { z = Mathf.Lerp(-3.9f, -17f, Ease((progress - .56f) / .44f)); yaw = 180f; }
            army.position = new Vector3(0f, 10f, z);
            army.rotation = Quaternion.Euler(0f, yaw, 0f);
            GroundOnHill(army, hill);
            foreach (var soldier in army.GetComponentsInChildren<SoldierRestPosition>())
                soldier.transform.localPosition = soldier.rest + Vector3.up * Mathf.Abs(Mathf.Sin(progress * Mathf.PI * 20f + soldier.phase)) * .07f;
        }

        private static void AnimateDuck(Transform duck, float progress)
        {
            duck.localRotation = Quaternion.Euler(0f, -90f + Mathf.Sin(progress * Mathf.PI * 4f) * 8f, 0f);
        }

        private static void PositionCamera(Camera camera, Vector3 army, Vector3 duck, float progress)
        {
            var reveal = Ease(Mathf.Clamp01((progress - .25f) / .30f));
            camera.transform.position = new Vector3(Mathf.Lerp(0f, -1.5f, reveal), 5.5f, army.z - 14f);
            var target = Vector3.Lerp(army + Vector3.up * 1.3f, (army + duck) * .5f + Vector3.up * .8f, reveal);
            camera.transform.LookAt(target);
        }

        private static GameObject CreateSoldier(Transform parent, Vector3 localPosition, int index)
        {
            var root = new GameObject("Soldier " + index); root.transform.SetParent(parent); root.transform.localPosition = localPosition;
            var rest = root.AddComponent<SoldierRestPosition>(); rest.rest = localPosition; rest.phase = index;
            Primitive("Body", PrimitiveType.Capsule, Vector3.zero, new Vector3(.65f, 1.25f, .65f), ArmyColor, root.transform);
            Primitive("Helmet", PrimitiveType.Sphere, new Vector3(0f, .9f, 0f), new Vector3(.72f, .45f, .72f), new Color(.42f, .45f, .48f), root.transform);
            Primitive("Shield", PrimitiveType.Cube, new Vector3(-.45f, .15f, .20f), new Vector3(.12f, .7f, .8f), new Color(.5f, .18f, .15f), root.transform);
            return root;
        }

        private static GameObject CreateDuck(Vector3 position)
        {
            var duck = new GameObject("Fearsome Yellow Duck"); duck.transform.position = position;
            Primitive("Duck Body", PrimitiveType.Sphere, new Vector3(0f, .45f, 0f), new Vector3(1.4f, .85f, 1.7f), DuckColor, duck.transform);
            Primitive("Duck Head", PrimitiveType.Sphere, new Vector3(0f, 1.05f, .45f), new Vector3(.75f, .75f, .75f), DuckColor, duck.transform);
            Primitive("Orange Beak", PrimitiveType.Cube, new Vector3(0f, 1.02f, .88f), new Vector3(.52f, .20f, .35f), new Color(1f, .42f, .06f), duck.transform);
            return duck;
        }

        private static GameObject Primitive(string name, PrimitiveType type, Vector3 position, Vector3 scale, Color color, Transform parent = null)
        {
            var item = GameObject.CreatePrimitive(type); item.name = name; item.transform.SetParent(parent); item.transform.localPosition = position; item.transform.localScale = scale;
            var material = new Material(Shader.Find("Standard")) { name = "Stylized Procedural Swatch" }; material.color = color;
            material.SetTexture("_MainTex", ProceduralSwatch());
            material.SetTextureScale("_MainTex", Vector2.one * 16f);
            item.GetComponent<Renderer>().sharedMaterial = material;
            return item;
        }

        private static void GroundOnHill(Transform subject, Collider hill)
        {
            var renderers = subject.GetComponentsInChildren<Renderer>(true).Where(renderer => renderer.enabled).ToArray();
            var bottom = renderers.Min(renderer => renderer.bounds.min.y);
            var box = hill as BoxCollider;
            if (box == null) throw new InvalidOperationException("Army hill requires a BoxCollider support surface.");
            var local = hill.transform.InverseTransformPoint(subject.position);
            local.y = box.center.y + box.size.y * .5f;
            var supportTop = hill.transform.TransformPoint(local).y;
            subject.position += Vector3.up * (supportTop + .025f - bottom);
        }

        private static Texture2D ProceduralSwatch()
        {
            if (proceduralSwatch != null) return proceduralSwatch;
            proceduralSwatch = new Texture2D(128, 128, TextureFormat.RGB24, false) { name = "Stylized Procedural Swatch Texture" };
            var dark = new Color(.82f, .82f, .82f); var light = Color.white;
            proceduralSwatch.SetPixels(Enumerable.Range(0, 128 * 128).Select(index => ((index / 128 + index % 128) & 8) == 0 ? dark : light).ToArray());
            proceduralSwatch.Apply(false);
            return proceduralSwatch;
        }

        private static float Ease(float value) { value = Mathf.Clamp01(value); return value * value * value * (value * (value * 6f - 15f) + 10f); }

        private static int PositiveInt(string flag, int fallback) { var raw = CommandLineValue(flag); return string.IsNullOrWhiteSpace(raw) ? fallback : int.TryParse(raw, out var value) && value > 0 ? value : throw new InvalidOperationException(flag + " must be a positive integer."); }
        private static string CommandLineValue(string flag) { var values = Environment.GetCommandLineArgs(); for (var i = 0; i < values.Length - 1; i++) if (values[i] == flag) return values[i + 1]; return null; }
    }

    public sealed class SoldierRestPosition : MonoBehaviour
    {
        public Vector3 rest;
        public float phase;
    }
}
