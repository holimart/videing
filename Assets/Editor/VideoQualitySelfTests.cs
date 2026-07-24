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
            Debug.Log("VIDEO_QUALITY_SELF_TESTS passed=8");
        }

        private static void RequireApproximately(float actual, float expected, string message)
        {
            if (Mathf.Abs(actual - expected) > 0.0001f)
                throw new InvalidOperationException($"{message} Expected {expected:F5}; got {actual:F5}.");
        }
    }
}
