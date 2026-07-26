namespace Videing.Editor
{
    /// <summary>Small, explainable composition predicates for rendered-frame diagnostics.</summary>
    public static class CompositionQuality
    {
        /// <summary>
        /// Returns true when one side owns more visual luminance weight than the
        /// configured normalized imbalance. A zero threshold explicitly disables
        /// this advisory: asymmetry is often a deliberate storytelling choice.
        /// </summary>
        public static bool HasExtremeSideWeightImbalance(double leftWeight, double rightWeight, double maximumImbalance)
        {
            if (maximumImbalance <= 0d) return false;
            var total = leftWeight + rightWeight;
            return total > 0d && System.Math.Abs(leftWeight - rightWeight) / total > maximumImbalance;
        }
    }
}
