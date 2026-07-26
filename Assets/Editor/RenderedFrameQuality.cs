using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using UnityEngine;

namespace Videing.Editor
{
    /// <summary>
    /// Reusable, deterministic diagnostics for arbitrary Unity image sequences.
    /// It measures the exact pixels rendered by a camera; it has no scene or asset dependency.
    /// </summary>
    public sealed class RenderedFrameQuality
    {
        private const int HistogramBins = 32;
        private const int TileColumns = 12;
        private const int TileRows = 7;
        private readonly Color background;
        private readonly int width;
        private readonly int height;
        private readonly double maximumBackgroundFraction;
        private readonly double maximumSideWeightImbalance;
        private readonly string backgroundAllowanceRationale;
        private readonly List<string> rows = new List<string>();
        private readonly List<double> temporalChanges = new List<double>();
        private Color32[] previous;
        private double backgroundTotal, entropyTotal, contrastTotal, edgeTotal, texturedTileTotal;
        private double lowClipTotal, highClipTotal, temporalTotal, redTotal, greenTotal, blueTotal, sideWeightImbalanceTotal;
        private int temporalFrames, frames;

        /// <param name="maximumBackgroundFraction">Maximum sampled camera-clear-colour coverage before warning. Keep the default for enclosed/hero shots; an exterior or abstract shot may use a higher value only when its scene also declares an explicit VideoShotContract.</param>
        public RenderedFrameQuality(Color background, int width, int height, double maximumBackgroundFraction = .30d, string backgroundAllowanceRationale = null, double maximumSideWeightImbalance = 0d)
        {
            if (width < 1 || height < 1) throw new ArgumentOutOfRangeException("Rendered dimensions must be positive.");
            if (maximumBackgroundFraction < 0d || maximumBackgroundFraction > 1d) throw new ArgumentOutOfRangeException(nameof(maximumBackgroundFraction), "Background allowance must be between zero and one.");
            if (maximumSideWeightImbalance < 0d || maximumSideWeightImbalance > 1d) throw new ArgumentOutOfRangeException(nameof(maximumSideWeightImbalance), "Side-weight imbalance allowance must be between zero and one.");
            this.background = background;
            this.width = width;
            this.height = height;
            this.maximumBackgroundFraction = maximumBackgroundFraction;
            this.maximumSideWeightImbalance = maximumSideWeightImbalance;
            this.backgroundAllowanceRationale = backgroundAllowanceRationale;
            rows.Add("frame,background_fraction,luminance_mean,luminance_stddev,entropy_bits,edge_fraction,textured_tile_fraction,foreground_black_clip,foreground_white_clip,side_weight_imbalance,temporal_mean_absolute_difference");
        }

        public int FrameCount => frames;

