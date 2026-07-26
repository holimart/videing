using System;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Videing.Editor
{
    /// <summary>Independent asset-only establishing-shot regression, deliberately without a character hero.</summary>
    public static class ModelFirstFeastRegressionRenderer
    {
        public static void GenerateAndRender()
        {
            ModelFirstCastleFeastGenerator.CreateScene();
            var contractObject = new GameObject("Feast Establishing Shot Contract");
            var contract = contractObject.AddComponent<Videing.VideoShotContract>();
            contract.intent = Videing.VideoShotContract.Intent.Establishing;
            contract.rationale = "Independent architecture and material regression: the CC0 feast hall is intentionally captured without a character hero.";
            var output = Path.GetFullPath(CommandLineValue("-renderOutput") ?? "../renders/model-first-feast-regression");
            Directory.CreateDirectory(output);
            VideoSceneLinter.LintOpenScene(output);
            var camera = Camera.main;
            if (camera == null) throw new InvalidOperationException("Feast regression needs a MainCamera.");
            var width = PositiveInt("-renderWidth", 960);
            var height = PositiveInt("-renderHeight", 540);
            var frameCount = PositiveInt("-frameCount", 90);
            var renderTexture = new RenderTexture(width, height, 24, RenderTextureFormat.ARGB32);
            var pixels = new Texture2D(width, height, TextureFormat.RGB24, false);
            var frames = new RenderedFrameQuality(camera.backgroundColor, width, height);
            var motion = new CameraMotionQuality();
            var pacing = new ShotPacingQuality("feast establishing dolly");
            var sceneBounds = UnityEngine.Object.FindObjectsByType<Renderer>(FindObjectsInactive.Include, FindObjectsSortMode.None).Where(renderer => renderer.enabled).Select(renderer => renderer.bounds).ToArray();
            var minimumClearance = float.PositiveInfinity;
            camera.targetTexture = renderTexture;
            for (var frame = 0; frame < frameCount; frame++)
            {
                var progress = frame / (float)Mathf.Max(1, frameCount - 1);
                var eased = Mathf.SmoothStep(0f, 1f, progress);
                // The first independent capture exposed 88% clear-colour pixels:
                // an establishing shot still needs the set to occupy the frame.
                // Start inside the hall and arc across the banquet/dais instead.
                camera.fieldOfView = 48f;
                camera.transform.position = new Vector3(Mathf.Lerp(-2.2f, 1.4f, eased), 2.9f, Mathf.Lerp(2.3f, 4.1f, eased));
                camera.transform.LookAt(new Vector3(0.6f, 1.45f, 11.9f));
                foreach (var bounds in sceneBounds) minimumClearance = Mathf.Min(minimumClearance, CameraClearanceQuality.DistanceToBounds(camera.transform.position, bounds));
                motion.Sample(camera.transform.position, camera.transform.rotation);
                pacing.Sample(camera.transform.position);
                camera.Render();
                RenderTexture.active = renderTexture;
                pixels.ReadPixels(new Rect(0, 0, width, height), 0, 0);
                pixels.Apply(false);
                frames.Sample(frame, pixels.GetPixels32());
                File.WriteAllBytes(Path.Combine(output, $"feast_establish_{frame:D04}.png"), pixels.EncodeToPNG());
            }
            frames.WriteReports(output);
            motion.WriteReport(output);
            ShotPacingQuality.WriteReport(output, pacing);
            File.WriteAllText(Path.Combine(output, "camera-clearance-quality.md"), $"# Camera path clearance\n\nMinimum sampled camera-to-renderer-bounds clearance: **{minimumClearance:F3} m**.\n\n" + (minimumClearance < .25f ? "- WARNING CAMERA_PATH_CLEARANCE_LOW: camera enters the configured 0.25 m clearance margin.\n" : "- PASS Camera samples remain at least 0.25 m from rendered bounds.\n"));
            File.WriteAllText(Path.Combine(output, "shot-contract.md"), "# Feast establishing-shot contract\n\nThis independent model-first regression intentionally has no moving character subject. It tests imported-asset scale, texture/detail, room closure, camera cadence, and pace without relying on the spider semantic profile.\n");
            camera.targetTexture = null;
            RenderTexture.active = null;
            UnityEngine.Object.DestroyImmediate(renderTexture);
            UnityEngine.Object.DestroyImmediate(pixels);
            EditorSceneManager.SaveOpenScenes();
            Debug.Log($"Rendered {frameCount} independent feast regression frames to {output}");
        }

        private static string CommandLineValue(string flag)
        {
            var arguments = Environment.GetCommandLineArgs();
            for (var index = 0; index < arguments.Length - 1; index++) if (arguments[index] == flag) return arguments[index + 1];
            return null;
        }

        private static int PositiveInt(string flag, int fallback)
        {
            var raw = CommandLineValue(flag);
            if (string.IsNullOrWhiteSpace(raw)) return fallback;
            if (!int.TryParse(raw, out var value) || value < 1) throw new InvalidOperationException(flag + " must be positive.");
            return value;
        }
    }
}
