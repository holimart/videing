using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.Rendering;

namespace Videing.Editor
{
    /// <summary>Minimal shadow-caster availability checks for opt-in grounded hero shots.</summary>
    public static class ShadowQuality
    {
        public static bool HasEnabledShadowCaster(IEnumerable<Renderer> renderers)
        {
            return renderers != null && renderers.Any(renderer => renderer != null && renderer.enabled && renderer.gameObject.activeInHierarchy &&
                renderer.shadowCastingMode != ShadowCastingMode.Off);
        }
    }
}
