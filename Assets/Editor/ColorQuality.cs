using UnityEngine;

namespace Videing.Editor
{
    /// <summary>Conservative color-balance diagnostics for rendered video frames.</summary>
    public static class ColorQuality
    {
        public static bool HasExtremeChannelDeficit(double red, double green, double blue)
        {
            var maximum = System.Math.Max(red, System.Math.Max(green, blue));
            var minimum = System.Math.Min(red, System.Math.Min(green, blue));
            return maximum > 0.15d && minimum / maximum < 0.20d;
        }
    }
}
