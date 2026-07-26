#!/usr/bin/env bash
# Render a bounded CC0 fairytale-market framing probe and its deterministic reports.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
set -a
source "$ROOT_DIR/.env"
set +a

WIDTH="${FAIRYTALE_MARKET_RENDER_WIDTH:-640}"
HEIGHT="${FAIRYTALE_MARKET_RENDER_HEIGHT:-360}"
OUTPUT_DIR="${FAIRYTALE_MARKET_OUTPUT_DIR:-$RENDER_DRAFT_ROOT/fairytale-market-probe}"
IMAGE="${UNITY_DOCKER_IMAGE:-unityci/editor:ubuntu-6000.3.20f1-base-3.2.2}"
mkdir -p "$OUTPUT_DIR"
rsync -a "$ROOT_DIR/Assets/" "$UNITY_PROJECT_PATH/Assets/"

docker run --rm --gpus all --user "$(id -u):$(id -g)" \
  -e HOME=/workspace/unity-home -e NVIDIA_DRIVER_CAPABILITIES=graphics,compute,utility \
  -v "$UNITY_PROJECT_PATH:/workspace/project" -v "$UNITY_CACHE_ROOT/unity-cli-root-home:/workspace/unity-home" \
  -v "$OUTPUT_DIR:/workspace/output" "$IMAGE" \
  unity-editor -batchmode -quit -projectPath /workspace/project \
  -executeMethod Videing.Editor.ModelFirstFairytaleMarketGenerator.RenderCompositionProbe \
  -renderOutput /workspace/output -renderWidth "$WIDTH" -renderHeight "$HEIGHT" \
  -logFile /workspace/output/unity.log

