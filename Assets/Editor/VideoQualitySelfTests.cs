using System;
using UnityEditor;
using UnityEngine;

namespace Videing.Editor
{
    /// <summary>Dependency-free batch tests for generic scene-quality geometry.</summary>
    public static class VideoQualitySelfTests
    {
        [MenuItem("Videing/Quality/Run geometry self-tests")]
        public static void RunGeometrySelfTests()
        {
            var anchor = new Bounds(Vector3.zero, Vector3.one * 2f);
            var touching = new Bounds(new Vector3(2f, 0f, 0f), Vector3.one * 2f);
            RequireApproximately(SceneGeometry.BoundsGap(anchor, touching), 0f, "Touching AABBs must have zero gap.");
            RequireApproximately(SceneGeometry.HorizontalAngle(Vector3.forward, Vector3.forward), 0f, "Matching horizontal directions must have zero angle.");
            RequireApproximately(SceneGeometry.HorizontalAngle(Vector3.forward, Vector3.back), 180f, "Opposite horizontal directions must have 180 degree angle.");
            RequireApproximately(SceneGeometry.HorizontalBoundsGap(anchor, touching), 0f, "Touching plan-view bounds must have zero horizontal gap.");

            var diagonal = new Bounds(new Vector3(3f, 3f, 0f), Vector3.one * 2f);
            RequireApproximately(SceneGeometry.BoundsGap(anchor, diagonal), Mathf.Sqrt(2f), "Diagonal AABB gap must use Euclidean distance.");

            var detached = new Bounds(new Vector3(4f, 3f, 0f), Vector3.one * 2f);
            detached.center += SceneGeometry.ContactCorrection(detached, anchor);
            if (SceneGeometry.BoundsGap(detached, anchor) > 0.02f)
                throw new InvalidOperationException("Contact correction must bring detached bounds within its configured shallow overlap tolerance.");

            var prop = new Bounds(new Vector3(0f, 5f, 0f), Vector3.one);
            var surface = new Bounds(new Vector3(0f, 1f, 0f), new Vector3(4f, 2f, 4f));
            prop.center += Vector3.up * SceneGeometry.RestOnTopDelta(prop, surface);
            RequireApproximately(prop.min.y, surface.max.y + 0.01f, "Rest-on-top placement must use actual bounds, not pivots.");

            var standard = Shader.Find("Standard");
            if (standard == null) throw new InvalidOperationException("Standard shader is required for material-quality self-tests.");
            var material = new Material(standard);
            var normal = new Texture2D(2, 2);
            try
            {
                material.SetTexture("_BumpMap", normal);
                material.DisableKeyword("_NORMALMAP");
                if (!MaterialQuality.NormalMapKeywordMissing(material))
                    throw new InvalidOperationException("Assigned Standard normal map without keyword must be detected.");
                material.EnableKeyword("_NORMALMAP");
                if (MaterialQuality.NormalMapKeywordMissing(material))
                    throw new InvalidOperationException("Enabled Standard normal-map keyword must clear the mismatch.");
                material.SetFloat("_Metallic", 1.2f);
                if (!MaterialQuality.StandardScalarOutOfRange(material, "_Metallic"))
                    throw new InvalidOperationException("Out-of-range Standard metallic must be detected.");
                material.SetFloat("_Metallic", 0.7f);
                material.SetFloat("_Glossiness", 0.35f);
            if (MaterialQuality.StandardScalarOutOfRange(material, "_Metallic") || MaterialQuality.StandardScalarOutOfRange(material, "_Glossiness"))
                    throw new InvalidOperationException("Valid Standard PBR scalar values must not be flagged.");
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(normal);
                UnityEngine.Object.DestroyImmediate(material);
            }
            if (!CameraQuality.RequiresClearBaseCameraWarning(CameraClearFlags.Depth, 1))
                throw new InvalidOperationException("A single Depth-only camera must be flagged as unsafe delivery configuration.");
            if (CameraQuality.RequiresClearBaseCameraWarning(CameraClearFlags.SolidColor, 1))
                throw new InvalidOperationException("A single SolidColor camera must be valid for delivery.");
            if (CameraQuality.RequiresClearBaseCameraWarning(CameraClearFlags.Nothing, 2))
                throw new InvalidOperationException("Multi-camera compositions may intentionally use a non-clearing overlay camera.");
            if (!CameraQuality.PerspectiveFovInvalid(false, 0.5f) || CameraQuality.PerspectiveFovInvalid(false, 48f) || CameraQuality.PerspectiveFovInvalid(true, 0.5f))
                throw new InvalidOperationException("Perspective FOV validation must reject degenerate perspective lenses but allow valid and orthographic configurations.");
            if (!CameraQuality.ExcessiveHeroHeadroom(.49f) || CameraQuality.ExcessiveHeroHeadroom(.50f) || CameraQuality.ExcessiveHeroHeadroom(float.NaN))
                throw new InvalidOperationException("Hero-headroom check must warn only when a fully visible subject occupies the lower half of the frame.");
            var cameraLayerHost = new GameObject("camera-layer-test");
            var cameraLayerTest = cameraLayerHost.AddComponent<Camera>();
            var cameraLayerRendererHost = GameObject.CreatePrimitive(PrimitiveType.Cube);
            cameraLayerRendererHost.layer = 10;
            var cameraLayerRenderer = cameraLayerRendererHost.GetComponent<Renderer>();
            cameraLayerTest.cullingMask = 1 << 0;
            if (CameraQuality.CanRenderAnyRenderer(cameraLayerTest, new[] { cameraLayerRenderer }))
                throw new InvalidOperationException("A MainCamera excluding every hero renderer layer must not count as visible.");
            cameraLayerTest.cullingMask = 1 << cameraLayerRendererHost.layer;
            if (!CameraQuality.CanRenderAnyRenderer(cameraLayerTest, new[] { cameraLayerRenderer }) || CameraQuality.CanRenderAnyRenderer(null, new[] { cameraLayerRenderer }))
                throw new InvalidOperationException("Camera layer visibility must accept included layers and reject an absent camera.");
            cameraLayerRendererHost.transform.position = new Vector3(0f, 0f, 20f);
            var layerDistances = new float[32]; layerDistances[cameraLayerRendererHost.layer] = 5f;
            cameraLayerTest.layerCullDistances = layerDistances;
            if (CameraQuality.CanKeepAnyRendererWithinLayerCullDistance(cameraLayerTest, new[] { cameraLayerRenderer }))
                throw new InvalidOperationException("A hero beyond its positive per-layer cull distance must not count as camera-eligible.");
            layerDistances[cameraLayerRendererHost.layer] = 30f;
            cameraLayerTest.layerCullDistances = layerDistances;
            if (!CameraQuality.CanKeepAnyRendererWithinLayerCullDistance(cameraLayerTest, new[] { cameraLayerRenderer }) || CameraQuality.CanKeepAnyRendererWithinLayerCullDistance(null, new[] { cameraLayerRenderer }))
                throw new InvalidOperationException("A sufficient per-layer cull distance must allow the hero while an absent camera cannot.");
            UnityEngine.Object.DestroyImmediate(cameraLayerRendererHost);
            UnityEngine.Object.DestroyImmediate(cameraLayerHost);
            var lightingTest = new GameObject("lighting-quality-test");
            var point = lightingTest.AddComponent<Light>(); point.type = LightType.Point; point.range = 3f; point.intensity = 1f;
            var lightingBounds = new Bounds(new Vector3(2.5f, 0f, 0f), Vector3.one);
            if (!LightingQuality.HasPlausibleDirectLight(lightingBounds, new[] { point }))
                throw new InvalidOperationException("A local direct light whose range reaches a subject must be accepted.");
            lightingBounds.center = new Vector3(10f, 0f, 0f);
            if (LightingQuality.HasPlausibleDirectLight(lightingBounds, new[] { point }))
                throw new InvalidOperationException("An out-of-range local light must not be treated as a plausible direct subject light.");
            point.type = LightType.Directional;
            if (!LightingQuality.HasPlausibleDirectLight(lightingBounds, new[] { point }) || LightingQuality.HasPlausibleDirectLight(lightingBounds, null))
                throw new InvalidOperationException("Directional and absent-light cases must be distinguished for direct-light validation.");
            var layerRendererHost = GameObject.CreatePrimitive(PrimitiveType.Cube);
            layerRendererHost.layer = 9;
            var layerRenderer = layerRendererHost.GetComponent<Renderer>();
            point.type = LightType.Point; point.range = 20f; point.cullingMask = 1 << 0;
            if (LightingQuality.HasPlausibleDirectLight(new Bounds(Vector3.zero, Vector3.one), new[] { point }, new[] { layerRenderer }))
                throw new InvalidOperationException("A light that excludes every hero renderer layer must not satisfy direct-light reachability.");
            point.cullingMask = 1 << layerRendererHost.layer;
            if (!LightingQuality.HasPlausibleDirectLight(new Bounds(Vector3.zero, Vector3.one), new[] { point }, new[] { layerRenderer }))
                throw new InvalidOperationException("A light including a hero renderer layer must satisfy direct-light reachability when in range.");
            UnityEngine.Object.DestroyImmediate(layerRendererHost);
            UnityEngine.Object.DestroyImmediate(lightingTest);
            var shadowCasterTest = GameObject.CreatePrimitive(PrimitiveType.Cube);
            var shadowRenderer = shadowCasterTest.GetComponent<Renderer>();
            if (!ShadowQuality.HasEnabledShadowCaster(new[] { shadowRenderer }))
                throw new InvalidOperationException("A default enabled mesh renderer must qualify as a shadow caster.");
            shadowRenderer.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            if (ShadowQuality.HasEnabledShadowCaster(new[] { shadowRenderer }) || ShadowQuality.HasEnabledShadowCaster(null))
                throw new InvalidOperationException("Disabled and absent shadow casters must not satisfy the grounded-shot contract.");
            UnityEngine.Object.DestroyImmediate(shadowCasterTest);
            if (!SemanticMaskQuality.SubjectCoverageTooLow(0.005d) || SemanticMaskQuality.SubjectCoverageTooLow(0.02d))
                throw new InvalidOperationException("Semantic subject coverage threshold must distinguish tiny and readable heroes.");
            if (!SemanticMaskQuality.SubjectCoverageTooHigh(.66d, .65d) || SemanticMaskQuality.SubjectCoverageTooHigh(.65d, .65d) || SemanticMaskQuality.SubjectCoverageTooHigh(.95d, 0d))
                throw new InvalidOperationException("Semantic subject dominance must respect strict configured limits and an explicit disabled value.");
            if (!SemanticMaskQuality.ForegroundContextEmpty(0d, 0d, 0d, 0d) || SemanticMaskQuality.ForegroundContextEmpty(0d, 0d, 0.1d, 0d))
                throw new InvalidOperationException("Semantic foreground context rule must require at least one visible environment class.");
            if (!ColorQuality.HasExtremeChannelDeficit(0.8d, 0.1d, 0.7d) || ColorQuality.HasExtremeChannelDeficit(0.8d, 0.45d, 0.7d))
                throw new InvalidOperationException("Color-balance rule must identify only extreme channel deficits.");
            var pixels = new Color32[64];
            for (var y = 0; y < 8; y++)
            for (var x = 0; x < 8; x++)
                pixels[y * 8 + x] = x < 4 ? (y < 4 ? new Color32(20, 80, 120, 255) : new Color32(220, 160, 60, 255)) : new Color32(160, 60, 180, 255);
            var frameMetrics = new RenderedFrameQuality(Color.black, 8, 8);
            frameMetrics.Sample(0, pixels);
            pixels[0] = new Color32(230, 230, 230, 255);
            frameMetrics.Sample(1, pixels);
            var frameWarnings = false;
            foreach (var finding in frameMetrics.Findings())
                if (finding.StartsWith("WARNING", StringComparison.Ordinal)) frameWarnings = true;
            if (frameMetrics.FrameCount != 2 || frameWarnings)
                throw new InvalidOperationException("A small, varied, animated frame pair should pass generic rendered-frame diagnostics.");
            if (!CompositionQuality.HasExtremeSideWeightImbalance(.95d, .05d, .80d) || CompositionQuality.HasExtremeSideWeightImbalance(.95d, .05d, 0d) || CompositionQuality.HasExtremeSideWeightImbalance(.55d, .45d, .80d))
                throw new InvalidOperationException("Opt-in visual-weight imbalance must catch only severe one-sided staging and retain an explicit disabled state.");
            var unbalancedMetrics = new RenderedFrameQuality(Color.black, 8, 8, .30d, null, .80d);
            var unbalancedPixels = new Color32[64];
            for (var y = 0; y < 8; y++)
            for (var x = 0; x < 8; x++) unbalancedPixels[y * 8 + x] = x < 4 ? new Color32(240, 180, 60, 255) : new Color32(0, 0, 0, 255);
            unbalancedMetrics.Sample(0, unbalancedPixels);
            var imbalanceWarned = false;
            foreach (var finding in unbalancedMetrics.Findings()) if (finding.StartsWith("WARNING FRAME_VISUAL_WEIGHT_SIDE_IMBALANCE_HIGH", StringComparison.Ordinal)) imbalanceWarned = true;
            if (!imbalanceWarned) throw new InvalidOperationException("An authored visual-weight limit must report severe one-sided foreground staging.");
            var exteriorMetrics = new RenderedFrameQuality(Color.black, 8, 8, .80d, "test exterior");
            var skyFrame = new Color32[64];
            for (var y = 0; y < 8; y++)
            for (var x = 0; x < 8; x++) skyFrame[y * 8 + x] = x < 4 ? new Color32(0, 0, 0, 255) : new Color32(180, 120, 60, 255);
            exteriorMetrics.Sample(0, skyFrame);
            foreach (var finding in exteriorMetrics.Findings())
                if (finding.Contains("BACKGROUND_PIXEL_COVERAGE_HIGH")) throw new InvalidOperationException("A declared exterior allowance must not trigger the default background warning.");
            try { frameMetrics.Sample(2, new Color32[3]); throw new InvalidOperationException("Mismatched frame dimensions must be rejected."); }
            catch (ArgumentException) { }
            var smoothCamera = new CameraMotionQuality();
            smoothCamera.Sample(Vector3.zero, Quaternion.identity);
            smoothCamera.Sample(new Vector3(1f, 0f, 0f), Quaternion.Euler(0f, 3f, 0f));
            smoothCamera.Sample(new Vector3(2f, 0f, 0f), Quaternion.Euler(0f, 6f, 0f));
            foreach (var finding in smoothCamera.Findings())
                if (finding.StartsWith("WARNING", StringComparison.Ordinal)) throw new InvalidOperationException("Uniform camera motion must not be flagged.");
            var jumpingCamera = new CameraMotionQuality();
            jumpingCamera.Sample(Vector3.zero, Quaternion.identity);
            jumpingCamera.Sample(new Vector3(.1f, 0f, 0f), Quaternion.Euler(0f, 1f, 0f));
            jumpingCamera.Sample(new Vector3(.2f, 0f, 0f), Quaternion.Euler(0f, 2f, 0f));
            jumpingCamera.Sample(new Vector3(3.2f, 0f, 0f), Quaternion.Euler(0f, 52f, 0f));
            var cameraWarnings = 0;
            foreach (var finding in jumpingCamera.Findings()) if (finding.StartsWith("WARNING", StringComparison.Ordinal)) cameraWarnings++;
            if (cameraWarnings != 2) throw new InvalidOperationException("Large isolated position and rotation camera jumps must both be detected.");
            var easedPacing = new ShotPacingQuality("test ease");
            var linearPacing = new ShotPacingQuality("test linear");
            for (var index = 0; index < 21; index++)
            {
                var t = index / 20f;
                easedPacing.Sample(new Vector3(Mathf.SmoothStep(0f, 10f, t), 0f, 0f));
                linearPacing.Sample(new Vector3(10f * t, 0f, 0f));
            }
            foreach (var finding in easedPacing.Findings())
                if (finding.StartsWith("WARNING", StringComparison.Ordinal)) throw new InvalidOperationException("SmoothStep movement must satisfy an opted-in easing profile.");
            var linearWarned = false;
            foreach (var finding in linearPacing.Findings()) if (finding.StartsWith("WARNING SHOT_EASING_EXPECTED_MISSING", StringComparison.Ordinal)) linearWarned = true;
            if (!linearWarned) throw new InvalidOperationException("Linear movement must be flagged by an opted-in easing profile.");
            if (!TemporalQuality.HasTemporalChangeOutlier(new[] { .004d, .005d, .32d, .004d }))
                throw new InvalidOperationException("An isolated large rendered-frame change must be detected as a temporal outlier.");
            if (TemporalQuality.HasTemporalChangeOutlier(new[] { .12d, .13d, .14d, .13d }) || TemporalQuality.HasTemporalChangeOutlier(new[] { .01d, .8d, .01d }))
                throw new InvalidOperationException("Continuous fast motion and insufficient samples must not be misclassified as temporal flicker.");
            if (!SpiderEightLegGait.IsFirstTetrapod(true, 1) || !SpiderEightLegGait.IsFirstTetrapod(true, 3) || !SpiderEightLegGait.IsFirstTetrapod(false, 2) || !SpiderEightLegGait.IsFirstTetrapod(false, 4))
                throw new InvalidOperationException("Spider first tetrapod must be L1/L3/R2/R4.");
            if (SpiderEightLegGait.IsFirstTetrapod(false, 1) || SpiderEightLegGait.IsFirstTetrapod(true, 2))
                throw new InvalidOperationException("Spider opposing tetrapod phase assignment must remain anti-phase.");
            try { SpiderEightLegGait.IsFirstTetrapod(true, 0); throw new InvalidOperationException("Invalid spider leg pairs must be rejected."); }
            catch (ArgumentOutOfRangeException) { }
            var cameraObstacle = new Bounds(Vector3.zero, Vector3.one * 2f);
            RequireApproximately(CameraClearanceQuality.DistanceToBounds(new Vector3(3f, 0f, 0f), cameraObstacle), 2f, "Camera clearance must measure from the nearest renderer bound face.");
            if (!CameraClearanceQuality.ViolatesClearance(new Vector3(1.1f, 0f, 0f), cameraObstacle, .2f) || CameraClearanceQuality.ViolatesClearance(new Vector3(3f, 0f, 0f), cameraObstacle, .2f))
                throw new InvalidOperationException("Camera-clearance margin must distinguish near and safe path samples.");
            var contractHost = new GameObject("subjectless-contract-test");
            var contract = contractHost.AddComponent<Videing.VideoShotContract>();
            if (!contract.IsValid()) throw new InvalidOperationException("Default subjectless-shot contract must be reviewable.");
            contract.rationale = " ";
            if (contract.IsValid()) throw new InvalidOperationException("Blank subjectless-shot rationale must be rejected.");
            UnityEngine.Object.DestroyImmediate(contractHost);
            Debug.Log("VIDEO_QUALITY_SELF_TESTS passed=32");
        }

        private static void RequireApproximately(float actual, float expected, string message)
        {
            if (Mathf.Abs(actual - expected) > 0.0001f)
                throw new InvalidOperationException($"{message} Expected {expected:F5}; got {actual:F5}.");
        }
    }
}
