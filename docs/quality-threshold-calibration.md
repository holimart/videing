# Quality-threshold calibration

Deterministic lints are useful only when their limits remain explainable across
different scenes. Calibrate a generic limit from reviewed evidence; do not tune
it to make one render pass.

## Evidence set

For each candidate threshold, retain:

1. At least two accepted captures from materially different scene classes
   (for example, interior traversal and exterior establishing shot).
2. At least one intentionally broken fixture that should fail for that exact
   reason, not an adjacent rule.
3. The profile, sampled frames/masks, generated report, repair plan, and the
   reviewer decision for every example.

Compare ranges rather than a single average. If accepted and rejected examples
overlap, the metric is insufficient by itself: refine its definition, make it
profile-local, or retain it as advisory.

## Change procedure

1. State the visual claim and the scene-independent measurement.
2. Run the accepted and failure corpus with the proposed limit.
3. Change one limit or one measurement at a time.
4. Preserve a named local profile for intentional deviations.
5. Update the fixture, documentation, and handoff record in the same change.
6. Promote only after the evidence is reproducible and a reviewer can explain
   both a pass and a failure.

This makes the repository an evidence-driven previs system: virtual production
uses previs to support iterative decisions, while shot/VFX turnover depends on
keeping references, metadata, and notes with the result. [Virtual-production
previs overview](https://www.unrealengine.com/explainers/virtual-production/what-is-virtual-production?lang=en),
[VFX turnover guidance](https://fsufilmhandbook.com/turnover-to-vfx/).
