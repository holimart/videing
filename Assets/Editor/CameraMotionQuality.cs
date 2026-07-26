using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using UnityEngine;

namespace Videing.Editor
{
    /// <summary>
    /// Scene-independent camera-path continuity diagnostic. It finds isolated position
    /// or orientation jumps relative to the shot's own normal cadence, not a fixed world scale.
    /// </summary>
    public sealed class CameraMotionQuality
    {
        private readonly List<float> positionSteps = new List<float>();
        private readonly List<float> rotationSteps = new List<float>();
        private Vector3 previousPosition;
        private Quaternion previousRotation;
        private bool hasPrevious;

        public int Samples => hasPrevious ? positionSteps.Count + 1 : 0;

        public void Sample(Vector3 position, Quaternion rotation)
        {
            if (!hasPrevious) { previousPosition = position; previousRotation = rotation; hasPrevious = true; return; }
            positionSteps.Add(Vector3.Distance(previousPosition, position));
            rotationSteps.Add(Quaternion.Angle(previousRotation, rotation));
            previousPosition = position;
            previousRotation = rotation;
        }

        public IReadOnlyList<string> Findings()
        {
            var findings = new List<string>();
            if (Samples < 4)
            {
                findings.Add("INFO CAMERA_CADENCE_INSUFFICIENT_SAMPLES: fewer than four camera samples cannot establish a median cadence; use this only as a framing probe.");
                return findings;
            }
            AddCadenceFinding(findings, positionSteps, "CAMERA_POSITION_STEP_OUTLIER", "position", "m");
            AddCadenceFinding(findings, rotationSteps, "CAMERA_ROTATION_STEP_OUTLIER", "rotation", "degrees");
            if (findings.Count == 0) findings.Add("PASS No isolated camera-path cadence discontinuity was detected.");
            return findings;
        }

        public void WriteReport(string outputDirectory)
        {
            Directory.CreateDirectory(outputDirectory);
            var report = new System.Text.StringBuilder();
            report.AppendLine("# Camera motion continuity report\n");
            report.AppendLine("Compares every camera step to the median non-zero step in this shot. It intentionally catches isolated transform jumps, not intentional shot speed or a still camera.\n");
            report.AppendLine("| Metric | Value |");
            report.AppendLine("|---|---:|");
            report.AppendFormat(CultureInfo.InvariantCulture, "| Camera samples | {0} |\n", Samples);
            report.AppendFormat(CultureInfo.InvariantCulture, "| Median position step | {0:F5} m |\n", MedianNonZero(positionSteps));
            report.AppendFormat(CultureInfo.InvariantCulture, "| Maximum position step | {0:F5} m |\n", Maximum(positionSteps));
            report.AppendFormat(CultureInfo.InvariantCulture, "| Median rotation step | {0:F3}° |\n", MedianNonZero(rotationSteps));
            report.AppendFormat(CultureInfo.InvariantCulture, "| Maximum rotation step | {0:F3}° |\n", Maximum(rotationSteps));
            report.AppendLine("\n## Findings\n");
            foreach (var finding in Findings()) { report.AppendLine("- " + finding); if (finding.StartsWith("WARNING", StringComparison.Ordinal)) Debug.LogWarning(finding); }
            File.WriteAllText(Path.Combine(outputDirectory, "camera-motion-quality.md"), report.ToString());
        }

        private static void AddCadenceFinding(List<string> findings, List<float> steps, string rule, string label, string unit)
        {
            var median = MedianNonZero(steps);
            var maximum = Maximum(steps);
            // Require both a relative discontinuity and a visible absolute change. This
            // avoids false alarms from numerical noise and still cameras.
            var minimumVisible = label == "position" ? .05f : 2f;
            if (median > 0f && maximum >= minimumVisible && maximum / median > 5f)
                findings.Add(string.Format(CultureInfo.InvariantCulture,
                    "WARNING {0}: maximum {1} step ({2:F3} {3}) is over 5x this shot's median non-zero step ({4:F3} {3}); inspect for a transform jump or unintended hard cut.",
                    rule, label, maximum, unit, median));
        }

        private static float Maximum(List<float> values)
        {
            var maximum = 0f;
            foreach (var value in values) maximum = Mathf.Max(maximum, value);
            return maximum;
        }

        private static float MedianNonZero(List<float> values)
        {
            var nonZero = new List<float>();
            foreach (var value in values) if (value > 0.00001f) nonZero.Add(value);
            if (nonZero.Count == 0) return 0f;
            nonZero.Sort();
            var midpoint = nonZero.Count / 2;
            return nonZero.Count % 2 == 0 ? (nonZero[midpoint - 1] + nonZero[midpoint]) * .5f : nonZero[midpoint];
        }
    }
}
