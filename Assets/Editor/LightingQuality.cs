using System.Collections.Generic;
using System.Linq;
using UnityEngine;

namespace Videing.Editor
{
    /// <summary>Conservative direct-light reachability checks for declared hero shots.</summary>
    public static class LightingQuality
    {
        /// <summary>
        /// Checks only whether an enabled direct source can plausibly reach the
        /// subject bounds. It intentionally does not claim to score artistic light
        /// direction, bounced illumination, shadows, or a three-point setup.
        /// </summary>
        public static bool HasPlausibleDirectLight(Bounds subjectBounds, IEnumerable<Light> lights, IEnumerable<Renderer> subjectRenderers = null)
        {
            if (lights == null) return false;
            var radius = subjectBounds.extents.magnitude;
            var renderers = subjectRenderers == null ? null : subjectRenderers.Where(renderer => renderer != null && renderer.enabled && renderer.gameObject.activeInHierarchy).ToArray();
            foreach (var light in lights)
            {
                if (light == null || !light.enabled || !light.gameObject.activeInHierarchy || light.intensity <= 0f) continue;
                if (renderers != null && renderers.Length > 0 && !LightIncludesAnyRendererLayer(light, renderers)) continue;
                if (light.type == LightType.Directional) return true;
                if ((light.type == LightType.Point || light.type == LightType.Spot || light.type == LightType.Rectangle) &&
                    Vector3.Distance(light.transform.position, subjectBounds.center) <= light.range + radius) return true;
            }
            return false;
        }

        private static bool LightIncludesAnyRendererLayer(Light light, IEnumerable<Renderer> renderers)
        {
            return renderers.Any(renderer => (light.cullingMask & (1 << renderer.gameObject.layer)) != 0);
        }
    }
}
