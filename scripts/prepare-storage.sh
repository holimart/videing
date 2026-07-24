#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="$ROOT_DIR/.env"

if [[ ! -f "$ENV_FILE" ]]; then
  echo "Missing $ENV_FILE" >&2
  exit 1
fi

set -a
# shellcheck disable=SC1090
source "$ENV_FILE"
set +a

: "${VIDEING_STORAGE_ROOT:?VIDEING_STORAGE_ROOT must be set}"

if [[ ! -w "$(dirname "$VIDEING_STORAGE_ROOT")" && ! -w "$VIDEING_STORAGE_ROOT" ]]; then
  echo "Storage mount is not writable: $VIDEING_STORAGE_ROOT" >&2
  echo "Mount /mnt/rest5 read/write, then rerun this script." >&2
  exit 2
fi

mkdir -p \
  "$UNITY_PROJECT_PATH" \
  "$UNITY_EDITOR_ROOT" \
  "$UNITY_HUB_HOME" \
  "$UNITY_CACHE_ROOT" \
  "$ASSET_SOURCE_ROOT" \
  "$ASSET_PROCESSED_ROOT" \
  "$ASSET_LICENSE_ROOT" \
  "$RENDER_DRAFT_ROOT" \
  "$RENDER_FINAL_ROOT"

printf 'Prepared external storage at %s\n' "$VIDEING_STORAGE_ROOT"