        public void Sample(int frame, Color32[] image)
        {
            if (image == null || image.Length != width * height)
                throw new ArgumentException("Pixel array must exactly match the configured rendered dimensions.", nameof(image));
            const int stride = 4;
            var histogram = new int[HistogramBins];
            var tileSum = new double[TileColumns * TileRows];
            var tileSumSquared = new double[TileColumns * TileRows];
            var tileCount = new int[TileColumns * TileRows];
            var samples = 0; var backgroundSamples = 0; var foregroundSamples = 0;
            var lowClip = 0; var highClip = 0; var edgeSamples = 0; var edges = 0;
            double luminanceSum = 0, luminanceSquaredSum = 0, redSum = 0, greenSum = 0, blueSum = 0, temporalDifference = 0, leftWeight = 0, rightWeight = 0;
            var temporalSamples = 0;
            for (var y = 0; y < height; y += stride)
            for (var x = 0; x < width; x += stride)
            {
                var index = y * width + x;
                var pixel = image[index]; var luminance = Luminance(pixel); var isBackground = IsBackground(pixel);
                samples++; luminanceSum += luminance; luminanceSquaredSum += luminance * luminance;
                redSum += pixel.r / 255d; greenSum += pixel.g / 255d; blueSum += pixel.b / 255d;
                histogram[Mathf.Clamp((int)(luminance * HistogramBins), 0, HistogramBins - 1)]++;
                if (isBackground) backgroundSamples++;
                else { foregroundSamples++; if (x < width / 2) leftWeight += luminance; else rightWeight += luminance; if (luminance < .02f) lowClip++; if (luminance > .98f) highClip++; }
                var tile = Mathf.Min(TileRows - 1, y * TileRows / height) * TileColumns + Mathf.Min(TileColumns - 1, x * TileColumns / width);
                tileSum[tile] += luminance; tileSumSquared[tile] += luminance * luminance; tileCount[tile]++;
                if (x + stride < width && y + stride < height)
                {
                    var horizontal = Mathf.Abs(luminance - Luminance(image[index + stride]));
                    var vertical = Mathf.Abs(luminance - Luminance(image[index + stride * width]));
                    edgeSamples++; if (horizontal + vertical > .16f) edges++;
                }
                if (previous != null) { temporalDifference += Mathf.Abs(luminance - Luminance(previous[index])); temporalSamples++; }
            }
            var texturedTiles = 0; var populatedTiles = 0;
            for (var tile = 0; tile < tileCount.Length; tile++)
            {
                if (tileCount[tile] == 0) continue;
                populatedTiles++;
                var mean = tileSum[tile] / tileCount[tile];
                if (Math.Max(0d, tileSumSquared[tile] / tileCount[tile] - mean * mean) >= .0025d) texturedTiles++;
            }
            var meanLuminance = luminanceSum / samples;
            var standardDeviation = Math.Sqrt(Math.Max(0d, luminanceSquaredSum / samples - meanLuminance * meanLuminance));
            double entropy = 0;
            foreach (var count in histogram) if (count != 0) { var probability = count / (double)samples; entropy -= probability * Math.Log(probability, 2d); }
            var backgroundFraction = backgroundSamples / (double)samples;
            var edgeFraction = edges / (double)Math.Max(1, edgeSamples);
            var texturedTileFraction = texturedTiles / (double)Math.Max(1, populatedTiles);
            var foregroundBlackClip = lowClip / (double)Math.Max(1, foregroundSamples);
            var foregroundWhiteClip = highClip / (double)Math.Max(1, foregroundSamples);
            var temporal = temporalSamples == 0 ? 0d : temporalDifference / temporalSamples;
            var sideWeightImbalance = (leftWeight + rightWeight) <= 0d ? 0d : Math.Abs(leftWeight - rightWeight) / (leftWeight + rightWeight);
            rows.Add(string.Format(CultureInfo.InvariantCulture, "{0},{1:F6},{2:F6},{3:F6},{4:F6},{5:F6},{6:F6},{7:F6},{8:F6},{9:F6},{10:F6}", frame, backgroundFraction, meanLuminance, standardDeviation, entropy, edgeFraction, texturedTileFraction, foregroundBlackClip, foregroundWhiteClip, sideWeightImbalance, temporal));
            backgroundTotal += backgroundFraction; entropyTotal += entropy; contrastTotal += standardDeviation; edgeTotal += edgeFraction; texturedTileTotal += texturedTileFraction;
            lowClipTotal += foregroundBlackClip; highClipTotal += foregroundWhiteClip; redTotal += redSum / samples; greenTotal += greenSum / samples; blueTotal += blueSum / samples;
            sideWeightImbalanceTotal += sideWeightImbalance;
            if (temporalSamples > 0) { temporalTotal += temporal; temporalFrames++; temporalChanges.Add(temporal); }
            frames++; previous = (Color32[])image.Clone();
        }

        public IReadOnlyList<string> Findings()
        {
            var result = new List<string>();
            if (frames == 0) { result.Add("WARNING NO_RENDERED_FRAMES: no pixel data was sampled."); return result; }
            if (backgroundTotal / frames > maximumBackgroundFraction) result.Add(string.Format(CultureInfo.InvariantCulture, "WARNING BACKGROUND_PIXEL_COVERAGE_HIGH: more than {0:P0} of sampled pixels match the camera background; tighten framing or close the set.", maximumBackgroundFraction));
            if (CompositionQuality.HasExtremeSideWeightImbalance(sideWeightImbalanceTotal / frames, 0d, maximumSideWeightImbalance)) result.Add(string.Format(CultureInfo.InvariantCulture, "WARNING FRAME_VISUAL_WEIGHT_SIDE_IMBALANCE_HIGH: average foreground luminance weight is concentrated on one side of the frame above the authored {0:P0} limit; rebalance staging or declare intentional asymmetry.", maximumSideWeightImbalance));
            if (texturedTileTotal / frames < .12d && edgeTotal / frames < .02d) result.Add("WARNING TEXTURE_DETAIL_PROXY_LOW: both local luminance variation and edge coverage are very low; inspect for broad untextured/stretched surfaces.");
            if (lowClipTotal / frames > .45d || highClipTotal / frames > .20d) result.Add("WARNING FOREGROUND_EXPOSURE_CLIPPING_HIGH: a large share of non-background pixels is clipped near black or white.");
            if (temporalFrames > 0 && temporalTotal / temporalFrames < .0005d) result.Add("WARNING TEMPORAL_CHANGE_NEAR_ZERO: rendered frames are nearly identical; verify animation and capture progression.");
            if (TemporalQuality.HasTemporalChangeOutlier(temporalChanges)) result.Add("WARNING TEMPORAL_CHANGE_OUTLIER: one or two adjacent frame transitions change far more than this shot's usual cadence; inspect for a flash, render-state reset, or unintended cut.");
            if (ColorQuality.HasExtremeChannelDeficit(redTotal / frames, greenTotal / frames, blueTotal / frames)) result.Add("WARNING COLOR_CHANNEL_DEFICIT_EXTREME: one average RGB channel is under 20% of the strongest; inspect for an unintended color cast or overpowered colored light.");
            if (result.Count == 0) result.Add("PASS No deterministic rendered-frame quality threshold was exceeded.");
            return result;
        }

