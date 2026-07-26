namespace Videing.Editor
{
    /// <summary>Pure visual-evidence thresholds shared by still and video semantic-mask audits.</summary>
    public static class SemanticMaskQuality
    {
        public const double MinimumSubjectCoverage = 0.01d;

        public static bool SubjectCoverageTooLow(double subjectFraction) => subjectFraction < MinimumSubjectCoverage;

        public static bool SubjectCoverageTooHigh(double subjectFraction, double maximumFraction) =>
            maximumFraction > 0d && subjectFraction > maximumFraction;

        public static bool ForegroundContextEmpty(double chairFraction, double tableFraction, double wallFraction, double otherFraction) =>
            chairFraction + tableFraction + wallFraction + otherFraction <= 0d;
    }
}
