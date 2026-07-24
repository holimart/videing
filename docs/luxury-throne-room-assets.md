# Luxury throne-room CC0 asset library

Run `scripts/download-luxury-cc0-assets.sh` to acquire the curated starter library into `$ASSET_SOURCE_ROOT/polyhaven-luxury-cc0`. It writes exact source URLs and SHA-256 checksums to `$ASSET_LICENSE_ROOT/polyhaven-luxury-cc0-manifest.tsv`.

Selected assets: white marble, marble mosaics, dark wood, gold crepe satin, cobblestone, chandelier, brass vase, brass goblets, and a warm church-interior HDRI. These are intentionally chosen for a sumptuous fairytale palace rather than a generic asset dump.

Every downloaded item is from Poly Haven under CC0. Use is unrestricted, including commercial use; attribution is not required, though Poly Haven appreciates it. The source site and license are recorded in the generated manifest: [Poly Haven license](https://polyhaven.com/license), [Poly Haven API](https://polyhaven.com/our-api).

The `.gltf` props are source assets for a future glTF importer pass. The 2K PBR material maps can be copied into the external Unity project and used immediately by the scene generator. Do not commit downloaded binaries or private render assets.

Status, 2026-07-23: the library was downloaded (24 files / approximately 46 MB), the five PBR material sets were installed into `$UNITY_PROJECT_PATH/Assets/External/CC0Luxury/materials`, and the materialized render was verified at `$RENDER_DRAFT_ROOT/spider-king/spider-king-throne-room-pbr-v2.mp4`.
