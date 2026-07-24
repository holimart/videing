using System;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.Animations;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace Videing.Editor
{
    /// <summary>Renders the imported CC0 animated spider walking through the model-only castle feast hall.</summary>
    public static class SpiderCastleWalkthroughGenerator
    {
        private const string ScenePath = "Assets/Scenes/ModelFirstCastleFeast.unity";
        private const string SpiderPath = "Assets/External/OGASpider/spider-animated.fbx";
        private const string ControllerPath = "Assets/Generated/OGASpiderWalk.controller";
        // The imported spider extends 1.1m ahead of its root; start far enough
        // inside the floor footprint for the whole model, not just its pivot.
        private const float WalkStartZ = 5.15f;
        private const float WalkEndZ = 13.5f;

        public static void GenerateAndRenderWalkthrough()
        {
            ModelFirstCastleFeastGenerator.CreateScene();
            var scene = EditorSceneManager.OpenScene(ScenePath, OpenSceneMode.Single);
            var spider = CreateAnimatedSpider();
            var subject = spider.GetComponent<Videing.VideoSubject>() ?? spider.AddComponent<Videing.VideoSubject>();
            subject.movesDuringShot = true;
            subject.allowScriptedMotion = true;
            subject.expectedMaximumSize = 20f;
            subject.minimumHeightRelativeToChair = 1.1f;
            subject.maximumHeightRelativeToChair = 2.8f;
            subject.maximumHeightRelativeToWall = 0.55f;
            subject.expectedTravelDirection = Vector3.forward;
            spider.transform.position = new Vector3(0f, 0f, WalkStartZ);
            var groundedY = GroundSubjectOnFloor(spider);
            var camera = Camera.main;
            if (camera == null)
                throw new InvalidOperationException("Model-first feast scene has no MainCamera.");
            PositionWalkthroughCamera(camera, WalkStartZ);

            var outputDirectory = GetCommandLineValue("-renderOutput") ?? "../renders/spider-castle-walkthrough";
            outputDirectory = Path.GetFullPath(outputDirectory);
            Directory.CreateDirectory(outputDirectory);
            VisualStructuralAudit.WriteAudit(outputDirectory, camera, spider.transform);
            VideoSceneLinter.LintOpenScene(outputDirectory);
            const int width = 1280, height = 720, frameCount = 120;
            const float fps = 30f;
            var renderTexture = new RenderTexture(width, height, 24, RenderTextureFormat.ARGB32);
            var pixels = new Texture2D(width, height, TextureFormat.RGB24, false);
            var quality = new FrameQualityMetrics(camera.backgroundColor, width, height);
            var semanticQuality = new SemanticVideoMetrics(camera, spider.transform, outputDirectory, frameCount);
            camera.targetTexture = renderTexture;
            var animator = spider.GetComponent<Animator>();

            for (var frame = 0; frame < frameCount; frame++)
            {
                var progress = frame / (float)(frameCount - 1);
                // The CC0 source is a legacy Blender file whose embedded action is not
                // readable by current Blender.  Keep the imported articulated model and
                // give the traversal a deliberate gait-like body bob while it advances.
                spider.transform.position = new Vector3(
                    Mathf.Sin(progress * Mathf.PI * 6f) * 0.16f,
                    groundedY + Mathf.Abs(Mathf.Sin(progress * Mathf.PI * 12f)) * 0.09f,
                    Mathf.Lerp(WalkStartZ, WalkEndZ, progress));
                // The converted spider's authored head points along +Z. Keep that
                // forward axis aligned with its +Z hallway travel; yaw wobble made
                // the character look as though it was sliding sideways.
                spider.transform.rotation = Quaternion.LookRotation(Vector3.forward, Vector3.up);
                if (animator != null)
                    animator.Update(1f / fps);
                PositionWalkthroughCamera(camera, spider.transform.position.z);
                camera.Render();
                RenderTexture.active = renderTexture;
                pixels.ReadPixels(new Rect(0, 0, width, height), 0, 0);
                pixels.Apply(false);
                quality.Sample(frame, pixels.GetPixels32());
                File.WriteAllBytes(Path.Combine(outputDirectory, $"castle_walk_{frame:D04}.png"), pixels.EncodeToPNG());
                if (semanticQuality.ShouldSample(frame)) semanticQuality.Sample(frame);
            }

            quality.WriteReports(outputDirectory);
            semanticQuality.WriteReports();

            camera.targetTexture = null;
            RenderTexture.active = null;
            UnityEngine.Object.DestroyImmediate(renderTexture);
            UnityEngine.Object.DestroyImmediate(pixels);
            EditorSceneManager.SaveScene(scene, ScenePath);
            Debug.Log($"Rendered {frameCount} spider walkthrough frames to {outputDirectory}");
        }

        private static GameObject CreateAnimatedSpider()
        {
            var importer = AssetImporter.GetAtPath(SpiderPath) as ModelImporter;
            if (importer == null)
                throw new InvalidOperationException($"CC0 spider is missing: {SpiderPath}");
            if (importer.animationType != ModelImporterAnimationType.Generic || !importer.importAnimation)
            {
                importer.animationType = ModelImporterAnimationType.Generic;
                importer.importAnimation = true;
                importer.SaveAndReimport();
            }

            var spiderPrefab = AssetDatabase.LoadAssetAtPath<GameObject>(SpiderPath);
            var walk = AssetDatabase.LoadAllAssetsAtPath(SpiderPath).OfType<AnimationClip>()
                .FirstOrDefault(clip => clip.name.IndexOf("walk", StringComparison.OrdinalIgnoreCase) >= 0);
            if (spiderPrefab == null)
                throw new InvalidOperationException($"CC0 spider model is missing: {SpiderPath}");
            if (!AssetDatabase.IsValidFolder("Assets/Generated"))
                AssetDatabase.CreateFolder("Assets", "Generated");
            AnimatorController controller = null;
            if (walk != null)
            {
                controller = AssetDatabase.LoadAssetAtPath<AnimatorController>(ControllerPath)
                             ?? AnimatorController.CreateAnimatorControllerAtPath(ControllerPath);
                var stateMachine = controller.layers[0].stateMachine;
                AnimatorState state = null;
                foreach (var childState in stateMachine.states)
                {
                    if (childState.state != null && childState.state.name == "Walk")
                    {
                        state = childState.state;
                        break;
                    }
                }
                if (state == null)
                    state = stateMachine.AddState("Walk");
                state.motion = walk;
                stateMachine.defaultState = state;
                EditorUtility.SetDirty(controller);
                AssetDatabase.SaveAssets();
            }
            else
                Debug.LogWarning("The legacy CC0 spider FBX has no importable action; rendering its real model with a scripted traversal gait.");

            var instance = PrefabUtility.InstantiatePrefab(spiderPrefab) as GameObject;
            instance.name = "CC0 Spider King";
            // 1.8× keeps the King visibly larger than a 1.18m feast chair while
            // remaining below the declared chair/wall composition limits.
            instance.transform.localScale = Vector3.one * 1.8f;
            instance.transform.rotation = Quaternion.Euler(0f, 0f, 0f);
            ApplySpiderTexture(instance);
            if (controller != null)
            {
                var animator = instance.GetComponent<Animator>() ?? instance.AddComponent<Animator>();
                animator.runtimeAnimatorController = controller;
                animator.Play("Walk", 0, 0f);
            }
            return instance;
        }

        private static void ApplySpiderTexture(GameObject spider)
        {
            var texture = AssetDatabase.LoadAssetAtPath<Texture2D>("Assets/External/OGASpider/spider.png");
            if (texture == null)
                throw new InvalidOperationException("CC0 spider texture is missing: Assets/External/OGASpider/spider.png");
            var material = new Material(Shader.Find("Standard")) { name = "CC0 Spider Textured Material" };
            material.SetTexture("_MainTex", texture);
            foreach (var renderer in spider.GetComponentsInChildren<Renderer>(true))
                renderer.sharedMaterials = Enumerable.Repeat(material, renderer.sharedMaterials.Length).ToArray();
        }

        private static float GroundSubjectOnFloor(GameObject subject)
        {
            var floorTop = SceneManager.GetActiveScene().GetRootGameObjects()
                .Where(root => root.name.IndexOf("floor", StringComparison.OrdinalIgnoreCase) >= 0 || root.name.IndexOf("ground", StringComparison.OrdinalIgnoreCase) >= 0)
                .SelectMany(root => root.GetComponentsInChildren<Renderer>(true))
                .Where(renderer => renderer.enabled)
                .Select(renderer => renderer.bounds.max.y).DefaultIfEmpty(float.NaN).Max();
            if (float.IsNaN(floorTop))
                throw new InvalidOperationException("Spider grounding requires a named floor or ground renderer.");
            var subjectBottom = subject.GetComponentsInChildren<Renderer>(true).Where(renderer => renderer.enabled)
                .Select(renderer => renderer.bounds.min.y).DefaultIfEmpty(float.NaN).Min();
            if (float.IsNaN(subjectBottom))
                throw new InvalidOperationException("Spider grounding requires an enabled renderer.");
            subject.transform.position += Vector3.up * (floorTop + 0.02f - subjectBottom);
            return subject.transform.position.y;
        }

        private static void PositionWalkthroughCamera(Camera camera, float subjectZ)
        {
            // Follow from just behind the subject rather than observing the hall from
            // twelve metres outside it. This keeps the actual textured set in frame.
            camera.fieldOfView = 48f;
            camera.transform.position = new Vector3(0f, 2.35f, subjectZ - 3.2f);
            camera.transform.LookAt(new Vector3(0f, 1.45f, subjectZ + 3.8f));
        }

        private static string GetCommandLineValue(string flag)
        {
            var arguments = Environment.GetCommandLineArgs();
            for (var index = 0; index < arguments.Length - 1; index++)
                if (arguments[index] == flag)
                    return arguments[index + 1];
            return null;
        }

        /// <summary>
        /// Samples the same semantic ID renderer used by the still-image audit at
        /// fixed video frames. This measures visible scene identity rather than RGB
        /// appearance, making it robust to intentional lighting or palette changes.
        /// </summary>
        private sealed class SemanticVideoMetrics
        {
            private const int SampleInterval = 15;
            private readonly Camera camera;
            private readonly Transform subject;
            private readonly string directory;
            private readonly int lastFrame;
            private readonly System.Collections.Generic.List<string> rows = new System.Collections.Generic.List<string>();
            private readonly System.Collections.Generic.List<string> findings = new System.Collections.Generic.List<string>();
            private Color32[] previous;
            private int samples;
            private double subjectTotal;
            private double sceneTotal;
            private double changeTotal;
            private double minimumSubject = 1d;

            public SemanticVideoMetrics(Camera camera, Transform subject, string outputDirectory, int frameCount)
            {
                this.camera = camera;
                this.subject = subject;
                directory = Path.Combine(outputDirectory, "semantic-video");
                Directory.CreateDirectory(directory);
                lastFrame = frameCount - 1;
                rows.Add("frame,subject_fraction,scene_geometry_fraction,semantic_pixel_change");
            }

            public bool ShouldSample(int frame) => frame == 0 || frame == lastFrame || frame % SampleInterval == 0;

            public void Sample(int frame)
            {
                var sample = VisualStructuralAudit.CaptureSemanticMask(camera, subject);
                var subjectFraction = sample.Fraction('S');
                var sceneFraction = sample.Fraction('S') + sample.Fraction('C') + sample.Fraction('T') + sample.Fraction('W') + sample.Fraction('#');
                var change = previous == null ? 0d : PixelChange(previous, sample.pixels);
                rows.Add(string.Format(System.Globalization.CultureInfo.InvariantCulture,
                    "{0},{1:F6},{2:F6},{3:F6}", frame, subjectFraction, sceneFraction, change));
                VisualStructuralAudit.WriteSemanticMask(Path.Combine(directory, $"semantic_{frame:D04}.png"), sample);
                if (subjectFraction < 0.01d)
                    findings.Add($"WARNING SUBJECT_VISIBLE_COVERAGE_LOW frame {frame}: subject semantic coverage is {subjectFraction:P2}; repair camera tracking or occlusion.");
                if (sceneFraction < 0.10d)
                    findings.Add($"WARNING SEMANTIC_SCENE_COVERAGE_LOW frame {frame}: identified geometry covers only {sceneFraction:P2}; inspect room closure/framing.");
                minimumSubject = Math.Min(minimumSubject, subjectFraction);
                subjectTotal += subjectFraction;
                sceneTotal += sceneFraction;
                if (previous != null) changeTotal += change;
                samples++;
                previous = sample.pixels;
            }

            public void WriteReports()
            {
                File.WriteAllLines(Path.Combine(directory, "semantic-video-quality.csv"), rows);
                var averageSubject = subjectTotal / Math.Max(1, samples);
                var averageScene = sceneTotal / Math.Max(1, samples);
                var averageChange = changeTotal / Math.Max(1, samples - 1);
                if (findings.Count == 0)
                    findings.Add("PASS No sampled semantic-coverage threshold was exceeded.");
                var report = new System.Text.StringBuilder();
                report.AppendLine("# Semantic video quality report\n");
                report.AppendLine("Sampled camera-space ID masks separate visible subject and scene geometry from lighting/texture variation. These masks are a deterministic critic signal, not a replacement for reference-image segmentation.\n");
                report.AppendLine("| Metric | Value |");
                report.AppendLine("|---|---:|");
                report.AppendLine(string.Format(System.Globalization.CultureInfo.InvariantCulture, "| Samples | {0} |", samples));
                report.AppendLine(string.Format(System.Globalization.CultureInfo.InvariantCulture, "| Average subject coverage | {0:P2} |", averageSubject));
                report.AppendLine(string.Format(System.Globalization.CultureInfo.InvariantCulture, "| Minimum subject coverage | {0:P2} |", minimumSubject));
                report.AppendLine(string.Format(System.Globalization.CultureInfo.InvariantCulture, "| Average identified scene coverage | {0:P2} |", averageScene));
                report.AppendLine(string.Format(System.Globalization.CultureInfo.InvariantCulture, "| Sample-to-sample semantic change | {0:P2} |", averageChange));
                report.AppendLine("\n## Findings\n");
                foreach (var finding in findings) report.AppendLine("- " + finding);
                File.WriteAllText(Path.Combine(directory, "semantic-video-quality.md"), report.ToString());
                foreach (var finding in findings.Where(finding => finding.StartsWith("WARNING", StringComparison.Ordinal))) Debug.LogWarning(finding);
            }

            private static double PixelChange(Color32[] before, Color32[] after)
            {
                var changed = 0;
                for (var index = 0; index < before.Length; index++)
                    if (before[index].r != after[index].r || before[index].g != after[index].g || before[index].b != after[index].b) changed++;
                return changed / (double)before.Length;
            }
        }

        /// <summary>
        /// Cheap, deterministic rendered-frame measurements. They are deliberately
        /// advisory: a stylized game shot may choose a sparse palette or a dark key.
        /// </summary>
        private sealed class FrameQualityMetrics
        {
            private const int HistogramBins = 32;
            private const int TileColumns = 12;
            private const int TileRows = 7;
            private readonly Color background;
            private readonly int width;
            private readonly int height;
            private readonly System.Collections.Generic.List<string> rows = new System.Collections.Generic.List<string>();
            private Color32[] previous;
            private double backgroundTotal;
            private double entropyTotal;
            private double contrastTotal;
            private double edgeTotal;
            private double texturedTileTotal;
            private double lowClipTotal;
            private double highClipTotal;
            private double temporalTotal;
            private int temporalFrames;
            private int frames;

            public FrameQualityMetrics(Color background, int width, int height)
            {
                this.background = background;
                this.width = width;
                this.height = height;
                rows.Add("frame,background_fraction,luminance_mean,luminance_stddev,entropy_bits,edge_fraction,textured_tile_fraction,foreground_black_clip,foreground_white_clip,temporal_mean_absolute_difference");
            }

            public void Sample(int frame, Color32[] image)
            {
                const int stride = 4;
                var histogram = new int[HistogramBins];
                var tileSum = new double[TileColumns * TileRows];
                var tileSumSquared = new double[TileColumns * TileRows];
                var tileCount = new int[TileColumns * TileRows];
                var samples = 0;
                var backgroundSamples = 0;
                var foregroundSamples = 0;
                var lowClip = 0;
                var highClip = 0;
                var edgeSamples = 0;
                var edges = 0;
                double luminanceSum = 0;
                double luminanceSquaredSum = 0;
                double temporalDifference = 0;
                var temporalSamples = 0;

                for (var y = 0; y < height; y += stride)
                for (var x = 0; x < width; x += stride)
                {
                    var index = y * width + x;
                    var pixel = image[index];
                    var luminance = Luminance(pixel);
                    var isBackground = IsBackground(pixel);
                    samples++;
                    luminanceSum += luminance;
                    luminanceSquaredSum += luminance * luminance;
                    histogram[Mathf.Clamp((int)(luminance * HistogramBins), 0, HistogramBins - 1)]++;
                    if (isBackground)
                        backgroundSamples++;
                    else
                    {
                        foregroundSamples++;
                        if (luminance < 0.02f) lowClip++;
                        if (luminance > 0.98f) highClip++;
                    }

                    var tileX = Mathf.Min(TileColumns - 1, x * TileColumns / width);
                    var tileY = Mathf.Min(TileRows - 1, y * TileRows / height);
                    var tile = tileY * TileColumns + tileX;
                    tileSum[tile] += luminance;
                    tileSumSquared[tile] += luminance * luminance;
                    tileCount[tile]++;

                    if (x + stride < width && y + stride < height)
                    {
                        var horizontal = Mathf.Abs(luminance - Luminance(image[index + stride]));
                        var vertical = Mathf.Abs(luminance - Luminance(image[index + stride * width]));
                        edgeSamples++;
                        if (horizontal + vertical > 0.16f) edges++;
                    }

                    if (previous != null)
                    {
                        temporalDifference += Mathf.Abs(luminance - Luminance(previous[index]));
                        temporalSamples++;
                    }
                }

                var texturedTiles = 0;
                var populatedTiles = 0;
                for (var tile = 0; tile < tileCount.Length; tile++)
                {
                    if (tileCount[tile] == 0) continue;
                    populatedTiles++;
                    var mean = tileSum[tile] / tileCount[tile];
                    var variance = Math.Max(0d, tileSumSquared[tile] / tileCount[tile] - mean * mean);
                    if (variance >= 0.0025d) texturedTiles++;
                }

                var meanLuminance = luminanceSum / samples;
                var standardDeviation = Math.Sqrt(Math.Max(0d, luminanceSquaredSum / samples - meanLuminance * meanLuminance));
                double entropy = 0;
                foreach (var count in histogram)
                {
                    if (count == 0) continue;
                    var probability = count / (double)samples;
                    entropy -= probability * Math.Log(probability, 2d);
                }
                var backgroundFraction = backgroundSamples / (double)samples;
                var edgeFraction = edges / (double)Math.Max(1, edgeSamples);
                var texturedTileFraction = texturedTiles / (double)Math.Max(1, populatedTiles);
                var foregroundBlackClip = lowClip / (double)Math.Max(1, foregroundSamples);
                var foregroundWhiteClip = highClip / (double)Math.Max(1, foregroundSamples);
                var temporal = temporalSamples == 0 ? 0d : temporalDifference / temporalSamples;
                rows.Add(string.Format(System.Globalization.CultureInfo.InvariantCulture,
                    "{0},{1:F6},{2:F6},{3:F6},{4:F6},{5:F6},{6:F6},{7:F6},{8:F6},{9:F6}",
                    frame, backgroundFraction, meanLuminance, standardDeviation, entropy, edgeFraction,
                    texturedTileFraction, foregroundBlackClip, foregroundWhiteClip, temporal));

                backgroundTotal += backgroundFraction;
                entropyTotal += entropy;
                contrastTotal += standardDeviation;
                edgeTotal += edgeFraction;
                texturedTileTotal += texturedTileFraction;
                lowClipTotal += foregroundBlackClip;
                highClipTotal += foregroundWhiteClip;
                if (temporalSamples > 0) { temporalTotal += temporal; temporalFrames++; }
                frames++;
                previous = (Color32[])image.Clone();
            }

            public void WriteReports(string outputDirectory)
            {
                File.WriteAllLines(Path.Combine(outputDirectory, "render-frame-quality.csv"), rows);
                var averageBackground = backgroundTotal / Math.Max(1, frames);
                var averageEntropy = entropyTotal / Math.Max(1, frames);
                var averageContrast = contrastTotal / Math.Max(1, frames);
                var averageEdge = edgeTotal / Math.Max(1, frames);
                var averageTexturedTiles = texturedTileTotal / Math.Max(1, frames);
                var averageLowClip = lowClipTotal / Math.Max(1, frames);
                var averageHighClip = highClipTotal / Math.Max(1, frames);
                var averageTemporal = temporalTotal / Math.Max(1, temporalFrames);
                var findings = new System.Collections.Generic.List<string>();
                if (averageBackground > 0.30d)
                    findings.Add("WARNING BACKGROUND_PIXEL_COVERAGE_HIGH: more than 30% of sampled pixels match the camera background; tighten framing or close the set.");
                if (averageTexturedTiles < 0.12d && averageEdge < 0.02d)
                    findings.Add("WARNING TEXTURE_DETAIL_PROXY_LOW: both local luminance variation and edge coverage are very low; inspect for broad untextured/stretched surfaces.");
                if (averageLowClip > 0.45d || averageHighClip > 0.20d)
                    findings.Add("WARNING FOREGROUND_EXPOSURE_CLIPPING_HIGH: a large share of non-background pixels is clipped near black or white.");
                if (averageTemporal < 0.0005d && frames > 1)
                    findings.Add("WARNING TEMPORAL_CHANGE_NEAR_ZERO: rendered frames are nearly identical; verify animation and capture progression.");
                if (findings.Count == 0) findings.Add("PASS No deterministic rendered-frame quality threshold was exceeded.");
                var report = new System.Text.StringBuilder();
                report.AppendLine("# Rendered-frame quality report");
                report.AppendLine();
                report.AppendLine("This is a deterministic sampled-pixel report (every fourth pixel). It is an advisory composition/texture diagnostic, not a natural-image aesthetic score.");
                report.AppendLine();
                report.AppendLine("| Metric | Average |");
                report.AppendLine("|---|---:|");
                report.AppendLine(string.Format(System.Globalization.CultureInfo.InvariantCulture, "| Camera-background fraction | {0:P2} |", averageBackground));
                report.AppendLine(string.Format(System.Globalization.CultureInfo.InvariantCulture, "| Luminance standard deviation | {0:F4} |", averageContrast));
                report.AppendLine(string.Format(System.Globalization.CultureInfo.InvariantCulture, "| Luminance histogram entropy (bits) | {0:F3} |", averageEntropy));
                report.AppendLine(string.Format(System.Globalization.CultureInfo.InvariantCulture, "| Edge fraction | {0:P2} |", averageEdge));
                report.AppendLine(string.Format(System.Globalization.CultureInfo.InvariantCulture, "| Locally detailed tiles | {0:P2} |", averageTexturedTiles));
                report.AppendLine(string.Format(System.Globalization.CultureInfo.InvariantCulture, "| Foreground black clip | {0:P2} |", averageLowClip));
                report.AppendLine(string.Format(System.Globalization.CultureInfo.InvariantCulture, "| Foreground white clip | {0:P2} |", averageHighClip));
                report.AppendLine(string.Format(System.Globalization.CultureInfo.InvariantCulture, "| Frame-to-frame luminance change | {0:F5} |", averageTemporal));
                report.AppendLine();
                report.AppendLine("## Findings");
                report.AppendLine();
                foreach (var finding in findings) report.AppendLine("- " + finding);
                File.WriteAllText(Path.Combine(outputDirectory, "render-frame-quality.md"), report.ToString());
                foreach (var finding in findings.Where(finding => finding.StartsWith("WARNING", StringComparison.Ordinal))) Debug.LogWarning(finding);
            }

            private bool IsBackground(Color32 pixel)
            {
                var red = pixel.r / 255f - background.r;
                var green = pixel.g / 255f - background.g;
                var blue = pixel.b / 255f - background.b;
                return red * red + green * green + blue * blue < 0.004f;
            }

            private static float Luminance(Color32 pixel)
            {
                return (0.2126f * pixel.r + 0.7152f * pixel.g + 0.0722f * pixel.b) / 255f;
            }
        }
    }
}
