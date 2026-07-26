using UnityEngine;
using System.Collections.Generic;
using System.Linq;

namespace Videing.Editor
{
    /// <summary>Reusable camera configuration invariants for deterministic single-camera delivery shots.</summary>
    public static class CameraQuality
    {
        public static bool RequiresClearBaseCameraWarning(CameraClearFlags clearFlags, int enabledCameraCount)
        {
            return enabledCameraCount == 1 && (clearFlags == CameraClearFlags.Depth || clearFlags == CameraClearFlags.Nothing);
        }

        public static bool PerspectiveFovInvalid(bool orthographic, float fieldOfView)
        {
            return !orthographic && (float.IsNaN(fieldOfView) || float.IsInfinity(fieldOfView) || fieldOfView <= 1f || fieldOfView >= 179f);
        }

        /// <summary>
        /// A fully visible declared hero whose top is in the lower half of the frame
        /// has more than half a frame of empty headroom. This is deliberately a
        /// conservative staging warning, not a demand for a particular rule-of-thirds pose.
        /// </summary>
        public static bool ExcessiveHeroHeadroom(float topViewportY)
        {
            return !float.IsNaN(topViewportY) && !float.IsInfinity(topViewportY) && topViewportY < .50f;
        }

        /// <summary>Tests camera-layer visibility only; frustum and occlusion are separate checks.</summary>
        public static bool CanRenderAnyRenderer(Camera camera, IEnumerable<Renderer> renderers)
        {
            return camera != null && renderers != null && renderers.Any(renderer => renderer != null && renderer.enabled && renderer.gameObject.activeInHierarchy &&
                (camera.cullingMask & (1 << renderer.gameObject.layer)) != 0);
        }

        /// <summary>Checks per-layer distance-cull eligibility only; frustum and occlusion are separate checks.</summary>
        public static bool CanKeepAnyRendererWithinLayerCullDistance(Camera camera, IEnumerable<Renderer> renderers)
        {
            if (camera == null || renderers == null) return false;
            foreach (var renderer in renderers.Where(renderer => renderer != null && renderer.enabled && renderer.gameObject.activeInHierarchy))
            {
                var distances = camera.layerCullDistances;
                var configured = distances != null && renderer.gameObject.layer >= 0 && renderer.gameObject.layer < distances.Length
                    ? distances[renderer.gameObject.layer] : 0f;
                var limit = configured <= 0f ? camera.farClipPlane : configured;
                var nearest = camera.layerCullSpherical
                    ? Mathf.Max(0f, Vector3.Distance(camera.transform.position, renderer.bounds.center) - renderer.bounds.extents.magnitude)
                    : NearestCameraForwardBoundsDistance(camera, renderer.bounds);
                if (nearest <= limit) return true;
            }
            return false;
        }

        private static float NearestCameraForwardBoundsDistance(Camera camera, Bounds bounds)
        {
            var min = bounds.min; var max = bounds.max;
            var nearest = float.PositiveInfinity;
            foreach (var corner in new[]
            {
                new Vector3(min.x, min.y, min.z), new Vector3(min.x, min.y, max.z), new Vector3(min.x, max.y, min.z), new Vector3(min.x, max.y, max.z),
                new Vector3(max.x, min.y, min.z), new Vector3(max.x, min.y, max.z), new Vector3(max.x, max.y, min.z), new Vector3(max.x, max.y, max.z)
            }) nearest = Mathf.Min(nearest, camera.transform.InverseTransformPoint(corner).z);
            return nearest;
        }
    }
}
