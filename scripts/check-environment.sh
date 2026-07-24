#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
set -a
# shellcheck disable=SC1090
source "$ROOT_DIR/.env"
set +a

printf 'Storage root: %s\n' "$VIDEING_STORAGE_ROOT"
if [[ -w "$VIDEING_STORAGE_ROOT" || -w "$(dirname "$VIDEING_STORAGE_ROOT")" ]]; then
  echo 'Storage status: writable'
else
  echo 'Storage status: NOT writable (expected mount: /mnt/rest5)'
fi

for binary in unityhub UnityHub unity-editor ffmpeg; do
  if command -v "$binary" >/dev/null 2>&1; then
    printf '%s: %s\n' "$binary" "$(command -v "$binary")"
  fi
done
