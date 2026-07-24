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
        }

        [MenuItem("Videing/Quality/Run deterministic preflight")]
        public static void RunPreflight()
        {
            var report = NewReport();
            LintImportedModels(report);

            var requestedScene = GetCommandLineValue("-lintScene");
            var scenePaths = string.IsNullOrWhiteSpace(requestedScene)
                ? AssetDatabase.FindAssets("t:Scene", new[] { "Assets/Scenes" })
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
            var enabledLights = 0;
            foreach (var root in roots)
            {
                foreach (var transform in root.GetComponentsInChildren<Transform>(true))
                {
                    var gameObject = transform.gameObject;
                    var path = scenePath + ":" + HierarchyPath(transform);
                    if (gameObject.GetComponents<Component>().Any(component => component == null))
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
                        if (light.enabled && light.gameObject.activeInHierarchy && light.intensity > 0f) enabledLights++;
                    var subject = gameObject.GetComponent<Videing.VideoSubject>();
                    if (subject != null)
                        LintSubject(subject, path, report);
                    LintLikelyProceduralMover(gameObject, path, report);
                }
            }
            LintCameras(enabledCameras, scenePath, report);
            LintRelativeFurnitureScale(sceneRenderers, report);
            LintSpatialLayout(BuildSpatialObjects(roots, scenePath), report);
            if (enabledLights == 0 && RenderSettings.ambientLight.maxColorComponent <= 0.001f && RenderSettings.skybox == null)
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
                var renderers = root.GetComponentsInChildren<Renderer>(true)
                    .Where(renderer => renderer.enabled && renderer.gameObject.activeInHierarchy).ToArray();
                if (renderers.Length == 0)
                    continue;
                var combined = renderers[0].bounds;
                foreach (var renderer in renderers.Skip(1)) combined.Encapsulate(renderer.bounds);
                objects.Add(new SpatialObject { root = root.transform, path = scenePath + ":" + root.name, bounds = combined });
            }
            return objects.OrderBy(item => item.path, StringComparer.Ordinal).ToList();
        }

        private static void LintSpatialLayout(List<SpatialObject> objects, Report report)
        {
            LintContactGraph(objects, report);
            var floor = objects.Where(item => HasAny(item.path, "floor", "ground"))
                .OrderByDescending(item => item.bounds.size.x * item.bounds.size.z).FirstOrDefault();
            var walls = objects.Where(item => HasAny(item.path, "wall", "tower", "arch")).ToArray();
            var chairs = objects.Where(item => HasAny(item.path, "chair")).ToArray();
            var roomFurniture = objects.Where(item => HasAny(item.path, "chair", "table", "bench", "cabinet", "bookcase", "plant", "rug", "lantern"))
                .ToArray();

            foreach (var item in roomFurniture)
            {
                var tilt = Vector3.Angle(item.root.up, Vector3.up);
                if (tilt > 8f)
                    Add(report, "WARNING", "ORIENTATION_NOT_UPRIGHT", item.path, $"Root is tilted {tilt:F1}° away from world up. Furniture should normally remain upright.");
                var yaw = Mathf.Repeat(item.root.eulerAngles.y, 90f);
                var cardinalDeviation = Mathf.Min(yaw, 90f - yaw);
                if (cardinalDeviation > 5f && !HasAny(item.path, "plant"))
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
            foreach (var item in roomFurniture)
            {
                if (item == floor)
                    continue;
                if (item.bounds.min.y < floorTop - 0.08f)
                    Add(report, "WARNING", "OBJECT_BURIED_IN_FLOOR", item.path, $"Bottom {item.bounds.min.y:F2}m is below floor top {floorTop:F2}m. Raise or correct its pivot.");
                else if (!HasAny(item.path, "lantern") && item.bounds.min.y > floorTop + 0.25f)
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
                if (subject.expectedTravelDirection.sqrMagnitude > 0.001f && Vector3.Angle(item.root.forward, subject.expectedTravelDirection.normalized) > 20f)
                    Add(report, "WARNING", "SUBJECT_FORWARD_MISMATCH", item.path, "Hero forward axis differs from the declared travel direction by over 20°. Correct model-forward conversion or root rotation.");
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
                    foreach (var obstacle in objects.Where(candidate => candidate != item && HasAny(candidate.path, "table", "rug")))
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

        private static void LintSubjectFraming(List<SpatialObject> objects, Report report)
        {
            var camera = Camera.main;
            if (camera == null) return;
            foreach (var item in objects.Where(candidate => candidate.root.GetComponent<Videing.VideoSubject>() != null))
            {
                var bounds = item.bounds;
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
