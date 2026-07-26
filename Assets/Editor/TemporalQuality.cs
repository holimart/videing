using System;
using System.Collections.Generic;
using System.Linq;

namespace Videing.Editor
{
    /// <summary>Shot-local temporal continuity heuristics for sampled rendered frames.</summary>
    public static class TemporalQuality
    {
        /// <summary>
        /// Detects an isolated large image-change burst without imposing a global
        /// speed limit. Continuous fast motion has a similarly high lower quartile;
        /// a one-frame flash/cut does not.
        /// </summary>
        public static bool HasTemporalChangeOutlier(IEnumerable<double> changes)
        {
            if (changes == null) return false;
            var values = changes.Where(value => !double.IsNaN(value) && !double.IsInfinity(value) && value >= 0d).OrderBy(value => value).ToArray();
            if (values.Length < 4) return false;
            var baseline = Math.Max(.003d, values[values.Length / 4]);
            return values[values.Length - 1] > .05d && values[values.Length - 1] > baseline * 6d;
        }
    }
}
