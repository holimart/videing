using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace Videing.Editor
{
    /// <summary>
    /// Deterministic, batch-safe preflight for imported models and render scenes.
    /// It deliberately separates factual breakage (errors) from art-direction and
    /// performance suggestions (warnings), and writes stable JSON/Markdown reports.
    /// </summary>
    public static class VideoSceneLinter
    {
        private const float MinimumBoundsExtent = 0.0001f;
        private const float TinySceneObjectMetres = 0.005f;
        private const float LargeSceneObjectMetres = 100f;
        private const int WarnTriangleBudget = 100000;

        [Serializable]
        private sealed class Report
        {
            public string generatedUtc;
            public string unityVersion;
            public int errors;
            public int warnings;
            public int infos;
            public List<Finding> findings = new List<Finding>();
        }

        [Serializable]
        private sealed class Finding
        {
            public string severity;
            public string code;
            public string path;
            public string message;
        }

        private sealed class SceneRenderer
        {
            public Renderer renderer;
            public string path;
        }

        private sealed class SpatialObject
        {
            public Transform root;
            public string path;
            public Bounds bounds;
            public Videing.SceneSemanticLabel label;
            // Renderer bounds expressed in root-local space preserve enough of
            // an imported object's footprint to identify route-like geometry.
            public Vector3 localSize;
        }

        [MenuItem("Videing/Quality/Run deterministic preflight")]
        public static void RunPreflight()
        {
            var report = NewReport();
            LintImportedModels(report);

            var requestedScene = GetCommandLineValue("-lintScene");
            var scenePaths = string.IsNullOrWhiteSpace(requestedScene)
                ? AssetDatabase.FindAssets("t:Scene")
                    .Select(AssetDatabase.GUIDToAssetPath).OrderBy(path => path, StringComparer.Ordinal).ToArray()
                : new[] { requestedScene };
            if (scenePaths.Length == 0)
                Add(report, "WARNING", "SCENE_NONE", "Assets/Scenes", "No scene was found for scene validation.");
            foreach (var scenePath in scenePaths)
                LintScenePath(scenePath, report);

            WriteReport(report, GetCommandLineValue("-lintOutput"));
            if (Application.isBatchMode && report.errors > 0)
                EditorApplication.Exit(1);
        }

        /// <summary>Used by procedural scene generators after creating shot participants.</summary>
        public static void LintOpenScene(string outputDirectory = null)
        {
            var report = NewReport();
            LintScene(SceneManager.GetActiveScene(), report);
            WriteReport(report, outputDirectory ?? GetCommandLineValue("-lintOutput"));
            if (report.errors > 0)
                throw new InvalidOperationException($"Scene preflight found {report.errors} error(s). See the lint report.");
        }

        private static Report NewReport()
        {
            return new Report
            {
                generatedUtc = DateTime.UtcNow.ToString("O", CultureInfo.InvariantCulture),
                unityVersion = Application.unityVersion
            };
        }

        private static void LintImportedModels(Report report)
        {
            var extensions = new HashSet<string>(StringComparer.OrdinalIgnoreCase) { ".fbx", ".obj", ".blend", ".dae" };
            var paths = Directory.GetFiles(Application.dataPath, "*.*", SearchOption.AllDirectories)
                .Select(path => "Assets" + path.Substring(Application.dataPath.Length).Replace('\\', '/'))
                .Where(path => extensions.Contains(Path.GetExtension(path)))
                .OrderBy(path => path, StringComparer.Ordinal);
            foreach (var assetPath in paths)
                LintModelAsset(assetPath, report);
        }

        private static void LintModelAsset(string assetPath, Report report)
        {
            var importer = AssetImporter.GetAtPath(assetPath) as ModelImporter;
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(assetPath);
            if (importer == null || prefab == null)
            {
                Add(report, "ERROR", "MODEL_UNREADABLE", assetPath, "Unity could not load this model or its importer.");
                return;
            }
            if (!Finite(importer.globalScale) || importer.globalScale <= 0f)
                Add(report, "ERROR", "MODEL_IMPORT_SCALE_INVALID", assetPath, "ModelImporter.globalScale must be finite and greater than zero.");
            else if (importer.globalScale < 0.01f || importer.globalScale > 100f)
                Add(report, "WARNING", "MODEL_IMPORT_SCALE_UNUSUAL", assetPath, $"Importer scale is {importer.globalScale:F4}; verify Unity metres.");
            if (importer.isReadable)
                Add(report, "INFO", "MODEL_READ_WRITE_ENABLED", assetPath, "Read/Write is enabled; disable it unless runtime mesh access is required.");

            var meshCount = 0;
            foreach (var filter in prefab.GetComponentsInChildren<MeshFilter>(true))
                LintMesh(filter.sharedMesh, assetPath, report, ref meshCount);
            foreach (var skinned in prefab.GetComponentsInChildren<SkinnedMeshRenderer>(true))
            {
                LintMesh(skinned.sharedMesh, assetPath, report, ref meshCount);
                if (skinned.rootBone == null)
                    Add(report, "WARNING", "SKINNED_ROOT_BONE_MISSING", assetPath, $"{skinned.name} has no root bone; verify a non-humanoid rig is intentional.");
            }
            if (meshCount == 0)
                Add(report, "ERROR", "MODEL_NO_MESH", assetPath, "Model imports no MeshFilter or SkinnedMeshRenderer mesh.");
            var vertexTotal = prefab.GetComponentsInChildren<MeshFilter>(true).Where(filter => filter.sharedMesh != null).Sum(filter => filter.sharedMesh.vertexCount) +
                              prefab.GetComponentsInChildren<SkinnedMeshRenderer>(true).Where(renderer => renderer.sharedMesh != null).Sum(renderer => renderer.sharedMesh.vertexCount);
            if (vertexTotal > 40000 && prefab.GetComponentInChildren<LODGroup>(true) == null)
                Add(report, "WARNING", "MODEL_LOD_MISSING", assetPath,
                    $"Model has {vertexTotal} vertices and no LODGroup. Add decreasing-detail meshes for camera-distance changes, or document that it is a fixed close-up hero asset.");

            foreach (var renderer in prefab.GetComponentsInChildren<Renderer>(true))
                LintRenderer(renderer, assetPath, report);
        }

        private static void LintMesh(Mesh mesh, string path, Report report, ref int meshCount)
        {
            if (mesh == null)
            {
                Add(report, "ERROR", "MESH_MISSING", path, "A renderer/filter has no shared mesh.");
                return;
            }
            meshCount++;
            if (mesh.vertexCount == 0 || mesh.subMeshCount == 0)
                Add(report, "ERROR", "MESH_EMPTY", path, $"Mesh {mesh.name} has no vertices or submeshes.");
            if (mesh.bounds.size.sqrMagnitude < MinimumBoundsExtent)
                Add(report, "ERROR", "MESH_ZERO_BOUNDS", path, $"Mesh {mesh.name} has near-zero bounds.");
            if (mesh.vertexCount > WarnTriangleBudget)
                Add(report, "WARNING", "MESH_HIGH_VERTEX_COUNT", path, $"Mesh {mesh.name} has {mesh.vertexCount} vertices; review its shot budget.");
            if (mesh.normals == null || mesh.normals.Length == 0)
                Add(report, "WARNING", "MESH_NORMALS_MISSING", path, $"Mesh {mesh.name} has no normals.");
            if (mesh.uv == null || mesh.uv.Length == 0)
                Add(report, "WARNING", "MESH_UV0_MISSING", path, $"Mesh {mesh.name} has no UV0; textured materials will not map predictably.");
        }

        private static void LintRenderer(Renderer renderer, string path, Report report)
        {
            if (renderer == null)
                return;
            var materials = renderer.sharedMaterials;
            if (materials == null || materials.Length == 0)
            {
                Add(report, "ERROR", "RENDERER_NO_MATERIAL", path, $"{renderer.name} has no material slots.");
                return;
            }
            for (var index = 0; index < materials.Length; index++)
            {
                var material = materials[index];
                if (material == null)
                {
                    Add(report, "ERROR", "MATERIAL_MISSING", path, $"{renderer.name} has a null material in slot {index}.");
                    continue;
                }
                if (material.shader == null)
                    Add(report, "ERROR", "MATERIAL_SHADER_MISSING", path, $"{renderer.name} material {material.name} has no shader.");
                else if (!material.shader.isSupported)
                    Add(report, "ERROR", "MATERIAL_SHADER_UNSUPPORTED", path, $"{renderer.name} material {material.name} uses unsupported shader {material.shader.name}.");
                if (MaterialQuality.NormalMapKeywordMissing(material))
                    Add(report, "WARNING", "MATERIAL_NORMALMAP_KEYWORD_MISSING", path,
                        $"{renderer.name} material {material.name} assigns _BumpMap but has no _NORMALMAP keyword. Enable it so the Standard shader actually applies normal detail.");
                if (MaterialQuality.StandardScalarOutOfRange(material, "_Metallic"))
                    Add(report, "WARNING", "MATERIAL_METALLIC_OUT_OF_RANGE", path,
                        $"{renderer.name} material {material.name} has _Metallic={material.GetFloat("_Metallic"):F3}; Standard metallic values must remain in [0,1].");
                if (MaterialQuality.StandardScalarOutOfRange(material, "_Glossiness"))
                    Add(report, "WARNING", "MATERIAL_SMOOTHNESS_OUT_OF_RANGE", path,
                        $"{renderer.name} material {material.name} has _Glossiness={material.GetFloat("_Glossiness"):F3}; Standard smoothness values must remain in [0,1].");
                var hasAssignedTexture = material.GetTexturePropertyNames().Any(property => material.GetTexture(property) != null);
                if (!hasAssignedTexture && !IsApprovedFlatStyleModel(path) && !HasAdjacentSourceTexture(path))
                    Add(report, "WARNING", "MATERIAL_TEXTURELESS", path, $"{renderer.name} material {material.name} has no assigned texture; assign a texture set or explicitly register a flat/stylized exception.");
                foreach (var property in material.GetTexturePropertyNames())
                    LintTextureSampling(material.GetTexture(property), path, renderer.name, material.name, property, report);
            }
        }

        private static void LintTextureSampling(Texture texture, string path, string rendererName, string materialName, string property, Report report)
        {
            if (texture == null || texture.width < 512 || texture.height < 512)
                return;
            var assetPath = AssetDatabase.GetAssetPath(texture);
            var importer = AssetImporter.GetAtPath(assetPath) as TextureImporter;
            if (importer == null || importer.textureType == TextureImporterType.Sprite)
                return;
            if (!importer.mipmapEnabled)
                Add(report, "WARNING", "TEXTURE_MIPMAPS_DISABLED", path,
                    $"{rendererName} material {materialName} uses large 3D texture {assetPath} on {property} without mipmaps. Enable mipmaps unless it is a documented fixed-size/UI exception to avoid distance shimmer.");
            if (texture.filterMode == FilterMode.Point)
                Add(report, "WARNING", "TEXTURE_POINT_FILTERING", path,
                    $"{rendererName} material {materialName} uses Point filtering for large 3D texture {assetPath} on {property}. Use bilinear/trilinear unless a pixel-art look is intentional.");
            if (property == "_BumpMap" && MaterialQuality.NormalMapImporterInvalid(importer))
                Add(report, "WARNING", "NORMALMAP_IMPORT_COLORSPACE_INVALID", path,
                    $"{rendererName} material {materialName} assigns {assetPath} to _BumpMap but it is not imported as a linear Normal Map.");
            if (property == "_MainTex" && MaterialQuality.ColorTextureImporterInvalid(importer))
                Add(report, "WARNING", "ALBEDO_IMPORT_COLORSPACE_INVALID", path,
                    $"{rendererName} material {materialName} assigns {assetPath} to _MainTex but it is not imported as an sRGB color texture.");
        }

        private static void LintScenePath(string scenePath, Report report)
        {
            if (!File.Exists(scenePath))
            {
                Add(report, "ERROR", "SCENE_MISSING", scenePath, "Requested scene file does not exist.");
                return;
            }
            var scene = EditorSceneManager.OpenScene(scenePath, OpenSceneMode.Single);
            LintScene(scene, report);
        }

        private static void LintScene(Scene scene, Report report)
        {
            var scenePath = string.IsNullOrEmpty(scene.path) ? scene.name : scene.path;
            var roots = scene.GetRootGameObjects().OrderBy(root => HierarchyPath(root.transform), StringComparer.Ordinal).ToArray();
            var enabledCameras = new List<Camera>();
            var sceneRenderers = new List<SceneRenderer>();
            var enabledLights = new List<Light>();
            var subjects = 0;
            var declaredSubjects = new List<Tuple<Videing.VideoSubject, string>>();
            var shotContracts = new List<Tuple<Videing.VideoShotContract, string>>();
            foreach (var root in roots)
            {
                foreach (var transform in root.GetComponentsInChildren<Transform>(true))
                {
                    var gameObject = transform.gameObject;
                    var path = scenePath + ":" + HierarchyPath(transform);
                    // Imported FBX internals can expose transient null native
                    // components. Only Unity's explicit missing-MonoBehaviour
                    // count represents a broken scene script reference.
                    if (GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(gameObject) > 0)
                        Add(report, "ERROR", "SCENE_MISSING_SCRIPT", path, "GameObject has a missing component/script reference.");
                    LintTransform(transform, path, report);
                    foreach (var renderer in gameObject.GetComponents<Renderer>())
                    {
                        LintSceneRenderer(renderer, path, report);
                        if (renderer.enabled && renderer.gameObject.activeInHierarchy)
                            sceneRenderers.Add(new SceneRenderer { renderer = renderer, path = path });
                    }
                    foreach (var camera in gameObject.GetComponents<Camera>())
                        if (camera.enabled && camera.gameObject.activeInHierarchy) enabledCameras.Add(camera);
                    foreach (var light in gameObject.GetComponents<Light>())
                        if (light.enabled && light.gameObject.activeInHierarchy && light.intensity > 0f) enabledLights.Add(light);
                    var subject = gameObject.GetComponent<Videing.VideoSubject>();
                    if (subject != null)
                    {
                        subjects++;
                        LintSubject(subject, path, report);
                        declaredSubjects.Add(Tuple.Create(subject, path));
                    }
                    var shotContract = gameObject.GetComponent<Videing.VideoShotContract>();
                    if (shotContract != null) shotContracts.Add(Tuple.Create(shotContract, path));
                    LintLikelyProceduralMover(gameObject, path, report);
                }
            }
            LintCameras(enabledCameras, scenePath, report);
            foreach (var subject in declaredSubjects) LintSubjectDirectLighting(subject.Item1, subject.Item2, enabledLights, report);
            LintRelativeFurnitureScale(sceneRenderers, report);
            var spatialObjects = BuildSpatialObjects(roots, scenePath);
            LintSpatialLayout(spatialObjects, report);
            LintTraversalContracts(roots, spatialObjects, scenePath, report);
            if (subjects == 0 && shotContracts.Count == 0)
                Add(report, "WARNING", "SUBJECTLESS_SHOT_UNDECLARED", scenePath, "No VideoSubject or VideoShotContract was found. Declare an intentional establishing/environment shot or add the hero subject marker.");
            if (subjects > 0 && shotContracts.Count > 0)
                Add(report, "WARNING", "SHOT_CONTRACT_CONFLICT", scenePath, "A scene cannot simultaneously be hero-led and declared subjectless; split the shots or remove the stale marker.");
            foreach (var contract in shotContracts)
                if (!contract.Item1.IsValid())
                    Add(report, "WARNING", "SUBJECTLESS_SHOT_RATIONALE_MISSING", contract.Item2, "VideoShotContract requires a non-empty rationale so subjectless capture is reviewable.");
            if (enabledLights.Count == 0 && RenderSettings.ambientLight.maxColorComponent <= 0.001f && RenderSettings.skybox == null)
                Add(report, "WARNING", "LIGHTING_NONE", scenePath, "No enabled light, ambient light, or skybox was found; render may be black.");
        }

        private static void LintTransform(Transform transform, string path, Report report)
        {
            var scale = transform.lossyScale;
            if (!Finite(scale.x) || !Finite(scale.y) || !Finite(scale.z) || scale.x == 0f || scale.y == 0f || scale.z == 0f)
                Add(report, "ERROR", "TRANSFORM_SCALE_INVALID", path, "Transform scale contains zero, NaN, or infinity.");
            else if (scale.x < 0f || scale.y < 0f || scale.z < 0f)
                Add(report, "WARNING", "TRANSFORM_NEGATIVE_SCALE", path, "Negative scale can flip normals and animation axes.");
        }

        private static void LintSceneRenderer(Renderer renderer, string path, Report report)
        {
            LintRenderer(renderer, path, report);
            LintTextureDensity(renderer, path, report);
            if (!renderer.enabled || !renderer.gameObject.activeInHierarchy)
                return;
            var size = renderer.bounds.size;
            if (!Finite(size.x) || !Finite(size.y) || !Finite(size.z) || size.sqrMagnitude < MinimumBoundsExtent)
                Add(report, "ERROR", "RENDERER_BOUNDS_INVALID", path, "Enabled renderer has zero, NaN, or infinite world bounds.");
            else if (size.x > LargeSceneObjectMetres || size.y > LargeSceneObjectMetres || size.z > LargeSceneObjectMetres)
                Add(report, "WARNING", "RENDERER_TOO_LARGE", path, $"World bounds are {size}; verify this model is not incorrectly scaled.");
            else if (Mathf.Max(size.x, size.y, size.z) < TinySceneObjectMetres)
                Add(report, "WARNING", "RENDERER_TOO_SMALL", path, $"World bounds are {size}; verify Unity metre scale.");
        }

        private static void LintTextureDensity(Renderer renderer, string path, Report report)
        {
            if (renderer == null || !renderer.enabled || !renderer.gameObject.activeInHierarchy)
                return;
            var horizontalSpan = Mathf.Max(renderer.bounds.size.x, renderer.bounds.size.z);
            if (horizontalSpan < 0.01f)
                return;
            foreach (var material in renderer.sharedMaterials.Where(material => material != null))
            {
                var texture = material.mainTexture as Texture2D;
                if (texture == null)
                    continue;
                var tiling = material.mainTextureScale;
                var repeats = Mathf.Max(Mathf.Abs(tiling.x), Mathf.Abs(tiling.y));
                if (!Finite(repeats) || repeats <= 0f)
                {
                    Add(report, "WARNING", "TEXTURE_TILING_INVALID", path, $"{material.name} has invalid main-texture tiling {tiling}.");
                    continue;
                }
                var metresPerRepeat = horizontalSpan / repeats;
                var texelsPerMetre = Mathf.Max(texture.width, texture.height) / metresPerRepeat;
                if (metresPerRepeat > 8f)
                    Add(report, "WARNING", "TEXTURE_REPEAT_SPAN_TOO_LARGE", path,
                        $"{material.name} repeats once per {metresPerRepeat:F1}m across {renderer.name}; increase UV/material tiling to avoid visibly stretched maps.");
                if (texelsPerMetre < 64f)
                    Add(report, "WARNING", "TEXTURE_DENSITY_TOO_LOW", path,
                        $"{material.name} provides about {texelsPerMetre:F0} texels/m on {renderer.name}; use a higher-resolution map or increase repeat density.");
            }
        }

        private static void LintSubject(Videing.VideoSubject subject, string path, Report report)
        {
            var renderers = subject.GetComponentsInChildren<Renderer>(true);
            if (renderers.Length == 0)
                Add(report, "ERROR", "SUBJECT_NO_RENDERER", path, "Declared video subject has no renderer.");
            if (subject.requireShadowCaster && !ShadowQuality.HasEnabledShadowCaster(renderers))
                Add(report, "WARNING", "SUBJECT_SHADOW_CASTER_MISSING", path,
                    "Hero requires a contact/grounding shadow, but all its renderers have shadow casting disabled. Enable shadow casting on an intended hero renderer, or disable this opt-in for a deliberate flat/unshadowed art direction.");
            if (!subject.movesDuringShot)
                return;
            var animator = subject.GetComponent<Animator>();
            var legacy = subject.GetComponent<Animation>();
            var hasAnimator = animator != null && animator.enabled && animator.runtimeAnimatorController != null && animator.runtimeAnimatorController.animationClips.Length > 0;
            var hasLegacyAnimation = legacy != null && legacy.enabled && legacy.clip != null;
            if (!hasAnimator && !hasLegacyAnimation && !subject.allowScriptedMotion)
                Add(report, "WARNING", "MOVING_SUBJECT_WITHOUT_ANIMATION", path, "Moving subject has neither a playable Animator nor legacy Animation. Add a walk clip or mark an intentional deterministic scripted driver.");
            if (hasAnimator && animator.speed == 0f)
                Add(report, "WARNING", "ANIMATOR_ZERO_SPEED", path, "Animator has a controller but speed is zero.");
            if (subject.expectedMaximumSize > 0f && renderers.Length > 0)
            {
                var combined = renderers[0].bounds;
                foreach (var renderer in renderers.Skip(1)) combined.Encapsulate(renderer.bounds);
                if (combined.size.x > subject.expectedMaximumSize || combined.size.y > subject.expectedMaximumSize || combined.size.z > subject.expectedMaximumSize)
                    Add(report, "WARNING", "SUBJECT_TOO_LARGE", path, $"Subject bounds {combined.size} exceed expected maximum {subject.expectedMaximumSize:F2}m.");
            }
        }

        private static void LintSubjectDirectLighting(Videing.VideoSubject subject, string path, IEnumerable<Light> lights, Report report)
        {
            if (!subject.requirePlausibleDirectLight) return;
            var renderers = subject.GetComponentsInChildren<Renderer>(true).Where(renderer => renderer.enabled && renderer.gameObject.activeInHierarchy).ToArray();
            if (renderers.Length == 0) return;
            var bounds = renderers[0].bounds;
            foreach (var renderer in renderers.Skip(1)) bounds.Encapsulate(renderer.bounds);
            if (!LightingQuality.HasPlausibleDirectLight(bounds, lights, renderers))
                Add(report, "WARNING", "SUBJECT_DIRECT_LIGHT_UNREACHABLE", path,
                    "Hero requires plausible direct light, but no enabled directional light or local light range reaches its renderer bounds on an included layer. Add/aim a key, fill, or rim light, repair its light culling mask, or disable this opt-in for an ambient-only art direction.");
        }

        private static void LintLikelyProceduralMover(GameObject gameObject, string path, Report report)
        {
            var mover = gameObject.GetComponents<MonoBehaviour>().FirstOrDefault(component => component != null &&
                (component.GetType().Name.IndexOf("walk", StringComparison.OrdinalIgnoreCase) >= 0 ||
                 component.GetType().Name.IndexOf("move", StringComparison.OrdinalIgnoreCase) >= 0 ||
                 component.GetType().Name.IndexOf("orbit", StringComparison.OrdinalIgnoreCase) >= 0));
            if (mover != null && gameObject.GetComponent<Animator>() == null && gameObject.GetComponent<Animation>() == null && gameObject.GetComponent<Videing.VideoSubject>() == null)
                Add(report, "WARNING", "PROCEDURAL_MOVER_UNDECLARED", path, $"{mover.GetType().Name} moves a model without animation metadata. Add VideoSubject to declare the intended driver.");
        }

        private static void LintCameras(List<Camera> cameras, string path, Report report)
        {
            if (cameras.Count == 0)
            {
                Add(report, "ERROR", "CAMERA_NONE", path, "No enabled camera exists for rendering.");
                return;
            }
            var main = cameras.Where(camera => camera.CompareTag("MainCamera")).ToArray();
            if (main.Length != 1)
                Add(report, "ERROR", "CAMERA_MAIN_COUNT", path, $"Expected exactly one enabled MainCamera; found {main.Length}.");
            foreach (var camera in cameras)
            {
                if (camera.cullingMask == 0)
                    Add(report, "ERROR", "CAMERA_CULLS_ALL", path, $"Camera {camera.name} has an empty culling mask.");
                if (!Finite(camera.nearClipPlane) || !Finite(camera.farClipPlane) || camera.nearClipPlane <= 0f || camera.farClipPlane <= camera.nearClipPlane)
                    Add(report, "ERROR", "CAMERA_CLIP_INVALID", path, $"Camera {camera.name} has invalid near/far clipping planes.");
                else if (camera.farClipPlane / camera.nearClipPlane > 10000f)
                    Add(report, "WARNING", "CAMERA_DEPTH_RANGE_EXCESSIVE", path,
                        $"Camera {camera.name} uses far/near ratio {camera.farClipPlane / camera.nearClipPlane:F0}:1 ({camera.nearClipPlane:F3}m–{camera.farClipPlane:F1}m). Tighten the shot range or raise near clip to protect depth precision.");
                if (CameraQuality.RequiresClearBaseCameraWarning(camera.clearFlags, cameras.Count))
                    Add(report, "WARNING", "CAMERA_CLEAR_MODE_UNSAFE", path,
                        $"Camera {camera.name} is the only enabled camera but uses {camera.clearFlags}. Use SolidColor/Skybox for deterministic delivery frames, or add and document a base camera for a multi-camera composition.");
                if (CameraQuality.PerspectiveFovInvalid(camera.orthographic, camera.fieldOfView))
                    Add(report, "WARNING", "CAMERA_FOV_INVALID", path,
                        $"Perspective camera {camera.name} has field of view {camera.fieldOfView:F2}°. Keep delivery FOV strictly between 1° and 179°, or use orthographic projection intentionally.");
            }
        }

        private static void LintRelativeFurnitureScale(List<SceneRenderer> renderers, Report report)
        {
            var floorSpan = renderers.Where(entry => HasAny(entry.path, "floor", "ground"))
                .Select(entry => Mathf.Max(entry.renderer.bounds.size.x, entry.renderer.bounds.size.z)).DefaultIfEmpty(0f).Max();
            var wallHeight = renderers.Where(entry => HasAny(entry.path, "wall", "tower", "arch"))
                .Select(entry => entry.renderer.bounds.size.y).DefaultIfEmpty(0f).Max();
            if (floorSpan <= 0f && wallHeight <= 0f)
                return;

            foreach (var entry in renderers.Where(entry => HasAny(entry.path, "chair", "table", "bench", "cabinet", "bookcase")))
            {
                var bounds = entry.renderer.bounds.size;
                var footprint = Mathf.Max(bounds.x, bounds.z);
                if ((floorSpan > 0f && footprint > floorSpan * 0.35f) || (wallHeight > 0f && bounds.y > wallHeight * 0.55f))
                    Add(report, "WARNING", "FURNITURE_DOMINATES_ROOM", entry.path,
                        $"Furniture bounds {bounds} are oversized against floor span {floorSpan:F2}m / wall height {wallHeight:F2}m. Check model units and instance scale.");
            }
        }

        private static List<SpatialObject> BuildSpatialObjects(IEnumerable<GameObject> roots, string scenePath)
        {
            var objects = new List<SpatialObject>();
            foreach (var root in roots)
            {
                var labels = root.GetComponentsInChildren<Videing.SceneSemanticLabel>(true);
                if (labels.Length > 0)
                {
                    foreach (var label in labels)
                        AddSpatialObject(objects, label.transform, scenePath, label);
                    continue;
                }
                AddSpatialObject(objects, root.transform, scenePath, null);
            }
            return objects.OrderBy(item => item.path, StringComparer.Ordinal).ToList();
        }

        private static void AddSpatialObject(List<SpatialObject> objects, Transform root, string scenePath, Videing.SceneSemanticLabel label)
        {
                var nestedLabels = root.GetComponentsInChildren<Videing.SceneSemanticLabel>(true)
                    .Where(candidate => candidate.transform != root).Select(candidate => candidate.transform).ToArray();
                var renderers = root.GetComponentsInChildren<Renderer>(true)
                    .Where(renderer => renderer.enabled && renderer.gameObject.activeInHierarchy && !nestedLabels.Any(nested => renderer.transform.IsChildOf(nested))).ToArray();
                if (renderers.Length == 0)
                    return;
                var combined = renderers[0].bounds;
                foreach (var renderer in renderers.Skip(1)) combined.Encapsulate(renderer.bounds);
                objects.Add(new SpatialObject
                {
                    root = root,
                    path = scenePath + ":" + root.name,
                    bounds = combined,
                    label = label,
                    localSize = RootLocalBounds(root, renderers).size
                });
        }

        private static void LintSpatialLayout(List<SpatialObject> objects, Report report)
        {
            LintContactGraph(objects, report);
            LintOrientationGraph(objects, report);
            LintDirectionalContinuityGraph(objects, report);
            var floor = objects.Where(item => HasAny(item.path, "floor", "ground"))
                .OrderByDescending(item => item.bounds.size.x * item.bounds.size.z).FirstOrDefault();
            var walls = objects.Where(item => HasAny(item.path, "wall", "tower", "arch")).ToArray();
            var chairs = objects.Where(item => HasAny(item.path, "chair")).ToArray();
            var roomFurniture = objects.Where(item => item.label != null || HasAny(item.path, "chair", "table", "bench", "cabinet", "bookcase", "plant", "rug", "lantern"))
                .ToArray();

            LintExplicitSupport(objects, report);

            foreach (var item in roomFurniture)
            {
                var tilt = Vector3.Angle(item.root.up, Vector3.up);
                if (tilt > 8f)
                    Add(report, "WARNING", "ORIENTATION_NOT_UPRIGHT", item.path, $"Root is tilted {tilt:F1}° away from world up. Furniture should normally remain upright.");
                var yaw = Mathf.Repeat(item.root.eulerAngles.y, 90f);
                var cardinalDeviation = Mathf.Min(yaw, 90f - yaw);
                var hasExplicitOrientation = item.root.GetComponentInChildren<Videing.SceneOrientationConstraint>(true) != null;
                if (cardinalDeviation > 5f && item.label == null && !hasExplicitOrientation && !HasAny(item.path, "plant"))
                    Add(report, "WARNING", "ORIENTATION_OFF_GRID", item.path, $"Yaw {item.root.eulerAngles.y:F1}° is {cardinalDeviation:F1}° off the 90° room grid. Verify orientation intentionally.");
            }

            if (floor == null)
            {
                LintCharacterScale(objects, chairs, walls, null, report);
                return;
            }
            var floorTop = floor.bounds.max.y;
            var floorBounds = floor.bounds;
            foreach (var architecture in objects.Where(item => HasAny(item.path, "wall", "tower", "arch")))
            {
                var overlapsFloorXz = architecture.bounds.max.x >= floorBounds.min.x - 0.2f && architecture.bounds.min.x <= floorBounds.max.x + 0.2f &&
                                      architecture.bounds.max.z >= floorBounds.min.z - 0.2f && architecture.bounds.min.z <= floorBounds.max.z + 0.2f;
                if (!overlapsFloorXz)
                    Add(report, "WARNING", "ARCHITECTURE_DISCONNECTED_FROM_FLOOR", architecture.path,
                        $"Architecture bounds {architecture.bounds.min}..{architecture.bounds.max} do not connect to floor {floorBounds.min}..{floorBounds.max}. Correct pivot-aware placement or room scale.");
            }
            var architectureBlockers = objects.Where(item => HasAny(item.path, "wall", "tower", "arch")).ToArray();
            foreach (var item in roomFurniture.Where(item => !HasAny(item.path, "rug", "lantern")))
            foreach (var architecture in architectureBlockers)
            {
                if (!item.bounds.Intersects(architecture.bounds)) continue;
                var overlap = IntersectionVolume(item.bounds, architecture.bounds);
                if (overlap > 0.0001f)
                    Add(report, "ERROR", "SET_DRESSING_INTERSECTS_ARCHITECTURE", item.path + " <-> " + architecture.path,
                        "Rendered bounds intersect architecture. Recompute placement after final rotation and move the set dressing inside the room clearance.");
            }
            foreach (var item in roomFurniture)
            {
                if (item == floor)
                    continue;
                if (item.bounds.min.y < floorTop - 0.08f)
                    Add(report, "WARNING", "OBJECT_BURIED_IN_FLOOR", item.path, $"Bottom {item.bounds.min.y:F2}m is below floor top {floorTop:F2}m. Raise or correct its pivot.");
                else if (item.label?.support == null && !HasAny(item.path, "lantern") && item.bounds.min.y > floorTop + 0.25f)
                    Add(report, "WARNING", "OBJECT_FLOATING_ABOVE_FLOOR", item.path, $"Bottom {item.bounds.min.y:F2}m floats above floor top {floorTop:F2}m. Use table/ceiling metadata for intentional placement.");
                if (item.bounds.min.x < floorBounds.min.x - 0.5f || item.bounds.max.x > floorBounds.max.x + 0.5f ||
                    item.bounds.min.z < floorBounds.min.z - 0.5f || item.bounds.max.z > floorBounds.max.z + 0.5f)
                    Add(report, "WARNING", "OBJECT_OUTSIDE_ROOM_FOOTPRINT", item.path,
                        $"Object bounds {item.bounds.min}..{item.bounds.max} extend beyond floor {floorBounds.min}..{floorBounds.max} by more than 0.5m; verify coordinates and unit scale.");
            }

            var collisionCandidates = roomFurniture.Where(item => !HasAny(item.path, "rug", "lantern", "plant")).ToArray();
            for (var first = 0; first < collisionCandidates.Length; first++)
            for (var second = first + 1; second < collisionCandidates.Length; second++)
            {
                var a = collisionCandidates[first];
                var b = collisionCandidates[second];
                if (IsSupportOf(a, b) || IsSupportOf(b, a))
                    continue;
                if (!a.bounds.Intersects(b.bounds))
                    continue;
                var overlap = IntersectionVolume(a.bounds, b.bounds);
                var smaller = Mathf.Min(a.bounds.size.x * a.bounds.size.y * a.bounds.size.z, b.bounds.size.x * b.bounds.size.y * b.bounds.size.z);
                if (smaller > 0.0001f && overlap / smaller > 0.15f)
                    Add(report, "WARNING", "SET_DRESSING_OVERLAP", a.path + " <-> " + b.path,
                        $"World bounds overlap by {(overlap / smaller) * 100f:F0}% of the smaller object. Separate them or record an intentional nesting.");
            }

            LintCharacterScale(objects, chairs, walls, floor, report);
            LintSubjectFraming(objects, report);
        }

        private static void LintExplicitSupport(List<SpatialObject> objects, Report report)
        {
            foreach (var item in objects.Where(candidate => candidate.label?.support != null))
            {
                var support = objects.FirstOrDefault(candidate => item.label.support == candidate.root || item.label.support.IsChildOf(candidate.root));
                if (support == null)
                {
                    Add(report, "WARNING", "PROP_SUPPORT_UNRESOLVED", item.path,
                        $"Semantic prop '{item.label.category}' references support '{item.label.support.name}', but it has no renderable spatial node.");
                    continue;
                }
                var horizontalOverlap = Mathf.Max(0f, Mathf.Min(item.bounds.max.x, support.bounds.max.x) - Mathf.Max(item.bounds.min.x, support.bounds.min.x)) *
                                        Mathf.Max(0f, Mathf.Min(item.bounds.max.z, support.bounds.max.z) - Mathf.Max(item.bounds.min.z, support.bounds.min.z));
                var footprint = Mathf.Max(0.0001f, item.bounds.size.x * item.bounds.size.z);
                if (horizontalOverlap / footprint < 0.2f)
                    Add(report, "WARNING", "PROP_UNSUPPORTED_ABOVE_SURFACE", item.path,
                        $"Semantic prop '{item.label.category}' overlaps only {(horizontalOverlap / footprint):P0} of support '{support.path}' in plan view.");
                var verticalGap = item.bounds.min.y - support.bounds.max.y;
                if (verticalGap > 0.08f)
                    Add(report, "WARNING", "PROP_UNSUPPORTED_ABOVE_SURFACE", item.path,
                        $"Semantic prop '{item.label.category}' floats {verticalGap:F3}m above support '{support.path}'.");
                else if (verticalGap < -Mathf.Max(0.04f, item.bounds.size.y * 0.25f))
                    Add(report, "WARNING", "PROP_BURIED_IN_SURFACE", item.path,
                        $"Semantic prop '{item.label.category}' is embedded {-verticalGap:F3}m into support '{support.path}'.");
            }
        }

        private static bool IsSupportOf(SpatialObject prop, SpatialObject candidate)
        {
            return prop.label?.support != null && (prop.label.support == candidate.root || prop.label.support.IsChildOf(candidate.root));
        }

        /// <summary>
        /// Validates a second, functional graph rather than treating contact as
        /// evidence of intent. Explicit constraints cover every object class;
        /// small semantic rules provide useful coverage for conventional props
        /// which have not yet been annotated.
        /// </summary>
        private static void LintOrientationGraph(List<SpatialObject> objects, Report report)
        {
            var explicitlyConstrained = new HashSet<SpatialObject>();
            foreach (var source in objects)
            {
                foreach (var constraint in source.root.GetComponentsInChildren<Videing.SceneOrientationConstraint>(true)
                    .Where(item => item.enabled && item.gameObject.activeInHierarchy))
                {
                    explicitlyConstrained.Add(source);
                    if (constraint.target == null)
                    {
                        Add(report, "WARNING", "ORIENTATION_TARGET_MISSING", source.path,
                            "SceneOrientationConstraint has no target. Assign the object this prop should face, or remove the stale constraint.");
                        continue;
                    }
                    var target = objects.FirstOrDefault(candidate => constraint.target == candidate.root || constraint.target.IsChildOf(candidate.root));
                    if (target == null)
                    {
                        Add(report, "WARNING", "ORIENTATION_TARGET_NOT_RENDERED", source.path,
                            $"SceneOrientationConstraint target {constraint.target.name} is not a rendered scene object. Target the visible destination or remove the constraint.");
                        continue;
                    }
                    LintOrientationEdge(source, target, constraint.transform, constraint.direction, constraint.maximumYawError,
                        constraint.maximumDistance, "ORIENTATION_CONSTRAINT_MISMATCH", report);
                }
            }

            // Inferred edges are deliberately narrow: they make the common
            // chair/table and stair/destination failures visible without
            // pretending that a name alone establishes every scene's intent.
            foreach (var seat in objects.Where(item => !explicitlyConstrained.Contains(item) && HasAny(item.path, "chair", "bench")))
            {
                var surface = NearestOrientationTarget(seat, objects, "table", "desk", "altar");
                if (surface != null)
                    LintOrientationEdge(seat, surface, seat.root, Videing.SceneOrientationConstraint.Direction.FaceTarget, 55f, 4f,
                        "ORIENTATION_SEAT_AWAY_FROM_SURFACE", report);
            }
            foreach (var stairs in objects.Where(item => !explicitlyConstrained.Contains(item) && HasAny(item.path, "stair", "steps", "ramp")))
            {
                var destination = NearestOrientationTarget(stairs, objects, "throne", "dais", "platform", "altar", "door", "gate", "entrance");
                if (destination != null)
                    LintOrientationEdge(stairs, destination, stairs.root, Videing.SceneOrientationConstraint.Direction.FaceTarget, 50f, 6f,
                        "ORIENTATION_STAIRS_AWAY_FROM_DESTINATION", report);
            }
        }

        /// <summary>
        /// Label-free continuity heuristic for route-like geometry. It only
        /// considers two close, end-to-end objects that are both substantially
        /// longer along their local forward axis. If one faces backwards while
        /// its neighbour faces along the connection, a half-turn makes the pair
        /// continuous and is therefore worth inspecting. This deliberately does
        /// not run on square props, seats, or explicitly constrained objects.
        /// </summary>
        private static void LintDirectionalContinuityGraph(List<SpatialObject> objects, Report report)
        {
            var unconstrained = objects.Where(item => item.root.GetComponentInChildren<Videing.SceneOrientationConstraint>(true) == null).ToArray();
            for (var first = 0; first < unconstrained.Length; first++)
            for (var second = first + 1; second < unconstrained.Length; second++)
            {
                var a = unconstrained[first];
                var b = unconstrained[second];
                if (SceneGeometry.HorizontalBoundsGap(a.bounds, b.bounds) > 0.65f || Mathf.Abs(a.bounds.min.y - b.bounds.min.y) > 0.5f)
                    continue;
                LintDirectionalContinuityEdge(a, b, report);
                LintDirectionalContinuityEdge(b, a, report);
            }
        }

        private static void LintDirectionalContinuityEdge(SpatialObject source, SpatialObject neighbour, Report report)
        {
            if (!IsForwardElongated(source) || !IsForwardElongated(neighbour))
                return;
            var connection = SceneGeometry.Horizontal(neighbour.bounds.center - source.bounds.center);
            if (connection.sqrMagnitude < 0.01f)
                return;
            connection.Normalize();
            var sourceAlignment = Vector3.Dot(SceneGeometry.Horizontal(source.root.forward).normalized, connection);
            var neighbourAlignment = Vector3.Dot(SceneGeometry.Horizontal(neighbour.root.forward).normalized, connection);
            // Current source points away; rotating it 180° makes both forward
            // axes follow the same end-to-end connection.
            if (sourceAlignment < -0.80f && neighbourAlignment > 0.80f)
                Add(report, "WARNING", "ORIENTATION_CONTINUITY_BREAK", source.path + " -> " + neighbour.path,
                    $"Close, forward-elongated geometry is end-to-end with {neighbour.root.name}, but {source.root.name} faces {Mathf.Acos(sourceAlignment) * Mathf.Rad2Deg:F1}° away from that connection. A 180° yaw flip would make their route direction continuous; inspect the authored forward axis and placement.");
        }

        private static bool IsForwardElongated(SpatialObject item)
        {
            var size = item.localSize;
            return size.z >= 0.25f && size.z >= size.x * 1.35f;
        }

        private static Bounds RootLocalBounds(Transform root, IEnumerable<Renderer> renderers)
        {
            var hasBounds = false;
            var localBounds = new Bounds();
            foreach (var renderer in renderers)
            {
                var worldBounds = renderer.bounds;
                foreach (var x in new[] { worldBounds.min.x, worldBounds.max.x })
                foreach (var y in new[] { worldBounds.min.y, worldBounds.max.y })
                foreach (var z in new[] { worldBounds.min.z, worldBounds.max.z })
                {
                    var point = root.InverseTransformPoint(new Vector3(x, y, z));
                    if (!hasBounds) { localBounds = new Bounds(point, Vector3.zero); hasBounds = true; }
                    else localBounds.Encapsulate(point);
                }
            }
            return localBounds;
        }

        private static SpatialObject NearestOrientationTarget(SpatialObject source, IEnumerable<SpatialObject> objects, params string[] keywords)
        {
            return objects.Where(candidate => candidate != source && HasAny(candidate.path, keywords))
                .Select(candidate => new { candidate, distance = SceneGeometry.HorizontalDistance(source.bounds.center, candidate.bounds.center) })
                .Where(candidate => candidate.distance > 0.05f)
                .OrderBy(candidate => candidate.distance).ThenBy(candidate => candidate.candidate.path, StringComparer.Ordinal)
                .Select(candidate => candidate.candidate).FirstOrDefault();
        }

        private static void LintOrientationEdge(SpatialObject source, SpatialObject target, Transform facingTransform,
            Videing.SceneOrientationConstraint.Direction direction, float maximumYawError, float maximumDistance, string code, Report report)
        {
            var targetDirection = SceneGeometry.Horizontal(target.bounds.center - facingTransform.position);
            var distance = targetDirection.magnitude;
            if (distance < 0.05f || (maximumDistance > 0f && distance > maximumDistance))
                return;
            if (direction == Videing.SceneOrientationConstraint.Direction.FaceAwayFromTarget)
                targetDirection = -targetDirection;
            var error = SceneGeometry.HorizontalAngle(facingTransform.forward, targetDirection);
            if (error <= Mathf.Clamp(maximumYawError, 1f, 180f))
                return;
            var expectation = direction == Videing.SceneOrientationConstraint.Direction.FaceTarget ? "face" : "face away from";
            Add(report, "WARNING", code, source.path + " -> " + target.path,
                $"{source.root.name} should {expectation} {target.root.name}, but its forward axis is {error:F1}° off at {distance:F2}m horizontal separation. Correct its root yaw/model-forward conversion or its orientation contract.");
        }

        private static void LintContactGraph(List<SpatialObject> objects, Report report)
        {
            const float contactTolerance = 0.12f;
            var neighbours = objects.ToDictionary(item => item, item => new List<SpatialObject>());
            for (var first = 0; first < objects.Count; first++)
            for (var second = first + 1; second < objects.Count; second++)
                if (SceneGeometry.BoundsGap(objects[first].bounds, objects[second].bounds) <= contactTolerance)
                {
                    neighbours[objects[first]].Add(objects[second]);
                    neighbours[objects[second]].Add(objects[first]);
                }
            var seen = new HashSet<SpatialObject>();
            var components = new List<List<SpatialObject>>();
            foreach (var item in objects)
            {
                if (!seen.Add(item)) continue;
                var component = new List<SpatialObject>();
                var queue = new Queue<SpatialObject>();
                queue.Enqueue(item);
                while (queue.Count > 0)
                {
                    var current = queue.Dequeue();
                    component.Add(current);
                    foreach (var neighbour in neighbours[current]) if (seen.Add(neighbour)) queue.Enqueue(neighbour);
                }
                components.Add(component);
            }
            if (components.Count <= 1) return;
            var primary = components.OrderByDescending(component => component.Count).First();
            foreach (var component in components.Where(component => component != primary))
            {
                var names = string.Join(", ", component.Select(item => item.root.name).OrderBy(name => name, StringComparer.Ordinal));
                var nearest = component.SelectMany(item => primary.Select(primaryItem => new ContactCandidate
                {
                    disconnected = item,
                    primary = primaryItem,
                    gap = SceneGeometry.BoundsGap(item.bounds, primaryItem.bounds)
                })).OrderBy(candidate => candidate.gap).ThenBy(candidate => candidate.disconnected.path, StringComparer.Ordinal).First();
                Add(report, "WARNING", component.Count == 1 ? "GEOMETRY_NODE_ISOLATED" : "GEOMETRY_CONTACT_GRAPH_DISCONNECTED",
                    "contact-graph", $"Disconnected component ({component.Count} node(s)): {names}. Nearest primary geometry is {nearest.primary.root.name} at a bounds gap of {nearest.gap:F2}m; connect it to the room envelope or intentionally exclude it.");
            }
        }

        private sealed class ContactCandidate
        {
            public SpatialObject disconnected;
            public SpatialObject primary;
            public float gap;
        }

        private static void LintCharacterScale(List<SpatialObject> objects, SpatialObject[] chairs, SpatialObject[] walls, SpatialObject floor, Report report)
        {
            var chairHeight = chairs.Select(chair => chair.bounds.size.y).Where(height => height > 0.01f).DefaultIfEmpty(0f).Average();
            var wallHeight = walls.Select(wall => wall.bounds.size.y).Where(height => height > 0.01f).DefaultIfEmpty(0f).Max();
            if (chairHeight > 0f && wallHeight > 0f && chairHeight > wallHeight * 0.45f)
                Add(report, "WARNING", "CHAIR_TOO_LARGE_FOR_WALL", "room-scale",
                    $"Average chair height {chairHeight:F2}m is over 45% of wall height {wallHeight:F2}m. Correct chair or architecture units.");

            foreach (var item in objects)
            {
                var subject = item.root.GetComponent<Videing.VideoSubject>();
                if (subject == null)
                    continue;
                var subjectHeight = item.bounds.size.y;
                var tilt = Vector3.Angle(item.root.up, Vector3.up);
                if (tilt > 5f)
                    Add(report, "WARNING", "SUBJECT_TILTED", item.path, $"Hero root is tilted {tilt:F1}° away from world up.");
                var usesDefaultVisibleForward = Vector3.Angle(subject.visibleForwardLocalAxis, Vector3.forward) < .1f;
                if (usesDefaultVisibleForward && subject.expectedTravelDirection.sqrMagnitude > 0.001f && Vector3.Angle(item.root.forward, subject.expectedTravelDirection.normalized) > 20f)
                    Add(report, "WARNING", "SUBJECT_FORWARD_MISMATCH", item.path, "Hero forward axis differs from the declared travel direction by over 20°. Correct model-forward conversion or root rotation.");
                var visibleForward = item.root.TransformDirection(subject.visibleForwardLocalAxis);
                if (subject.expectedTravelDirection.sqrMagnitude > 0.001f && visibleForward.sqrMagnitude > 0.001f &&
                    Vector3.Angle(visibleForward, subject.expectedTravelDirection.normalized) > 20f)
                    Add(report, "ERROR", "SUBJECT_VISIBLE_FORWARD_MISMATCH", item.path,
                        "The declared visible model-forward axis differs from travel by over 20°. Correct the imported-model axis conversion or root rotation; root +Z alone is not sufficient evidence.");
                if (floor != null)
                {
                    var gap = item.bounds.min.y - floor.bounds.max.y;
                    if (gap < -0.04f)
                        Add(report, "WARNING", "SUBJECT_BURIED_IN_FLOOR", item.path, $"Hero penetrates the floor by {-gap:F2}m.");
                    else if (gap > 0.08f)
                        Add(report, "WARNING", "SUBJECT_FLOATING_ABOVE_FLOOR", item.path, $"Hero bottom floats {gap:F2}m above the floor.");
                    if (item.bounds.min.x < floor.bounds.min.x || item.bounds.max.x > floor.bounds.max.x ||
                        item.bounds.min.z < floor.bounds.min.z || item.bounds.max.z > floor.bounds.max.z)
                        Add(report, "WARNING", "SUBJECT_OUTSIDE_ROOM_FOOTPRINT", item.path,
                            $"Hero bounds {item.bounds.min}..{item.bounds.max} leave the floor footprint {floor.bounds.min}..{floor.bounds.max}. Keep the full travel path inside the room.");
                    var corridorHalfWidth = item.bounds.size.x * 0.65f + 0.2f;
                    foreach (var obstacle in objects.Where(candidate => candidate != item && HasAny(candidate.path, "table")))
                    {
                        var intersectsAisle = obstacle.bounds.max.x >= item.root.position.x - corridorHalfWidth && obstacle.bounds.min.x <= item.root.position.x + corridorHalfWidth &&
                                              obstacle.bounds.max.z >= floor.bounds.min.z && obstacle.bounds.min.z <= floor.bounds.max.z;
                        if (intersectsAisle)
                            Add(report, "WARNING", "SUBJECT_PATH_BLOCKED", item.path + " <-> " + obstacle.path,
                                $"{obstacle.root.name} intersects the reserved {corridorHalfWidth * 2f:F2}m hero aisle. Move set dressing out of the travel corridor.");
                    }
                }
                if (chairHeight > 0f && subject.minimumHeightRelativeToChair > 0f && subjectHeight < chairHeight * subject.minimumHeightRelativeToChair)
                    Add(report, "WARNING", "SUBJECT_SMALLER_THAN_INTENDED", item.path,
                        $"Hero height {subjectHeight:F2}m is below {subject.minimumHeightRelativeToChair:F2}× chair height ({chairHeight:F2}m). Increase its authored scale or lower the declared king-size target.");
                if (chairHeight > 0f && subject.maximumHeightRelativeToChair > 0f && subjectHeight > chairHeight * subject.maximumHeightRelativeToChair)
                    Add(report, "WARNING", "SUBJECT_TOO_LARGE_FOR_CHAIRS", item.path,
                        $"Hero height {subjectHeight:F2}m exceeds {subject.maximumHeightRelativeToChair:F2}× chair height ({chairHeight:F2}m). Reduce character scale.");
                if (wallHeight > 0f && subject.maximumHeightRelativeToWall > 0f && subjectHeight > wallHeight * subject.maximumHeightRelativeToWall)
                    Add(report, "WARNING", "SUBJECT_TOO_LARGE_FOR_WALLS", item.path,
                        $"Hero height {subjectHeight:F2}m exceeds {subject.maximumHeightRelativeToWall:P0} of wall height ({wallHeight:F2}m). Reduce character scale or revise the room scale.");
            }
        }

        private static void LintTraversalContracts(IEnumerable<GameObject> roots, List<SpatialObject> objects, string scenePath, Report report)
        {
            foreach (var contract in roots.SelectMany(root => root.GetComponentsInChildren<Videing.VideoTraversalContract>(true)))
            {
                var path = scenePath + ":" + HierarchyPath(contract.transform);
                if (contract.subject == null)
                {
                    Add(report, "ERROR", "TRAVERSAL_SUBJECT_MISSING", path, "VideoTraversalContract has no subject.");
                    continue;
                }
                var subject = objects.FirstOrDefault(item => item.root == contract.subject);
                if (subject == null)
                {
                    Add(report, "ERROR", "TRAVERSAL_SUBJECT_UNRENDERABLE", path, "Traversal subject has no renderable spatial node.");
                    continue;
                }
                var keywords = (contract.obstacleKeywords ?? Array.Empty<string>()).Where(keyword => !string.IsNullOrWhiteSpace(keyword)).ToArray();
                if (keywords.Length == 0)
                {
                    Add(report, "WARNING", "TRAVERSAL_OBSTACLES_UNDECLARED", path, "Traversal has no obstacle keywords; declare the geometry classes that must remain clear.");
                    continue;
                }
                var obstacles = objects.Where(item => item != subject && HasAny(item.path, keywords)).ToArray();
                for (var sample = 0; sample <= Mathf.Max(2, contract.samples); sample++)
                {
                    var progress = sample / (float)Mathf.Max(2, contract.samples);
                    var offset = Vector3.Lerp(contract.start, contract.end, progress) - contract.subject.position;
                    var swept = subject.bounds;
                    swept.center += offset;
                    swept.Expand(contract.clearance * 2f);
                    foreach (var obstacle in obstacles)
                    {
                        if (!swept.Intersects(obstacle.bounds)) continue;
                        Add(report, "ERROR", "TRAVERSAL_OBSTACLE_COLLISION", path + " <-> " + obstacle.path,
                            $"Sample {sample}/{Mathf.Max(2, contract.samples)} sweeps {contract.subject.name} into {obstacle.root.name}. Repair the route, elevation, or obstacle placement before rendering.");
                    }
                }
            }
        }

        private static void LintSubjectFraming(List<SpatialObject> objects, Report report)
        {
            var camera = Camera.main;
            if (camera == null) return;
            foreach (var item in objects.Where(candidate => candidate.root.GetComponent<Videing.VideoSubject>() != null))
            {
                var bounds = item.bounds;
                var subjectRenderers = item.root.GetComponentsInChildren<Renderer>(true);
                if (!CameraQuality.CanRenderAnyRenderer(camera, subjectRenderers))
                {
                    Add(report, "WARNING", "SUBJECT_CAMERA_LAYER_EXCLUDED", item.path,
                        "MainCamera culling mask excludes every enabled hero-renderer layer. Include a hero layer before assessing framing; projected bounds alone do not prove it will render.");
                    continue;
                }
                if (!CameraQuality.CanKeepAnyRendererWithinLayerCullDistance(camera, subjectRenderers))
                {
                    Add(report, "WARNING", "SUBJECT_LAYER_CULL_DISTANCE_EXCEEDED", item.path,
                        "MainCamera layerCullDistances removes every enabled hero renderer before its bounds can reach the frame. Increase that layer's distance or use zero to inherit the far clip plane.");
                    continue;
                }
                var corners = new[]
                {
                    new Vector3(bounds.min.x, bounds.min.y, bounds.min.z), new Vector3(bounds.min.x, bounds.min.y, bounds.max.z),
                    new Vector3(bounds.min.x, bounds.max.y, bounds.min.z), new Vector3(bounds.min.x, bounds.max.y, bounds.max.z),
                    new Vector3(bounds.max.x, bounds.min.y, bounds.min.z), new Vector3(bounds.max.x, bounds.min.y, bounds.max.z),
                    new Vector3(bounds.max.x, bounds.max.y, bounds.min.z), new Vector3(bounds.max.x, bounds.max.y, bounds.max.z)
                };
                var projected = corners.Select(camera.WorldToViewportPoint).Where(point => point.z > 0f).ToArray();
                if (projected.Length == 0)
                {
                    Add(report, "WARNING", "SUBJECT_NOT_IN_CAMERA_FRUSTUM", item.path, "Hero bounds are completely behind the MainCamera. Reframe the shot or correct camera orientation.");
                    continue;
                }
                var minX = projected.Min(point => point.x);
                var maxX = projected.Max(point => point.x);
                var minY = projected.Min(point => point.y);
                var maxY = projected.Max(point => point.y);
                if (minX < 0.03f || maxX > 0.97f || minY < 0.03f || maxY > 0.97f)
                    Add(report, "WARNING", "SUBJECT_UNSAFE_FRAME_EDGE", item.path,
                        $"Hero projects to viewport x={minX:F2}..{maxX:F2}, y={minY:F2}..{maxY:F2}; keep a 3% frame-edge clearance unless the crop is deliberate.");
                else if (CameraQuality.ExcessiveHeroHeadroom(maxY))
                    Add(report, "WARNING", "SUBJECT_HEADROOM_EXCESSIVE", item.path,
                        $"Hero top reaches only viewport y={maxY:F2}, leaving over half the frame above it. Tighten/reposition the camera unless the negative space is an intentional staging choice.");
                if ((maxX - minX) * (maxY - minY) < 0.01f)
                    Add(report, "WARNING", "SUBJECT_TOO_SMALL_IN_FRAME", item.path,
                        $"Hero occupies under 1% of the viewport bounding rectangle ({(maxX - minX) * (maxY - minY):P2}). Tighten focal length or camera distance for a character-focused shot.");
                var cameraDistances = corners.Select(corner => camera.transform.InverseTransformPoint(corner).z).ToArray();
                var nearest = cameraDistances.Min();
                var furthest = cameraDistances.Max();
                const float clipSafety = 0.05f;
                if (nearest <= camera.nearClipPlane + clipSafety)
                    Add(report, "WARNING", "SUBJECT_NEAR_CLIP_RISK", item.path,
                        $"Hero reaches {nearest:F2}m along camera forward, within {clipSafety:F2}m of near clip {camera.nearClipPlane:F2}m. Move the camera back or reduce the near plane deliberately.");
                if (furthest >= camera.farClipPlane - clipSafety)
                    Add(report, "WARNING", "SUBJECT_FAR_CLIP_RISK", item.path,
                        $"Hero reaches {furthest:F2}m along camera forward, within {clipSafety:F2}m of far clip {camera.farClipPlane:F2}m. Increase the far plane or reframe.");
            }
        }

        private static float IntersectionVolume(Bounds a, Bounds b)
        {
            var x = Mathf.Max(0f, Mathf.Min(a.max.x, b.max.x) - Mathf.Max(a.min.x, b.min.x));
            var y = Mathf.Max(0f, Mathf.Min(a.max.y, b.max.y) - Mathf.Max(a.min.y, b.min.y));
            var z = Mathf.Max(0f, Mathf.Min(a.max.z, b.max.z) - Mathf.Max(a.min.z, b.min.z));
            return x * y * z;
        }

        private static bool HasAny(string text, params string[] terms) =>
            terms.Any(term => text.IndexOf(term, StringComparison.OrdinalIgnoreCase) >= 0);

        private static void WriteReport(Report report, string outputDirectory)
        {
            outputDirectory = string.IsNullOrWhiteSpace(outputDirectory)
                ? Path.Combine(Directory.GetCurrentDirectory(), "LintReports")
                : Path.GetFullPath(outputDirectory);
            Directory.CreateDirectory(outputDirectory);
            report.errors = report.findings.Count(finding => finding.severity == "ERROR");
            report.warnings = report.findings.Count(finding => finding.severity == "WARNING");
            report.infos = report.findings.Count(finding => finding.severity == "INFO");
            File.WriteAllText(Path.Combine(outputDirectory, "unity-preflight.json"), JsonUtility.ToJson(report, true));
            var markdown = new StringBuilder();
            markdown.AppendLine("# Unity deterministic preflight report");
            markdown.AppendLine();
            markdown.AppendLine($"Generated: `{report.generatedUtc}`  ");
            markdown.AppendLine($"Unity: `{report.unityVersion}`  ");
            markdown.AppendLine($"Errors: **{report.errors}** · Warnings: **{report.warnings}** · Info: **{report.infos}**");
            markdown.AppendLine();
            markdown.AppendLine("| Severity | Rule | Path | Detail |");
            markdown.AppendLine("|---|---|---|---|");
            foreach (var finding in report.findings.OrderBy(finding => finding.severity, StringComparer.Ordinal).ThenBy(finding => finding.code, StringComparer.Ordinal).ThenBy(finding => finding.path, StringComparer.Ordinal))
                markdown.AppendLine($"| {finding.severity} | `{finding.code}` | `{finding.path}` | {finding.message.Replace("|", "\\|")} |");
            File.WriteAllText(Path.Combine(outputDirectory, "unity-preflight.md"), markdown.ToString());
            Debug.Log($"UNITY_PREFLIGHT errors={report.errors} warnings={report.warnings} info={report.infos} report={outputDirectory}");
        }

        private static void Add(Report report, string severity, string code, string path, string message)
        {
            report.findings.Add(new Finding { severity = severity, code = code, path = path, message = message });
        }

        private static bool Finite(float value) => !float.IsNaN(value) && !float.IsInfinity(value);

        // Kenney CC0 kits used in the current feast scene intentionally use flat
        // stylized colors. Keeping this narrow, source-path exception lets the
        // linter catch accidental textureless materials everywhere else.
        private static bool IsApprovedFlatStyleModel(string path) =>
            path.StartsWith("Assets/External/Kenney", StringComparison.Ordinal);

        private static bool HasAdjacentSourceTexture(string path)
        {
            if (!path.StartsWith("Assets/", StringComparison.Ordinal) || !path.EndsWith(".fbx", StringComparison.OrdinalIgnoreCase))
                return false;
            var projectRoot = Directory.GetParent(Application.dataPath).FullName;
            var directory = Path.Combine(projectRoot, Path.GetDirectoryName(path) ?? string.Empty);
            return Directory.Exists(directory) && Directory.EnumerateFiles(directory)
                .Any(file => new[] { ".png", ".jpg", ".jpeg", ".tga", ".exr" }.Contains(Path.GetExtension(file), StringComparer.OrdinalIgnoreCase));
        }

        private static string HierarchyPath(Transform transform)
        {
            var parts = new List<string>();
            for (var current = transform; current != null; current = current.parent) parts.Add(current.name);
            parts.Reverse();
            return string.Join("/", parts);
        }

        private static string GetCommandLineValue(string flag)
        {
            var arguments = Environment.GetCommandLineArgs();
            for (var index = 0; index < arguments.Length - 1; index++)
                if (arguments[index] == flag) return arguments[index + 1];
            return null;
        }
    }
}
