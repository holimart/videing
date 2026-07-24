#!/usr/bin/env bash
# Generate the model-only CC0 castle feast scene in the persistent Unity project.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
set -a
# shellcheck disable=SC1090
source "$ROOT_DIR/.env"
set +a

IMAGE="${UNITY_DOCKER_IMAGE:-unityci/editor:ubuntu-6000.3.20f1-base-3.2.2}"
PROJECT_DIR="$UNITY_PROJECT_PATH"
UNITY_HOME="$UNITY_CACHE_ROOT/unity-cli-root-home"

[[ -f "$PROJECT_DIR/ProjectSettings/ProjectVersion.txt" ]] || { echo "Unity project is not initialized: $PROJECT_DIR" >&2; exit 66; }
[[ -d "$PROJECT_DIR/Assets/External/KenneyCastle" ]] || { echo 'Import the CC0 model library into the external project first.' >&2; exit 66; }

rsync -a "$ROOT_DIR/Assets/" "$PROJECT_DIR/Assets/"
docker run --rm --gpus all \
  --user "$(id -u):$(id -g)" \
  -e HOME=/workspace/unity-home \
  -e NVIDIA_DRIVER_CAPABILITIES=graphics,compute,utility \
  -v "$PROJECT_DIR:/workspace/project" \
  -v "$UNITY_HOME:/workspace/unity-home" \
  "$IMAGE" unity-editor -batchmode -quit \
  -projectPath /workspace/project \
  -executeMethod Videing.Editor.ModelFirstCastleFeastGenerator.CreateScene \
  -logFile /workspace/project/model-first-castle-feast.log
