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
    }
}
