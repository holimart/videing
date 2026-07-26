using UnityEngine;

namespace Videing
{
    /// <summary>
    /// Declares the intentional subject of a rendered shot. The preflight linter
    /// validates only these marked objects for animation/framing requirements,
    /// preventing decorative scene objects from becoming false positives.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class VideoSubject : MonoBehaviour
    {
        [Tooltip("The lint pass reports a warning when this moving subject has no Animator, Animation, or explicit scripted driver.")]
        public bool movesDuringShot = true;

        [Tooltip("Allow a deterministic generator or runtime script to drive this subject instead of a skeletal clip.")]
        public bool allowScriptedMotion;

        [Tooltip("Expected approximate world-space size in metres. Zero disables the subject-size check.")]
        [Min(0f)] public float expectedMaximumSize = 20f;

        [Tooltip("Minimum hero height expressed as a multiple of the average chair height. Zero disables the check.")]
        [Min(0f)] public float minimumHeightRelativeToChair = 0.8f;

        [Tooltip("Maximum hero height expressed as a multiple of the average chair height. Zero disables the check.")]
        [Min(0f)] public float maximumHeightRelativeToChair = 3.5f;

        [Tooltip("Maximum hero height expressed as a fraction of room-wall height. Zero disables the check.")]
        [Min(0f)] public float maximumHeightRelativeToWall = 0.6f;

        [Tooltip("Expected normalized world travel direction. Used to catch a character that is visibly walking sideways/backwards.")]
        public Vector3 expectedTravelDirection = Vector3.forward;

        [Tooltip("Model-local axis that visually points out of the hero's front. Imported assets often do not use Unity +Z; the linter transforms this axis before comparing it with travel.")]
        public Vector3 visibleForwardLocalAxis = Vector3.forward;

        [Tooltip("Opt in for hero/product shots that require an authored direct key, rim, or fill source rather than ambient-only lighting.")]
        public bool requirePlausibleDirectLight;

        [Tooltip("Opt in when this hero must be able to cast a contact/grounding shadow in the delivery lighting setup.")]
        public bool requireShadowCaster;

        [Tooltip("Maximum semantic-mask fraction this hero may occupy in a context-bearing shot. Zero disables the dominant-subject check; use a higher value for an intentional extreme close-up.")]
        [Range(0f, 1f)] public float maximumVisibleScreenFraction = .65f;
    }

    /// <summary>
    /// Makes a subjectless camera shot intentional. This prevents a missing hero
    /// marker from silently looking like a legitimate establishing shot.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class VideoShotContract : MonoBehaviour
    {
        public enum Intent { Establishing, Insert, Environment, Abstract }

        [Tooltip("The intended subjectless shot type. A hero shot should use VideoSubject instead.")]
        public Intent intent = Intent.Establishing;

        [Tooltip("Brief human-readable reason this shot intentionally has no VideoSubject.")]
        [TextArea] public string rationale = "Intentional subjectless establishing shot.";

        public bool IsValid() => !string.IsNullOrWhiteSpace(rationale);
    }

    /// <summary>
    /// Declares a directional relationship between two scene objects.  The
    /// preflight uses the real world-space transforms and renderer bounds, so
    /// this works equally for imported, procedural, and nested prefabs.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class SceneOrientationConstraint : MonoBehaviour
    {
        public enum Direction { FaceTarget, FaceAwayFromTarget }

        [Tooltip("The nearby object this object's forward axis is related to.")]
        public Transform target;

        [Tooltip("Whether this object's forward axis should point at, or away from, the target.")]
        public Direction direction = Direction.FaceTarget;

        [Tooltip("Maximum allowed horizontal yaw error in degrees.")]
        [Range(1f, 180f)] public float maximumYawError = 35f;

        [Tooltip("Optional maximum horizontal distance to the target in metres. Zero accepts any distance.")]
        [Min(0f)] public float maximumDistance = 0f;
    }

    /// <summary>
    /// Declares a deterministic straight traversal for preflight clearance checks.
    /// The linter sweeps the subject's renderer bounds along the segment and reports
    /// intersections with named obstacle classes before a render is promoted.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class VideoTraversalContract : MonoBehaviour
    {
        public Transform subject;
        public Vector3 start;
        public Vector3 end;
        [Min(2)] public int samples = 16;
        [Min(0f)] public float clearance = .05f;
        public string[] obstacleKeywords = { "stair", "steps", "table", "wall", "tower" };
    }
}
