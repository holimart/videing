#!/usr/bin/env bash
# Download a curated, renderer-friendly CC0 luxury-fantasy starter library.
# Files live on external storage; this script and the manifest are the provenance record.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
set -a
# shellcheck disable=SC1090
source "$ROOT_DIR/.env"
set +a

DEST="$ASSET_SOURCE_ROOT/polyhaven-luxury-cc0"
MANIFEST="$ASSET_LICENSE_ROOT/polyhaven-luxury-cc0-manifest.tsv"
USER_AGENT='videing-asset-pipeline/1.0 (+local Unity video project)'

command -v curl >/dev/null || { echo 'curl is required.' >&2; exit 69; }
command -v sha256sum >/dev/null || { echo 'sha256sum is required.' >&2; exit 69; }
mkdir -p "$DEST" "$(dirname "$MANIFEST")"

# asset-id | local-relative-path | direct CC0 asset URL
ASSETS=(
  'marble_01|materials/marble_01/marble_01_diff_2k.jpg|https://dl.polyhaven.org/file/ph-assets/Textures/jpg/2k/marble_01/marble_01_diff_2k.jpg'
  'marble_01|materials/marble_01/marble_01_nor_dx_2k.jpg|https://dl.polyhaven.org/file/ph-assets/Textures/jpg/2k/marble_01/marble_01_nor_dx_2k.jpg'
  'marble_01|materials/marble_01/marble_01_rough_2k.jpg|https://dl.polyhaven.org/file/ph-assets/Textures/jpg/2k/marble_01/marble_01_rough_2k.jpg'
  'marble_mosaic_tiles|materials/marble_mosaic_tiles/marble_mosaic_tiles_diff_2k.jpg|https://dl.polyhaven.org/file/ph-assets/Textures/jpg/2k/marble_mosaic_tiles/marble_mosaic_tiles_diff_2k.jpg'
  'marble_mosaic_tiles|materials/marble_mosaic_tiles/marble_mosaic_tiles_nor_dx_2k.jpg|https://dl.polyhaven.org/file/ph-assets/Textures/jpg/2k/marble_mosaic_tiles/marble_mosaic_tiles_nor_dx_2k.jpg'
  'marble_mosaic_tiles|materials/marble_mosaic_tiles/marble_mosaic_tiles_rough_2k.jpg|https://dl.polyhaven.org/file/ph-assets/Textures/jpg/2k/marble_mosaic_tiles/marble_mosaic_tiles_rough_2k.jpg'
  'dark_wood|materials/dark_wood/dark_wood_diff_2k.jpg|https://dl.polyhaven.org/file/ph-assets/Textures/jpg/2k/dark_wood/dark_wood_diff_2k.jpg'
  'dark_wood|materials/dark_wood/dark_wood_nor_dx_2k.jpg|https://dl.polyhaven.org/file/ph-assets/Textures/jpg/2k/dark_wood/dark_wood_nor_dx_2k.jpg'
  'dark_wood|materials/dark_wood/dark_wood_rough_2k.jpg|https://dl.polyhaven.org/file/ph-assets/Textures/jpg/2k/dark_wood/dark_wood_rough_2k.jpg'
  'crepe_satin|materials/crepe_satin/crepe_satin_diff_2k.jpg|https://dl.polyhaven.org/file/ph-assets/Textures/jpg/2k/crepe_satin/crepe_satin_diff_2k.jpg'
  'crepe_satin|materials/crepe_satin/crepe_satin_nor_gl_2k.jpg|https://dl.polyhaven.org/file/ph-assets/Textures/jpg/2k/crepe_satin/crepe_satin_nor_gl_2k.jpg'
  'crepe_satin|materials/crepe_satin/crepe_satin_rough_2k.jpg|https://dl.polyhaven.org/file/ph-assets/Textures/jpg/2k/crepe_satin/crepe_satin_rough_2k.jpg'
  'cobblestone_floor_08|materials/cobblestone_floor_08/cobblestone_floor_08_diff_2k.jpg|https://dl.polyhaven.org/file/ph-assets/Textures/jpg/2k/cobblestone_floor_08/cobblestone_floor_08_diff_2k.jpg'
  'cobblestone_floor_08|materials/cobblestone_floor_08/cobblestone_floor_08_nor_dx_2k.jpg|https://dl.polyhaven.org/file/ph-assets/Textures/jpg/2k/cobblestone_floor_08/cobblestone_floor_08_nor_dx_2k.jpg'
  'cobblestone_floor_08|materials/cobblestone_floor_08/cobblestone_floor_08_rough_2k.jpg|https://dl.polyhaven.org/file/ph-assets/Textures/jpg/2k/cobblestone_floor_08/cobblestone_floor_08_rough_2k.jpg'
  'Chandelier_01|models/Chandelier_01/Chandelier_01_2k.gltf|https://dl.polyhaven.org/file/ph-assets/Models/gltf/2k/Chandelier_01/Chandelier_01_2k.gltf'
  'Chandelier_01|models/Chandelier_01/Chandelier_01.bin|https://dl.polyhaven.org/file/ph-assets/Models/gltf/4k/Chandelier_01/Chandelier_01.bin'
  'Chandelier_01|models/Chandelier_01/Chandelier_01_diff_2k.jpg|https://dl.polyhaven.org/file/ph-assets/Models/jpg/2k/Chandelier_01/Chandelier_01_diff_2k.jpg'
  'brass_vase_03|models/brass_vase_03/brass_vase_03_2k.gltf|https://dl.polyhaven.org/file/ph-assets/Models/gltf/2k/brass_vase_03/brass_vase_03_2k.gltf'
  'brass_vase_03|models/brass_vase_03/brass_vase_03.bin|https://dl.polyhaven.org/file/ph-assets/Models/gltf/4k/brass_vase_03/brass_vase_03.bin'
  'brass_vase_03|models/brass_vase_03/brass_vase_03_diff_2k.jpg|https://dl.polyhaven.org/file/ph-assets/Models/jpg/2k/brass_vase_03/brass_vase_03_diff_2k.jpg'
  'brass_goblets|models/brass_goblets/brass_goblets_2k.gltf|https://dl.polyhaven.org/file/ph-assets/Models/gltf/2k/brass_goblets/brass_goblets_2k.gltf'
  'brass_goblets|models/brass_goblets/brass_goblets.bin|https://dl.polyhaven.org/file/ph-assets/Models/gltf/4k/brass_goblets/brass_goblets.bin'
  'afrikaans_church_interior|lighting/afrikaans_church_interior_2k.hdr|https://dl.polyhaven.org/file/ph-assets/HDRIs/hdr/2k/afrikaans_church_interior_2k.hdr'
)

printf 'asset_id\tfile\tsha256\tlicense\tsource\n' >"$MANIFEST"
for entry in "${ASSETS[@]}"; do
  IFS='|' read -r asset_id relative url <<<"$entry"
  target="$DEST/$relative"
  mkdir -p "$(dirname "$target")"
  if [[ ! -s "$target" ]]; then
    curl --fail --location --retry 3 --user-agent "$USER_AGENT" --output "$target" "$url"
  fi
  printf '%s\t%s\t%s\tCC0-1.0\t%s\n' "$asset_id" "$relative" "$(sha256sum "$target" | awk '{print $1}')" "$url" >>"$MANIFEST"
done

printf 'Downloaded %s CC0 files to %s\nManifest: %s\n' "${#ASSETS[@]}" "$DEST" "$MANIFEST"
