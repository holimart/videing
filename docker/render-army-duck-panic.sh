#!/usr/bin/env bash
# Render the adversarial army/duck story-beat fixture and its generic quality reports.
set -euo pipefail
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
set -a; source "$ROOT_DIR/.env"; set +a
OUTPUT_NAME="${ARMY_DUCK_OUTPUT_NAME:-army-duck-panic}"
FRAME_COUNT="${ARMY_DUCK_FRAME_COUNT:-90}"
WIDTH="${ARMY_DUCK_RENDER_WIDTH:-960}"
HEIGHT="${ARMY_DUCK_RENDER_HEIGHT:-540}"
[[ "$OUTPUT_NAME" != */* && "$OUTPUT_NAME" != . && "$OUTPUT_NAME" != .. ]] || { echo 'ARMY_DUCK_OUTPUT_NAME must be one directory name.' >&2; exit 64; }
for value in "$FRAME_COUNT" "$WIDTH" "$HEIGHT"; do [[ "$value" =~ ^[1-9][0-9]*$ ]] || { echo 'Army/duck dimensions and count must be positive integers.' >&2; exit 64; }; done
OUTPUT_DIR="$RENDER_DRAFT_ROOT/$OUTPUT_NAME"
mkdir -p "$UNITY_PROJECT_PATH/Assets" "$OUTPUT_DIR" "$UNITY_CACHE_ROOT/unity-cli-root-home"
rsync -a "$ROOT_DIR/Assets/" "$UNITY_PROJECT_PATH/Assets/"
docker run --rm --gpus all --user "$(id -u):$(id -g)" -e HOME=/workspace/unity-home -e NVIDIA_DRIVER_CAPABILITIES=graphics,compute,utility -v "$UNITY_PROJECT_PATH:/workspace/project" -v "$UNITY_CACHE_ROOT/unity-cli-root-home:/workspace/unity-home" -v "$OUTPUT_DIR:/workspace/output" "${UNITY_DOCKER_IMAGE:-unityci/editor:ubuntu-6000.3.20f1-base-3.2.2}" unity-editor -batchmode -quit -projectPath /workspace/project -executeMethod Videing.Editor.ArmyDuckPanicGenerator.GenerateAndRender -renderOutput /workspace/output/frames -frameCount "$FRAME_COUNT" -renderWidth "$WIDTH" -renderHeight "$HEIGHT" -logFile /workspace/output/unity-army-duck.log
ffmpeg -y -v error -framerate 30 -i "$OUTPUT_DIR/frames/army_duck_%04d.png" -c:v libx264 -pix_fmt yuv420p "$OUTPUT_DIR/army-duck-panic.mp4"
python3 "$ROOT_DIR/scripts/detect-video-shot-boundaries.py" "$OUTPUT_DIR/frames" "$OUTPUT_DIR/frames/shot-boundaries.json"
echo "Rendered army/duck fixture: $OUTPUT_DIR"
