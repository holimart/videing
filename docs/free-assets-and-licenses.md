# Free assets, animations, backgrounds, and licensing

“Free” is not a license. For every downloaded item, retain its source URL, author, exact license/version, download date, original file path, changes made, and required credit in [`asset-manifest.template.md`](asset-manifest.template.md). This is production guidance, not legal advice.

| Need | Good source | Practical license rule |
| --- | --- | --- |
| Unity-native packs | [Unity Asset Store](https://assetstore.unity.com/) — filter *Free* | Usually Standard Asset Store EULA; use in a project/output but do not redistribute standalone source assets. Inspect each listing and its EULA. |
| Stylized models, sprites, UI, audio | [Kenney](https://kenney.nl/assets) | [CC0](https://kenney.nl/support); excellent default, attribution not required. |
| Stylized modeled environments, props, monsters | [Quaternius](https://quaternius.com/) | CC0 on the individual free pack page; verify the actual free-pack contents before depending on it. Prefer FBX for Unity. |
| PBR textures, HDRIs, models | [Poly Haven](https://polyhaven.com/) and [ambientCG](https://ambientcg.com/) | Both provide assets under CC0; select sane texture resolution for the shot. |
| Human characters and motion | [Adobe Mixamo](https://www.mixamo.com/) | Royalty-free output use under its [FAQ](https://helpx.adobe.com/creative-cloud/faq/mixamo-faq.html); do not redistribute raw characters/animations. |
| Open models, sprites, music, SFX | [OpenGameArt](https://opengameart.org/) | Per-asset license: prefer CC0, then CC-BY with credits; review GPL/LGPL before using. |
| Foley/environment audio | [Freesound](https://freesound.org/) | Filter CC0 when possible; CC-BY requires credit, CC-BY-NC is unsuitable for commercial/unclear use. See its [license FAQ](https://freesound.org/help/faq/). |
| Stock plates, images, music | [Pixabay](https://pixabay.com/) | Its custom [Content License](https://pixabay.com/service/license-summary/) forbids standalone redistribution and has people/logo/music restrictions; retain proof and consider Content ID risk. |
| Film-quality source material | [Blender Open Movies](https://studio.blender.org/films/) | License differs per film/asset; many are CC-BY, so preserve required credits. |

## Quick license rule

- **CC0:** preferred; commercial use/modification allowed, attribution optional.
- **CC-BY:** usable with complete final credits/manifest attribution.
- **CC-BY-SA:** pause for release review; share-alike obligations can matter for adaptations.
- **NC:** do not use for monetized, sponsored, client, or uncertain commercial work.
- **Marketplace/custom “royalty-free”:** final video may be allowed while raw redistribution is forbidden; read the actual terms.

## Import without creating a maintenance problem

Store originals at `$ASSET_SOURCE_ROOT` and derivative/converted work at `$ASSET_PROCESSED_ROOT`. Import only the project-ready copy. Use the external Unity project’s `Assets/External/<source>` for untouched vendor material, and keep project-owned prefabs/materials elsewhere. Follow the [model-first policy](model-first-policy.md): use models and their authored textures before making fallback primitives.

For Mixamo, download one character **with skin**, then motion files **without skin**. Set the character Rig to Humanoid/Create From This Model, and each motion to Copy From Other Avatar; inspect bone mapping and every clip. Unity's [avatar configuration guide](https://docs.unity3d.com/Manual/ConfiguringtheAvatar.html) is the reference.

For PBR materials, wire base color, normal (mark as Normal Map), AO, and metallic/roughness according to the active URP/HDRP shader's expected map packing. Test every source on a small turntable under the project color space before using it in a shot.
