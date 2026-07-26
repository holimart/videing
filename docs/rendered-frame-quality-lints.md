# Rendered-frame quality metrics

Every headless Unity generator can use `RenderedFrameQuality`, a scene-independent editor utility that calculates inexpensive, deterministic pixel statistics while each PNG is already present in memory. The Spider King render uses it today; new generators should instantiate it with their camera clear colour, call `Sample` for every captured `Color32[]`, then call `WriteReports` beside the frames.

The default camera-background warning limit is 30%. Do not change it simply to make an enclosed scene pass. A declared exterior/environment or abstract shot may pass a narrower, scene-local allowance and a reviewer-facing reason, but it must also carry a `VideoShotContract`; the report records that exception. The fairytale market uses a 60% allowance for its intentional indigo sky, while hero and interior shots retain the default.

## Composition lesson: headroom is authored, not accidental

Headroom is the vertical space above a subject. The preflight projects every declared `VideoSubject` bounds through `MainCamera`; if a fully visible hero does not reach the upper half of the frame, it reports `SUBJECT_HEADROOM_EXCESSIVE`. This is a conservative staging review prompt rather than a rigid rule-of-thirds algorithm: a deliberate low-frame hero, title-safe layout, or broad establishing shot can be valid, but it must be a conscious choice. The rule complements the existing edge-crop and tiny-subject checks. [Headroom definition](https://howtofilmschool.com/dictionary/headroom/), [Unity camera coordinate API](https://docs.unity3d.com/es/2020.1/ScriptReference/Camera.html).

## Continuity lesson: reject isolated frame-change bursts

`RenderedFrameQuality` now records each frame-to-frame mean absolute luminance difference. With four or more transitions, it reports `TEMPORAL_CHANGE_OUTLIER` when the largest transition exceeds both 5% absolute change and six times the shot's lower-quartile cadence. This catches a one-frame lighting flash, history-buffer/state reset, or accidental cut without penalizing a deliberately fast but consistently fast camera move. Split an intentional cut into separate shot captures rather than suppressing the warning. Unity notes that temporal anti-aliasing is computed over time and can produce artifacts in extreme motion, while continuity editing treats unintended visual discontinuities as distracting. [Unity URP anti-aliasing](https://docs.unity3d.com/kr/Packages/com.unity.render-pipelines.universal%4015.0/manual/anti-aliasing.html), [Adobe on jump cuts](https://www.adobe.com/creativecloud/video/post-production/cuts-in-film/jump-cut.html).

## Lighting lesson: direct-light reachability is a contract, not an aesthetic score

Three-point lighting assigns distinct key, fill, and back/rim roles; the rim helps separate a subject from its background. For hero or product shots that require an authored direct source, enable `VideoSubject.requirePlausibleDirectLight`. The preflight then reports `SUBJECT_DIRECT_LIGHT_UNREACHABLE` if no enabled directional source or local light range can reach the subject's renderer bounds. It is intentionally opt-in and conservative: the rule does not mislabel an ambient-only art direction or claim to assess shadow quality, bounce light, or a complete three-point setup. [Three-point lighting lesson](https://acd.pressbooks.pub/videoproduction/chapter/3-point-lighting/), [Unity lighting overview](https://docs.unity3d.com/cn/2018.3/Manual/LightingInUnity.html).

The reachability check is layer-aware: Unity illuminates an object only when the light's `cullingMask` includes that object's layer. A nearby, bright light therefore cannot silently satisfy the contract if its mask excludes every enabled hero renderer. This turns a common light-linking/configuration mistake into a deterministic repair target. [Unity `Light.cullingMask`](https://docs.unity3d.com/jp/460/ScriptReference/Light-cullingMask.html).

## Staging lesson: camera eligibility precedes composition

Staging can guide an audience only if the intended subject is actually rendered. `SUBJECT_CAMERA_LAYER_EXCLUDED` now checks that `MainCamera.cullingMask` includes at least one enabled renderer layer belonging to every declared hero before interpreting its projected bounds. Repair that eligibility defect before reacting to camera-frustum, crop, or headroom findings; those geometric values alone cannot prove visibility. [Unity camera culling mask](https://docs.unity3d.com/ja/560/ScriptReference/Camera-cullingMask.html), [Unity camera manual](https://docs.unity3d.com/kr/2018.3/Manual/class-Camera.html).

Per-layer camera culling can also remove a correctly layered hero before the far plane. `SUBJECT_LAYER_CULL_DISTANCE_EXCEEDED` checks the declared hero's nearest bounds point against its camera-layer distance, respecting Unity's zero-means-far-plane convention and its plane/spherical setting. This makes performance culling an explicit visibility contract rather than a late render surprise. [Unity `Camera.layerCullDistances`](https://docs.unity3d.com/ja/460/ScriptReference/Camera-layerCullDistances.html).

## Shot-size lesson: large subjects must be intentional

The semantic audit now checks both ends of visible subject coverage. `VideoSubject.maximumVisibleScreenFraction` defaults to 65%; when an occlusion-aware semantic mask exceeds it, `SUBJECT_VISIBLE_COVERAGE_DOMINANT` asks for a wider context shot or an explicit higher/disabled value for an intended extreme close-up. This does not prohibit close-ups—an extreme close-up is a deliberate storytelling tool precisely because it removes context—but makes that loss of context explicit in a reusable shot contract. [Extreme close-up guide](https://www.nfi.edu/extreme-close-up/), [Cinemachine composition rules](https://docs.unity3d.com/ja/Packages/com.unity.cinemachine%402.6/api/Cinemachine.CinemachineComposer.html).

The same idea now applies to an entire semantic-video sequence: profile `temporal.max_focus_coverage` defaults to 65%, and `analyze-semantic-video.py` records each transition's source/destination coverage plus the full sequence range. `FOCUS_COVERAGE_DOMINANT` identifies the exact later frame where a continuous shot drifts into an unintended close-up. Set the profile value to zero only for a deliberately close-up-led sequence; do not use a one-frame probe as evidence for later framing.

Context-bearing shots also declare `temporal.min_context_coverage` (default 3%). The analyzer counts visible semantic classes that are neither focus nor background, writes their per-transition and sequence range, and reports `FOCUS_CONTEXT_COVERAGE_LOW` when context collapses. Disable it only for an intentional isolated close-up profile; it is especially useful for wide/master/establishing shots, whose storytelling job is to retain spatial context. [Adobe wide-shot guidance](https://www.adobe.com/creativecloud/video/production/cinematography/camera-shots-and-angles/wide-shot.html).

Moving-hero profiles also declare `temporal.max_focus_absent_fraction` (default 10%). The analyzer reports `FOCUS_ABSENT_FRACTION_HIGH` when the semantic focus is absent across too much of the sampled sequence, even if no one transition alone explains the problem. Use a dedicated exit/cut profile for a planned disappearance; otherwise repair camera culling, occlusion, blocking, or framing. Continuity editing relies on keeping screen action legible across adjacent shots. [Continuity editing lesson](https://human.libretexts.org/Courses/Nashville_State_Community_College/Tokyo_in_Film/04%253A_Post-Production/4.03%253A_Editing_and_Animation/4.3.04%253A_Continuity_Editing).

For continuous moving-hero shots, `temporal.max_focus_screen_direction_reversals` defaults to one. The analyzer derives horizontal direction from successive semantic-focus centroids, ignores sub-pixel jitter, and resets across focus absence. `FOCUS_SCREEN_DIRECTION_REVERSALS_HIGH` is a review signal for accidental camera-axis flips or unplanned reversals; raise the profile limit or split a deliberate turn/cut into its own shot contract. [Screen-direction continuity](https://lmu.pressbooks.pub/filmmaking/chapter/screen-direction/).

`temporal.min_context_class_count` adds a richer context check: it counts distinct visible semantic classes excluding focus and background, then reports `FOCUS_CONTEXT_CLASS_DIVERSITY_LOW` when a context-bearing shot falls below its profile minimum. The standard scene profile requires two classes; profiles with only focus/background automatically default to zero, and a deliberate minimalist shot can set zero explicitly. This is not a physics-based depth estimator, but it prevents a large semantic context area from being satisfied by a single undifferentiated surface. [Foreground/midground/background lesson](https://www.getty.edu/education/teachers/classroom_resources/curricula/landscapes/lesson02.html).

`temporal.max_focus_centroid_step_change` is a separate spacing/acceleration proxy. It compares consecutive normalized semantic-focus screen-speed measurements, resets across a focus absence, and reports `FOCUS_TEMPORAL_SPEED_CHANGE_HIGH` only when the authored non-zero limit is exceeded. This catches a single motion pop that can hide inside individually acceptable speed steps. Set it to zero for a deliberately percussive or cut-driven shot; otherwise repair animation-curve tangents, camera damping, keyframe spacing, or a bad tracking transition. Unity animation curves interpolate values between keyframes, and their tangents are designed to control that trajectory. [Unity animation-curve lesson](https://learn.unity.com/tutorial/working-with-animations-and-animation-curves?source=share-platform), [timing-and-spacing lesson](https://ed.ted.com/lessons/animation-basics-the-art-of-timing-and-spacing-ted-ed).

For a shot that promises on-screen travel, set `temporal.min_focus_screen_path_length` to a positive fraction of the image diagonal. The semantic analyzer sums visible focus-centroid travel and emits `FOCUS_SCREEN_PATH_LENGTH_LOW` when the hero is effectively frozen. It is disabled by default because a held portrait, tableau, or camera-lock shot is legitimate; focus absence resets the path so separate cuts are never treated as continuous travel. This is an evidence check for declared blocking, not a demand that every video move. Blocking coordinates actor/subject movement with the camera and framing. [Blocking definition](https://www.filmmakersacademy.com/glossary/blocking/), [camera-aware blocking lesson](https://blog.celtx.com/block-film-scene/).

## Grounding lesson: shadow capability must be deliberate

A contact shadow is densest at the object/surface contact and helps an object read as part of the scene rather than as a floating cutout. Enable `VideoSubject.requireShadowCaster` for hero/product shots where that grounding cue is required. The preflight reports `SUBJECT_SHADOW_CASTER_MISSING` if every enabled subject renderer has shadow casting disabled. This is intentionally only a capability check: the selected render pipeline, receiver surface, global shadow settings, and artistic lighting still determine whether a visible shadow appears, so rendered-frame review remains necessary. [Unity `Renderer.shadowCastingMode`](https://docs.unity3d.com/es/current/ScriptReference/Renderer-shadowCastingMode.html), [contact-shadow explanation](https://pixel-monkey.com/posts/shadow-creation-composited-objects/).

## Articulated-character gait evidence

Before declaring that an imported animal walks, run `./docker/audit-imported-character-rig.sh`. It writes a complete transform hierarchy and verifies that named limb chains are available. A traversal root moving or bobbing is not evidence that the legs walk. For the supplied spider, `SpiderEightLegGait` requires the eight `hip1..4.L/R` chains and their child thigh/shin bones, drives all eight as two anti-phase tetrapods, and writes `spider-eight-leg-gait.md` from the rendered capture. Any named hip that rotates by less than 4° receives `SPIDER_LIMB_MOTION_MISSING`.

The phase grouping is `L1/L3/R2/R4` versus `R1/R3/L2/L4`; this is based on measured spider locomotion rather than a generic biped cycle. It is intentionally modest and deterministic, not a substitute for ground-aware IK or a hand-authored performance. [Wang et al., spider movement study](https://link.springer.com/article/10.1007/s11434-011-4584-y), [spider gait kinematics study](https://pmc.ncbi.nlm.nih.gov/articles/PMC6935789/), [Unity Animation Rigging workflow](https://docs.unity.cn/Packages/com.unity.animation.rigging%406.6/manual/RiggingWorkflow.html).

## Independent scene regressions

`./docker/render-model-first-feast-regression.sh` renders an imported-asset castle-feast establishing shot with no spider or character semantic profile. It applies the same preflight, frame-detail, background-closure, camera-motion, and shot-pacing checks to a separate camera path. This prevents a future change from passing simply because it overfits the Spider King walkthrough. The output contains `shot-contract.md` explaining the intentionally hero-free frame contract.

Use `FEAST_REGRESSION_SMOKE=1` only with a bounded capture (`<=16` frames, `<=640x360`). The shell gate rejects an accidental full-resolution/full-duration render under the smoke label, keeping a fast regression lane distinct from final delivery capture.

For a new or repaired camera path, first run a one-frame probe: `FEAST_REGRESSION_FRAMING_PROBE=1 FEAST_REGRESSION_FRAME_COUNT=1 FEAST_REGRESSION_RENDER_WIDTH=640 FEAST_REGRESSION_RENDER_HEIGHT=360`. Inspect `render-frame-quality.md` before authorizing sequence capture. This implements a cheap framing gate: background coverage and detail must be plausible before time is spent on temporal evidence.

When encoding a delivery, set `ENCODE_EXPECTED_FRAME_COUNT` to the declared render count. `encode-image-sequence.sh` then checks every expected numbered PNG is non-empty and rejects both a missing/gapped frame (`FRAME_SEQUENCE_INCOMPLETE`) and an unexpected extra frame (`FRAME_SEQUENCE_COUNT_MISMATCH`). This blocks a stalled capture's partial prefix from becoming a deceptively valid short video.

After encoding, the same declared count is checked against `ffprobe`'s decoded video-frame count. `ENCODED_VIDEO_FRAME_COUNT_MISMATCH` means a playable MP4 is still not an acceptable delivery artifact.

## Camera-path clearance (next capture gate)

The framing probe validates only the initial view. Before extending any generated camera move, sample the planned path against scene bounds and inspect its near-plane clearance: Unity omits geometry closer than `Camera.nearClipPlane`, and that plane also affects depth precision. Treat a camera that enters furniture, walls, or an oversized prop as a path defect even if its first frame passes pixel-quality checks. The next runtime camera-path lint should record the minimum bounds distance per sampled camera position and warn below an authored clearance margin. [Unity camera clipping-plane reference](https://docs.unity3d.com/kr/2021.2/ScriptReference/Camera-nearClipPlane.html), [Unity camera manual](https://docs.unity3d.com/kr/2018.3/Manual/class-Camera.html).

The Unity preflight also requires a `VideoShotContract` for any subjectless shot. It flags an undeclared absence of `VideoSubject`, conflicting hero/subjectless metadata, and an empty rationale. This is a production-metadata lint rather than an aesthetic judgment: an establishing shot is valid, but an accidentally omitted hero should be visible in review.

```text
render-frame-quality.md     human-readable averages and findings
render-frame-quality.csv    one stable row per frame for CI or plotting
semantic-video/semantic-video-quality.md   sampled semantic visibility findings
semantic-video/semantic-video-quality.csv  stable semantic fractions per sampled frame
semantic-video/semantic_*.png              camera-space ID masks for visual review
relative-depth-video/depth_*.png           sampled occlusion-correct grayscale relative-depth passes
semantic-temporal/semantic-temporal-quality.md  continuity findings for semantic video masks
semantic-temporal/semantic-temporal-quality.csv per-transition semantic continuity metrics
semantic-temporal/semantic-temporal-repair-plan.json deterministic temporal repair tasks
semantic-temporal/scene-repair-directives.json renderer-agnostic timeline controls from those tasks
camera-motion-quality.md    transform-step continuity report for the active camera
shot-pacing-quality.md      opted-in entry/exit easing report for subject and camera paths
```

The current measurements are deliberately simple and explainable.

## Opt-in visual-weight balance

The sampled-pixel report can now measure the normalized difference between left
and right foreground luminance weight.  It ignores camera-clear background and
is disabled by default (`maximumSideWeightImbalance = 0`), because a frame that
is purposefully asymmetric, uneasy, or leaving look-room must remain valid.
When an authored shot contract enables a limit, a one-sided average above it
emits `FRAME_VISUAL_WEIGHT_SIDE_IMBALANCE_HIGH`.  Repair accidental cases by
rebalancing blocking, practical lights, negative space, or camera position; use
a declared asymmetric shot profile when the tension is the point. Composition
uses visual weight and placement to establish balance, not merely symmetry.
[Composition and balance lesson](https://cineaim.com/learn/composition/),
[edge-weight example](https://petapixel.com/2023/01/28/how-to-achieve-compositional-balance-in-photography/).

The walkthrough command also runs the profile-driven semantic temporal analyzer after Unity completes. It reads the sampled ID masks, then records class overlap, focus motion, and focus area change between samples. This makes temporal segmentation evidence a normal delivery gate rather than a manual optional diagnostic.

## Camera-path cadence

`CameraMotionQuality` samples the actual active camera transform once per output frame. It compares each position and orientation step to the shot's median non-zero step and warns only when an isolated step exceeds five times that cadence (and a conservative visible absolute change). This catches an accidental transform jump, faulty target handoff, or unintended hard cut without imposing a world-scale speed limit on a slow dolly, a fast action shot, or a static composition. Unity's Cinemachine documentation describes damping as the mechanism that makes camera corrections return gradually, and `Vector3.SmoothDamp` is explicitly documented as useful for follow-camera smoothing; the report is a delivery-side check that the resulting path actually behaves continuously. [Cinemachine damping](https://docs.unity3d.com/kr/Packages/com.unity.cinemachine%402.3/api/Cinemachine.CinemachineCollider.m_Damping.html), [Unity SmoothDamp](https://docs.unity3d.com/ja/current/ScriptReference/Vector3.SmoothDamp.html).

Repair a warning by inspecting the named frame transition first. Fix source target handoff, interpolation/keyframes, or camera blending; do not hide a transform jump by merely relaxing the ratio. A deliberate edit cut should be represented as separate shots, each with its own continuity report.

## Opt-in shot pacing

Some movements are deliberately linear (a mechanical scan, a steady tracking shot) and some are deliberately abrupt (an impact or cut), so no global lint should demand easing. When a shot is declared as an entrance/exit, `ShotPacingQuality` compares its first and last fifth to the central motion. It warns if either outer segment exceeds 70% of the middle speed. The Spider King traversal opts in for both subject and dolly, using `Mathf.SmoothStep`; Unity documents `SmoothStep` as interpolation with smoothing at the limits. This operationalizes the slow-in/slow-out principle—motion begins slowly, builds momentum, then finishes slowly—rather than merely describing it. [Unity SmoothStep](https://docs.unity3d.com/ja/current/ScriptReference/Mathf.html), [animation-principles lesson](https://dsource.in/sites/default/files/course/principles-animation/downloads/file/Course-Principles-animation_new_version_Final_New.pdf).

Repair an easing warning by using an ease curve, adding settles/holds, or declaring the movement as a linear or impact profile. Do not apply this profile to every shot: the report is intentionally an authored-shot contract, not a universal aesthetic gate.

For an isolated smoke capture that exercises the full video/mask/temporal path before a long delivery render, use a unique output name and a short sequence:

```bash
WALKTHROUGH_OUTPUT_NAME=spider-castle-smoke \
WALKTHROUGH_FRAME_COUNT=4 \
WALKTHROUGH_RENDER_WIDTH=320 \
WALKTHROUGH_RENDER_HEIGHT=180 \
./docker/render-spider-castle-walkthrough.sh
```

The defaults remain 120 frames at 1280×720. The generator rejects non-positive numeric overrides.

## Semantic video evidence

Every 15 frames (plus the first and final frame), the walkthrough also renders a low-resolution semantic ID mask using the same active camera. The masks use fixed colours: red subject, cyan chair, green table, yellow wall/tower, purple other geometry, and black background. This is intentionally independent of lighting, materials, and texture variation.

At those same sampled frames it also exports `relative-depth-video/depth_*.png`: an occlusion-correct grayscale replacement pass normalized between the active camera near and far planes. Uncovered background clears to white (far depth), rather than black (near depth), so whole-frame comparison does not invent foreground geometry. It is a renderer-side relative-depth signal, not metric world depth. Pair it with a locally inferred reference map through `compare-relative-depth.py`; when canonical reference/generated masks are available, restrict comparison to the focus or another named class so background depth does not dominate geometry repair.

The semantic CSV records subject fraction, identified-scene fraction, and changed ID pixels between adjacent samples. The report warns when the subject occupies less than 1% of a sampled frame or all identified geometry occupies less than 10%. The temporal semantic report also checks that the focus silhouette stays inside a profile-controlled 5% action-safe inset on every sampled mask. This makes loss of the hero, accidental edge-cropping, a camera escaping the set, and severe occlusion concrete repair targets. Unity viewport coordinates are normalized from bottom-left `(0,0)` to top-right `(1,1)`, making the invariant independent of output resolution. [Unity WorldToViewportPoint](https://docs.unity3d.com/ja/2023.1/ScriptReference/Camera.WorldToViewportPoint.html) The default follows conventional action-safe framing guidance, but is profile data rather than a blanket ban on intentionally claustrophobic edge composition. [ITU-R safe-area recommendation](https://www.itu.int/dms_pubrec/itu-r/rec/bt/R-REC-BT.1848-1-201510-I%21%21PDF-E.pdf)

The same temporal profile now bounds the focus-area ratio between consecutive semantic masks (default `0.60–1.60`). This detects scale pumping: an accidental camera-distance/FOV jump, occlusion pop, or broken target handoff that makes the hero abruptly appear much smaller or larger. It is not a universal ban on a deliberate crash zoom; declare a wider profile for that shot. Cinemachine exposes framing size/distance and damping specifically because subject screen size is a controllable camera constraint. [Cinemachine Framing Transposer](https://docs.unity3d.com/ja/Packages/com.unity.cinemachine%402.6/manual/CinemachineBodyFramingTransposer.html), [Cinemachine follow-zoom damping](https://docs.unity3d.com/ja/Packages/com.unity.cinemachine%402.6/api/Cinemachine.CinemachineFollowZoom.m_Damping.html)

For silhouette readability, the temporal profile also limits the focus connected-component count and its inter-sample change. This catches a hero being fragmented by an occluder, broken mesh, or mask transition even when its total visible area is unchanged. Components smaller than the profile speckle floor are ignored. The default scene profile permits up to three visible spider islands and a two-island transition; another character can declare tighter or looser values. Shape clarity is a visual-storytelling concern, while Unity’s visibility/occlusion system determines what reaches the render; this is an output-side check of the consequence. [Shape clarity lesson](https://www.nma.art/videolessons/shape-clarity-and-distinction/), [Unity occlusion culling](https://docs.unity.cn/Manual/OcclusionCulling.html)

## Semantic appearance separation

`analyze-semantic-appearance.py` pairs each sampled canonical mask with its matching rendered frame, resizes the frame to the mask grid, then compares the focus class’s mean luminance and RGB to all visible non-background context. It infers any unique `*_0007.png` rendered-frame prefix from `semantic_0007.png`, so it is not tied to the walkthrough's filename; use `--frame-template 'take-{frame}-final.png'` when a renderer uses another convention. It warns only if both luminance and color separation fall below profile minima; a dark silhouette against a bright set, or a deliberately equal-luminance complementary-color design, can therefore pass. It also writes `semantic-appearance-repair-plan.json`; the walkthrough automatically translates and aggregates those findings into `focus.context_separation` candidates for lighting, material, or framing changes. This is a deterministic output check for subject/background separation, not an accessibility claim or a replacement for shot review. Three-point and separation lighting use key/fill/backlight specifically to distinguish a subject from its background. [SAE lighting guide](https://www.sae.edu/gbr/insights/the-art-and-science-of-film-lighting/), [American Society of Cinematographers article](https://theasc.com/articles/key-light-vs-background-illumination)

The report also limits the change in subject/context separation between adjacent sampled frames (defaults `0.06` luminance and `0.06` RGB distance). It flags only abrupt jumps, not a gradual motivated lighting transition, making emissive-material pops, stochastic post-processing, and unintended light changes deterministic `FOCUS_CONTEXT_SEPARATION_FLICKER` repair targets. Temporal consistency is a core concern in video rendering because framewise appearance changes read as flicker rather than a stable light cue. [Video flickering reconstruction research](https://research.polyu.edu.hk/en/publications/video-flickering-removal-using-temporal-reconstruction-optimizati/), [temporal-consistency video research](https://proceedings.mlr.press/v202/yan23b.html)

| Measurement | What it helps reveal | Automatic advisory threshold |
|---|---|---|
| Camera-background fraction | empty/unclosed set, framing that looks out of the room | More than 30% sampled background pixels |
| Luminance mean and standard deviation | unintentionally flat or unusably low-contrast capture | reported; interpreted with the other metrics |
| 32-bin luminance entropy | collapsed tonal palette/banding proxy | reported; not a standalone failure |
| Edge fraction | very broad featureless areas, missing model detail | combined with detailed-tile fraction |
| Locally detailed tile fraction | undertextured or excessively stretched-looking surfaces | under 12% *and* edge fraction under 2% |
| Foreground near-black/near-white clip | lost detail due to exposure/light/material errors | black over 45% or white over 20% of non-background samples |
| Frame-to-frame luminance MAD | a frozen capture or failed animation progression | below 0.0005 over a multi-frame shot |
| Mean RGB / channel-deficit check | an accidental overpowering colored light or color-grade cast | weakest average channel under 20% of strongest |

These are rendering diagnostics, not artistic constraints. A silhouette, intentional fog, a night shot, or a deliberately graphic flat-color asset can legitimately trigger an advisory. Fix a warning by inspecting its named metric and frames, then adjust the scene, material/UV tiling, camera, lighting, or declared shot profile—never by suppressing the number.

The scene preflight complements these pixels with a geometry-aware hero-frame check: project the subject bounds through the MainCamera, then warn if it is behind the camera, grazes the viewport edge, is implausibly small for a character-focused shot, or approaches either clip plane. This implements a basic screen-clearance invariant rather than pretending that a rule of thirds is universally correct.

## Repair sequence

1. Read the Markdown summary, then locate outlier frames in the CSV.
2. For high background coverage, tighten the camera framing, add/close architectural surfaces, or deliberately render a sky/backdrop. Do not treat raw black pixels as geometry.
3. For low detail proxies, first inspect material assignment and texture repeat span with the scene preflight. Then inspect UVs, texture resolution, mip settings, lighting and camera distance.
4. For clipping, check light intensity, tone mapping/exposure, material albedo/emission and the camera clear mode. The statistic intentionally excludes camera-background pixels.
5. For an extreme channel deficit, inspect colored ambient/fill lights, emissive materials, and post-processing before changing asset textures. This is advisory: a deliberately monochrome/night shot can document an exception.
6. For near-zero temporal change, verify the shot loop advances both its character and animation before re-encoding the image sequence.

## Why this deliberately avoids a single "beauty score"

Classical no-reference image-quality metrics such as BRISQUE model natural-scene statistics. They are useful optional research baselines, but a colorful stylized Unity scene deliberately violates many natural-image assumptions, so they should not be a blocking render gate without calibration on approved project frames. The project therefore starts with transparent moments, histogram, gradient and temporal measurements that can be reproduced in every Docker render.

The broader technique is grounded in natural-scene-statistics IQA research, but the implementation is a purpose-built game-render diagnostic rather than a claim of perceptual quality: [BRISQUE paper](https://live.ece.utexas.edu/research/quality/brisque_journal.pdf), [BIQ resource and paper index](https://medialab.sjtu.edu.cn/publication/song-2014-biq/).

Unity makes this inexpensive because the generator renders into a target texture and reads that exact GPU output before encoding the PNG. [Camera target texture](https://docs.unity3d.com/6000.0/ScriptReference/Camera-targetTexture.html), [Texture2D.ReadPixels](https://docs.unity3d.com/6000.0/ScriptReference/Texture2D.ReadPixels.html).

Unity defines the camera frustum through its clip planes and field of view; composition guidance also emphasizes maintaining clearance for key elements rather than awkward edge crops. [Unity Camera manual](https://docs.unity3d.com/kr/2018.3/Manual/class-Camera.html), [Marmoset cinematic presentation guide](https://marmoset.co/posts/cinematic-presentation-for-3d-art-in-marmoset-toolbag/).
