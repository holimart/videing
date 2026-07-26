# Visual structural audit loop

Every Spider King walkthrough render now writes a visual audit beside its frames:

```text
$RENDER_DRAFT_ROOT/spider-castle-walkthrough/frames/visual-audit/
├── hero.png
├── hero-semantic-mask.png
├── top-plan.png
├── front-elevation.png
├── hero-contact.png
└── visual-audit.md
```

`visual-audit.md` contains deterministic luminance ASCII for each rendered view, a camera-space semantic ID mask, and a semantic top-down plan (`S` subject, `C` chair, `T` table, `W` wall/tower, `#` other geometry). `hero-semantic-mask.png` uses exact unlit colours (red subject, cyan chair, green table, yellow wall/tower, purple other geometry; black is background) and reports visible-pixel fractions. The generic `SemanticMaskQuality` rule flags hero coverage below 1% and a shot with no non-hero context; both thresholds have independent self-tests. It therefore reflects actual hero-camera occlusion/framing rather than hierarchy bounds. The PNGs remain the source of truth: ASCII is a compact structural cue, not a substitute for pixels.

## Required repeatable review

1. Run `./docker/render-spider-castle-walkthrough.sh`.
2. Inspect the labelled PNG probes, `hero-semantic-mask.png`, and the semantic plan; `hero-contact.png` is the mandatory close evidence for grounding/orientation. Treat `SUBJECT_VISIBLE_COVERAGE_LOW` or `SEMANTIC_FOREGROUND_EMPTY` as actionable framing/closure findings. An LLM review is advisory and must identify named objects/rule IDs, never directly edit the scene.
3. Read `frames/unity-preflight.md` and `frames/render-frame-quality.md`. Repair deterministic findings in the generator.
4. Regenerate, rerender the audit, and repeat. Stop only when the deterministic preflight is clean and the visual reviewer has no actionable, named concern.

For a fast validation of generator, camera, and mask changes before the full 120-frame capture, run `./docker/audit-spider-castle-walkthrough.sh`. It writes an isolated audit output and exits before video-frame rendering.

The current automatic repair/lint side of the loop covers camera/mesh/material health, room-relative scale, orientation, floor contact, room containment, overlap, contact-graph connectivity, hero-to-chair/wall composition, sampled rendered-frame coverage/detail/exposure/motion metrics, and an occlusion-aware hero semantic mask. Planned additions are wall penetration and path-clearance capsules. These remain explicitly planned rather than silently claimed as checks.

The walkthrough extends the same mask renderer to sampled video frames in `frames/semantic-video/`. Its report catches the subject leaving/being hidden from the shot and a camera that sees too little identified geometry. The profile-driven temporal report also verifies that the visible focus silhouette stays within its action-safe inset at every sampled frame; this protects against accidental edge-cropping while still allowing a production to declare a different framing profile. These stable class fractions are designed to become direct comparison features once a reference photo receives compatible segmentation labels.

## Why fixed probes

The audit uses a copied, disabled camera with a fixed `RenderTexture`, calls `Camera.Render`, then copies the GPU output with `Texture2D.ReadPixels`. This is deterministic in batch mode and avoids asynchronous thumbnail APIs. [Unity Camera target texture](https://docs.unity3d.com/6000.0/ScriptReference/Camera-targetTexture.html), [Unity ReadPixels](https://docs.unity3d.com/6000.0/ScriptReference/Texture2D.ReadPixels.html)

World-space renderer bounds are combined into a scene envelope for the top/front/side probes and semantic plan. [Unity Renderer bounds](https://docs.unity3d.com/6000.0/ScriptReference/Renderer.html), [Unity Bounds](https://docs.unity3d.com/ScriptReference/Bounds.html)

For future camera framing gates, Unity provides frustum-plane tests through `GeometryUtility.CalculateFrustumPlanes` and `TestPlanesAABB`; these are conservative tests and should be combined with pixel probes. [Unity frustum bounds test](https://docs.unity3d.com/ScriptReference/GeometryUtility.TestPlanesAABB.html)
