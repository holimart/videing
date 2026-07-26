# External reference fixtures

Large downloaded source images stay outside the repository at
`$ASSET_PROCESSED_ROOT/reference-fixtures/`. This directory records their
provenance and immutable checksums so a fixture can be reacquired and reviewed.

| Local filename | Source | Intended exercise | SHA-256 |
| --- | --- | --- | --- |
| `pexels-perfume-pedestal-7670683.jpg` | [Pexels: Minimalist perfume bottle on a pedestal](https://www.pexels.com/photo/a-perfume-bottle-over-a-white-box-7670683/) (author: alleksana; Pexels marks it free to use) | Vertical product, support/pedestal, large backdrop, soft background | `e5b025653c5aab9f871cef71d616707be483b000cbf9f96450122b8521232c36` |
| `pexels-skincare-plate-8100816.jpg` | [Pexels: Products on a Plate](https://www.pexels.com/photo/products-on-a-plate-8100816/) (author: Polina; Pexels marks it free to use) | Top-down product and plate/support, unlike the frontal pedestal layout | `34c13f8bd0280cc9efe6bb8b0104c2a4700368c9311503e548d00bbfd8e3ae14` |
| `unsplash-reading-nook-4Z_FFwTb2Sg.jpg` | [Unsplash: brown fabric chair near beige floor lamp](https://unsplash.com/photos/brown-fabric-chair-near-beige-floor-lamp-4Z_FFwTb2Sg) (author: Joshua Newton; Unsplash marks it free to use) | Interior composition with chair, lamp, window, radiator, plant, strong daylight, and occlusion | `7f17fdccc57469dd7b4611a660794bd88840fd32ccafeb84195f3b85f3471887` |
| `wikimedia-office-desk-window.jpg` | [Wikimedia Commons: Wikimedia Foundation office in San Francisco – External view and a working desk](https://commons.wikimedia.org/wiki/File:Wikimedia_Foundation_office_in_San_Francisco_-_External_view_and_a_working_desk.jpg) (author: सरोज कुमार ढकाल; CC BY-SA 3.0) | Independent desk/window/chair interior with strong exterior detail and no declared plant or laptop; exercises both positive and negative open-vocabulary evidence | `1474cafbefec8bdd51340c7e9cc2c0d5603302afab83b32250313e847a8b2137` |
| `pexels-perfume-motion-8447672.mp4` | [Pexels: Video of a Perfume Bottle](https://www.pexels.com/video/video-of-a-perfume-bottle-8447672/) (author: MART PRODUCTION; Pexels marks it free to use) | Real vertical product-video motion with bottle, tabletop, vase, flowers, focus change, and lighting variation | `d12e7068afd450fb5cc4e819e1ea115f6902ea2145e6256b6f4eeb54134b5a61` |
| `pexels-workspace-plants-9583769.mp4` | [Pexels: Workspace Inside a House with Indoor Plants](https://www.pexels.com/video/workspace-inside-a-house-with-indoor-plants-9583769/) (author: Taryn Elliott; Pexels marks it free to use) | Horizontal interior/workspace motion with a desk, laptop, chair, plants, window, and camera movement; distinct from the product still life | `0e7d02f148a44d58b6d93f5ede774792ff293065ef376c79e9efaeef23e20b70` |

These sources are candidate reference material, not canonical masks. Review the
source licence and create/approve semantic prompts before it participates in a
comparison or render-repair decision.

`unsplash-reading-nook-4Z_FFwTb2Sg.exploratory-semantic.png` is an explicitly
non-canonical SAM2 candidate created from fresh Grounding DINO boxes. Its
pipeline manifest records `automatic_proposals_used: true`; the detector did
not find the declared plant class, so the candidate must be reviewed and
prompt-refined before it can become reference evidence.
Its sibling `.evidence-audit.json` records both conditions as review tasks and
does not promote or alter the candidate.

`wikimedia-office-desk-window.exploratory-owlv2.json` is a separate,
review-only OWLv2 still-image probe. It intentionally uses the workspace
profile but is not a workspace clip: desk and window meet its configured
evidence threshold, chair is weak, and plant/laptop are absent. This prevents
the pipeline from silently converting a profile's declared classes into claims
about every scene.

`pexels-workspace-plants-9583769.mp4` was sampled into four temporary frames
with the `workspace-interior-video.example.json` profile. Its first exploratory
Grounding-DINO/SAM2 run found laptop, chair, and window but no detector evidence
for the declared desk or plant classes. The generated video masks and temporal
report therefore remain non-canonical; add or reject reviewed prompts for those
classes before using this source as reference evidence.

The reviewed companion prompts and canonical mask use the same basename with
`.reviewed-prompts.json`, `.semantic.png`, `.semantic.review.json`, and
`.semantic.pipeline.json`. The current mask SHA-256 is
`76108e25a91f3a6d96a9087dfd5789db92805350fe02ee545f5c342526e6b7c7`.
