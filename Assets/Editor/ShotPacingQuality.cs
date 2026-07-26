using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using UnityEngine;

namespace Videing.Editor
{
    /// <summary>
    /// Opt-in timing profile for movements that are authored to ease into and out of a shot.
    /// Static, linear, and impact shots can deliberately use another profile instead.
    /// </summary>
    public sealed class ShotPacingQuality
    {
        private const float RequiredOuterToMiddleRatio = .70f;
        private readonly string label;
        private readonly List<float> steps = new List<float>();
        private Vector3 previous;
        private bool hasPrevious;

        public ShotPacingQuality(string label)
        {
            this.label = string.IsNullOrWhiteSpace(label) ? "movement" : label;
        }

        public void Sample(Vector3 position)
        {
            if (hasPrevious) steps.Add(Vector3.Distance(previous, position));
            previous = position;
            hasPrevious = true;
        }

        public IReadOnlyList<string> Findings()
        {
            var findings = new List<string>();
            if (steps.Count < 5)
            {
                findings.Add($"INFO SHOT_PACING_INSUFFICIENT_SAMPLES ({label}): fewer than six samples cannot assess eased entry and exit.");
                return findings;
            }
            var pacing = Measure();
            if (pacing.hasMeaningfulMovement && (pacing.entryToMiddle > RequiredOuterToMiddleRatio || pacing.exitToMiddle > RequiredOuterToMiddleRatio))
                findings.Add(string.Format(CultureInfo.InvariantCulture,
                    "WARNING SHOT_EASING_EXPECTED_MISSING ({0}): entry/middle={1:F2}, exit/middle={2:F2}; this movement is profiled as an eased entrance/exit but starts or stops too near its cruising speed.",
                    label, pacing.entryToMiddle, pacing.exitToMiddle));
            if (findings.Count == 0) findings.Add($"PASS {label} satisfies the opted-in eased shot-pacing profile.");
            return findings;
        }

        public static void WriteReport(string outputDirectory, params ShotPacingQuality[] signals)
        {
            Directory.CreateDirectory(outputDirectory);
            var report = new System.Text.StringBuilder();
            report.AppendLine("# Shot pacing report\n");
            report.AppendLine("This opt-in profile measures the first and last fifth of a movement against its central three fifths. It is for an authored slow-in/slow-out movement, not a universal speed rule.\n");
            report.AppendLine("| Signal | Samples | Entry/middle speed | Exit/middle speed |");
            report.AppendLine("|---|---:|---:|---:|");
            var allFindings = new List<string>();
            foreach (var signal in signals)
            {
                var pacing = signal.Measure();
                report.AppendFormat(CultureInfo.InvariantCulture, "| {0} | {1} | {2:F2} | {3:F2} |\n", signal.label, signal.steps.Count + (signal.hasPrevious ? 1 : 0), pacing.entryToMiddle, pacing.exitToMiddle);
                allFindings.AddRange(signal.Findings());
            }
            report.AppendLine("\n## Findings\n");
            foreach (var finding in allFindings) { report.AppendLine("- " + finding); if (finding.StartsWith("WARNING", StringComparison.Ordinal)) Debug.LogWarning(finding); }
            File.WriteAllText(Path.Combine(outputDirectory, "shot-pacing-quality.md"), report.ToString());
        }

        private (bool hasMeaningfulMovement, float entryToMiddle, float exitToMiddle) Measure()
        {
            if (steps.Count < 5) return (false, 0f, 0f);
            var outerCount = Math.Max(1, steps.Count / 5);
            var middleStart = outerCount;
            var middleEnd = steps.Count - outerCount;
            var entry = Mean(0, outerCount);
            var middle = Mean(middleStart, middleEnd);
            var exit = Mean(middleEnd, steps.Count);
            if (middle < .00001f) return (false, 0f, 0f);
            return (true, entry / middle, exit / middle);
        }

        private float Mean(int startInclusive, int endExclusive)
        {
            var total = 0f;
            for (var index = startInclusive; index < endExclusive; index++) total += steps[index];
            return total / Math.Max(1, endExclusive - startInclusive);
        }
    }
}
