using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace Videing.Editor
{
    /// <summary>
    /// Renders deterministic overview probes and writes low-resolution ASCII plus a
    /// semantic plan. This gives automated and human reviewers a compact way to
    /// inspect silhouette, connectivity, grounding, and room composition in CI.
    /// </summary>
    public static class VisualStructuralAudit
    {
        private const int Width = 480;
        private const int Height = 270;
        private const string Palette = " .:-=+*#%@";
        private static readonly SemanticClass[] SemanticClasses =
        {
            // Binary RGB endpoints survive both Gamma and Linear project colour
            // spaces, allowing exact ID-pixel counting after ReadPixels.
            new SemanticClass("subject", 'S', new Color(1f, 0f, 0f)),
            new SemanticClass("chair", 'C', new Color(0f, 1f, 1f)),
            new SemanticClass("table", 'T', new Color(0f, 1f, 0f)),
            new SemanticClass("wall_or_tower", 'W', new Color(1f, 1f, 0f)),
            // Explicit labels are the extensibility path for props. Keep their
            // colours fixed and distinct so downstream mask readers can count
            // them exactly, just as they do the legacy scene categories.
            new SemanticClass("food", 'F', new Color(0f, 0f, 1f)),
            new SemanticClass("drink", 'D', new Color(1f, 0f, 0.5f)),
            new SemanticClass("plate", 'P', new Color(0f, 0.5f, 1f)),
            new SemanticClass("cutlery", 'U', new Color(0.5f, 1f, 0f)),
            new SemanticClass("other_geometry", '#', new Color(1f, 0f, 1f))
        };

        public static void WriteAudit(string outputDirectory, Camera heroCamera, Transform subject)
        {
            var auditDirectory = Path.Combine(outputDirectory, "visual-audit");
            Directory.CreateDirectory(auditDirectory);
            var renderers = SceneManager.GetActiveScene().GetRootGameObjects()
                .SelectMany(root => root.GetComponentsInChildren<Renderer>(true))
                .Where(renderer => renderer.enabled && renderer.gameObject.activeInHierarchy).ToArray();
            if (renderers.Length == 0)
                throw new InvalidOperationException("Visual audit has no enabled renderers.");
            var allBounds = renderers[0].bounds;
            foreach (var renderer in renderers.Skip(1)) allBounds.Encapsulate(renderer.bounds);
            var floor = renderers.Where(renderer => renderer.transform.root.name.IndexOf("floor", StringComparison.OrdinalIgnoreCase) >= 0 || renderer.transform.root.name.IndexOf("ground", StringComparison.OrdinalIgnoreCase) >= 0)
                .OrderByDescending(renderer => renderer.bounds.size.x * renderer.bounds.size.z).FirstOrDefault();
            var roomBounds = floor == null ? allBounds : floor.bounds;
            if (floor != null)
            {
                var expandedFloor = floor.bounds;
                expandedFloor.Expand(new Vector3(1.2f, 20f, 1.2f));
                foreach (var renderer in renderers.Where(renderer => renderer.bounds.Intersects(expandedFloor))) roomBounds.Encapsulate(renderer.bounds);
            }
            var centre = roomBounds.center;
            var extent = Mathf.Max(roomBounds.size.x, roomBounds.size.z);
            var elevation = Mathf.Max(roomBounds.size.y, 4f);
            var auditCameraObject = new GameObject("__VisualAuditCamera");
            var auditCamera = auditCameraObject.AddComponent<Camera>();
            auditCamera.CopyFrom(heroCamera);
            auditCamera.enabled = false;

            var ascii = new StringBuilder("# Visual structural audit\n\n");
            ascii.AppendLine("Rendered probes are intentionally low-resolution and deterministic. Review PNGs with an LLM/human alongside these silhouettes before delivery.\n");
            RenderView("hero", auditCamera, heroCamera.transform.position, heroCamera.transform.rotation, false, 0f, auditDirectory, ascii);
            RenderSemanticMask("hero-semantic-mask", auditCamera, heroCamera.transform.position, heroCamera.transform.rotation, renderers, subject, auditDirectory, ascii);
            RenderView("top-plan", auditCamera, centre + Vector3.up * (elevation + extent * 0.6f), Quaternion.LookRotation(Vector3.down, Vector3.forward), true, extent * 0.62f, auditDirectory, ascii);
            RenderView("front-elevation", auditCamera, centre + Vector3.back * (extent * 1.15f) + Vector3.up * elevation * 0.3f, LookAt(centre + Vector3.up * elevation * 0.25f, centre + Vector3.back * (extent * 1.15f) + Vector3.up * elevation * 0.3f), true, Mathf.Max(elevation, extent / (Width / (float)Height)) * 0.58f, auditDirectory, ascii);
            if (subject != null)
            {
                var subjectRenderers = subject.GetComponentsInChildren<Renderer>(true).Where(renderer => renderer.enabled).ToArray();
                if (subjectRenderers.Length > 0)
                {
                    var subjectBounds = subjectRenderers[0].bounds;
                    foreach (var renderer in subjectRenderers.Skip(1)) subjectBounds.Encapsulate(renderer.bounds);
                    var closePosition = subjectBounds.center - Vector3.forward * (subjectBounds.size.z + 1.5f) + Vector3.up * subjectBounds.size.y * 0.15f;
                    RenderView("hero-contact", auditCamera, closePosition, LookAt(subjectBounds.center, closePosition), true, Mathf.Max(subjectBounds.size.y * 0.72f, 1f), auditDirectory, ascii);
                }
            }
            ascii.AppendLine("## Semantic plan\n\n```text");
            ascii.Append(BuildPlan(renderers, subject, allBounds));
            ascii.AppendLine("```\n\nLegend: `S` subject, `C` chair, `T` table, `W` wall/tower, `#` other geometry.");
            File.WriteAllText(Path.Combine(auditDirectory, "visual-audit.md"), ascii.ToString());
            UnityEngine.Object.DestroyImmediate(auditCameraObject);
        }

        private static Quaternion LookAt(Vector3 target, Vector3 position) => Quaternion.LookRotation(target - position, Vector3.up);

        private static void RenderView(string name, Camera camera, Vector3 position, Quaternion rotation, bool orthographic, float orthographicSize, string directory, StringBuilder markdown)
        {
            camera.transform.SetPositionAndRotation(position, rotation);
            camera.orthographic = orthographic;
            if (orthographic) camera.orthographicSize = orthographicSize;
            var renderTexture = new RenderTexture(Width, Height, 24, RenderTextureFormat.ARGB32);
            var pixels = new Texture2D(Width, Height, TextureFormat.RGB24, false);
            camera.targetTexture = renderTexture;
            camera.Render();
            RenderTexture.active = renderTexture;
            pixels.ReadPixels(new Rect(0, 0, Width, Height), 0, 0);
            pixels.Apply(false);
            File.WriteAllBytes(Path.Combine(directory, name + ".png"), pixels.EncodeToPNG());
            markdown.AppendLine("## " + name + "\n\n```text");
            markdown.Append(ToAscii(pixels));
            markdown.AppendLine("```\n");
            camera.targetTexture = null;
            RenderTexture.active = null;
            UnityEngine.Object.DestroyImmediate(renderTexture);
            UnityEngine.Object.DestroyImmediate(pixels);
        }

        /// <summary>Writes an occlusion-aware, exact-colour camera-space ID mask.</summary>
        private static void RenderSemanticMask(string name, Camera camera, Vector3 position, Quaternion rotation, Renderer[] renderers, Transform subject, string directory, StringBuilder markdown)
        {
            camera.transform.SetPositionAndRotation(position, rotation);
            camera.orthographic = false;
            var sample = CaptureSemanticMask(camera, subject, Width, Height, renderers);
            WriteSemanticMask(Path.Combine(directory, name + ".png"), sample);
            AppendSemanticCoverage(markdown, sample, subject);
        }

        /// <summary>
        /// Captures a small semantic ID frame for a generated video. Callers own the
        /// returned pixels and can save or compare them without re-reading the GPU.
        /// </summary>
        public static SemanticMaskSample CaptureSemanticMask(Camera camera, Transform subject, int width = 160, int height = 90)
        {
            var renderers = SceneManager.GetActiveScene().GetRootGameObjects()
                .SelectMany(root => root.GetComponentsInChildren<Renderer>(true))
                .Where(renderer => renderer.enabled && renderer.gameObject.activeInHierarchy).ToArray();
            return CaptureSemanticMask(camera, subject, width, height, renderers);
        }

        public static void WriteSemanticMask(string path, SemanticMaskSample sample)
        {
            var pixels = new Texture2D(sample.width, sample.height, TextureFormat.RGB24, false);
            try
            {
                pixels.SetPixels32(sample.pixels);
                pixels.Apply(false);
                File.WriteAllBytes(path, pixels.EncodeToPNG());
            }
            finally { UnityEngine.Object.DestroyImmediate(pixels); }
        }

        /// <summary>Writes an occlusion-correct grayscale camera-relative depth map.</summary>
        public static void CaptureRelativeDepth(string path, Camera camera, int width = 160, int height = 90)
        {
            var shader = Shader.Find("Videing/RelativeDepth");
            if (shader == null) throw new InvalidOperationException("Relative depth shader is missing: Videing/RelativeDepth.");
            var renderers = SceneManager.GetActiveScene().GetRootGameObjects()
                .SelectMany(root => root.GetComponentsInChildren<Renderer>(true))
                .Where(renderer => renderer.enabled && renderer.gameObject.activeInHierarchy).ToArray();
            var priorMaterials = renderers.ToDictionary(renderer => renderer, renderer => renderer.sharedMaterials);
            var material = new Material(shader) { name = "__RelativeDepth" };
            var priorTarget = camera.targetTexture;
            var priorClearFlags = camera.clearFlags;
            var priorBackground = camera.backgroundColor;
            var priorAllowMsaa = camera.allowMSAA;
            var priorActive = RenderTexture.active;
            var renderTexture = new RenderTexture(width, height, 24, RenderTextureFormat.ARGB32) { antiAliasing = 1 };
            var pixels = new Texture2D(width, height, TextureFormat.RGB24, false);
            try
            {
                material.SetFloat("_DepthNear", camera.nearClipPlane);
                material.SetFloat("_DepthFar", camera.farClipPlane);
                camera.clearFlags = CameraClearFlags.SolidColor;
                // In this normalized map black is near and white is far. Clear to
                // far depth so uncovered background does not impersonate foreground.
                camera.backgroundColor = Color.white;
                camera.allowMSAA = false;
                camera.targetTexture = renderTexture;
                foreach (var renderer in renderers)
                {
                    var materials = priorMaterials[renderer];
                    if (materials != null && materials.Length > 0) renderer.sharedMaterials = Enumerable.Repeat(material, materials.Length).ToArray();
                }
                camera.Render();
                RenderTexture.active = renderTexture;
                pixels.ReadPixels(new Rect(0, 0, width, height), 0, 0);
                pixels.Apply(false);
                File.WriteAllBytes(path, pixels.EncodeToPNG());
            }
            finally
            {
                foreach (var renderer in renderers) renderer.sharedMaterials = priorMaterials[renderer];
                camera.targetTexture = priorTarget;
                camera.clearFlags = priorClearFlags;
                camera.backgroundColor = priorBackground;
                camera.allowMSAA = priorAllowMsaa;
                RenderTexture.active = priorActive;
                UnityEngine.Object.DestroyImmediate(renderTexture);
                UnityEngine.Object.DestroyImmediate(pixels);
                UnityEngine.Object.DestroyImmediate(material);
            }
        }

        private static SemanticMaskSample CaptureSemanticMask(Camera camera, Transform subject, int width, int height, Renderer[] renderers)
        {
            var shader = Shader.Find("Videing/SemanticMask");
            if (shader == null) throw new InvalidOperationException("Semantic mask shader is missing: Videing/SemanticMask.");
            var priorMaterials = renderers.ToDictionary(renderer => renderer, renderer => renderer.sharedMaterials);
            var semanticMaterials = SemanticClasses.ToDictionary(semanticClass => semanticClass.symbol, semanticClass =>
            {
                var material = new Material(shader) { name = "__SemanticMask_" + semanticClass.name };
                material.SetColor("_SemanticColor", semanticClass.color);
                return material;
            });
            var priorTarget = camera.targetTexture;
            var priorClearFlags = camera.clearFlags;
            var priorBackground = camera.backgroundColor;
            var priorAllowMsaa = camera.allowMSAA;
            var priorActive = RenderTexture.active;
            var renderTexture = new RenderTexture(width, height, 24, RenderTextureFormat.ARGB32);
            renderTexture.antiAliasing = 1;
            var pixels = new Texture2D(width, height, TextureFormat.RGB24, false);
            try
            {
                camera.clearFlags = CameraClearFlags.SolidColor;
                camera.backgroundColor = Color.black;
                camera.allowMSAA = false;
                camera.targetTexture = renderTexture;
                // Render every category in one camera pass. Repeated camera renders
                // can reset the depth buffer on some batch backends, causing later
                // classes to overwrite a genuinely foreground subject.
                foreach (var renderer in renderers)
                {
                    var materials = priorMaterials[renderer];
                    if (materials == null || materials.Length == 0) continue;
                    var material = semanticMaterials[Category(renderer.transform, subject)];
                    renderer.sharedMaterials = Enumerable.Repeat(material, materials.Length).ToArray();
                }
                camera.Render();
                RenderTexture.active = renderTexture;
                pixels.ReadPixels(new Rect(0, 0, width, height), 0, 0);
                pixels.Apply(false);
                return new SemanticMaskSample(width, height, pixels.GetPixels32(), SemanticClasses);
            }
            finally
            {
                foreach (var renderer in renderers) renderer.sharedMaterials = priorMaterials[renderer];
                foreach (var material in semanticMaterials.Values) UnityEngine.Object.DestroyImmediate(material);
                camera.targetTexture = priorTarget;
                camera.clearFlags = priorClearFlags;
                camera.backgroundColor = priorBackground;
                camera.allowMSAA = priorAllowMsaa;
                RenderTexture.active = priorActive;
                UnityEngine.Object.DestroyImmediate(renderTexture);
                UnityEngine.Object.DestroyImmediate(pixels);
            }
        }

        private static void AppendSemanticCoverage(StringBuilder markdown, SemanticMaskSample sample, Transform subject)
        {
            markdown.AppendLine("## Hero semantic mask\n");
            markdown.AppendLine("`hero-semantic-mask.png` is an unlit ID render: red subject, cyan chair, green table, yellow wall/tower, purple other geometry, black background. It is camera-space evidence, including occlusion.\n");
            markdown.AppendLine("| Class | Visible pixels |");
            markdown.AppendLine("|---|---:|");
            for (var index = 0; index < SemanticClasses.Length; index++)
                markdown.AppendLine($"| {SemanticClasses[index].name} | {sample.Fraction(SemanticClasses[index].symbol):P2} |");
            if (SemanticMaskQuality.SubjectCoverageTooLow(sample.Fraction('S')))
                markdown.AppendLine("\nWARNING SUBJECT_VISIBLE_COVERAGE_LOW: the subject covers under 1% of the hero mask; tighten or repair the hero camera before accepting this shot.");
            var contract = subject == null ? null : subject.GetComponent<Videing.VideoSubject>();
            if (contract != null && SemanticMaskQuality.SubjectCoverageTooHigh(sample.Fraction('S'), contract.maximumVisibleScreenFraction))
                markdown.AppendLine($"\nWARNING SUBJECT_VISIBLE_COVERAGE_DOMINANT: the subject covers {sample.Fraction('S'):P2} of the hero mask, above its declared {contract.maximumVisibleScreenFraction:P0} maximum. Widen the shot or explicitly raise/disable the maximum for an intentional extreme close-up.");
            if (SemanticMaskQuality.ForegroundContextEmpty(sample.Fraction('C'), sample.Fraction('T'), sample.Fraction('W'), sample.Fraction('#')))
                markdown.AppendLine("\nWARNING SEMANTIC_FOREGROUND_EMPTY: no non-subject scene geometry is visible in the hero mask; inspect room closure and camera placement.");
            markdown.AppendLine();
        }

        private static string ToAscii(Texture2D texture)
        {
            const int columns = 80, rows = 32;
            var result = new StringBuilder();
            for (var row = rows - 1; row >= 0; row--)
            {
                for (var column = 0; column < columns; column++)
                {
                    var color = texture.GetPixel(column * texture.width / columns, row * texture.height / rows);
                    var luminance = color.r * 0.2126f + color.g * 0.7152f + color.b * 0.0722f;
                    result.Append(Palette[Mathf.Clamp(Mathf.FloorToInt(luminance * (Palette.Length - 1)), 0, Palette.Length - 1)]);
                }
                result.AppendLine();
            }
            return result.ToString();
        }

        private static string BuildPlan(IEnumerable<Renderer> renderers, Transform subject, Bounds sceneBounds)
        {
            const int columns = 64, rows = 30;
            var grid = new char[rows, columns];
            for (var row = 0; row < rows; row++) for (var column = 0; column < columns; column++) grid[row, column] = ' ';
            foreach (var renderer in renderers.OrderBy(renderer => Category(renderer.transform, subject)))
            {
                var symbol = Category(renderer.transform, subject);
                var minColumn = Map(renderer.bounds.min.x, sceneBounds.min.x, sceneBounds.max.x, columns);
                var maxColumn = Map(renderer.bounds.max.x, sceneBounds.min.x, sceneBounds.max.x, columns);
                var minRow = Map(renderer.bounds.min.z, sceneBounds.min.z, sceneBounds.max.z, rows);
                var maxRow = Map(renderer.bounds.max.z, sceneBounds.min.z, sceneBounds.max.z, rows);
                for (var row = minRow; row <= maxRow; row++) for (var column = minColumn; column <= maxColumn; column++) grid[row, column] = symbol;
            }
            var result = new StringBuilder();
            for (var row = rows - 1; row >= 0; row--)
            {
                for (var column = 0; column < columns; column++) result.Append(grid[row, column]);
                result.AppendLine();
            }
            return result.ToString();
        }

        private static char Category(Transform transform, Transform subject)
        {
            if (subject != null && (transform == subject || transform.IsChildOf(subject))) return 'S';
            // A label can sit on an imported prefab root while its renderers are
            // nested several levels below. Resolve it before legacy name hints.
            var label = transform.GetComponentInParent<Videing.SceneSemanticLabel>();
            if (label != null)
            {
                switch ((label.category ?? string.Empty).Trim().ToLowerInvariant())
                {
                    case "subject": return 'S';
                    case "chair": return 'C';
                    case "table": return 'T';
                    case "wall":
                    case "tower":
                    case "architecture": return 'W';
                    case "food": return 'F';
                    case "drink": return 'D';
                    case "plate": return 'P';
                    case "cutlery": return 'U';
                }
            }
            var name = transform.root.name.ToLowerInvariant();
            if (name.Contains("chair")) return 'C';
            if (name.Contains("table")) return 'T';
            if (name.Contains("wall") || name.Contains("tower")) return 'W';
            return '#';
        }

        internal sealed class SemanticClass
        {
            public readonly string name;
            public readonly char symbol;
            public readonly Color color;

            public SemanticClass(string name, char symbol, Color color)
            {
                this.name = name;
                this.symbol = symbol;
                this.color = color;
            }
        }

        public sealed class SemanticMaskSample
        {
            public readonly int width;
            public readonly int height;
            public readonly Color32[] pixels;
            private readonly char[] symbols;
            private readonly int[] counts;

            internal SemanticMaskSample(int width, int height, Color32[] pixels, SemanticClass[] classes)
            {
                this.width = width;
                this.height = height;
                this.pixels = pixels;
                symbols = classes.Select(semanticClass => semanticClass.symbol).ToArray();
                counts = new int[classes.Length];
                foreach (var pixel in pixels)
                    for (var index = 0; index < classes.Length; index++)
                    {
                        var expected = (Color32)classes[index].color;
                        if (pixel.r == expected.r && pixel.g == expected.g && pixel.b == expected.b)
                        {
                            counts[index]++;
                            break;
                        }
                    }
            }

            public double Fraction(char symbol)
            {
                for (var index = 0; index < symbols.Length; index++)
                    if (symbols[index] == symbol) return counts[index] / (double)pixels.Length;
                return 0d;
            }
        }

        private static int Map(float value, float min, float max, int count) =>
            Mathf.Clamp(Mathf.FloorToInt((value - min) / Mathf.Max(max - min, 0.001f) * (count - 1)), 0, count - 1);
    }
}
