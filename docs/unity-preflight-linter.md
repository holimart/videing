# Deterministic Unity preflight linter

Run the full model-and-scene preflight before committing a scene generator or accepting a render:

```bash
./docker/lint-unity-project.sh
```

It synchronizes repository-owned editor code into the external Unity project, runs the pinned Unity Docker editor, lints every imported scene by default (or the `-lintScene` override), and writes reproducible reports to `$LINT_REPORT_ROOT`:

- `unity-preflight.json` — machine-readable CI artifact.
- `unity-preflight.md` — sorted, human-readable finding list.
- `unity-preflight.log` — Unity batch log.

Exit code zero means there are no **error** findings. Warnings are intentionally non-blocking but must be reviewed before a final render.

## What it validates now

| Area | Errors (block batch) | Warnings / information |
|---|---|---|
| Imported models | Unreadable model, no mesh, empty/zero-bounds mesh, invalid import scale, missing material or shader | Unusual scale, very high vertex count, missing normals/UV0, Read/Write enabled, textureless materials, high-detail model without LODGroup |
| Texture mapping density | — | Invalid tiling, a single main-texture repeat spanning over 8m, or fewer than 64 source texels per world metre |
| Texture sampling | — | Large non-sprite texture used without mipmaps or with Point filtering, which can shimmer/alias under camera motion |
| Standard-shader normal detail | — | Assigned `_BumpMap` without `_NORMALMAP` enabled, causing normal detail to render flat |
| Standard-shader PBR scalars | — | Metallic or smoothness scalar outside the valid `[0,1]` range |
| Scene graph | Missing component/script, invalid transform scale, invalid renderer bounds | Negative scale, very small/large rendered object, furniture that dominates its floor/wall reference |
| Spatial layout | — | Tilted or off-grid furniture, object buried in/floating above floor, object outside room footprint, substantial set-dressing overlap |
| Functional orientation graph | — | Explicit object-to-object facing contracts; inferred chair/bench → table/desk/altar and stairs/ramp → throne/dais/platform/door relationships; label-free end-to-end directional-continuity breaks |
| Character composition | — | Average chair height relative to walls; marked hero size relative to chairs and walls |
| Character contact/orientation | — | Hero tilted, forward axis mismatched to declared travel, buried in/floating above the floor |
| Character camera framing | — | Hero excluded by MainCamera layer mask or layer-cull distance, behind the MainCamera, cropped inside a 3% frame-edge margin, occupying less than 1% of viewport area, excessive empty headroom, or within 5cm of near/far clipping |
| Character path | — | Table or rug intruding into the reserved, hero-width-derived central travel aisle |
| Architectural connection | — | Wall/tower/arch bounds not connected to the named floor footprint |
| Set contact graph | — | A rendered scene node is isolated, or belongs to a component disconnected from the primary geometry component (12cm bounds-gap tolerance) |
| Render camera and light | No enabled camera, no unique `MainCamera`, empty culling mask, invalid clipping planes | Excessive far/near clip ratio, invalid perspective FOV, unsafe sole-camera clear mode; no light/ambient/skybox |
| Shot subject | Subject has no renderer | Moving subject has no declared animation driver, zero-speed animator, subject exceeds configured size, or opted-in direct light/shadow-caster contract fails |
| Procedural motion | — | A component named `Walk`, `Move`, or `Orbit` is undeclared and has no animation metadata |

The checks are deterministic: paths and report rows are sorted; timestamps are the only nondeterministic report field. The tool uses only imported Unity assets and scene data—no AI judgment, no network request, and no mutation of third-party source assets.

## Mark intended moving subjects

Attach `Videing.VideoSubject` to the actual hero/camera-facing model. It limits animation checks to intended shot participants and prevents every static chair or lantern from becoming a false positive.

- `movesDuringShot`: enable for a moving subject.
- `allowScriptedMotion`: only enable when a deterministic generator/runtime script deliberately drives its motion.
- `expectedMaximumSize`: catches unit/scale mistakes for the hero.

Prefer a playable imported Animator or legacy Animation clip. `allowScriptedMotion` is a declared exception, not evidence of skeletal animation. A scene generator can call `VideoSceneLinter.LintOpenScene(outputDirectory)` after it creates temporary shot participants; the Spider King walkthrough does this before it renders frames.

### Texture color-data contract

