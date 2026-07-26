# Reference semantic critic

The renderer writes canonical semantic masks for sampled walkthrough frames under:

```text
frames/semantic-video/semantic_0000.png
frames/semantic-video/semantic-video-quality.csv
```

Use a reference photo or accepted render to create a matching labelled mask, then compare it to the generated sequence:

```bash
python3 scripts/compare-semantic-reference.py \
  /path/to/reference-semantic-mask.png \
  "$RENDER_DRAFT_ROOT/spider-castle-walkthrough/frames/semantic-video" \
  "$RENDER_DRAFT_ROOT/spider-castle-walkthrough/frames/reference-semantic"
```

The command is offline once the two mask sources exist. It writes a stable CSV and Markdown report with per-frame pixel agreement, macro class IoU, per-class reference/generated coverage and IoU, focus-class IoU/coverage, focus-area ratio, focus-centroid drift, signed normalized focus-centroid offsets, focus bounding-box IoU, one-pixel-tolerant focus boundary F1, visible focus-component counts, profile-declared relative-position drift, and identified coverage. It never alters either source mask or render frame.

It also writes `reference-semantic-repair-plan.json`: a deterministic, ranked list of frame-specific repair tasks. Each task carries a code, target, observed value, threshold, and generic action. A scene-generation loop can consume this JSON to choose its next targeted mutation; it should treat the plan as an advisory critic signal and rerender after every repair.

Convert that diagnostic plan into stable renderer-facing controls with:

```bash
python3 scripts/synthesize-scene-repair-directives.py \
  comparison-output/reference-semantic-repair-plan.json \
  comparison-output/scene-repair-directives.json
```

The directives are generic control intents, not Unity-specific mutations: for example `focus.screen_position`, `focus.visible_scale`, `class.<name>.visibility`, `relation.<name>.relative_position`, and `timeline.semantic_event_timing`. A generator maps only the controls it owns, applies one high-priority directive at a time, then rerenders and remeasures. Centroid directives preserve the critic's signed screen correction; area directives propose an inverse-square-root visible-scale factor. The normal render command writes this sidecar automatically whenever an image or video reference comparison runs.

It also writes `scene-repair-candidates.json`, which aggregates compatible frame-level directives by control, operation, and target. Numeric and consistent numeric-vector values (such as screen `x/y` or color `r/g/b`) use a priority-weighted median; non-numeric controls retain the highest-priority evidence and their source-frame list. Apply one top candidate per iteration, rather than all suggestions at once, then rerender to preserve causal feedback.

After rerendering a single candidate, decide whether to keep it with the shared CSV schema:

```bash
python3 scripts/evaluate-semantic-iteration.py \
  previous/reference-semantic-comparison.csv \
  candidate/reference-semantic-comparison.csv \
  candidate/semantic-iteration-decision.json
```

The evaluator accepts a measurable aggregate improvement, rejects any material minimum-focus-IoU regression even if secondary metrics improve, and marks tiny changes inconclusive. Its `--minimum-improvement` and `--maximum-focus-regression` tolerances are explicit loop policy: record them with the experiment rather than silently accepting a worse hero framing.

When an appearance candidate was applied, include both appearance CSVs to give RGB convergence a 20% weight while semantic evidence retains 80% and focus regression remains a hard rejection:

```bash
python3 scripts/evaluate-semantic-iteration.py previous/semantic.csv candidate/semantic.csv candidate/decision.json \
  --previous-appearance-csv previous/reference-appearance-comparison.csv \
  --candidate-appearance-csv candidate/reference-appearance-comparison.csv
```

For a run that also used class-conditioned appearance comparison, pass the paired `semantic-reference-appearance-comparison.csv` artifacts with `--previous-semantic-appearance-csv` and `--candidate-semantic-appearance-csv`. When available, its score combines mean RGB error with within-class luminance-contrast error, so a material-detail improvement is visible to the iteration gate. Visual evidence retains a total 20% weight; when both global and class-conditioned evidence are present, each receives 10%, while focus-IoU regression remains a hard rejection.

Pass paired `relative-depth-comparison.csv` or `relative-depth-video-comparison.csv` artifacts with `--previous-depth-csv` and `--candidate-depth-csv` to include reference-depth evidence. When present, rank correlation, depth-discontinuity edge F1, and polarity stability share the depth score, so a candidate cannot claim depth improvement by improving only broad ordering while regressing occlusion edges or temporal orientation. All optional visual signals share the same total 20% budget; semantic focus regression remains a hard rejection regardless of depth improvement.

When a depth-led iteration also has paired `depth-model-agreement-review.json` artifacts, pass `--previous-depth-model-review` and `--candidate-depth-model-review`. An otherwise accepted change becomes inconclusive unless both reviews have no warnings and `source_compatibility: match`.

Likewise, pass the paired `reference-structure-comparison.csv` artifacts with `--previous-structure-csv` and `--candidate-structure-csv`. The evaluator rescales correlation values from `[-1,1]` to `[0,1]`, combines them with edge F1, and shares the same 20% visual-evidence budget.

Set `REFERENCE_SEMANTIC_MASK=/absolute/path/to/reference-semantic-mask.png` in `.env` to run the same comparison automatically after `./docker/render-spider-castle-walkthrough.sh`. Set `SEMANTIC_PROFILE=/absolute/path/to/profile.json` to propagate one non-default profile through every semantic analyzer, review validator, and reference critic in that command. Leave reference inputs empty when there is no reviewed target; an unset target does not weaken the ordinary geometry/render quality gates.

## Reference appearance critic

Semantic masks judge composition and object layout, but not whether a render has the reference’s lighting or palette. Provide a reviewed RGB reference photo or render to compare each PNG frame (or select a sequence with `--frame-glob`):

```bash
python3 scripts/compare-appearance-reference.py reference.png rendered-frames/ appearance-output/
```

The dependency-free critic records normalized mean absolute RGB error, signed per-channel drift, and luminance drift after resizing frames to the reference grid. It emits lighting and color-balance repair tasks, which become `scene.luminance` and `scene.color_balance` directives. Set `REFERENCE_APPEARANCE_IMAGE=/absolute/path/to/reference.png` to run it automatically after rendering. `REFERENCE_APPEARANCE_LUMINANCE_THRESHOLD` and `REFERENCE_APPEARANCE_COLOR_BALANCE_THRESHOLD` default to `0.08` and can be calibrated from approved material for a domain. It is deliberately a broad appearance signal: use it with semantic evidence rather than allowing a color match to hide incorrect geometry.

When both `REFERENCE_APPEARANCE_IMAGE` and `REFERENCE_SEMANTIC_MASK` are set, the walkthrough also runs `compare-semantic-appearance-reference.py`. It compares mean RGB, luminance, and within-class luminance standard deviation only inside matching canonical classes, then emits class-scoped material or local-lighting candidates such as `class.product.color_balance` and `class.product.material_detail_contrast`. The latter catches a flat replacement material with the same mean colour as a textured reference; tune `--texture-contrast-threshold` only against approved semantic correspondences. In the automatic render hook, set `REFERENCE_SEMANTIC_APPEARANCE_TEXTURE_CONTRAST_THRESHOLD` (default `0.08`) after calibration. This prevents a correct background from masking an incorrect hero material in a whole-frame RGB score.

For any renderer, use `run-reference-semantic-appearance.py reference.png reference-mask.png rendered-frames/ generated-masks/ output/ --profile profile.json`. It runs the comparison, generic directive synthesis, and candidate aggregation without relying on the walkthrough scene or asset layout.

