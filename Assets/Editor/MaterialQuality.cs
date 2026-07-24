using UnityEngine;

namespace Videing.Editor
{
    /// <summary>Reusable material consistency checks for built-in Standard-shader scene assets.</summary>
    public static class MaterialQuality
    {
        public static bool NormalMapKeywordMissing(Material material)
        {
            return material != null && material.shader != null && material.shader.name == "Standard" &&
                   material.HasProperty("_BumpMap") && material.GetTexture("_BumpMap") != null &&
                   !material.IsKeywordEnabled("_NORMALMAP");
        }

        public static bool StandardScalarOutOfRange(Material material, string property)
        {
            if (material == null || material.shader == null || material.shader.name != "Standard" || !material.HasProperty(property))
                return false;
            var value = material.GetFloat(property);
            return float.IsNaN(value) || float.IsInfinity(value) || value < 0f || value > 1f;
        }
    }
}
