#!/usr/bin/env bash
# Deterministic model and scene preflight in the pinned Unity Docker editor.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
set -a
# shellcheck disable=SC1090
source "$ROOT_DIR/.env"
set +a

IMAGE="${UNITY_DOCKER_IMAGE:-unityci/editor:ubuntu-6000.3.20f1-base-3.2.2}"
PROJECT_DIR="$UNITY_PROJECT_PATH"
OUTPUT_DIR="${LINT_REPORT_ROOT:-$RENDER_DRAFT_ROOT/quality-reports/unity-preflight}"
UNITY_HOME="$UNITY_CACHE_ROOT/unity-cli-root-home"

command -v docker >/dev/null 2>&1 || { echo 'Docker is required.' >&2; exit 69; }
[[ -f "$PROJECT_DIR/ProjectSettings/ProjectVersion.txt" ]] || {
  echo "Unity project has not been initialized at $PROJECT_DIR." >&2
  exit 66
}

mkdir -p "$PROJECT_DIR/Assets" "$OUTPUT_DIR" "$UNITY_HOME"
# Do not use --delete: imported third-party assets live only in the external project.
rsync -a "$ROOT_DIR/Assets/" "$PROJECT_DIR/Assets/"

docker run --rm --gpus all \
  --user "$(id -u):$(id -g)" \
  -e HOME=/workspace/unity-home \
  -e NVIDIA_DRIVER_CAPABILITIES=graphics,compute,utility \
  -v "$PROJECT_DIR:/workspace/project" \
  -v "$UNITY_HOME:/workspace/unity-home" \
  -v "$OUTPUT_DIR:/workspace/output" \
  "$IMAGE" \
  unity-editor -batchmode -quit \
  -projectPath /workspace/project \
  -executeMethod Videing.Editor.VideoSceneLinter.RunPreflight \
  -lintOutput /workspace/output \
  -logFile /workspace/output/unity-preflight.log
