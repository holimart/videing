#!/usr/bin/env bash
# Run a deterministic, non-rendering Unity editor task with external caches/logs.
set -euo pipefail

if [[ $# -lt 3 ]]; then
  echo "Usage: $0 <editor-version> <execute-method> <job-id> [extra Unity args...]" >&2
  exit 64
fi

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
set -a
# shellcheck disable=SC1090
source "$ROOT_DIR/.env"
set +a

EDITOR_VERSION="$1"
METHOD="$2"
JOB_ID="$3"
shift 3

UNITY_BIN="$UNITY_EDITOR_ROOT/$EDITOR_VERSION/Editor/Unity"
LOG_DIR="$RENDER_DRAFT_ROOT/$JOB_ID"

if [[ ! -x "$UNITY_BIN" ]]; then
  echo "Unity Editor not found/executable: $UNITY_BIN" >&2
  exit 66
fi
mkdir -p "$LOG_DIR" "$UNITY_CACHE_ROOT/upm" "$UNITY_CACHE_ROOT/bee"

export UPM_CACHE_ROOT="$UNITY_CACHE_ROOT/upm"
export BEE_CACHE_DIRECTORY="$UNITY_CACHE_ROOT/bee"

exec "$UNITY_BIN" \
  -batchmode -quit -projectPath "$UNITY_PROJECT_PATH" \
  -executeMethod "$METHOD" -logFile "$LOG_DIR/unity.log" "$@"
