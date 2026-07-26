using UnityEngine;

namespace Videing.Editor
{
    /// <summary>Small deterministic bounds operations shared by scene generators and preflight rules.</summary>
    public static class SceneGeometry
    {
        public static Vector3 Horizontal(Vector3 value) => new Vector3(value.x, 0f, value.z);

        public static float HorizontalDistance(Vector3 a, Vector3 b) => Horizontal(a - b).magnitude;

        public static float HorizontalBoundsGap(Bounds a, Bounds b)
        {
            var x = Mathf.Max(0f, Mathf.Max(a.min.x - b.max.x, b.min.x - a.max.x));
            var z = Mathf.Max(0f, Mathf.Max(a.min.z - b.max.z, b.min.z - a.max.z));
            return Mathf.Sqrt(x * x + z * z);
        }

        public static float HorizontalAngle(Vector3 forward, Vector3 targetDirection)
        {
            var horizontalForward = Horizontal(forward);
            var horizontalTarget = Horizontal(targetDirection);
            if (horizontalForward.sqrMagnitude < 0.000001f || horizontalTarget.sqrMagnitude < 0.000001f)
                return 0f;
            return Vector3.Angle(horizontalForward, horizontalTarget);
        }

        public static float BoundsGap(Bounds a, Bounds b)
        {
            var x = Mathf.Max(0f, Mathf.Max(a.min.x - b.max.x, b.min.x - a.max.x));
            var y = Mathf.Max(0f, Mathf.Max(a.min.y - b.max.y, b.min.y - a.max.y));
            var z = Mathf.Max(0f, Mathf.Max(a.min.z - b.max.z, b.min.z - a.max.z));
            return Mathf.Sqrt(x * x + y * y + z * z);
        }

        /// <summary>Moves a detached object to shallowly overlap its intended support/anchor.</summary>
        public static Vector3 ContactCorrection(Bounds movable, Bounds anchor, float overlap = 0.01f)
        {
            var correction = Vector3.zero;
            if (movable.min.x > anchor.max.x) correction.x = anchor.max.x - movable.min.x + overlap;
            else if (movable.max.x < anchor.min.x) correction.x = anchor.min.x - movable.max.x - overlap;
            if (movable.min.y > anchor.max.y) correction.y = anchor.max.y - movable.min.y + overlap;
            else if (movable.max.y < anchor.min.y) correction.y = anchor.min.y - movable.max.y - overlap;
            if (movable.min.z > anchor.max.z) correction.z = anchor.max.z - movable.min.z + overlap;
            else if (movable.max.z < anchor.min.z) correction.z = anchor.min.z - movable.max.z - overlap;
            return correction;
        }

        public static float RestOnTopDelta(Bounds movable, Bounds surface, float overlap = 0.01f) =>
            surface.max.y - movable.min.y + overlap;
    }
}
