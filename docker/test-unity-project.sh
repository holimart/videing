#!/usr/bin/env bash
# Dependency-free Unity Editor self-tests for reusable scene-quality geometry.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
set -a
source "$ROOT_DIR/.env"
set +a

IMAGE="${UNITY_DOCKER_IMAGE:-unityci/editor:ubuntu-6000.3.20f1-base-3.2.2}"
rsync -a "$ROOT_DIR/Assets/" "$UNITY_PROJECT_PATH/Assets/"
docker run --rm --gpus all --user "$(id -u):$(id -g)" \
  -e HOME=/workspace/unity-home -e NVIDIA_DRIVER_CAPABILITIES=graphics,compute,utility \
  -v "$UNITY_PROJECT_PATH:/workspace/project" -v "$UNITY_CACHE_ROOT/unity-cli-root-home:/workspace/unity-home" \
  "$IMAGE" unity-editor -batchmode -quit -projectPath /workspace/project \
  -executeMethod Videing.Editor.VideoQualitySelfTests.RunGeometrySelfTests \
  -logFile /workspace/project/video-quality-self-tests.log
