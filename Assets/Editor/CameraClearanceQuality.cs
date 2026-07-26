using UnityEngine;

namespace Videing.Editor
{
    /// <summary>Pure bounds-distance helpers for generated camera-path clearance checks.</summary>
    public static class CameraClearanceQuality
    {
        public static float DistanceToBounds(Vector3 point, Bounds bounds)
        {
            var closest = bounds.ClosestPoint(point);
            return Vector3.Distance(point, closest);
        }

        public static bool ViolatesClearance(Vector3 point, Bounds bounds, float margin)
        {
            return margin > 0f && DistanceToBounds(point, bounds) < margin;
        }
    }
}