The preflight warns when a Standard `_BumpMap` texture is not imported as a linear Normal Map (`NORMALMAP_IMPORT_COLORSPACE_INVALID`) or when Standard `_MainTex` is not imported as an sRGB color texture (`ALBEDO_IMPORT_COLORSPACE_INVALID`). Unity documents normal and other data textures as linear, while ordinary non-HDR color textures are sRGB; this check prevents a subtle material-richness failure that can survive basic texture-assignment checks. [Unity TextureImporter sRGB API](https://docs.unity3d.com/ja/current/ScriptReference/TextureImporter-sRGBTexture.html), [Unity texture types](https://docs.unity3d.com/es/2021.1/Manual/TextureTypes.html).

### Subjectless shot contract

An intentionally character-free establishing, environment, abstract, or insert shot must add `VideoShotContract` with a non-empty rationale. Otherwise `SUBJECTLESS_SHOT_UNDECLARED` warns: a missing `VideoSubject` marker is not automatically valid creative intent. Conversely, a scene containing both a `VideoSubject` and a subjectless contract warns with `SHOT_CONTRACT_CONFLICT`; split those shots or remove stale metadata. This records shot purpose in the scene and makes automated regression renders generic rather than implicitly “spider-less.”

## Repair rules

1. Repair every error before rerunning. Do not merely silence a broken mesh, material, camera, or script.
2. For a scale warning, correct units at the source/importer first; do not hide a centimetre-vs-metre conversion through arbitrary nested transform scale. `FURNITURE_DOMINATES_ROOM` compares named chairs/tables/benches/cabinets/bookcases to named floor/ground and wall/tower/arch references, so it catches a visually absurd chair even when it is below the absolute 100m limit.
3. Spatial checks use the largest named `floor`/`ground` renderer as the room coordinate reference. Furniture is expected upright within 8°, aligned to a 90° room grid within 5°, resting on that floor (±8cm below / +25cm above), and within its footprint plus 0.5m. These are scene conventions, so name deliberately tilted, hanging, or exterior objects without furniture keywords.
4. `VideoSubject` adds an explicit character-composition contract: its hero height is checked against average chair height and the tallest named room wall. The Spider King uses 1.1–2.8× chair height and at most 55% of wall height. Change those declared ratios for a giant, miniature, or non-human shot rather than accepting an accidental unit mismatch.
5. `VideoSubject.expectedTravelDirection` makes character orientation testable. The current spider must be upright, face world `+Z`, and rest 2cm above the named floor; its generator computes that contact from actual renderer bounds rather than assuming the source FBX pivot is at its feet.
6. The subject’s full renderer bounds must remain inside the floor footprint. `ARCHITECTURE_DISCONNECTED_FROM_FLOOR` makes the same room-connectivity expectation explicit for walls, towers, and arches; inspect its printed bounds before correcting models with off-centre FBX pivots.
7. For a textureless-material warning, either assign the documented texture set or explicitly accept a flat/stylized material in the asset manifest. It is intentionally a warning because CC0 Kenney-style packs often use intentional flat colors.
8. Texture-density rules are independent of texture-presence rules. They estimate repeat span from `Renderer.bounds`, `mainTextureScale`, and source texture resolution; unusual authored UVs can require a documented exception, but large architecture should never silently stretch one tiny repeat across a room.
9. Replace a moving subject without a playable walk clip where possible. Mark scripted movement only when a valid source clip is genuinely unavailable and record the limitation.
10. Keep third-party source meshes immutable under `Assets/External`; create project-owned materials/prefabs around them.
11. `GEOMETRY_NODE_ISOLATED` and `GEOMETRY_CONTACT_GRAPH_DISCONNECTED` are intentional set-dressing gates: join a prop to its table/floor/wall or remove it. Each result reports the nearest node in the primary room component and its exact bounds gap, so correct the named relationship rather than blindly enlarging tolerance. Inspect world bounds before changing an asset with an off-centre pivot. The 12cm tolerance accounts for floating-point bounds and shallow visual contact, not visibly detached objects.
12. `SUBJECT_NOT_IN_CAMERA_FRUSTUM`, `SUBJECT_UNSAFE_FRAME_EDGE`, `SUBJECT_HEADROOM_EXCESSIVE`, and `SUBJECT_TOO_SMALL_IN_FRAME` use the world bounds projected through the tagged `MainCamera`. The headroom rule is deliberately conservative: a fully visible hero must reach at least halfway up the viewport, otherwise more than half the frame is empty above it. It is a staging prompt, not a ban on intentional negative space. `SUBJECT_NEAR_CLIP_RISK` and `SUBJECT_FAR_CLIP_RISK` also check every hero bounds corner in camera space against the active clip planes. They protect readable hero framing, while still allowing a deliberately documented close crop or establishing shot.
13. `TEXTURE_MIPMAPS_DISABLED` and `TEXTURE_POINT_FILTERING` inspect assigned 512px-and-larger non-sprite assets. Enable mipmaps and use bilinear/trilinear filtering for moving 3D shots unless a documented UI, fixed-size, or pixel-art exception applies.
14. `CAMERA_DEPTH_RANGE_EXCESSIVE` warns above a 10,000:1 far/near range. It is intentionally advisory because scene scale and graphics API matter, but tighten the far plane and push the near plane outward whenever the shot permits; this protects depth-buffer precision and reduces z-fighting risk.
15. `MODEL_LOD_MISSING` warns only when an imported asset exceeds 40,000 vertices and has no `LODGroup`. Do not manufacture LODs for a fixed close-up hero asset, but supply decreasing-detail meshes for models that the shot can view from multiple distances.
16. Model-first generators should not assume authored FBX pivots are at the surface. Use renderer bounds to place food on tabletops and set dressing against its intended architectural anchor; this project uses `RestOnTop` and `TouchAnchor` to make the contact graph meaningful after a regeneration.
17. `MATERIAL_NORMALMAP_KEYWORD_MISSING` applies only to the built-in `Standard` shader. If a normal texture is present in `_BumpMap`, enable `_NORMALMAP`; custom shaders are intentionally outside this narrow rule and need their own profile-specific validation.
18. `MATERIAL_METALLIC_OUT_OF_RANGE` and `MATERIAL_SMOOTHNESS_OUT_OF_RANGE` apply to Standard-shader scalar workflows only. Keep `_Metallic` and `_Glossiness` in `[0,1]`; when a metallic/specular map is assigned, its channels are the source of those values instead.
19. `CAMERA_CLEAR_MODE_UNSAFE` applies only when exactly one camera renders the scene. A sole `Depth` or `Nothing` camera has no base color pass and can preserve stale/undefined pixels; use `SolidColor` or `Skybox`. Multi-camera overlays are explicitly permitted.
20. `CAMERA_FOV_INVALID` applies only to perspective cameras. FOV is measured in degrees; values at or outside 1°–179° make a delivery lens degenerate, while orthographic cameras are excluded because they use size rather than FOV.
21. `VideoSubject.requirePlausibleDirectLight` is an opt-in for product/hero shots that need an authored key, fill, or rim source. `SUBJECT_DIRECT_LIGHT_UNREACHABLE` warns only when no enabled directional source or enabled local-light range reaches the hero renderer bounds **on a layer included by that light's culling mask**. It does not attempt to judge bounced light, shadows, or whether an artistic three-point setup is appropriate.
22. `VideoSubject.requireShadowCaster` is an opt-in for a hero that must visually ground through a cast/contact shadow. `SUBJECT_SHADOW_CASTER_MISSING` warns only if every enabled hero renderer has `shadowCastingMode` set to `Off`. This verifies renderer capability, not whether the current render pipeline, receiver surface, or artistic lighting actually produces a visible shadow.
23. `SceneOrientationConstraint` is the generic orientation contract. Add it to any rendered object, set its `target`, choose `FaceTarget` or `FaceAwayFromTarget`, and tune `maximumYawError`/`maximumDistance` only where the shot requires it. The linter computes the relation from actual world transforms and neighbouring renderer bounds, then emits `ORIENTATION_CONSTRAINT_MISMATCH` when the forward axis is wrong. As a safety net for unannotated conventional props, it also builds conservative proximity edges for chairs/benches facing tables/desks/altars and stairs/ramps leading to a throne/dais/platform/door. Those inferred checks are warnings—not a claim that name matching can understand every scene—so use an explicit contract for any meaningful relationship or unconventional layout.
24. `ORIENTATION_CONTINUITY_BREAK` needs neither an object name nor a target contract. It examines close, similarly grounded geometry that is elongated along each root's forward axis and lies end-to-end. It warns only when one piece faces away while a 180° yaw flip would make both axes follow the shared connection. It intentionally excludes square objects, furniture that is not route-like, and every explicit orientation contract; this is a conservative “inspect this likely broken join” heuristic, not an assertion that all neighbouring props must point the same way.
25. `SUBJECT_CAMERA_LAYER_EXCLUDED` runs before bounds/frustum framing rules. A projected hero can still render as nothing when `MainCamera.cullingMask` excludes every enabled hero renderer layer. Repair the layer mask first; the rule checks layer eligibility only, while later checks cover frustum, crop, and occlusion evidence.
26. `SUBJECT_LAYER_CULL_DISTANCE_EXCEEDED` catches a second visibility prerequisite: a positive `Camera.layerCullDistances[layer]` overrides the far plane for that layer. The check uses the nearest renderer-bound point (camera-forward plane by default, sphere when `layerCullSpherical` is enabled); a zero configured distance intentionally inherits the far plane. Repair this before reading other hero-framing results.
27. `VideoSubject.maximumVisibleScreenFraction` governs an occlusion-aware rendered semantic-mask check rather than a static preflight rule. Its default 65% ceiling is for context-bearing hero shots; set it higher or zero only when the shot contract deliberately calls for a close/extreme close-up.

## Rendered-frame quality companion

The Spider King renderer also writes `render-frame-quality.md` and `render-frame-quality.csv` beside its numbered PNG frames. It samples every fourth pixel during the existing headless capture and reports background coverage, luminance mean/stddev, histogram entropy, edge fraction, locally detailed tile fraction, foreground black/white clipping, and frame-to-frame luminance difference. It warns for excessive camera-background coverage, nearly featureless output, severe foreground clipping, and a practically frozen sequence. See [rendered-frame quality metrics](rendered-frame-quality-lints.md) for scope and repair guidance.

## Planned extensions

The current linter deliberately does not claim it can determine topology defects, visual taste, or every animation system from static data. The walkthrough audit now adds a camera-space semantic-mask render; the next deterministic layers are frame sequence/hash validation, texture color-space/import-policy checks, manifest/license gate, and profile-specific triangle/texture budgets. Add them after a small explicit `VideoValidationProfile` exists per shot to avoid false positives.

## Why these checks exist

Unity expects one unit to represent one metre and exposes model scale/unit conversion in the importer. It also exposes mesh/import optimization controls and material import choices. [Unity model importing](https://docs.unity3d.com/6000.0/Manual/ImportingModelFiles.html)

Transform position, rotation, and scale are hierarchical; Unity exposes world-space `up`/`forward` and local/world transforms, which is why this pass measures normalized room-relative bounds rather than raw Euler values alone. [Unity transforms](https://docs.unity3d.com/6000.0/ScriptReference/Transform.html), [Unity quaternion/angle operations](https://docs.unity3d.com/6000.0/ScriptReference/Quaternion.html)

An Animator needs an assigned controller that supplies animation clips; root motion should be an explicit choice rather than accidentally combined with script translation. [Unity Animator component](https://docs.unity3d.com/6000.0/Manual/class-Animator.html), [Unity root motion](https://docs.unity3d.com/Manual/RootMotion.html)

The preflight treats missing scripts as hard failures because Unity exposes their hierarchy count directly. [Unity missing-script API](https://docs.unity3d.com/6000.0/ScriptReference/GameObjectUtility.GetMonoBehavioursWithMissingScriptCount.html)

Texture color space and type need source-specific care: albedo maps are normally sRGB, while data maps are not, and normal maps have a dedicated importer type. [Unity texture importer](https://docs.unity3d.com/6000.0/Manual/class-TextureImporter.html), [normal-map importer](https://docs.unity3d.com/6000.0/Manual/texture-type-normal-map.html)

Mipmaps provide lower-resolution texture versions for distant surfaces; Unity notes that they reduce aliasing and shimmering, with a memory trade-off. [Unity texture importing and mipmaps](https://docs.unity3d.com/2020.2/Documentation/Manual/ImportingTextures.html)

Unity’s camera documentation notes that clip planes determine depth-buffer precision and recommends moving the near plane as far out as practical. [Unity Camera manual](https://docs.unity.cn/520/Documentation/Manual/class-Camera.html)

Unity documents `Depth` as a depth-buffer-only overlay mode and `Nothing` as a non-clearing mode; both depend on a prior/base camera rather than providing deterministic standalone delivery frames. [Unity Camera Clear Flags](https://docs.unity3d.com/2020.2/Documentation/Manual/class-Camera.html)

Unity LOD Groups switch among decreasing-detail meshes as camera distance changes, avoiding wasted GPU work on distant geometry. [Unity LOD manual](https://docs.unity3d.com/2019.4/Documentation/Manual/LevelOfDetail.html)

Normal maps are special texture data that modify lighting normals, rather than ordinary color images; Unity requires them to be imported and used as normal maps. [Unity normal-map guide](https://docs.unity3d.com/6000.1/Documentation/Manual/StandardShaderMaterialParameterNormalMap.html)
