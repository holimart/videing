using UnityEngine;

namespace Videing
{
    /// <summary>Versionable inputs for a generated video scene.</summary>
    [CreateAssetMenu(menuName = "Videing/Video Scene Recipe")]
    public sealed class VideoSceneRecipe : ScriptableObject
    {
        [Min(1)] public int width = 1920;
        [Min(1)] public int height = 1080;
        [Min(1)] public int frameRate = 30;
        [Min(0.1f)] public float durationSeconds = 10f;
        public Color backgroundColor = Color.black;
        public string outputStem = "scene";
    }
}
