# Semantic delivery promotion

This is the reusable evidence ladder for any generated Unity shot.  It treats a
render as previsualization: a cheap, reviewable test of blocking, framing,
lighting, and motion before a delivery is accepted.  It is deliberately not an
automatic "looks good" score.

## Promotion ladder

1. **Declare the shot.** Add a `VideoSubject`/`VideoShotContract` and select a
   semantic profile.  State the hero, intended screen direction, expected shot
   scale, and any intentional exception (for example, an extreme close-up).
2. **Prove the scene is renderable.** Run `./docker/lint-unity-project.sh` and
   repair factual errors first: invisible layers, invalid bounds, unsupported
   materials, unreachable direct light, missing shadows, bad scale, or isolated
   geometry.
3. **Inspect a one-frame probe.** Review its RGB frame, semantic mask, and
   structural/ASCII audit from at least the delivery camera and one contrasting
   view.  Repair composition, room connectivity, and accidental background
   exposure in the scene, not by weakening an unrelated threshold.
4. **Capture a short temporal probe.** Use multiple ordered frames (five is a
   useful minimum for motion review).  A single beauty frame cannot prove that
   the hero remains readable or that camera motion is continuous.
5. **Run the semantic-video gate.** For sampled semantic masks, use:

   ```bash
   python3 scripts/analyze-semantic-video.py MASK_DIRECTORY REPORT_DIRECTORY \
     --profile configs/semantic-profiles/scene-composition.json
   ```

   Resolve profile warnings such as `FOCUS_COVERAGE_DOMINANT`,
   `FOCUS_CONTEXT_COVERAGE_LOW`, `FOCUS_ABSENT_FRACTION_HIGH`,
   `FOCUS_SCREEN_DIRECTION_REVERSALS_HIGH`, and
   `FOCUS_CONTEXT_CLASS_DIVERSITY_LOW`.  These are evidence prompts, not proof
   that every intentional stylistic choice is a defect.
6. **Promote with provenance.** Keep the scene revision, profile, lint report,
   RGB and semantic samples, structural audit, and encoded-video verification
   together.  A delivery is promotable only when its chosen profile passes, or
   a documented shot-specific profile records a deliberate exception and its
   rationale.

   Create and validate the review packet before handoff, so a later critic or
   delivery reviewer sees the exact hashed evidence that was reviewed.

## Repair loop

Change one cause at a time, re-run the smallest relevant probe, then re-run the
full ladder.  Typical causes are camera placement, object scale/orientation,
layer masks, light range, material assignment, animation timing, or semantic
class coverage.  Do not hide a defect by globally relaxing a limit: use a
named, versioned shot profile only when the visual intention truly differs.

An RGB/LLM review remains a separate critic.  Semantic masks make occupancy and
continuity measurable; they cannot judge whether an asset choice, palette, or
story beat is appealing.  Record both kinds of review before a long render.

## Why this is the default

Previsualization is used to establish visual direction before expensive
production, and virtual-camera moves are practical starting points for blocking
and later adjustment.  This repository turns that practice into deterministic
scene and render evidence rather than relying on memory or a single screenshot.

Sources: [Autodesk on previs](https://www.autodesk.com/solutions/previsualization-software), [Unreal Engine virtual-production overview](https://www.unrealengine.com/explainers/virtual-production/what-is-virtual-production?lang=en).