`analyze-semantic-appearance.py` also tracks within-focus luminance contrast through a semantic video. `FOCUS_MATERIAL_CONTRAST_FLICKER` catches texture, emission, or local-lighting instability even when focus/context separation is unchanged; set `temporal.max_focus_material_contrast_step` after calibration (default `0.08`). Pass `--shot-boundaries reviewed-cuts.json` to reset temporal appearance evidence at intentional cuts. Its generic repair directive is `timeline.focus.material_detail_contrast`.

Before accepting detector-derived prompts, render visual review evidence with `render-sam2-prompt-review-overlays.py frames/ prompts.review.json overlays/ --profile profile.json`. It writes only the source frames that have proposed boxes, colour-coded by the canonical profile and labelled with class/frame; inspect these overlays before SAM2 propagation.

After review, apply every candidate decision explicitly with `finalize-sam2-prompt-review.py refinement.review.json reviewed-prompts.json --accept plant@2 --reject chair@2 --reject laptop@1 --reject desk@1`. It preserves base prompts, includes only accepted refinement candidates in `classes`, and records rejected candidates as provenance. The command refuses incomplete or conflicting review decisions.

For the walkthrough hook, set `SEMANTIC_APPEARANCE_SHOT_BOUNDARIES=/absolute/path/to/reviewed-cuts.json` to forward that same reviewed cut evidence into the automatic semantic-appearance analysis. It is optional; the hook refuses a configured missing artifact.

## Relative-depth critic

`compare-relative-depth.py reference-depth.png rendered-depth.png depth-output/` compares any ffmpeg-decodable local depth maps. It uses rank correlation and normalized depth error after automatically accepting an inverted monocular-depth polarity, so it does not assume a provider's absolute scale. It also measures normalized depth-discontinuity edge F1: broad order can agree while an occlusion/silhouette edge is shifted. Low rank agreement emits `scene.depth_order`; low edge F1 emits `scene.depth_discontinuities` for camera, placement, silhouette, occlusion, or geometry repair. Feed it locally generated Depth Anything V2 or Video Depth Anything maps and a rendered depth pass; the script deliberately performs no model download or inference itself. [Depth Anything V2](https://github.com/DepthAnything/Depth-Anything-V2), [Video Depth Anything](https://github.com/DepthAnything/Video-Depth-Anything)

Pass `--reference-semantic-mask`, `--generated-semantic-mask`, and optionally `--profile`/`--class-name` to compare only pixels where both masks identify the same class (the profile focus by default). This prevents background depth from overwhelming the depth evidence for a tracked product, character, vehicle, or other focus object. Semantic-filtered comparisons require at least 16 overlapping pixels by default (`--minimum-compared-pixels`); insufficient support is reported as unavailable rather than producing a false geometry repair.

With those two semantic masks, the same command also compares every sufficiently
large pair of semantic classes by its median normalized depth, without requiring
the two masks to overlap at pixel level. It automatically picks depth polarity
that best explains all class pairs and emits `CLASS_DEPTH_ORDER_MISMATCH` only
when the remaining front/back order conflicts. This catches a chair behind a
desk, a character behind its prop, or a building part with incorrect occlusion
even when the camera has shifted. Tune `--minimum-class-depth-pixels`,
`--minimum-class-depth-separation`, and
`--minimum-class-depth-order-agreement` only against reviewed references.

For a local Transformers checkpoint, run `predict-depth-local.py reference.png reference-depth.png --model-directory /absolute/local/checkpoint`. It explicitly requires a local `config.json` and loads the processor/model with `local_files_only=True`; it never fetches weights. The output is normalized 16-bit relative depth, ready for the rank-based comparator. It also writes `reference-depth.png.provenance.json`, binding the source image, model configuration, output map, resolution, device, and their checksums so a depth repair can be audited or reproduced later.

For ordered reference-video frames, use `predict-depth-video-local.py frames/ depth-maps/ --model-directory /absolute/local/checkpoint`. It loads the model once, refuses a non-empty destination, enforces a common input resolution, and writes `depth_0000.png`… plus individual provenance sidecars and `relative-depth-video-manifest.json`. These maps are relative and model-dependent, so compare them to the renderer's corresponding depth passes rather than interpreting their values as metric distances.

For the official Video Depth Anything runner, convert its `*_depths.npz` with `convert-video-depth-anything-output.py depths.npz depth-maps/ --model-directory /local/video-depth-anything-small`. The converter uses one raw min/max range for the full sequence (not a separate range per frame), preserving temporal scale relationships, and writes a checksum-backed manifest before the normal video comparator consumes the maps.

`run-video-depth-anything-local.py input.mp4 depth-maps/ --python /local/venv/bin/python --repository /local/video-depth-anything --model-directory /local/video-depth-anything-small --encoder vits` performs both steps locally. It requires the official checkout's expected `checkpoints/video_depth_anything_vits.pth` (or selected encoder) to already be present, rather than downloading or mutating model files. The runner sets an invocation-local import path and Matplotlib cache, preserves the raw NPZ in a hidden sibling directory for audit, refuses to overwrite either output, and records the exact checkpoint path and SHA-256 in the canonical-map manifest.

The walkthrough can invoke that local stage after rendering: set `REFERENCE_RELATIVE_DEPTH_VIDEO=/absolute/path/to/source.mp4`, `REFERENCE_VIDEO_DEPTH_PYTHON`, `REFERENCE_VIDEO_DEPTH_REPOSITORY`, and `REFERENCE_VIDEO_DEPTH_MODEL_DIRECTORY`. It derives maps under the render artifact at `frames/reference-video-depth-anything/`, then passes them to the normal depth-video critic. This is mutually exclusive with a precomputed `REFERENCE_RELATIVE_DEPTH_VIDEO_DIR`; all model paths remain explicit local inputs and no network download occurs during rendering.

Set `REFERENCE_DEPTH_MODEL_AGREEMENT_DIRECTORY` to a second independently inferred trace of the same reviewed source to write `frames/reference-depth-model-agreement/` during the walkthrough. Its `DEPTH_MODEL_DISAGREEMENT` records are review-only uncertainty—not scene repair candidates—so model disagreement cannot automatically steer the renderer. Video Depth Anything manifests record the source-video SHA-256, and `predict-depth-video-local.py` carries the same identity when its frame directory came from `extract-video-reference-frames.sh`; when both compared traces provide it, a mismatch emits review-only `DEPTH_MODEL_SOURCE_PROVENANCE_MISMATCH` rather than falsely calling unrelated source footage consensus.

For a conservative automated loop, set `REFERENCE_DEPTH_REQUIRE_MODEL_AGREEMENT=1` with that second trace. The depth comparison remains available for review, but renderer-facing depth directives and candidates are withheld unless the model review has no warnings **and** reports `source_compatibility: match`; unavailable provenance is deliberately insufficient. Leave it at `0` when a reviewer, rather than the hook, decides how to handle model uncertainty.

`compare-relative-depth-video.py reference-depth-maps/ rendered-depth-maps/ depth-review/` compares matching map stems across a whole sequence. It emits a frame CSV, mean rank correlation, `DEPTH_AGREEMENT_TEMPORAL_STEP_HIGH` when agreement abruptly changes, and `DEPTH_POLARITY_FLIP` when the selected reference/render front-back orientation reverses across continuous samples. The latter prevents absolute rank correlation from hiding inconsistent occlusion interpretation. Pass `--shot-boundaries reviewed-cuts.json` to suppress only cross-cut temporal evidence; per-frame depth evidence remains visible. This is an advisory temporal-occlusion signal, not automatic scene mutation.

