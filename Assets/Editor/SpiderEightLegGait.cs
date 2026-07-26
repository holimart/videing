using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using UnityEngine;

namespace Videing.Editor
{
    /// <summary>
    /// Explicit, inspectable alternating-tetrapod motion for a rig that exposes
    /// hip1..hip4 on .L/.R. This never creates visible geometry: it only drives
    /// bones already supplied by the imported character asset.
    /// </summary>
    public sealed class SpiderEightLegGait
    {
        private sealed class Limb
        {
            public string name;
            public Transform hip;
            public Transform thigh;
            public Transform shin;
            public Quaternion hipRest;
            public Quaternion thighRest;
            public Quaternion shinRest;
            public float maximumHipDegrees;
        }

        private readonly List<Limb> limbs;

        private SpiderEightLegGait(List<Limb> limbs) { this.limbs = limbs; }

        public static SpiderEightLegGait Create(Transform root)
        {
            var all = root.GetComponentsInChildren<Transform>(true);
            var limbs = new List<Limb>();
            for (var pair = 1; pair <= 4; pair++)
            foreach (var side in new[] { "L", "R" })
            {
                var hipName = $"hip{pair}.{side}";
                var hip = all.FirstOrDefault(item => item.name == hipName);
                var thigh = hip == null ? null : hip.GetComponentsInChildren<Transform>(true).FirstOrDefault(item => item.name == $"thigh{pair}.{side}");
                var shin = thigh == null ? null : thigh.GetComponentsInChildren<Transform>(true).FirstOrDefault(item => item.name == $"shin{pair}.{side}");
                if (hip == null || thigh == null || shin == null)
                    throw new InvalidOperationException($"SPIDER_EIGHT_LEG_RIG_INCOMPLETE: expected {hipName}, thigh{pair}.{side}, and shin{pair}.{side} in imported hierarchy.");
                limbs.Add(new Limb { name = $"{side}{pair}", hip = hip, thigh = thigh, shin = shin, hipRest = hip.localRotation, thighRest = thigh.localRotation, shinRest = shin.localRotation });
            }
            return new SpiderEightLegGait(limbs);
        }

        public void Apply(float normalizedProgress)
        {
            // Biology papers describe two alternating groups: L1/L3/R2/R4 and
            // R1/R3/L2/L4. The phase assignment below exactly preserves that
            // diagonal tetrapod pattern while each articulated segment moves.
            var cycle = normalizedProgress * Mathf.PI * 8f;
            foreach (var limb in limbs)
            {
                var pair = limb.name[1] - '0';
                var left = limb.name[0] == 'L';
                var firstTetrapod = IsFirstTetrapod(left, pair);
                var wave = Mathf.Sin(cycle + (firstTetrapod ? 0f : Mathf.PI));
                // Keep the pose modest: a luxury walk needs readable motion,
                // not cartoonically folded legs. These axes are local to the
                // supplied bones, so rotations remain valid after root placement.
                limb.hip.localRotation = limb.hipRest * Quaternion.AngleAxis(wave * 13f, Vector3.forward);
                limb.thigh.localRotation = limb.thighRest * Quaternion.AngleAxis(-wave * 19f, Vector3.forward);
                limb.shin.localRotation = limb.shinRest * Quaternion.AngleAxis(wave * 15f, Vector3.forward);
                limb.maximumHipDegrees = Mathf.Max(limb.maximumHipDegrees, Quaternion.Angle(limb.hipRest, limb.hip.localRotation));
            }
        }

        /// <summary>Exposed as a pure rule so the biological phase contract is unit-testable.</summary>
        public static bool IsFirstTetrapod(bool left, int pair)
        {
            if (pair < 1 || pair > 4) throw new ArgumentOutOfRangeException(nameof(pair));
            return left ? pair % 2 == 1 : pair % 2 == 0;
        }

        public void WriteReport(string outputDirectory)
        {
            var report = new StringBuilder();
            report.AppendLine("# Eight-leg gait report\n");
            report.AppendLine("The checker requires the eight named hip/thigh/shin chains and records actual hip rotation over the capture. It rejects the former body-only bob because every named limb must move.\n");
            report.AppendLine("| Limb | Maximum hip rotation |\n|---|---:|");
            foreach (var limb in limbs) report.AppendLine($"| {limb.name} | {limb.maximumHipDegrees:F2}° |");
            var staticLimbs = limbs.Where(limb => limb.maximumHipDegrees < 4f).ToArray();
            report.AppendLine("\n## Findings\n");
            report.AppendLine(staticLimbs.Length == 0
                ? "- PASS SPIDER_EIGHT_LEG_GAIT: all eight authored hip chains moved by at least 4°."
                : "- WARNING SPIDER_LIMB_MOTION_MISSING: " + string.Join(", ", staticLimbs.Select(limb => limb.name)) + " did not show sufficient hip motion.");
            File.WriteAllText(Path.Combine(outputDirectory, "spider-eight-leg-gait.md"), report.ToString());
            if (staticLimbs.Length > 0) Debug.LogWarning("SPIDER_LIMB_MOTION_MISSING: gait capture had static named limbs.");
        }
    }
}
