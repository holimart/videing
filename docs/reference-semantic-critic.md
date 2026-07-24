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

The command is offline once the two mask sources exist. It writes a stable CSV and Markdown report with per-frame pixel agreement, macro class IoU, per-class reference/generated coverage and IoU, focus-class IoU/coverage, focus-area ratio, focus-centroid drift, visible focus-component counts, and identified coverage. It never alters either source mask or render frame.

Set `REFERENCE_SEMANTIC_MASK=/absolute/path/to/reference-semantic-mask.png` in `.env` to run the same comparison automatically after `./docker/render-spider-castle-walkthrough.sh`. Leave it empty when there is no reviewed reference target; an unset target does not weaken the ordinary geometry/render quality gates.

## Semantic profiles and canonical mask contract

The default [scene-composition profile](../configs/semantic-profiles/scene-composition.json) is appropriate for the current Unity walkthrough, but the critic itself is generic. A profile declares named classes, unique exact RGB IDs, one background class, an optional `focus_class` used for the per-frame focus IoU gate, and `minimum_component_pixels` to ignore tiny segmentation speckles. Use any compatible profile for a different scene type:

```bash
python3 scripts/compare-semantic-reference.py --profile /path/to/traffic-profile.json \
  reference.png generated-masks/ comparison-output/
```

For example, a traffic profile can use `vehicle` as focus and classes such as `road`, `building`, and `pedestrian`; a product profile can focus `product` with `background`, `support`, and `label`. Generated and reference masks must use the same selected profile.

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

SAM 2 is a suitable optional annotator because it supports promptable object masks for both images and video, including propagating prompted objects across a sequence. Prompt the hero and relevant architectural/furniture regions, review the result, then compose the accepted class masks using the canonical palette above. Do not treat automatic labels as ground truth; a wrong class mapping would drive the scene in the wrong direction. The current critic stays dependency-free and consumes the reviewed output rather than downloading model checkpoints during a render. See the [official SAM 2 repository](https://github.com/facebookresearch/sam2) and the [SAM 2 paper](https://arxiv.org/abs/2408.00714).

## How to act on findings

- Low **subject IoU**: correct camera follow distance, hero scale, travel path, or occluding set pieces.
- High **focus centroid drift**: move the object in the world or pan/track the camera toward the reference location. It is normalized by image diagonal, so it is comparable across resolutions.
- Incorrect **focus area ratio**: rescale the object, alter camera distance/FOV, or remove an occluder. A value above 100% means the generated focus occupies more visible area than the reference.
- Non-zero **focus component delta**: find missing/duplicated objects or unwanted fragmentation. Components use 4-connectivity and ignore regions smaller than `minimum_component_pixels`; keep that threshold below the smallest meaningful visible object for the selected profile.
- Low **wall/tower IoU** or scene coverage: close the room, restore architectural silhouette, or alter the camera angle.
- Low **chair/table IoU**: move the prop or change the shot framing; do not relabel generated geometry to hide the difference.
- Low **macro IoU** with reasonable subject IoU: inspect the class rows to identify the missing composition element, then revise the scene generator.

The CSV exposes each configured class as `class_<name>_iou`, `reference_<name>_coverage`, and `generated_<name>_coverage`. These columns are intentionally profile-driven, so a product, vehicle, or interior profile gets the same diagnostic detail without castle-specific code.

The default warnings are deliberately advisory: macro class IoU below 35% across the sampled sequence and any focus-class IoU below 20%. Calibrate them only against approved reference/render pairs, never by suppressing a failing comparison.