Pass `--reference-semantic-directory`, `--generated-semantic-directory`, and `--profile` to add class-pair relative-depth ordering for every video frame. Conventional `depth_0003.png` maps automatically pair with `semantic_0003.png` masks. The resulting `CLASS_DEPTH_ORDER_MISMATCH` evidence identifies an object relationship rather than letting broad background depth dominate the repair signal.

By default map stems must match exactly. Use `--alignment normalized` only when a renderer deliberately exports fewer evenly spaced depth samples than the reference sequence; it maps the first and last generated samples to the first and last reference maps and interpolates positions between them. The walkthrough hook uses this mode because its quality capture can sample a sparse subset of the requested frame range.

`compare-depth-model-video-traces.py first-depth-maps/ second-depth-maps/ depth-model-review/` compares two independently inferred reference traces without proposing scene edits. Low `DEPTH_MODEL_DISAGREEMENT` is review-only uncertainty: inspect models, source frames, and semantic correspondence before choosing either trace as render evidence.

The generic directive synthesizer maps `CLASS_DEPTH_ORDER_MISMATCH` to a named front/back relation control and both `DEPTH_AGREEMENT_TEMPORAL_STEP_HIGH` and `DEPTH_POLARITY_FLIP` to `timeline.depth_order_stability`. They remain alternatives for a renderer or reviewer to select, never direct scene edits.

## Structural RGB critic

`compare-image-structure-reference.py reference.png rendered-frames/ structure-output/` adds non-semantic visual evidence that is deliberately independent of a learned model: luminance correlation, gradient-magnitude correlation, and a one-pixel-tolerant edge F1. Its comparisons are useful for interior material boundaries, architectural lines, broad light/shadow layout, and camera alignment that remain invisible to palette masks. Correlation is unavailable for a flat image rather than being misreported as a match.

When `REFERENCE_APPEARANCE_IMAGE` is set, the walkthrough automatically writes `frames/reference-structure/` and converts low agreement to the generic `scene.image_structure` repair control. Tune the three `REFERENCE_STRUCTURE_*_THRESHOLD` environment values only against accepted examples; this critic complements, rather than replaces, semantic silhouettes, class-conditioned appearance, and relative depth.

Set `REFERENCE_RELATIVE_DEPTH_MAP=/absolute/path/to/reference-depth.png` to run this critic automatically after the walkthrough export. `REFERENCE_DEPTH_FRAME` selects a sampled frame (default `0000`), `REFERENCE_DEPTH_MINIMUM_RANK_CORRELATION` defaults to `0.75`, and `REFERENCE_DEPTH_MINIMUM_COMPARED_PIXELS` defaults to `16`. When `REFERENCE_SEMANTIC_MASK` is also set, comparison is automatically restricted to matching focus-class mask pixels.

## Local perceptual-feature critic

`compare-perceptual-reference-local.py` adds an optional learned similarity signal using a pre-downloaded DINOv2-compatible Transformers image encoder. It uses the encoder's pooled visual feature (or CLS token fallback) and cosine distance, so it can catch higher-level image disagreement that RGB error, edges, and canonical masks do not fully express. It also records mean/max DINO patch disagreement and the normalized screen position of the worst patch, making a learned failure inspectable rather than a single opaque score. It is advisory: use it after semantic framing is trustworthy, since a strong visual feature score must never override a wrong object identity or silhouette.

```bash
python3 scripts/compare-perceptual-reference-local.py reference.png rendered-frames/ perceptual-output/ \
  --model-directory /models/dinov2-base --maximum-feature-distance 0.25 --device cuda
python3 scripts/synthesize-scene-repair-directives.py \
  perceptual-output/reference-perceptual-repair-plan.json \
  perceptual-output/scene-repair-directives.json
```

The adapter checks for a local `config.json`, loads both processor and model with `local_files_only=True`, and never downloads weights. Keep the runtime and checkpoint outside the repository, record the chosen threshold with accepted reference examples, and inspect `reference-perceptual-repair-plan.json` for model/device provenance. Hugging Face documents DINOv2's `AutoImageProcessor`/`Dinov2Model` image-feature interface in its [DINOv2 model documentation](https://huggingface.co/docs/transformers/en/model_doc/dinov2).

To run this stage automatically after the walkthrough, set `REFERENCE_PERCEPTUAL_MODEL_DIRECTORY` with `REFERENCE_APPEARANCE_IMAGE`. `REFERENCE_PERCEPTUAL_PYTHON`, `REFERENCE_PERCEPTUAL_PYTHONPATH`, and `REFERENCE_PERCEPTUAL_DEVICE` select the isolated runtime. Set `REFERENCE_PERCEPTUAL_CALIBRATION` to an approved calibration JSON; any non-empty explicit `REFERENCE_PERCEPTUAL_MAXIMUM_*` value overrides that suggested threshold, otherwise the critic uses its conservative default. Set `REFERENCE_PERCEPTUAL_MAXIMUM_ADJACENT_FEATURE_DISTANCE` only after calibration to enable a learned temporal-continuity gate; it emits `timeline.perceptual_continuity` for high-level visual pops. `REFERENCE_PERCEPTUAL_MAXIMUM_PATCH_FEATURE_DISTANCE` optionally emits `scene.perceptual_locality` with a normalized worst-patch position for local investigation. When `REFERENCE_SEMANTIC_MASK` is also set, the render hook automatically passes it, the rendered semantic-video masks, and `SEMANTIC_PROFILE` (or the default profile) to the perceptual critic; `REFERENCE_PERCEPTUAL_MAXIMUM_CLASS_PATCH_FEATURE_DISTANCE` then emits targeted `class.<name>.perceptual_similarity` directives. `REFERENCE_PERCEPTUAL_MAXIMUM_PATCH_ALIGNMENT_DISPLACEMENT` additionally estimates coherent patch correspondence drift and, only above `REFERENCE_PERCEPTUAL_MINIMUM_PATCH_ALIGNMENT_MATCH_SIMILARITY`, emits an explicitly signed `scene.perceptual_patch_alignment` screen correction. The render script refuses a missing local `config.json` or missing reference image rather than downloading or falling back silently, then writes `frames/reference-perceptual/` CSV, plan, directives, and aggregated candidates.

Calibrate those policy values only from approved same-domain reference/render runs. Combine their `reference-perceptual-comparison.csv` artifacts with a documented quantile and safety margin:

```bash
python3 scripts/calibrate-perceptual-thresholds.py \
  approved-run-a/reference-perceptual-comparison.csv \
  approved-run-b/reference-perceptual-comparison.csv \
  --class-csv approved-run-a/semantic-perceptual-comparison.csv \
  --class-csv approved-run-b/semantic-perceptual-comparison.csv \
  --output perceptual-threshold-calibration.json \
  --quantile 0.95 --safety-factor 1.2
```

The optional class CSV inputs add `maximum_class_patch_feature_distance` to the
same calibration artifact. When semantic masks are supplied, the perceptual
critic uses that value unless an explicit class threshold overrides it. The
same class CSV can also calibrate `maximum_class_adjacent_feature_distance` for
class-specific video flicker; rows from an older calibration remain disabled
rather than guessed.

The output records every input, sample count, and policy value. It leaves the temporal threshold `null` when approved evidence contains no adjacent-frame measurements, rather than inventing a continuity limit from stills. Copy only reviewed suggested values into the corresponding `REFERENCE_PERCEPTUAL_*` environment variables.

## Semantic profiles and canonical mask contract

