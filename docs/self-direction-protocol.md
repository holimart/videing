# Self-direction protocol

Use this protocol to make the long-running improvement goal generate useful new work rather than repeat the latest scene fix.

## Required rotation

Every cycle must choose one primary stream, then record the next stream to avoid overfitting:

1. **New scenes:** add a model-first scene or shot type that is materially different from the spider walkthrough (establishing shot, prop insert, exterior, dialogue staging, product shot).
2. **Verification:** add or improve a deterministic invariant, regression test, render report, delivery check, or cross-scene test.
3. **Deep research:** search primary Unity documentation, papers, or asset licenses; translate one lesson into a falsifiable check or guide.
4. **Adversarial critique:** try to disprove acceptance—deliberately examine backgrounds, occlusion, size, texture density, clipping, continuity, missing frames, hierarchy/rig evidence, and second-scene generality.

Never accept a render merely because it is playable. Every delivery needs a declared contract, a reproducible command, and evidence that a plausible failure was checked.

## Candidate score

Score each proposed direction 0–3 for evidence, genericity, verifiability, impact, and cost. Choose the highest score, breaking ties in favour of a category not used recently and a non-spider scene.

| Candidate source | Required output |
|---|---|
| Render or lint failure | repair hypothesis plus rerender comparison |
| Web/paper lesson | source link, deterministic translation, test/report |
| Human/LLM critique | concrete falsifiable claim, not a taste-only verdict |
| New asset/scene idea | license/provenance, model-first scene, cross-scene test |

## Adversarial review questions

- Could a partial PNG sequence become a valid-looking MP4?
- Could the camera pass frame zero but collide, clip, or lose the subject later?
- Could model scale, texture mapping, or contact look plausible in one view but fail in another?
- Does every claimed animation move the real imported bones, not only the root object?
- Does this rule work for a second scene with a different subject contract?

## Scene-richness critic

Scene richness is a structured critique of whether a shot has enough intentional visual layers to read as a place, not simply enough polygons. It is advisory until a profile declares hard thresholds. Review in priority order:

1. **Readability and story (P0):** Is the subject/shot purpose clear, grounded, safely framed, and visibly connected to its environment? Fix clipping, isolation, empty background, scale, and contact failures first.
2. **Architectural closure (P1):** Does the frame show a coherent floor/walls/ceiling-or-sky relationship, depth layers, and a believable path through space? Check multiple views, not only the hero frame.
3. **Material and lighting variety (P1):** Do large visible surfaces have appropriate mapped detail, reasonable texel density, and subject/background separation? Avoid using random colour as a substitute for material identity.
4. **Set dressing and hierarchy (P2):** Are imported props arranged into a readable foreground/middle/background hierarchy, with negative space serving the camera rather than accidental emptiness?
5. **Motion and life (P2):** Do character, camera, lights, or secondary elements add intentional temporal change without flicker, frozen motion, or misleading root-only animation?
6. **Polish (P3):** Only after higher priorities pass, consider palette cohesion, atmospheric detail, accents, and optional visual novelty.

For each richness finding, record: `layer`, `priority`, `evidence view/frame`, `specific deficit`, `smallest model-first repair`, and `verification signal`. An LLM may propose the finding from contact sheets/ASCII/semantic evidence, but it must not accept its own repair; deterministic gates and a fresh rendered review remain required.

## Cycle record

Append to `docs/handoff.md` after each accepted cycle:

```text
Direction / stream:
Hypothesis:
Evidence and source:
Change and command:
Adversarial check:
Result and metrics:
Next-ranked direction:
```
