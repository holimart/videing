# Model-first scene policy

This project makes scripted Unity videos, not primitive-model showcases. Starting now, all visual scene work follows this order:

1. Search licensed reusable models, animation clips, PBR materials, and HDRIs.
2. Select a compatible file format (prefer FBX for Unity-native import; use glTF only with a pinned importer).
3. Save originals, source URL, author, license, date, checksum, and conversion notes on `$ASSET_SOURCE_ROOT` / `$ASSET_LICENSE_ROOT`.
4. Import the vendor mesh unchanged into `$UNITY_PROJECT_PATH/Assets/External/<vendor>/` and build project-owned materials/prefabs around it.
5. Use a primitive only as a temporary, visibly named `BLOCKOUT` or `FALLBACK` object. Replace it before release.

Approved default search order:

- **Kenney CC0:** coherent low-poly architecture, furniture, food, and props; FBX is preferred.
- **Quaternius CC0:** stylized fantasy/dungeon modules, props, and animated creatures; verify what is included in the free download.
- **Poly Haven CC0:** higher-detail hero furniture, lighting fixtures, statues, PBR sets, and HDRIs.
- **OpenGameArt:** use only when the individual asset license is confirmed (prefer CC0) and preserve the listing URL.

The current `SpiderKingThroneRoomGenerator` is a renderer-validation prototype and still contains fallback geometry. It must not be extended with additional primitives; the next art pass replaces it with imported CC0 models, starting with the downloaded Kenney architecture/furniture/food libraries and the CC0 animated spider source.
