# First-class capability inventory

## Reference evidence

- Local image/video intake, reproducible frame extraction, SHA-256 provenance, and reviewed CC0/Commons fixtures.
- Open-vocabulary object proposals: Grounding DINO and OWLv2, configurable aliases/templates, agreement/consensus reports, and review overlays.
- Promptable semantic segmentation: SAM2 image/video propagation, explicit prompt finalization, review validation, and detector/mask evidence audits.
- Local depth: Depth Anything V2 and Video Depth Anything, source/checkpoint provenance, independent-model agreement, and conservative source-match gating.

## Critics and post-processing

- Semantic image/video comparison: class IoU, focus framing/area/boundary, relations, timing, visibility, motion, acceleration, and cuts.
- Appearance, class-conditioned material contrast, structural RGB/edges, local DINOv2 perceptual features, and shot-boundary detection.
- Relative-depth rank/order, semantic class front/back relationships, discontinuity-edge F1, temporal agreement, and polarity stability.
- Generic repair directives, cross-frame candidate aggregation, and iteration accept/reject scoring that includes semantic, appearance, structure, depth, and optional model-trust evidence.
- Optional local Qwen2.5-VL dailies critic: bounded two-frame packets with source SHA-256 provenance, strict JSON/evidence/frame-ID validation, and module-specific posture, spatial-plausibility, and cinematic-finish review tasks. Qwen is review-only and cannot create repair directives without deterministic or independently reviewed corroboration.

## Renderer scenes and linting

- Model-first castle feast, spider walkthrough, feast regression, fairytale market, throne-room, and general scene-generation fixtures.
- Unity preflight/render linting for missing scripts, hierarchy integrity, import scale, floor contact, overlap, room containment, camera/frustum/depth range, orientation, lighting, material, cadence, and rendered semantic/depth quality.
- Explicit `SceneSemanticLabel` categories now drive semantic ID export for `food`, `drink`, `plate`, and `cutlery`, and support-linked props receive generic containment/resting/burial linting. The next extension is a profile-loaded palette and arbitrary category registry rather than adding fixed categories.

## Rich-prop adversarial target suite

- `dining-tabletop-rich-props.example.json`: table, food, drink, plate, cutlery, and generic tabletop relations.
- CC0 breakfast-table reference: detector stress case. OWLv2 found all declared classes; Grounding DINO missed the broad table and consensus correctly produced no automatic SAM2 prompts. Treat this as a review-required negative-consensus fixture.
- Recommended secondary target: prepared restaurant interior (multi-table spatial/layout stress), documented in task provenance.

## Operating rules

- Detector proposals and model agreement are evidence only; do not create canonical masks or mutate scenes without explicit reviewed prompts/directives.
- Prefer explicit semantic labels/components and profile data over scene-name or asset-name special cases.
- Run relevant unit tests, `git diff --check`, and a small real render/model smoke test whenever changing an end-to-end path.

## Expert-review hardening backlog

### P0 — required before claiming arbitrary-scene delivery

- Replace the current fixed Unity semantic palette with a profile-loaded taxonomy: categories, deterministic IDs, semantic roles (for example `floor_support`, `solid_obstacle`, `hanging`), and a manifest of unlabeled/unknown renderers. The current explicit rich-prop IDs are an interoperability bridge, not an arbitrary taxonomy.
- Make dense-reference evidence instance-aware end to end. Detector outputs must retain top-K/NMS instances with stable IDs; consensus must match instances per class; SAM2 must retain per-instance masks/tracks while composing class masks; critics must measure count, instance IoU, and centroid errors.
- Require reviewed, provenance-bound semantic mask/video evidence by default before reference-derived directives can steer a scene. An explicit audited override may remain for diagnosis only.

### P1 — delivery-quality safeguards

- Gate iteration acceptance per class, relation, worst frame, and metric/provenance coverage, not only an aggregate score plus focus-IoU veto. Missing declared classes/relations must be reported as unrepresented/unobservable rather than silently omitted.
- Add declarative 2D/3D relation predicates: support contact, containment/overlap, above/below, and compatible support categories. The current generic support lint checks a declared 3D link but does not yet validate profile-defined relation types.
- Use a generic capture plan for every scene/generator: sample every active delivery camera, camera path, moving object sweep, semantic/depth coverage, occlusion, and temporal stability. The spider walkthrough is currently the only full semantic/depth video sampler.
- Make detector provenance content-addressed (source dimensions/SHA, model config/weight hashes, package versions) and require ensemble traces when consensus is requested.

### P2 — robustness and usability

- Add render-type-aware semantic replacement for alpha-cutout, transparent, double-sided, terrain, skinned, and particle renderers; emit a review finding for unsupported visibility modes.
- Add a promotion gate that distinguishes a successfully written render from a deliverable render, with configured blocking codes/budgets and a PASS/FAIL manifest.
- Detect incompatible aggregated repair directives and preserve critic confidence/provenance instead of blindly median-merging controls.
- Maintain an inventory-driven scene × profile × lint × semantic-palette × short-render smoke matrix, including the dense tabletop and restaurant fixtures.
