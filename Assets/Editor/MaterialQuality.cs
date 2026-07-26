using UnityEngine;
using UnityEditor;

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

        public static bool NormalMapImporterInvalid(TextureImporter importer)
        {
            return importer != null && (importer.textureType != TextureImporterType.NormalMap || importer.sRGBTexture);
        }

        public static bool ColorTextureImporterInvalid(TextureImporter importer)
        {
            return importer != null && !importer.sRGBTexture;
        }
    }
}
