#!/usr/bin/env bash
# Experimental GPU Unity batch-render launcher. Requires NVIDIA Container Toolkit.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
set -a
# shellcheck disable=SC1090
source "$ROOT_DIR/.env"
set +a

IMAGE="${UNITY_DOCKER_IMAGE:-unityci/editor:ubuntu-6000.3.20f1-base-3.2.2}"
PROJECT_DIR="$UNITY_PROJECT_PATH"
OUTPUT_DIR="$RENDER_DRAFT_ROOT/spider-king"
# Private, host-local Unity CLI/Personal-license home. Never commit or copy it.
UNITY_HOME="$UNITY_CACHE_ROOT/unity-cli-root-home"

if ! command -v docker >/dev/null 2>&1; then
  echo 'Docker is required.' >&2
  exit 69
fi
if ! docker info --format '{{json .Runtimes}}' | grep -q nvidia; then
  echo 'NVIDIA Container Toolkit is not configured for Docker; see docs/docker-gpu-rendering.md.' >&2
  exit 69
fi
if [[ ! -f "$PROJECT_DIR/ProjectSettings/ProjectVersion.txt" ]]; then
  echo "Unity project has not been initialized at $PROJECT_DIR." >&2
  exit 66
fi

mkdir -p "$PROJECT_DIR/Assets" "$OUTPUT_DIR" "$UNITY_HOME"
# The repo is the source of truth. Syncing without --delete preserves any local
# Unity-generated folders while refreshing the scripted scene and art reference.
rsync -a "$ROOT_DIR/Assets/" "$PROJECT_DIR/Assets/"

docker run --rm --gpus all \
  --user "$(id -u):$(id -g)" \
  -e HOME=/workspace/unity-home \
  -e NVIDIA_DRIVER_CAPABILITIES=graphics,compute,utility \
  -v "$PROJECT_DIR:/workspace/project" \
  -v "$ROOT_DIR:/workspace/source:ro" \
  -v "$UNITY_HOME:/workspace/unity-home" \
  -v "$OUTPUT_DIR:/workspace/output" \
  "$IMAGE" \
  unity-editor -batchmode -quit \
  -projectPath /workspace/project \
  -executeMethod Videing.Editor.SpiderKingThroneRoomGenerator.GenerateAndRenderWalk \
  -renderOutput /workspace/output/frames \
  -logFile /workspace/output/unity-generate.log
