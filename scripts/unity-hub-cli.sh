#!/usr/bin/env bash
# Stable repository entry point for Unity Hub's Linux headless CLI.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
set -a
# shellcheck disable=SC1090
source "$ROOT_DIR/.env"
set +a

HUB_BIN="${UNITY_HUB_BIN:-}"
if [[ -z "$HUB_BIN" || ! -x "$HUB_BIN" ]]; then
  HUB_BIN="$(command -v unityhub || true)"
fi
if [[ -z "$HUB_BIN" || ! -x "$HUB_BIN" ]]; then
  echo 'Unity Hub executable not found. Install Unity Hub or set UNITY_HUB_BIN in .env.' >&2
  exit 66
fi

exec "$HUB_BIN" --headless "$@"
