using UnityEngine;

namespace Videing
{
    /// <summary>Explicit renderer-agnostic semantic category for audits and ID passes.</summary>
    [DisallowMultipleComponent]
    public sealed class SceneSemanticLabel : MonoBehaviour
    {
        [Tooltip("Profile-aligned category such as table, food, drink, tool, decor, or architecture.")]
        public string category = "other_geometry";

        [Tooltip("Optional supporting object; permits intentional elevated placement such as a cup on a table.")]
        public Transform support;
    }
}