The default [scene-composition profile](../configs/semantic-profiles/scene-composition.json) is appropriate for the current Unity walkthrough, but the critic itself is generic. A profile declares named classes, unique exact RGB IDs, one background class, an optional `focus_class` used for the per-frame focus IoU gate, `minimum_component_pixels` to ignore tiny segmentation speckles, and optional `relations`. A relation has `name`, `source`, and `target` class names; it compares the source-to-target centroid vector in the generated mask with the reference. Use any compatible profile for a different scene type:

```bash
python3 scripts/compare-semantic-reference.py --profile /path/to/traffic-profile.json \
  reference.png generated-masks/ comparison-output/
```

For example, a traffic profile can use `vehicle` as focus and classes such as `road`, `building`, and `pedestrian`; a product profile can focus `product` with `background`, `support`, and `label`. Generated and reference masks must use the same selected profile.

[`product-composition.example.json`](../configs/semantic-profiles/product-composition.example.json) is a directly runnable non-castle template with product/support/label relations, stricter framing thresholds, and palette IDs. Copy it before adapting a production taxonomy.

Profiles can also include `reference_thresholds` to calibrate advisory repair gates per domain. Supported keys are `min_macro_iou`, `min_focus_iou`, `max_focus_centroid_distance`, `min_focus_bbox_iou`, `min_focus_boundary_f1`, `min_focus_area_ratio`, `max_focus_area_ratio`, `min_class_iou`, and `max_relation_drift`. Omitted keys retain the conservative defaults. Calibrate against approved reference/render pairs; do not loosen thresholds merely to suppress a useful failure.

The default scene-composition profile has this contract:

Masks must be non-antialiased RGB PNGs. Use nearest-neighbour resizing only. Every pixel is one of the exact values below; black is the only permitted unlabelled/background value.

| Class | RGB | Meaning |
|---|---|---|
| background | `0,0,0` | camera background / ignored area |
| subject | `255,0,0` | hero to preserve and frame |
| chair | `0,255,255` | seat/throne target |
| table | `0,255,0` | banquet/foreground table target |
| wall_or_tower | `255,255,0` | enclosing architecture |
| other_geometry | `255,0,255` | remaining intentional set geometry |

The Unity mask renderer emits the default palette directly. A reference segmentation model does not know the selected taxonomy by itself: map its object IDs or masks into the profile classes before comparison. Reject blended previews—the critic fails on unknown colours to prevent a false metric.

## Producing the reference mask

