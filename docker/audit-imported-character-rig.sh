#!/usr/bin/env bash
# Inspect an imported character before attempting procedural limb animation.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
set -a
# shellcheck disable=SC1090
source "$ROOT_DIR/.env"
set +a

IMAGE="${UNITY_DOCKER_IMAGE:-unityci/editor:ubuntu-6000.3.20f1-base-3.2.2}"
MODEL_PATH="${RIG_AUDIT_MODEL_PATH:-Assets/External/OGASpider/spider-animated.fbx}"
OUTPUT_NAME="${RIG_AUDIT_OUTPUT_NAME:-imported-character-rig-audit}"
PROJECT_DIR="$UNITY_PROJECT_PATH"
OUTPUT_DIR="$RENDER_DRAFT_ROOT/$OUTPUT_NAME"
UNITY_HOME="$UNITY_CACHE_ROOT/unity-cli-root-home"

[[ "$OUTPUT_NAME" != */* && "$OUTPUT_NAME" != . && "$OUTPUT_NAME" != .. ]] || { echo 'RIG_AUDIT_OUTPUT_NAME must be one directory name.' >&2; exit 64; }
[[ "$MODEL_PATH" == Assets/* ]] || { echo 'RIG_AUDIT_MODEL_PATH must be a Unity Assets/ path.' >&2; exit 64; }
command -v docker >/dev/null 2>&1 || { echo 'Docker is required.' >&2; exit 69; }
[[ -f "$PROJECT_DIR/ProjectSettings/ProjectVersion.txt" ]] || { echo "Unity project missing: $PROJECT_DIR" >&2; exit 66; }

mkdir -p "$PROJECT_DIR/Assets" "$OUTPUT_DIR" "$UNITY_HOME"
rsync -a "$ROOT_DIR/Assets/" "$PROJECT_DIR/Assets/"
docker run --rm --gpus all --user "$(id -u):$(id -g)" \
  -e HOME=/workspace/unity-home -e NVIDIA_DRIVER_CAPABILITIES=graphics,compute,utility \
  -v "$PROJECT_DIR:/workspace/project" -v "$UNITY_HOME:/workspace/unity-home" -v "$OUTPUT_DIR:/workspace/output" \
  "$IMAGE" unity-editor -batchmode -quit -projectPath /workspace/project \
  -executeMethod Videing.Editor.ImportedCharacterRigAudit.AuditImportedCharacterRig \
  -modelPath "$MODEL_PATH" -rigAuditOutput /workspace/output/rig-audit.md \
  -logFile /workspace/output/unity-rig-audit.log

test -s "$OUTPUT_DIR/rig-audit.md"
echo "Rig audit: $OUTPUT_DIR/rig-audit.md"
