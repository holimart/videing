# Semantic profile authoring

A semantic profile is the shot contract consumed by the render-time critics. It
does not prescribe beauty; it makes a declared visual intention testable and
keeps an exception local to the shot that needs it.

## Choose the contract before rendering

Start from `configs/semantic-profiles/scene-composition.json`, give the copy a
descriptive name, and record the scene/shot it serves. A shot list normally
records framing, camera movement, and blocking; the profile is the
machine-checkable counterpart for a rendered shot.

Use one of these intents:

- **Moving hero:** set a positive `min_focus_screen_path_length` when the
  subject must visibly travel. Pair it with the normal continuity and
  speed-change limits.
- **Static tableau / portrait:** leave `min_focus_screen_path_length` at zero.
  Do not weaken unrelated continuity, visibility, or context rules merely
  because the shot is still.
- **Intentional close-up:** use a named profile with a suitable
  `max_focus_coverage` and a written rationale. Do not change the generic
  profile for one close frame.
- **Intentional edge tension or exit:** use a named profile with the relevant
  action-safe/absence exception and record the edit or story reason.
- **Deliberate impact or speed ramp:** set
  `max_focus_centroid_step_change` to zero only when the discontinuity is
  explicitly designed; otherwise retain the generic spacing diagnostic.

## Required review evidence

Keep the selected profile beside the render report, sampled RGB frames,
semantic masks, and repair plan. A reviewer should be able to answer: what is
the focus; should it move; how much context is required; which departures are
intentional; and which warning would prove that the declaration failed.

This mirrors pre-production shot planning: a shot list captures camera movement
and blocking rather than leaving them implicit. [Shot-list fields](https://openbooks.fitchburgstate.edu/preproduction/chapter/the-shot-list/), [virtual-production previs](https://www.unrealengine.com/explainers/virtual-production/what-is-virtual-production?lang=en).