`propose-semantic-prompts-grounding-dino.py reference.png proposals.json --model-directory /local/grounding-dino --profile profile.json` can propose one highest-confidence box per profile class from a pre-downloaded local Grounding DINO checkpoint. Review the resulting JSON before passing it to SAM2; it is an accelerator for annotation, never an unreviewed source of canonical masks. Use `--frame N` when the source image is frame `N` of a video: the proposal then seeds the existing SAM2 video propagation at that exact frame. Grounding DINO is open-vocabulary, so the same profile-driven route works for products, architecture, vehicles, or characters. It loads with `local_files_only=True` and never downloads model weights. [Transformers Grounding DINO documentation](https://huggingface.co/docs/transformers/model_doc/grounding-dino)

`propose-semantic-prompts-owlv2.py` provides an independent local OWLv2 open-vocabulary detector under that same review contract. It accepts the same image, output, `--profile`, `--model-directory`, `--frame`, and `--device` arguments (plus `--threshold`, default `0.10`):

```bash
python3 scripts/propose-semantic-prompts-owlv2.py reference.png owlv2-proposals.json \
  --model-directory /local/owlv2 --profile profile.json
```

OWLv2 labels are mapped back through the profile’s canonical class names and query aliases, and conflicting aliases are rejected. It uses bare canonical aliases by default; set `detector_review.owlv2_query_template` in a profile (it must contain `{query}`, for example `a studio photo of {query}`) only after evaluating it against approved domain examples. Its JSON explicitly identifies the detector and remains review-required; use agreement or disagreement with Grounding DINO as additional annotation evidence, never as an automatic mask or renderer edit. [Transformers OWLv2 documentation](https://huggingface.co/docs/transformers/model_doc/owlv2)

Use `benchmark-owlv2-query-templates.py images/ template-benchmark.json --model-directory /local/owlv2 --profile profile.json` to evaluate bare aliases and `a photo of {query}` (or repeated `--template` values) across a representative local image set. It ranks templates by expected-class score coverage, then mean score, and records the result as review evidence; inspect boxes and masks before copying its recommendation into a profile.

For a frame sequence, `propose-semantic-video-owlv2.py frames/ owlv2-trace.json --model-directory /local/owlv2 --profile profile.json` loads OWLv2 once, records a frame-indexed proposal and adjacent box-continuity metrics for every PNG/JPEG frame. The trace schema intentionally matches the Grounding DINO trace, so a reviewer can distinguish detector instability from a genuine scene transition before investing in SAM2 propagation or repair work.

Compare independent traces with `compare-open-vocabulary-detector-traces.py grounding-dino-trace.json owlv2-trace.json detector-consensus/`. It writes per-class/frame IoU, centroid and visibility evidence plus a review-only plan. It also groups the same disagreement over consecutive frames (default two; tune with `--sustained-disagreement-frames`) so persistent video uncertainty is visible without mistaking it for a renderer repair request. Pass `--shot-boundaries reviewed-cuts.json` from `detect-video-shot-boundaries.py` to split sustained runs at reviewed cut transitions. A detector conflict means the taxonomy, aliases, and frame need inspection; it never asserts an object disappeared.

When two single-frame detector proposals agree, `propose-consensus-sam2-prompts.py grounding-dino.json owlv2.json consensus.json --profile profile.json` creates one coordinate-midpoint box per class meeting `--minimum-box-iou` (default `0.5`). The manifest retains both scores, queries, overlap, and rejected classes. It remains review-required before SAM2 and never promotes agreement into a canonical mask or scene change.

For video traces, `propose-consensus-video-sam2-prompts.py grounding-dino-trace.json owlv2-trace.json consensus-video.json --profile profile.json` selects one agreeing coordinate-midpoint box per class, preferring a frame whose neighbouring consensus boxes are most stable. It verifies the trace/profile taxonomy and writes the profile's semantic `z_order` for deterministic overlapping-mask composition. Supply `--shot-boundaries reviewed-cuts.json` to prevent a hard cut from creating false temporal support; it then selects one seed per class per reviewed shot span, so SAM2 can be seeded on both sides of a cut. The manifest reports every shot span with no selected seed and its profile-declared `unseeded_expected_classes`, which need reviewed manual prompts before treating the masks as complete semantic coverage. The frame index is retained for SAM2 video seeding. It is an annotation accelerator only: inspect the chosen frame and box before propagation.

After an exploratory or reviewed SAM2 image run, combine its detector proposal,
SAM2 review manifest, and pipeline provenance into one review-only audit:

```bash
python3 scripts/audit-model-segmentation-evidence.py proposals.json mask.review.json \
  mask.pipeline.json evidence-audit.json --profile profile.json
```

The audit records detector weakness, unprompted detected classes, empty or
low-score prompted masks, and whether unreviewed proposals were used. It never
changes prompts, masks, profiles, or scene controls; use it to decide what a
reviewer must inspect before accepting a canonical reference mask.
The model coordinator writes this audit automatically for exploratory image
runs (`--use-proposed-prompts`), then records its path in the pipeline manifest.

For a video run traced with `--trace-detector-video`, use the video counterpart
to aggregate detector persistence, SAM2 coverage, and frame-level disagreement
evidence:

```bash
python3 scripts/audit-model-segmentation-video-evidence.py detector-trace.json \
  sam2-video-review.json detector-segmentation-review-plan.json pipeline.json \
  evidence-audit.json --profile profile.json
```

It flags a focus whose visible canonical coverage falls below its review floor,
classes never segmented in the sequence, exploratory provenance, and carries
through the detector/SAM2 disagreement tasks. The coordinator writes this audit
automatically whenever a traced video run produces detector agreement evidence.
It also records every near-duplicate cross-class detector pair and, by default,
emits `DETECTOR_CROSS_CLASS_DUPLICATE_BOXES` only when the same pair recurs in
at least two frames (`--minimum-duplicate-frames`). This separates a transient
open-vocabulary ambiguity from a prompt/taxonomy failure that could contaminate
an entire propagated mask sequence.

For a fast model-based trace before segmentation, use the video proposal adapter. It loads the local detector once, records reviewed class boxes for every PNG/JPEG frame, and writes per-class box IoU, centroid step, area ratio, and disappearance evidence for each adjacent transition:

```bash
python3 scripts/propose-semantic-video-grounding-dino.py source-frames/ detector-video-trace.json \
  --profile configs/semantic-profiles/product-composition.example.json \
  --model-directory /models/grounding-dino-tiny --device cuda
```

The trace is deliberately proposal-only: detector flicker can reveal a source/render problem or a detection limitation, but it must be reviewed before it seeds SAM2 or any renderer mutation. Use it for products, characters, vehicles, and architecture without assuming a fixed taxonomy.

Profiles may opt into `detector_review.expected_classes` and a
`detector_review.minimum_score`. Every image proposal then records an evidence
row for each expected class and `missing_or_weak_classes`. This is deliberately
an annotation-review signal—not proof that a class is absent from the source or
render. Omit the section to check only the profile focus class, which preserves
safe behavior for older profiles and for scenes with optional props.

`detector_review.query_aliases` can map a canonical class to visual nouns that
an open-vocabulary detector is more likely to recognize, such as a generic
`support` class using `plate`, `pedestal`, or `box`. Alias detections are mapped
back to the canonical class before prompt review, so the renderer-facing
taxonomy remains stable across products, vehicles, characters, and architecture.
Review aliases alongside their boxes: do not use a broad alias that can describe
another canonical class (for example, a bottle label query that captures an
entire bottle). Each resulting box retains `detector_query`, making the actual
matched term inspectable in image and video proposal evidence.

Set `detector_review.query_mode` to `per_class` when alias terms compete with
other classes in a combined prompt. It keeps one loaded detector but performs a
separate forward pass for each canonical class; this costs more inference time
in exchange for more isolated, auditable class evidence. `combined` remains the
default for inexpensive broad proposals and should remain the choice when
per-class review produces duplicate cross-class boxes.

The profile-level `detector_review.duplicate_box_iou` (default `0.85`) also
flags near-identical boxes assigned to different canonical classes. This catches
per-class false positives—such as a detector calling an entire product both the
product and its label—before an unreviewed prompt can seed segmentation.

To compare two detector-policy traces against the same reviewed masks, run:

```bash
python3 scripts/compare-detector-query-policies.py semantic-video/ policy-review.json \
  combined-trace.json per-class-trace.json --profile profile.json
```

It ranks expected-class visibility agreement and box IoU while penalizing
duplicate cross-class boxes, then writes a review-only policy recommendation.
Inspect the candidate boxes before changing a profile; it never edits query
policy, masks, or a scene automatically.
Each video trace records the evaluated query mode, aliases, and duplicate-box
threshold in `detector_evidence`, so the comparison remains reproducible.

## Class-conditioned learned appearance

The local perceptual critic exposes `class_patch_distances` for pipelines that
already have matching canonical masks. It pools DINO patch-feature distance only
at token positions where reference and generated masks name the same class, and
emits `CLASS_PERCEPTUAL_FEATURE_DISTANCE_HIGH` when a class exceeds a calibrated
threshold. Its directive is scoped to `class.<name>.perceptual_similarity`, so
material, geometry, local lighting, or occlusion work can target the failing
class rather than applying a whole-frame learned score blindly. The default
`--minimum-class-patch-iou 0.5` requires enough reference/generated semantic
token overlap before class appearance advice is emitted; this avoids treating a
silhouette or framing failure as a material failure. For adjacent
generated frames it also pools each class's DINO tokens and records their
cosine distance. A calibrated `--maximum-class-adjacent-feature-distance`
emits `CLASS_PERCEPTUAL_TEMPORAL_DISCONTINUITY_HIGH`, which becomes
`timeline.class.<name>.perceptual_continuity`. The default
`--minimum-class-temporal-patch-iou 0.5` requires the class to retain enough
semantic token overlap across the two frames, suppressing material-flicker
advice when large camera/object motion or an intentional entrance/exit is the
more likely explanation.
The optional `--maximum-class-anchor-feature-distance` compares every eligible
class with its first visible generated frame. It catches gradual material,
lighting, or deformation drift that can remain under every adjacent-frame
threshold, and emits `CLASS_PERCEPTUAL_ANCHOR_DRIFT_HIGH` as
`timeline.class.<name>.perceptual_anchor_stability`.

```bash
python3 scripts/compare-perceptual-reference-local.py reference.png rendered-frames/ perceptual-output/ \
  --model-directory /models/dinov2-small --reference-semantic-mask reference-semantic.png \
  --generated-semantic-directory rendered-semantic/ --profile profile.json \
  --maximum-class-patch-feature-distance 0.20 --device cuda
```

Video traces retain the same per-frame evidence and additionally group each
consecutive weak/missing run in `detector_evidence.weak_or_missing_runs`. A
long run is more useful review evidence than a single detector flicker, but it
still cannot be promoted into an automatic scene deletion or visibility repair.

When both a detector trace and SAM2 canonical video masks exist for the same frames, compare their independent evidence before using either as a scene signal:

```bash
python3 scripts/compare-detector-segmentation-video.py detector-video-trace.json semantic-video/ agreement-output/ \
  --profile configs/semantic-profiles/product-composition.example.json
```

It writes per-frame/class detector-versus-mask box IoU, centroid distance, and area ratio, plus a review-only disagreement plan. A mismatch means review prompt taxonomy, detector evidence, and mask evidence; it intentionally does not produce an automatic renderer mutation because two annotators disagreeing is evidence uncertainty, not proof that the render is wrong.
The agreement CSV preserves each proposal's `detector_query`, so alias-derived
evidence remains auditable when inspecting a temporal disagreement.

When the same detector/mask visibility conflict persists for two or more adjacent
frames, the plan also adds one `DETECTOR_SEGMENTATION_SUSTAINED_VISIBILITY_DISAGREEMENT`
event with its full frame range. This collapses noisy per-frame reports into an
actionable temporal review while retaining the underlying rows for inspection.

For a detector-visible class that SAM2 omitted, generate a review-required later-frame box candidate without overwriting any reviewed prompt:

```bash
python3 scripts/propose-sam2-prompt-refinements.py reviewed-prompts.json detector-video-trace.json \
  agreement-output/detector-segmentation-review-plan.json refined-prompts.review.json \
  --profile configs/semantic-profiles/product-composition.example.json
```

Inspect every `added_review_candidates` entry, especially its class mapping and box, before using the refined file in a new SAM2 run. The bridge never changes an existing class/frame prompt or turns disagreement into an automatic scene mutation. It may add the same class at distinct later frames, because an occlusion, reveal, cut, or tracker loss can require fresh reviewed seeds in video; the SAM2 adapter preserves those separate prompts.

For a sustained detector-visible/SAM2-omitted run, the bridge selects only one
unreviewed detector box: it first favors spatial consistency with the other
detector boxes in that contiguous run, then detector confidence, and records
the selected `detector_temporal_box_consistency` plus its range in
`evidence.sustained_disagreement_runs`. This reduces the chance that a
one-frame open-vocabulary false positive becomes the recovery seed. Isolated
conflicts still retain their own later-frame candidates. Every proposed box
remains subject to explicit human approval.

When Grounding DINO and SAM2 use separate local Python environments, use the coordinator to make that handoff reproducible. It stops after writing a proposal by default, preserving the required review boundary:

```bash
python3 scripts/segment-reference-with-models.py reference.png reference-semantic.png \
  --profile configs/semantic-profiles/product-composition.example.json \
  --dino-python /models/dino-python/bin/python \
  --dino-model-directory /models/grounding-dino-tiny
```

Edit and approve the emitted `reference.grounding-dino-proposals.json`, then invoke SAM2 with that reviewed file:

```bash
python3 scripts/segment-reference-with-models.py reference.png reference-semantic.png \
  --profile configs/semantic-profiles/product-composition.example.json \
  --prompts reference.grounding-dino-proposals.json \
  --sam2-python /models/sam2-python/bin/python \
  --sam2-model-config configs/sam2.1/sam2.1_hiera_t.yaml \
  --sam2-checkpoint /models/sam2.1_hiera_tiny.pt
```

Pass a PNG/JPEG frames directory instead of an image to produce a propagated video mask sequence; `--keyframe N` chooses the proposal seed frame. Proposal and pipeline provenance files remain siblings of the video output directory so SAM2's empty-destination safety check is retained. `--use-proposed-prompts` is intentionally explicit and only appropriate for exploratory, non-canonical masks; every accepted reference still needs review.

For a shot that begins in an occlusion, on a cut, or during a reveal, use
`--auto-keyframe` while creating a new proposal. The coordinator traces every
sampled frame with the local detector, ranks frames by the number of expected
classes that meet the profile's detector score floor and then their combined
score, and uses the earliest exact tie. The emitted proposal and pipeline
manifest retain every candidate score and the selected frame. This only chooses
which detector box set to review; it does not approve a mask or turn detector
evidence into a renderer mutation. Because SAM2 otherwise propagates only
forward, a selected seed after frame zero is propagated in both directions;
the reviewed seed itself is unchanged and reverse results only fill earlier
frames.

Combine `--auto-keyframe` with `--shot-boundaries` to select one strongest
detector seed for every declared shot. The proposal retains a per-shot candidate
ranking and can contain the same canonical class at separate `frame` values;
SAM2 then uses an isolated bounded state for each selected shot. This remains
exploratory until every generated prompt/mask is reviewed.

To make a first cut candidate from the source frames, add
`--detect-shot-boundaries` with `--auto-keyframe`. It writes a sibling
`*.shot-boundaries.json` RGB hard-cut candidate, records it in the proposal
(and later pipeline) provenance, and uses its spans only to improve the new
detector proposal. The
candidate is never silently canonical: review it, then rerun with the explicit
`--shot-boundaries REVIEWED.json` when creating accepted masks. Tune its
conservative hard-cut sensitivity with `--shot-boundary-histogram-distance`
(default `0.30`).

```bash
python3 scripts/segment-reference-with-models.py reference-frames/ reference-semantic-video/ \
  --profile configs/semantic-profiles/product-still-life-video.example.json \
  --dino-python /models/dino-python --dino-model-directory /models/grounding-dino-tiny \
  --auto-keyframe
```

With reviewed prompts, add `--trace-detector-video` plus the local Grounding DINO runtime/model options to the coordinator's video invocation. After SAM2 writes masks, it produces sibling `*.grounding-dino-video-trace.json` and `*.detector-segmentation-agreement/` review artifacts. Use `--dino-pythonpath` and/or `--sam2-pythonpath` when either interpreter needs an isolated module path: the coordinator otherwise strips inherited `PYTHONPATH` for each child process so incompatible model environments cannot contaminate one another. This is an optional uncertainty check: a detector/mask disagreement is recorded for review and never becomes an automatic scene repair.

## Local model runtime

Keep model packages, checkpoints, and caches outside the repository. The validated
local setup uses a compact Grounding DINO Tiny checkpoint plus SAM2.1 Hiera Tiny,
an isolated Python 3.12 environment with CUDA Torch 2.5.1, and
`configs/sam2.1/sam2.1_hiera_t.yaml`. SAM2.1 requires current SAM2 code that
matches the checkpoint; its official installation guide recommends Python 3.10+
and PyTorch 2.5.1+. [SAM2 installation and checkpoint guide](https://github.com/facebookresearch/sam2)

Use the isolated environment's Python to invoke either SAM2 adapter. For video,
the adapter converts inputs to a temporary ordered JPEG sequence with numeric
stems (`000000.jpg`, `000001.jpg`, …), which current SAM2 video loaders require.
On CUDA it keeps model setup, prompt submission, and propagation in SAM2's
recommended bfloat16 autocast inference context, preventing mixed-dtype failures
when a reviewed prompt is first introduced on a later frame.
The optional SAM2 CUDA extension can be unavailable; in that case SAM2 reports
that hole filling is skipped, while image and video mask inference remains valid.
Always inspect the generated `*.review.json` before treating a mask as canonical.

SAM 2 is a suitable optional annotator because it supports promptable object masks for both images and video, including propagating prompted objects across a sequence. The repository includes `scripts/segment-reference-with-sam2.py`, an adapter that runs a locally installed SAM 2 checkpoint and converts reviewed prompts directly into the selected profile palette. It never downloads checkpoints or runs during a Unity render.

Install SAM 2, PyTorch, NumPy, and Pillow in a dedicated environment following the [official SAM 2 repository](https://github.com/facebookresearch/sam2), then create a prompt file such as:

```json
{
  "classes": [
    { "name": "subject", "points": [[620, 410, 1]], "box": [420, 180, 820, 690] },
    { "name": "chair", "points": [[940, 480, 1]] }
  ]
}
```

Run the adapter with local model assets:

```bash
python3 scripts/segment-reference-with-sam2.py reference.png prompts.json reference-semantic-mask.png \
  --profile configs/semantic-profiles/scene-composition.json \
  --model-config configs/sam2.1/sam2.1_hiera_l.yaml \
  --checkpoint /models/sam2.1_hiera_large.pt
```

Class names must exist in the profile. `points` are `[x, y, label]`, with `1` foreground and `0` negative; `box` is optional. Prompt the relevant regions, review the result, then use the accepted canonical PNG in the comparison loop. Do not treat automatic labels as ground truth; a wrong class mapping would drive the scene in the wrong direction. See the [SAM 2 paper](https://arxiv.org/abs/2408.00714).

The image adapter also writes a sibling `reference-semantic-mask.review.json`. It records the selected profile, dimensions, visible canonical-palette coverage after z-order composition, prompt provenance, and SAM 2's returned score where available. Review zero-coverage prompted classes, unexpectedly dominant classes, and weak model scores before allowing a reference mask to influence scene changes.

Use the dependency-free gate before accepting an image-review artifact:

```bash
python3 scripts/validate-semantic-review.py reference-semantic-mask.review.json \
  --minimum-focus-coverage 0.001 --minimum-sam2-score 0.50
```

It rejects a mismatched profile, malformed dimensions, missing classes, non-partitioning canonical coverage, an invisible focus class, and any available score below the requested floor. `REFERENCE_SEMANTIC_REVIEW=/absolute/path/to/reference-semantic-mask.review.json` makes the standard render command run its conservative default gate automatically when `REFERENCE_SEMANTIC_MASK` is also set. It intentionally does not require a review manifest: hand-authored canonical masks remain valid reference evidence.

For an existing reference video or a produced render sequence, use the matching temporal adapter. It accepts PNG/JPEG frames, makes a temporary ordered JPEG copy required by SAM 2's video predictor, propagates each class prompt, and writes `semantic_0000.png`, `semantic_0001.png`, and so on:

```bash
python3 scripts/segment-video-with-sam2.py reference-frames/ prompts.json reference-semantic-video/ \
  --profile configs/semantic-profiles/scene-composition.json \
  --model-config configs/sam2.1/sam2.1_hiera_l.yaml \
  --checkpoint /models/sam2.1_hiera_large.pt
```

Set `frame` on a prompt to annotate a later frame (default `0`). The adapter preserves source frames and refuses a non-empty output directory. It writes `sam2-video-review.json` beside the masks with per-frame visible canonical coverage and prompt provenance, so dropouts and coverage changes can be inspected without opening every mask. Review the propagated masks before treating them as reference evidence; prompt refinements are preferable to silently accepting tracking drift.

When `detect-video-shot-boundaries.py` identifies a reviewed cut, pass its JSON
to the adapter or coordinator with `--shot-boundaries`. The adapter creates a
separate SAM2 state for each span and refuses to run unless every span has at
least one reviewed prompt. A canonical class may therefore appear once per shot
at distinct `frame` values; duplicate prompts for the same class on the same
frame remain invalid. This prevents tracking memory from leaking across a cut.
Each per-frame review records the prompt frames eligible for its own shot in
`prompt_frames`, the selected `prompt_frame`, and the class's complete
cross-shot history in `all_prompt_frames`, so reviewers can distinguish the
actual local seed from provenance retained for the full video.
`validate-semantic-video-review.py` enforces this when `shot_boundaries` are
present: every shot needs reviewed prompt provenance, and no frame may attribute
its prompt to a seed outside its own declared span.

Validate that propagated reference before comparison with:

```bash
python3 scripts/validate-semantic-video-review.py reference-semantic-video/sam2-video-review.json
```

The gate validates every frame using the same canonical-coverage contract and rejects focus disappearance between the first and last visible focus frames (while allowing prompts that begin later or a focus that exits at the end). Set `REFERENCE_SEMANTIC_VIDEO_REVIEW=/absolute/path/to/sam2-video-review.json` with `REFERENCE_SEMANTIC_VIDEO_DIR` to run it automatically. Use `--maximum-interior-focus-dropouts N` only when reviewed occlusion is expected.

## Temporal mask quality

Use the dependency-free temporal analyzer on either Unity-generated semantic masks or reviewed SAM 2 masks:

```bash
python3 scripts/analyze-semantic-video.py frames/semantic-video/ frames/semantic-temporal/ \
  --profile configs/semantic-profiles/scene-composition.json
```

It writes per-transition focus temporal IoU, centroid step, area ratio, and each class's temporal IoU. It warns about focus disappearance, implausibly large focus movement, and nearly non-overlapping focus regions. The profile's optional `temporal.max_focus_centroid_step` and `temporal.min_focus_temporal_iou` control advisory thresholds; calibrate them against approved videos for each domain.

The analyzer also writes `semantic-temporal-repair-plan.json`. Feed it through `synthesize-scene-repair-directives.py` to obtain timeline controls such as `timeline.focus_motion_continuity`, `timeline.focus_motion_easing`, `timeline.focus_framing_continuity`, `timeline.focus_visibility`, `timeline.focus_screen_direction`, and `timeline.focus_screen_travel`, plus scene context-visibility/diversity controls. These describe a quality failure without assuming the desired motion path, so they remain useful for products, characters, vehicles, and architectural camera moves. Treat intentional cuts, entrances, exits, and edge compositions as reviewed exceptions rather than silently weakening a generic profile threshold.

Before interpreting adjacent-frame semantic or perceptual scores as motion,
inspect the RGB sequence for hard cuts:

```bash
python3 scripts/detect-video-shot-boundaries.py source-frames/ shot-boundaries.json \
  --minimum-histogram-distance 0.30
```

This independent critic compares normalized 16-bin RGB distributions and mean
luminance. It writes `SHOT_BOUNDARY_DETECTED` review tasks with the exact frame
transition, but never changes prompts, masks, renderer controls, or timing.
For a confirmed boundary, split the sequence or add reviewed SAM2 prompts for
each shot; do not treat cross-boundary focus movement, relation drift, or
learned-feature change as a continuous animation failure. Calibrate the
histogram threshold only against approved material because a flash, major
lighting change, or deliberate graphic transition can resemble a cut.

Pass the resulting report into temporal semantic analysis to retain the boundary
in CSV/repair-plan provenance and suppress only cross-boundary continuity
repairs. Per-frame visibility, composition, and action-safe checks remain on:

```bash
python3 scripts/analyze-semantic-video.py frames/semantic-video/ frames/semantic-temporal/ \
  --profile profile.json --shot-boundaries shot-boundaries.json
```

For every declared profile relation, temporal analysis also records normalized
relative-centroid drift. It is unchanged by shared camera motion but rises when
the linked classes move independently; values above the profile's existing
`reference_thresholds.max_relation_drift` emit `RELATION_TEMPORAL_DRIFT_HIGH`
and become `timeline.relation.<name>.relative_position` controls. This catches
an object sliding off its support, a rider separating from a vehicle, or a prop
drifting from a character even when each individual mask remains plausible.

## Comparing reference and generated videos

When both an existing render and a generated render have canonical semantic sequences, compare them directly:

```bash
python3 scripts/compare-semantic-videos.py reference-semantic-video/ generated-semantic-video/ comparison-output/ \
  --profile configs/semantic-profiles/scene-composition.json
```

The comparator uses semantic dynamic-time-warping by default, finding the lowest-cost monotonic frame correspondence from profile semantic evidence. Its alignment cost weights macro class agreement (50%), focus IoU (40% when visible), and focus centroid placement (10% when visible), so a plausible background match does not outrank the wrong hero action. This tolerates different sequence lengths and pacing without comparing unrelated actions. Its CSV records the selected alignment cost and normalized timing offset; a large offset produces a `SEMANTIC_TIMING_DRIFT_HIGH` repair task, so a good spatial match cannot silently hide incorrect event timing. Use `--alignment normalized_time` for the original nearest normalized-time baseline when evaluating deliberately locked timing.

It produces per-frame CSV metrics and a `reference-semantic-video-repair-plan.json` with the same generic, ranked repair tasks as the single-image critic. It is a composition/semantic signal, not a substitute for reviewing timing or motion style.

When both sequences contain declared cuts, supply their matching RGB boundary
reports to align each corresponding shot independently:

```bash
python3 scripts/compare-semantic-videos.py reference-semantic/ generated-semantic/ comparison-output/ \
  --profile profile.json --reference-shot-boundaries reference-shot-boundaries.json \
  --generated-shot-boundaries generated-shot-boundaries.json
```

Both reports are required together. When they define the same number of shots,
DTW cannot match across paired cuts; the CSV records `reference_shot` and
`generated_shot`, and focus transition dynamics are unavailable at boundaries
rather than misreported as animation or camera mismatch. If the shot counts
differ, comparison still writes its evidence but falls back to global alignment
and emits high-priority `SEMANTIC_SHOT_COUNT_MISMATCH` / `timeline.shot_structure`
repair advice. Resolve the cut structure before trusting local cross-shot timing
or composition recommendations.

For adjacent generated frames that align to adjacent reference frames, the CSV also records reference-versus-generated focus transition dynamics: temporal-IoU error, screen-space motion-step error, and logarithmic visible-area-ratio error. This prevents a sequence from hiding incorrect speed, silhouette evolution, or zoom behavior behind individually plausible frames. The corresponding `REFERENCE_FOCUS_*_MISMATCH` tasks become `timeline.focus_motion_reference` or `timeline.focus_framing_reference` controls. Profile `reference_thresholds` can calibrate `max_focus_temporal_iou_error`, `max_focus_motion_step_error`, and `max_focus_area_ratio_log_error`; their defaults are deliberately advisory and should be tuned only using accepted target sequences.

The CSV also preserves normalized signed focus-motion vectors. This catches a
reversed path that has the same speed and would therefore pass a scalar
motion-step comparison. Above
`reference_thresholds.max_focus_motion_vector_error` (default `0.10`), it emits
`REFERENCE_FOCUS_MOTION_DIRECTION_MISMATCH` with a signed velocity correction
for the same `timeline.focus_motion_reference` control.

For three or more aligned continuous frames, the critic also compares signed
changes in that velocity. This identifies mismatched acceleration, easing, and
jerk even when the rendered path eventually reaches the correct screen position.
`reference_thresholds.max_focus_motion_acceleration_error` (default `0.10`)
emits `REFERENCE_FOCUS_MOTION_ACCELERATION_MISMATCH`, mapped to
`timeline.focus_motion_easing` with a signed acceleration correction. The value
is unavailable across cuts or missing focus evidence rather than inferred.

The same transition also records `class_motion_errors` for every non-background
canonical class visible in both frames. Each row preserves reference and
generated normalized centroid-velocity vectors plus a signed correction, so a
moving support, vehicle, character, architectural element, or product can be
repaired without conflating it with focus motion. Above the optional
`reference_thresholds.max_class_motion_step_error` (default `0.10`), the critic
emits `REFERENCE_CLASS_MOTION_STEP_MISMATCH`, which becomes the generic
`timeline.class.<name>.screen_motion` velocity control. It is semantic motion
evidence rather than raw optical flow: reviewed segmentation keeps the signal
class-scoped and interpretable through texture and lighting changes. Optical
flow is a complementary pixel-motion field, as described in the
[OpenCV optical-flow documentation](https://docs.opencv.org/trunk/d4/dee/tutorial_optical_flow.html),
but should not replace reviewed object identity for scene repair.

The CSV also records `class_visibility_events` whenever the aligned reference
and generated transitions disagree about a canonical class entering, exiting,
remaining visible, or remaining absent. This covers revealed or occluded objects
that cannot yield a centroid-motion vector. Each mismatch emits
`REFERENCE_CLASS_VISIBILITY_EVENT_MISMATCH` and becomes
`timeline.class.<name>.visibility` with the reference event as its target. Cut
boundaries remain excluded, so an intentional edit is not mistaken for a
culling, animation, or camera-framing error.

For profiles with declared relations, `relation_motion_errors` compares each
source-to-target vector's *change* across the aligned transition. Shared camera
motion cancels from this measure, exposing errors such as a product sliding on
its support, a character separating from a vehicle, or a prop failing to stay
parented to its carrier. A calibrated
`reference_thresholds.max_relation_motion_step_error` (default `0.10`) emits
`REFERENCE_RELATION_MOTION_MISMATCH`, which becomes
`timeline.relation.<name>.relative_motion` with a signed correction. This is a
compact, reviewable dynamic-scene-graph signal; research on dynamic scene graphs
likewise treats temporal object-relation changes as essential video evidence
([DSG-DETR](https://arxiv.org/abs/2112.09828)).

Set `REFERENCE_SEMANTIC_VIDEO_DIR=/absolute/path/to/reference-semantic-video` in `.env` to run this comparison automatically after `./docker/render-spider-castle-walkthrough.sh`. Set `REFERENCE_SEMANTIC_VIDEO_SHOT_BOUNDARIES` and `GENERATED_SEMANTIC_VIDEO_SHOT_BOUNDARIES` together when both sequences have reviewed cut reports; the render hook refuses either path alone. The render command writes its report under `frames/reference-semantic-video/`; it can be used alongside `REFERENCE_SEMANTIC_MASK` when both a key-frame and full-sequence target are useful. Leave it empty to skip only the optional reference-video critic.

For long or high-resolution sequences, set `REFERENCE_SEMANTIC_VIDEO_ANALYSIS_WIDTH` to a positive maximum width (for example `640`). The comparator validates exact palette IDs at each mask's native resolution, then resizes integer class IDs—not RGB pixels—to an aspect-preserving nearest-neighbour grid. It records the chosen dimensions in its JSON and Markdown outputs and never upscales; leave the variable unset for native-resolution analysis.

## How to act on findings

- Low **subject IoU**: correct camera follow distance, hero scale, travel path, or occluding set pieces.
- High **focus centroid drift**: move the object in the world or pan/track the camera toward the reference location. It is normalized by image diagonal, so it is comparable across resolutions. The repair task additionally contains `generated_minus_reference_screen_offset` and its negated `suggested_screen_correction`; X is rightward and Y is downward in image coordinates, each normalized to the corresponding image dimension.
- **Focus action-safe-area violation**: the visible focus crosses the profile’s `temporal.safe_area_margin` inset. The repair plan maps this to `focus.action_safe_area`; reframe or move the focus inside the inset unless the edge composition is explicitly intentional.
- Low **focus bounding-box IoU**: the focus may have broadly similar pixels but the wrong image extent. Adjust camera framing, scale, pose, or occlusion before refining the mesh silhouette. This measures overlap of the two enclosing pixel boxes and is unavailable when either focus mask is absent.
- Low **focus boundary F1**: the focus outline differs even after allowing one pixel of label/render edge tolerance. Repair mesh silhouette, animation pose, scale, or occlusion after matching framing; its directive maps to `focus.silhouette`.
- High **semantic timing drift**: visual content aligned only after a large normalized-time shift. Adjust animation speed, shot timing, or camera-path keyframes; use normalized-time alignment when the reference timing must be fixed exactly.
- Incorrect **focus area ratio**: rescale the object, alter camera distance/FOV, or remove an occluder. A value above 100% means the generated focus occupies more visible area than the reference.
- Non-zero **focus component delta**: find missing/duplicated objects or unwanted fragmentation. Components use 4-connectivity and ignore regions smaller than `minimum_component_pixels`; keep that threshold below the smallest meaningful visible object for the selected profile.
- High **relation drift**: preserve both classes but repair their relative arrangement—move either object, adjust the camera, or correct occlusion. This catches a plausible isolated object in the wrong composition.
- Low **wall/tower IoU** or scene coverage: close the room, restore architectural silhouette, or alter the camera angle.
- Low **chair/table IoU**: move the prop or change the shot framing; do not relabel generated geometry to hide the difference.
- Low **macro IoU** with reasonable subject IoU: inspect the class rows to identify the missing composition element, then revise the scene generator.

The CSV exposes each configured class as `class_<name>_iou`, `reference_<name>_coverage`, and `generated_<name>_coverage`. These columns are intentionally profile-driven, so a product, vehicle, or interior profile gets the same diagnostic detail without castle-specific code.

The default warnings are deliberately advisory: macro class IoU below 35% across the sampled sequence and any focus-class IoU below 20%. Calibrate them only against approved reference/render pairs, never by suppressing a failing comparison.
