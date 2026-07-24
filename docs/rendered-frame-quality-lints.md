# Rendered-frame quality metrics

The headless Spider King render calculates inexpensive, deterministic pixel statistics while each PNG is already present in memory. Results are saved beside the frames:

```text
render-frame-quality.md     human-readable averages and findings
render-frame-quality.csv    one stable row per frame for CI or plotting
semantic-video/semantic-video-quality.md   sampled semantic visibility findings
semantic-video/semantic-video-quality.csv  stable semantic fractions per sampled frame
semantic-video/semantic_*.png              camera-space ID masks for visual review
```

The current measurements are deliberately simple and explainable.

## Semantic video evidence

Every 15 frames (plus the first and final frame), the walkthrough also renders a low-resolution semantic ID mask using the same active camera. The masks use fixed colours: red subject, cyan chair, green table, yellow wall/tower, purple other geometry, and black background. This is intentionally independent of lighting, materials, and texture variation.

The semantic CSV records subject fraction, identified-scene fraction, and changed ID pixels between adjacent samples. The report warns when the subject occupies less than 1% of a sampled frame or all identified geometry occupies less than 10%. This makes loss of the hero, a camera escaping the set, and severe occlusion concrete repair targets. It does not claim semantic labels for arbitrary reference photos; use those masks as a target distribution when a reference-image segmentation model is integrated.

| Measurement | What it helps reveal | Automatic advisory threshold |
|---|---|---|
| Camera-background fraction | empty/unclosed set, framing that looks out of the room | More than 30% sampled background pixels |
| Luminance mean and standard deviation | unintentionally flat or unusably low-contrast capture | reported; interpreted with the other metrics |
| 32-bin luminance entropy | collapsed tonal palette/banding proxy | reported; not a standalone failure |
| Edge fraction | very broad featureless areas, missing model detail | combined with detailed-tile fraction |
| Locally detailed tile fraction | undertextured or excessively stretched-looking surfaces | under 12% *and* edge fraction under 2% |
| Foreground near-black/near-white clip | lost detail due to exposure/light/material errors | black over 45% or white over 20% of non-background samples |
| Frame-to-frame luminance MAD | a frozen capture or failed animation progression | below 0.0005 over a multi-frame shot |

These are rendering diagnostics, not artistic constraints. A silhouette, intentional fog, a night shot, or a deliberately graphic flat-color asset can legitimately trigger an advisory. Fix a warning by inspecting its named metric and frames, then adjust the scene, material/UV tiling, camera, lighting, or declared shot profile—never by suppressing the number.

The scene preflight complements these pixels with a geometry-aware hero-frame check: project the subject bounds through the MainCamera, then warn if it is behind the camera, grazes the viewport edge, is implausibly small for a character-focused shot, or approaches either clip plane. This implements a basic screen-clearance invariant rather than pretending that a rule of thirds is universally correct.

## Repair sequence

1. Read the Markdown summary, then locate outlier frames in the CSV.
2. For high background coverage, tighten the camera framing, add/close architectural surfaces, or deliberately render a sky/backdrop. Do not treat raw black pixels as geometry.
3. For low detail proxies, first inspect material assignment and texture repeat span with the scene preflight. Then inspect UVs, texture resolution, mip settings, lighting and camera distance.
4. For clipping, check light intensity, tone mapping/exposure, material albedo/emission and the camera clear mode. The statistic intentionally excludes camera-background pixels.
5. For near-zero temporal change, verify the shot loop advances both its character and animation before re-encoding the image sequence.

## Why this deliberately avoids a single "beauty score"

Classical no-reference image-quality metrics such as BRISQUE model natural-scene statistics. They are useful optional research baselines, but a colorful stylized Unity scene deliberately violates many natural-image assumptions, so they should not be a blocking render gate without calibration on approved project frames. The project therefore starts with transparent moments, histogram, gradient and temporal measurements that can be reproduced in every Docker render.

The broader technique is grounded in natural-scene-statistics IQA research, but the implementation is a purpose-built game-render diagnostic rather than a claim of perceptual quality: [BRISQUE paper](https://live.ece.utexas.edu/research/quality/brisque_journal.pdf), [BIQ resource and paper index](https://medialab.sjtu.edu.cn/publication/song-2014-biq/).

Unity makes this inexpensive because the generator renders into a target texture and reads that exact GPU output before encoding the PNG. [Camera target texture](https://docs.unity3d.com/6000.0/ScriptReference/Camera-targetTexture.html), [Texture2D.ReadPixels](https://docs.unity3d.com/6000.0/ScriptReference/Texture2D.ReadPixels.html).

Unity defines the camera frustum through its clip planes and field of view; composition guidance also emphasizes maintaining clearance for key elements rather than awkward edge crops. [Unity Camera manual](https://docs.unity3d.com/kr/2018.3/Manual/class-Camera.html), [Marmoset cinematic presentation guide](https://marmoset.co/posts/cinematic-presentation-for-3d-art-in-marmoset-toolbag/).