        public void WriteReports(string outputDirectory)
        {
            Directory.CreateDirectory(outputDirectory);
            File.WriteAllLines(Path.Combine(outputDirectory, "render-frame-quality.csv"), rows);
            var average = Math.Max(1, frames);
            var report = new System.Text.StringBuilder();
            report.AppendLine("# Rendered-frame quality report\n");
            report.AppendLine("This is a deterministic sampled-pixel report (every fourth pixel). It is an advisory composition/texture diagnostic, not a natural-image aesthetic score.\n");
            report.AppendLine("| Metric | Average |\n|---|---:|");
            report.AppendFormat(CultureInfo.InvariantCulture, "| Camera-background fraction | {0:P2} |\n", backgroundTotal / average);
            report.AppendFormat(CultureInfo.InvariantCulture, "| Background warning limit | {0:P0} |\n", maximumBackgroundFraction);
            report.AppendFormat(CultureInfo.InvariantCulture, "| Side visual-weight imbalance | {0:P2} (limit {1}) |\n", sideWeightImbalanceTotal / average, maximumSideWeightImbalance <= 0d ? "disabled" : maximumSideWeightImbalance.ToString("P0", CultureInfo.InvariantCulture));
            if (!string.IsNullOrWhiteSpace(backgroundAllowanceRationale)) report.AppendLine("| Declared background role | " + backgroundAllowanceRationale + " |");
            report.AppendFormat(CultureInfo.InvariantCulture, "| Luminance standard deviation | {0:F4} |\n", contrastTotal / average);
            report.AppendFormat(CultureInfo.InvariantCulture, "| Luminance histogram entropy (bits) | {0:F3} |\n", entropyTotal / average);
            report.AppendFormat(CultureInfo.InvariantCulture, "| Edge fraction | {0:P2} |\n", edgeTotal / average);
            report.AppendFormat(CultureInfo.InvariantCulture, "| Locally detailed tiles | {0:P2} |\n", texturedTileTotal / average);
            report.AppendFormat(CultureInfo.InvariantCulture, "| Foreground black clip | {0:P2} |\n", lowClipTotal / average);
            report.AppendFormat(CultureInfo.InvariantCulture, "| Foreground white clip | {0:P2} |\n", highClipTotal / average);
            report.AppendFormat(CultureInfo.InvariantCulture, "| Frame-to-frame luminance change | {0:F5} |\n", temporalFrames == 0 ? 0d : temporalTotal / temporalFrames);
            report.AppendFormat(CultureInfo.InvariantCulture, "| Mean RGB | {0:F3}, {1:F3}, {2:F3} |\n", redTotal / average, greenTotal / average, blueTotal / average);
            report.AppendLine("\n## Findings\n");
            foreach (var finding in Findings()) { report.AppendLine("- " + finding); if (finding.StartsWith("WARNING", StringComparison.Ordinal)) Debug.LogWarning(finding); }
            File.WriteAllText(Path.Combine(outputDirectory, "render-frame-quality.md"), report.ToString());
        }

        private bool IsBackground(Color32 pixel)
        {
            var red = pixel.r / 255f - background.r; var green = pixel.g / 255f - background.g; var blue = pixel.b / 255f - background.b;
            return red * red + green * green + blue * blue < .004f;
        }
        private static float Luminance(Color32 pixel) => (.2126f * pixel.r + .7152f * pixel.g + .0722f * pixel.b) / 255f;
    }
}
