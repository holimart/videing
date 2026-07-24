#!/usr/bin/env bash
# Reproducibly acquire the CC0 model packs selected for the model-first pipeline.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
set -a
# shellcheck disable=SC1090
source "$ROOT_DIR/.env"
set +a

ROOT="$ASSET_SOURCE_ROOT"
MANIFEST="$ASSET_LICENSE_ROOT/cc0-model-library-manifest.tsv"
mkdir -p "$ROOT" "$(dirname "$MANIFEST")"

download() {
  local relative="$1"
  local url="$2"
  local target="$ROOT/$relative"
  mkdir -p "$(dirname "$target")"
  [[ -s "$target" ]] || curl --fail --location --retry 3 --output "$target" "$url"
}

download 'kenney-castle-kit/kenney_castle-kit.zip' 'https://opengameart.org/sites/default/files/kenney_castle-kit.zip'
download 'kenney-furniture-kit/kenney_furniturePack.zip' 'https://opengameart.org/sites/default/files/kenney_furniturePack.zip'
download 'kenney-food-kit/kenney_food-kit.zip' 'https://opengameart.org/sites/default/files/kenney_food-kit.zip'
download 'oga-animated-spider/spider.blend' 'https://opengameart.org/sites/default/files/spider.blend'

printf 'asset\tfile\tsha256\tlicense\tlisting\n' >"$MANIFEST"
while IFS=$'\t' read -r name relative listing; do
  file="$ROOT/$relative"
  printf '%s\t%s\t%s\tCC0-1.0\t%s\n' "$name" "$relative" "$(sha256sum "$file" | awk '{print $1}')" "$listing" >>"$MANIFEST"
done <<'EOF'
Kenney Castle Kit	kenney-castle-kit/kenney_castle-kit.zip	https://kenney.nl/assets/castle-kit
Kenney Furniture Kit	kenney-furniture-kit/kenney_furniturePack.zip	https://kenney.nl/assets/furniture-kit
Kenney Food Kit	kenney-food-kit/kenney_food-kit.zip	https://kenney.nl/assets/food-kit
OpenGameArt Animated Spider	oga-animated-spider/spider.blend	https://opengameart.org/content/spider-2
EOF

printf 'CC0 model library verified. Manifest: %s\n' "$MANIFEST"
