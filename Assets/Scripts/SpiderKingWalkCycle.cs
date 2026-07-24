using UnityEngine;

namespace Videing
{
    /// <summary>Simple deterministic walk used by the procedural spider king.</summary>
    public sealed class SpiderKingWalkCycle : MonoBehaviour
    {
        [SerializeField] private float speed = 0.8f;
        [SerializeField] private float strideLength = 3.5f;
        [SerializeField] private float legSwingDegrees = 22f;

        private Transform[] legs;
        private Vector3 startPosition;

        private void Awake()
        {
            startPosition = transform.position;
            legs = new Transform[transform.childCount];
            for (var index = 0; index < transform.childCount; index++)
                legs[index] = transform.GetChild(index);
        }

        private void Update()
        {
            var phase = Time.time * speed;
            transform.position = startPosition + Vector3.forward * Mathf.PingPong(phase, strideLength);

            for (var index = 0; index < legs.Length; index++)
            {
                if (!legs[index].name.StartsWith("Leg"))
                    continue;

                var offset = index % 2 == 0 ? 0f : Mathf.PI;
                var swing = Mathf.Sin(phase * 3f + offset) * legSwingDegrees;
                legs[index].localRotation = Quaternion.Euler(0f, swing, 18f * (index % 2 == 0 ? 1f : -1f));
            }
        }
    }
}
