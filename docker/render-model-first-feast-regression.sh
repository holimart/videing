#!/usr/bin/env bash
# GPU headless render for a non-spider, imported-asset establishing-shot regression.
set -euo pipefail
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
set -a
# shellcheck disable=SC1090
source "$ROOT_DIR/.env"
set +a
IMAGE="${UNITY_DOCKER_IMAGE:-unityci/editor:ubuntu-6000.3.20f1-base-3.2.2}"
OUTPUT_NAME="${FEAST_REGRESSION_OUTPUT_NAME:-model-first-feast-regression}"
FRAME_COUNT="${FEAST_REGRESSION_FRAME_COUNT:-90}"
WIDTH="${FEAST_REGRESSION_RENDER_WIDTH:-960}"
HEIGHT="${FEAST_REGRESSION_RENDER_HEIGHT:-540}"
PROJECT_DIR="$UNITY_PROJECT_PATH"
OUTPUT_DIR="$RENDER_DRAFT_ROOT/$OUTPUT_NAME"
UNITY_HOME="$UNITY_CACHE_ROOT/unity-cli-root-home"
[[ "$OUTPUT_NAME" != */* && "$OUTPUT_NAME" != . && "$OUTPUT_NAME" != .. ]] || { echo 'FEAST_REGRESSION_OUTPUT_NAME must be one directory name.' >&2; exit 64; }
for VALUE in "$FRAME_COUNT" "$WIDTH" "$HEIGHT"; do [[ "$VALUE" =~ ^[1-9][0-9]*$ ]] || { echo 'Frame count and dimensions must be positive integers.' >&2; exit 64; }; done
if [[ "${FEAST_REGRESSION_SMOKE:-0}" == "1" ]]; then
  [[ "$FRAME_COUNT" -le 16 && "$WIDTH" -le 640 && "$HEIGHT" -le 360 ]] || {
    echo 'FEAST_REGRESSION_SMOKE=1 requires at most 16 frames at 640x360.' >&2; exit 64;
  }
fi
if [[ "${FEAST_REGRESSION_FRAMING_PROBE:-0}" == "1" ]]; then
  [[ "$FRAME_COUNT" -eq 1 && "$WIDTH" -le 640 && "$HEIGHT" -le 360 ]] || {
    echo 'FEAST_REGRESSION_FRAMING_PROBE=1 requires exactly 1 frame at <=640x360.' >&2; exit 64;
  }
fi
command -v docker >/dev/null 2>&1 || { echo 'Docker is required.' >&2; exit 69; }
docker info --format '{{json .Runtimes}}' | grep -q nvidia || { echo 'NVIDIA Container Toolkit is not configured.' >&2; exit 69; }
mkdir -p "$PROJECT_DIR/Assets" "$OUTPUT_DIR" "$UNITY_HOME"
rsync -a "$ROOT_DIR/Assets/" "$PROJECT_DIR/Assets/"
docker run --rm --gpus all --user "$(id -u):$(id -g)" -e HOME=/workspace/unity-home -e NVIDIA_DRIVER_CAPABILITIES=graphics,compute,utility \
  -v "$PROJECT_DIR:/workspace/project" -v "$UNITY_HOME:/workspace/unity-home" -v "$OUTPUT_DIR:/workspace/output" \
  "$IMAGE" unity-editor -batchmode -quit -projectPath /workspace/project \
  -executeMethod Videing.Editor.ModelFirstFeastRegressionRenderer.GenerateAndRender \
  -renderOutput /workspace/output/frames -frameCount "$FRAME_COUNT" -renderWidth "$WIDTH" -renderHeight "$HEIGHT" \
  -logFile /workspace/output/unity-feast-regression.log
echo "Frames: $OUTPUT_DIR/frames"
