#!/usr/bin/env bash
# GPU, headless render of the imported CC0 spider walking through the CC0-model feast hall.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
set -a
# shellcheck disable=SC1090
source "$ROOT_DIR/.env"
set +a

IMAGE="${UNITY_DOCKER_IMAGE:-unityci/editor:ubuntu-6000.3.20f1-base-3.2.2}"
PROJECT_DIR="$UNITY_PROJECT_PATH"
OUTPUT_NAME="${WALKTHROUGH_OUTPUT_NAME:-spider-castle-walkthrough}"
OUTPUT_DIR="$RENDER_DRAFT_ROOT/$OUTPUT_NAME"
FRAME_COUNT="${WALKTHROUGH_FRAME_COUNT:-120}"
RENDER_WIDTH="${WALKTHROUGH_RENDER_WIDTH:-1280}"
RENDER_HEIGHT="${WALKTHROUGH_RENDER_HEIGHT:-720}"
SEMANTIC_PROFILE="${SEMANTIC_PROFILE:-}"
SEMANTIC_PROFILE_ARGS=()
REVIEW_LINT_ARGS=()
REFERENCE_DEPTH_FRAME="${REFERENCE_DEPTH_FRAME:-0000}"
# Private Unity Personal activation state; it must stay outside git.
UNITY_HOME="$UNITY_CACHE_ROOT/unity-cli-root-home"

[[ "$OUTPUT_NAME" != */* && "$OUTPUT_NAME" != . && "$OUTPUT_NAME" != .. ]] || {
  echo 'WALKTHROUGH_OUTPUT_NAME must be a single directory name.' >&2; exit 64;
}
for CAPTURE_VALUE in "$FRAME_COUNT" "$RENDER_WIDTH" "$RENDER_HEIGHT"; do
  [[ "$CAPTURE_VALUE" =~ ^[1-9][0-9]*$ ]] || {
    echo 'WALKTHROUGH_FRAME_COUNT, WALKTHROUGH_RENDER_WIDTH, and WALKTHROUGH_RENDER_HEIGHT must be positive integers.' >&2; exit 64;
  }
done
if [[ -n "$SEMANTIC_PROFILE" ]]; then
  [[ -f "$SEMANTIC_PROFILE" ]] || { echo "SEMANTIC_PROFILE does not exist: $SEMANTIC_PROFILE" >&2; exit 66; }
  SEMANTIC_PROFILE_ARGS=(--profile "$SEMANTIC_PROFILE")
fi
[[ "$REFERENCE_DEPTH_FRAME" =~ ^[0-9]{4}$ ]] || { echo "REFERENCE_DEPTH_FRAME must be a four-digit sampled frame id." >&2; exit 64; }
case "${REFERENCE_DEPTH_REQUIRE_MODEL_AGREEMENT:-0}" in
  0|1) ;;
  *) echo "REFERENCE_DEPTH_REQUIRE_MODEL_AGREEMENT must be 0 or 1." >&2; exit 64 ;;
esac
case "${WALKTHROUGH_ALLOW_LINT_ERRORS_FOR_REVIEW:-0}" in
  0) ;;
  1) REVIEW_LINT_ARGS=(-allowLintErrorsForReview 1) ;;
  *) echo "WALKTHROUGH_ALLOW_LINT_ERRORS_FOR_REVIEW must be 0 or 1." >&2; exit 64 ;;
esac

command -v docker >/dev/null 2>&1 || { echo 'Docker is required.' >&2; exit 69; }
docker info --format '{{json .Runtimes}}' | grep -q nvidia || {
  echo 'NVIDIA Container Toolkit is not configured; see docs/docker-gpu-rendering.md.' >&2
  exit 69
}
[[ -f "$PROJECT_DIR/ProjectSettings/ProjectVersion.txt" ]] || {
  echo "Unity project has not been initialized at $PROJECT_DIR." >&2
  exit 66
}

mkdir -p "$PROJECT_DIR/Assets" "$OUTPUT_DIR" "$UNITY_HOME"
# Refresh tracked scripted assets without deleting imported CC0 source assets.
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
  -executeMethod Videing.Editor.SpiderCastleWalkthroughGenerator.GenerateAndRenderWalkthrough \
  -renderOutput /workspace/output/frames \
  -frameCount "$FRAME_COUNT" \
  -renderWidth "$RENDER_WIDTH" \
  -renderHeight "$RENDER_HEIGHT" \
  "${REVIEW_LINT_ARGS[@]}" \
  -logFile /workspace/output/unity-walkthrough.log

python3 "$ROOT_DIR/scripts/analyze-semantic-video.py" \
  "$OUTPUT_DIR/frames/semantic-video" \
  "$OUTPUT_DIR/frames/semantic-temporal" \
  "${SEMANTIC_PROFILE_ARGS[@]}"
python3 "$ROOT_DIR/scripts/synthesize-scene-repair-directives.py" \
  "$OUTPUT_DIR/frames/semantic-temporal/semantic-temporal-repair-plan.json" \
  "$OUTPUT_DIR/frames/semantic-temporal/scene-repair-directives.json"
python3 "$ROOT_DIR/scripts/aggregate-scene-repair-directives.py" \
  "$OUTPUT_DIR/frames/semantic-temporal/scene-repair-directives.json" \
  "$OUTPUT_DIR/frames/semantic-temporal/scene-repair-candidates.json"

SEMANTIC_APPEARANCE_SHOT_ARGS=()
if [[ -n "${SEMANTIC_APPEARANCE_SHOT_BOUNDARIES:-}" ]]; then
  [[ -f "$SEMANTIC_APPEARANCE_SHOT_BOUNDARIES" ]] || { echo "SEMANTIC_APPEARANCE_SHOT_BOUNDARIES does not exist: $SEMANTIC_APPEARANCE_SHOT_BOUNDARIES" >&2; exit 66; }
  SEMANTIC_APPEARANCE_SHOT_ARGS=(--shot-boundaries "$SEMANTIC_APPEARANCE_SHOT_BOUNDARIES")
fi
python3 "$ROOT_DIR/scripts/analyze-semantic-appearance.py" \
  "$OUTPUT_DIR/frames" \
  "$OUTPUT_DIR/frames/semantic-video" \
  "$OUTPUT_DIR/frames/semantic-appearance" \
  "${SEMANTIC_PROFILE_ARGS[@]}" \
  "${SEMANTIC_APPEARANCE_SHOT_ARGS[@]}"
python3 "$ROOT_DIR/scripts/synthesize-scene-repair-directives.py" \
  "$OUTPUT_DIR/frames/semantic-appearance/semantic-appearance-repair-plan.json" \
  "$OUTPUT_DIR/frames/semantic-appearance/scene-repair-directives.json"
python3 "$ROOT_DIR/scripts/aggregate-scene-repair-directives.py" \
  "$OUTPUT_DIR/frames/semantic-appearance/scene-repair-directives.json" \
  "$OUTPUT_DIR/frames/semantic-appearance/scene-repair-candidates.json"

# Qwen is an optional subjective dailies critic.  It never emits automatic
# repair directives: the strict validator binds every claim to supplied frames,
# and synthesis writes only review tasks for corroboration by a deterministic
# checker or a separately reviewed packet.
case "${QWEN_SCENE_CRITIC_ENABLED:-0}" in
  0) ;;
  1)
    [[ -n "${QWEN_SCENE_CRITIC_PYTHON:-}" && -x "$QWEN_SCENE_CRITIC_PYTHON" ]] || { echo "QWEN_SCENE_CRITIC_PYTHON must name an executable Python runtime." >&2; exit 66; }
    [[ -n "${QWEN_SCENE_CRITIC_MODEL_DIRECTORY:-}" && -d "$QWEN_SCENE_CRITIC_MODEL_DIRECTORY" ]] || { echo "QWEN_SCENE_CRITIC_MODEL_DIRECTORY must name a model directory." >&2; exit 66; }
    QWEN_CRITIC_DIR="$OUTPUT_DIR/frames/qwen-scene-critic"
    QWEN_CRITIC_CONFIG="${QWEN_SCENE_CRITIC_CONFIG:-$ROOT_DIR/configs/qwen-scene-critic/hollywood-dailies.json}"
    [[ -f "$QWEN_CRITIC_CONFIG" ]] || { echo "QWEN_SCENE_CRITIC_CONFIG does not exist: $QWEN_CRITIC_CONFIG" >&2; exit 66; }
    mkdir -p "$QWEN_CRITIC_DIR"
    QWEN_CRITIC_FRAME_ARGS=()
    if [[ -n "${QWEN_SCENE_CRITIC_FRAME_IDS:-}" ]]; then
      QWEN_CRITIC_FRAME_ARGS=(--frame-ids "$QWEN_SCENE_CRITIC_FRAME_IDS")
    fi
    IFS=',' read -r -a QWEN_CRITIC_MODULES <<< "${QWEN_SCENE_CRITIC_MODULES:-subject_motion_and_posture,geometry_and_spatial_plausibility,cinematic_finish}"
    for QWEN_CRITIC_MODULE in "${QWEN_CRITIC_MODULES[@]}"; do
      [[ "$QWEN_CRITIC_MODULE" =~ ^[a-z_]+$ ]] || { echo "invalid QWEN_SCENE_CRITIC_MODULES entry: $QWEN_CRITIC_MODULE" >&2; exit 64; }
      QWEN_MODULE_DIR="$QWEN_CRITIC_DIR/$QWEN_CRITIC_MODULE"
      python3 "$ROOT_DIR/scripts/create-qwen-scene-critic-packet.py" "$OUTPUT_DIR/frames" "$QWEN_MODULE_DIR/packet.json" --config "$QWEN_CRITIC_CONFIG" --module "$QWEN_CRITIC_MODULE" "${QWEN_CRITIC_FRAME_ARGS[@]}"
      if env PYTHONPATH="${QWEN_SCENE_CRITIC_PYTHONPATH:-}" "$QWEN_SCENE_CRITIC_PYTHON" "$ROOT_DIR/scripts/run-qwen-scene-critic-local.py" "$QWEN_MODULE_DIR/packet.json" "$QWEN_MODULE_DIR/raw.json" --model-directory "$QWEN_SCENE_CRITIC_MODEL_DIRECTORY" --max-pixels "${QWEN_SCENE_CRITIC_MAX_PIXELS:-65536}" --max-new-tokens "${QWEN_SCENE_CRITIC_MAX_NEW_TOKENS:-420}"; then
        python3 "$ROOT_DIR/scripts/validate-qwen-scene-critic.py" "$QWEN_MODULE_DIR/raw.json" "$QWEN_MODULE_DIR/validation.json"
        python3 "$ROOT_DIR/scripts/synthesize-qwen-scene-critic-review.py" "$QWEN_MODULE_DIR/validation.json" "$QWEN_MODULE_DIR/review-tasks.json"
      else
        printf '{"version":1,"status":"unavailable","reason":"local Qwen execution failed; deterministic postprocess checks still completed"}\n' > "$QWEN_MODULE_DIR/validation.json"
      fi
    done
    ;;
  *) echo "QWEN_SCENE_CRITIC_ENABLED must be 0 or 1." >&2; exit 64 ;;
esac

if [[ -n "${REFERENCE_APPEARANCE_IMAGE:-}" ]]; then
  [[ -f "$REFERENCE_APPEARANCE_IMAGE" ]] || { echo "REFERENCE_APPEARANCE_IMAGE does not exist: $REFERENCE_APPEARANCE_IMAGE" >&2; exit 66; }
  python3 "$ROOT_DIR/scripts/compare-appearance-reference.py" \
    "$REFERENCE_APPEARANCE_IMAGE" \
    "$OUTPUT_DIR/frames" \
    "$OUTPUT_DIR/frames/reference-appearance" \
    --luminance-threshold "${REFERENCE_APPEARANCE_LUMINANCE_THRESHOLD:-0.08}" \
    --color-balance-threshold "${REFERENCE_APPEARANCE_COLOR_BALANCE_THRESHOLD:-0.08}"
  python3 "$ROOT_DIR/scripts/synthesize-scene-repair-directives.py" \
    "$OUTPUT_DIR/frames/reference-appearance/reference-appearance-repair-plan.json" \
    "$OUTPUT_DIR/frames/reference-appearance/scene-repair-directives.json"
  python3 "$ROOT_DIR/scripts/aggregate-scene-repair-directives.py" \
    "$OUTPUT_DIR/frames/reference-appearance/scene-repair-directives.json" \
    "$OUTPUT_DIR/frames/reference-appearance/scene-repair-candidates.json"
  python3 "$ROOT_DIR/scripts/compare-image-structure-reference.py" \
    "$REFERENCE_APPEARANCE_IMAGE" \
    "$OUTPUT_DIR/frames" \
    "$OUTPUT_DIR/frames/reference-structure" \
    --luminance-correlation-threshold "${REFERENCE_STRUCTURE_LUMINANCE_CORRELATION_THRESHOLD:-0.70}" \
    --gradient-correlation-threshold "${REFERENCE_STRUCTURE_GRADIENT_CORRELATION_THRESHOLD:-0.50}" \
    --edge-f1-threshold "${REFERENCE_STRUCTURE_EDGE_F1_THRESHOLD:-0.50}"
  python3 "$ROOT_DIR/scripts/synthesize-scene-repair-directives.py" \
    "$OUTPUT_DIR/frames/reference-structure/reference-structure-repair-plan.json" \
    "$OUTPUT_DIR/frames/reference-structure/scene-repair-directives.json"
  python3 "$ROOT_DIR/scripts/aggregate-scene-repair-directives.py" \
    "$OUTPUT_DIR/frames/reference-structure/scene-repair-directives.json" \
    "$OUTPUT_DIR/frames/reference-structure/scene-repair-candidates.json"
fi

if [[ -n "${REFERENCE_PERCEPTUAL_MODEL_DIRECTORY:-}" ]]; then
  [[ -n "${REFERENCE_APPEARANCE_IMAGE:-}" ]] || { echo "REFERENCE_PERCEPTUAL_MODEL_DIRECTORY requires REFERENCE_APPEARANCE_IMAGE" >&2; exit 64; }
  [[ -d "$REFERENCE_PERCEPTUAL_MODEL_DIRECTORY" && -f "$REFERENCE_PERCEPTUAL_MODEL_DIRECTORY/config.json" ]] || { echo "REFERENCE_PERCEPTUAL_MODEL_DIRECTORY must contain config.json: $REFERENCE_PERCEPTUAL_MODEL_DIRECTORY" >&2; exit 66; }
  REFERENCE_PERCEPTUAL_PYTHON="${REFERENCE_PERCEPTUAL_PYTHON:-python3}"
  if [[ "$REFERENCE_PERCEPTUAL_PYTHON" == */* ]]; then
    [[ -x "$REFERENCE_PERCEPTUAL_PYTHON" ]] || { echo "REFERENCE_PERCEPTUAL_PYTHON is not executable: $REFERENCE_PERCEPTUAL_PYTHON" >&2; exit 69; }
  else
    command -v "$REFERENCE_PERCEPTUAL_PYTHON" >/dev/null 2>&1 || { echo "REFERENCE_PERCEPTUAL_PYTHON was not found: $REFERENCE_PERCEPTUAL_PYTHON" >&2; exit 69; }
  fi
  REFERENCE_PERCEPTUAL_ARGS=(--model-directory "$REFERENCE_PERCEPTUAL_MODEL_DIRECTORY" --device "${REFERENCE_PERCEPTUAL_DEVICE:-cuda}")
  if [[ -n "${REFERENCE_PERCEPTUAL_CALIBRATION:-}" ]]; then
    [[ -f "$REFERENCE_PERCEPTUAL_CALIBRATION" ]] || { echo "REFERENCE_PERCEPTUAL_CALIBRATION does not exist: $REFERENCE_PERCEPTUAL_CALIBRATION" >&2; exit 66; }
    REFERENCE_PERCEPTUAL_ARGS+=(--threshold-calibration "$REFERENCE_PERCEPTUAL_CALIBRATION")
  fi
  if [[ -n "${REFERENCE_PERCEPTUAL_MAXIMUM_FEATURE_DISTANCE:-}" ]]; then
    REFERENCE_PERCEPTUAL_ARGS+=(--maximum-feature-distance "$REFERENCE_PERCEPTUAL_MAXIMUM_FEATURE_DISTANCE")
  fi
  if [[ -n "${REFERENCE_PERCEPTUAL_MAXIMUM_ADJACENT_FEATURE_DISTANCE:-}" ]]; then
    REFERENCE_PERCEPTUAL_ARGS+=(--maximum-adjacent-feature-distance "$REFERENCE_PERCEPTUAL_MAXIMUM_ADJACENT_FEATURE_DISTANCE")
  fi
  if [[ -n "${REFERENCE_PERCEPTUAL_MAXIMUM_PATCH_FEATURE_DISTANCE:-}" ]]; then
    REFERENCE_PERCEPTUAL_ARGS+=(--maximum-patch-feature-distance "$REFERENCE_PERCEPTUAL_MAXIMUM_PATCH_FEATURE_DISTANCE")
  fi
  if [[ -n "${REFERENCE_PERCEPTUAL_MAXIMUM_CLASS_PATCH_FEATURE_DISTANCE:-}" ]]; then
    REFERENCE_PERCEPTUAL_ARGS+=(--maximum-class-patch-feature-distance "$REFERENCE_PERCEPTUAL_MAXIMUM_CLASS_PATCH_FEATURE_DISTANCE" --minimum-class-patch-iou "${REFERENCE_PERCEPTUAL_MINIMUM_CLASS_PATCH_IOU:-0.5}")
  fi
  if [[ -n "${REFERENCE_PERCEPTUAL_MAXIMUM_CLASS_ADJACENT_FEATURE_DISTANCE:-}" ]]; then
    REFERENCE_PERCEPTUAL_ARGS+=(--maximum-class-adjacent-feature-distance "$REFERENCE_PERCEPTUAL_MAXIMUM_CLASS_ADJACENT_FEATURE_DISTANCE" --minimum-class-temporal-patch-iou "${REFERENCE_PERCEPTUAL_MINIMUM_CLASS_TEMPORAL_PATCH_IOU:-0.5}")
  fi
  if [[ -n "${REFERENCE_PERCEPTUAL_MAXIMUM_CLASS_ANCHOR_FEATURE_DISTANCE:-}" ]]; then
    REFERENCE_PERCEPTUAL_ARGS+=(--maximum-class-anchor-feature-distance "$REFERENCE_PERCEPTUAL_MAXIMUM_CLASS_ANCHOR_FEATURE_DISTANCE" --minimum-class-anchor-patch-iou "${REFERENCE_PERCEPTUAL_MINIMUM_CLASS_ANCHOR_PATCH_IOU:-0.5}")
  fi
  if [[ -n "${REFERENCE_PERCEPTUAL_MAXIMUM_PATCH_ALIGNMENT_DISPLACEMENT:-}" ]]; then
    REFERENCE_PERCEPTUAL_ARGS+=(--maximum-patch-alignment-displacement "$REFERENCE_PERCEPTUAL_MAXIMUM_PATCH_ALIGNMENT_DISPLACEMENT" --minimum-patch-alignment-match-similarity "${REFERENCE_PERCEPTUAL_MINIMUM_PATCH_ALIGNMENT_MATCH_SIMILARITY:-0.5}")
  fi
  if [[ -n "${REFERENCE_SEMANTIC_MASK:-}" ]]; then
    [[ -f "$REFERENCE_SEMANTIC_MASK" ]] || { echo "REFERENCE_SEMANTIC_MASK does not exist: $REFERENCE_SEMANTIC_MASK" >&2; exit 66; }
    PERCEPTUAL_SEMANTIC_PROFILE="${SEMANTIC_PROFILE:-$ROOT_DIR/configs/semantic-profiles/scene-composition.json}"
    [[ -f "$PERCEPTUAL_SEMANTIC_PROFILE" ]] || { echo "perceptual semantic profile does not exist: $PERCEPTUAL_SEMANTIC_PROFILE" >&2; exit 66; }
    REFERENCE_PERCEPTUAL_ARGS+=(--reference-semantic-mask "$REFERENCE_SEMANTIC_MASK" --generated-semantic-directory "$OUTPUT_DIR/frames/semantic-video" --profile "$PERCEPTUAL_SEMANTIC_PROFILE")
  fi
  if [[ -n "${REFERENCE_PERCEPTUAL_PYTHONPATH:-}" ]]; then
    env PYTHONPATH="$REFERENCE_PERCEPTUAL_PYTHONPATH" "$REFERENCE_PERCEPTUAL_PYTHON" "$ROOT_DIR/scripts/compare-perceptual-reference-local.py" \
      "$REFERENCE_APPEARANCE_IMAGE" "$OUTPUT_DIR/frames" "$OUTPUT_DIR/frames/reference-perceptual" "${REFERENCE_PERCEPTUAL_ARGS[@]}"
  else
    "$REFERENCE_PERCEPTUAL_PYTHON" "$ROOT_DIR/scripts/compare-perceptual-reference-local.py" \
      "$REFERENCE_APPEARANCE_IMAGE" "$OUTPUT_DIR/frames" "$OUTPUT_DIR/frames/reference-perceptual" "${REFERENCE_PERCEPTUAL_ARGS[@]}"
  fi
  python3 "$ROOT_DIR/scripts/synthesize-scene-repair-directives.py" \
    "$OUTPUT_DIR/frames/reference-perceptual/reference-perceptual-repair-plan.json" \
    "$OUTPUT_DIR/frames/reference-perceptual/scene-repair-directives.json"
  python3 "$ROOT_DIR/scripts/aggregate-scene-repair-directives.py" \
    "$OUTPUT_DIR/frames/reference-perceptual/scene-repair-directives.json" \
    "$OUTPUT_DIR/frames/reference-perceptual/scene-repair-candidates.json"
fi

if [[ -n "${REFERENCE_APPEARANCE_IMAGE:-}" && -n "${REFERENCE_SEMANTIC_MASK:-}" ]]; then
  [[ -f "$REFERENCE_SEMANTIC_MASK" ]] || { echo "REFERENCE_SEMANTIC_MASK does not exist: $REFERENCE_SEMANTIC_MASK" >&2; exit 66; }
  python3 "$ROOT_DIR/scripts/run-reference-semantic-appearance.py" \
    "$REFERENCE_APPEARANCE_IMAGE" \
    "$REFERENCE_SEMANTIC_MASK" \
    "$OUTPUT_DIR/frames" \
    "$OUTPUT_DIR/frames/semantic-video" \
    "$OUTPUT_DIR/frames/reference-semantic-appearance" \
    "${SEMANTIC_PROFILE_ARGS[@]}" \
    --texture-contrast-threshold "${REFERENCE_SEMANTIC_APPEARANCE_TEXTURE_CONTRAST_THRESHOLD:-0.08}"
fi

if [[ -n "${REFERENCE_RELATIVE_DEPTH_MAP:-}" ]]; then
  [[ -f "$REFERENCE_RELATIVE_DEPTH_MAP" ]] || { echo "REFERENCE_RELATIVE_DEPTH_MAP does not exist: $REFERENCE_RELATIVE_DEPTH_MAP" >&2; exit 66; }
  GENERATED_DEPTH_MAP="$OUTPUT_DIR/frames/relative-depth-video/depth_${REFERENCE_DEPTH_FRAME}.png"
  [[ -f "$GENERATED_DEPTH_MAP" ]] || { echo "generated sampled depth map does not exist: $GENERATED_DEPTH_MAP" >&2; exit 66; }
  DEPTH_SEMANTIC_ARGS=()
  if [[ -n "${REFERENCE_SEMANTIC_MASK:-}" ]]; then
    DEPTH_SEMANTIC_ARGS=(--reference-semantic-mask "$REFERENCE_SEMANTIC_MASK" --generated-semantic-mask "$OUTPUT_DIR/frames/semantic-video/semantic_${REFERENCE_DEPTH_FRAME}.png")
  fi
  python3 "$ROOT_DIR/scripts/compare-relative-depth.py" \
    "$REFERENCE_RELATIVE_DEPTH_MAP" \
    "$GENERATED_DEPTH_MAP" \
    "$OUTPUT_DIR/frames/reference-relative-depth" \
    --minimum-rank-correlation "${REFERENCE_DEPTH_MINIMUM_RANK_CORRELATION:-0.75}" \
    --minimum-depth-edge-f1 "${REFERENCE_DEPTH_MINIMUM_EDGE_F1:-0.50}" \
    --minimum-compared-pixels "${REFERENCE_DEPTH_MINIMUM_COMPARED_PIXELS:-16}" \
    "${SEMANTIC_PROFILE_ARGS[@]}" \
    "${DEPTH_SEMANTIC_ARGS[@]}"
  python3 "$ROOT_DIR/scripts/synthesize-scene-repair-directives.py" \
    "$OUTPUT_DIR/frames/reference-relative-depth/relative-depth-repair-plan.json" \
    "$OUTPUT_DIR/frames/reference-relative-depth/scene-repair-directives.json"
  python3 "$ROOT_DIR/scripts/aggregate-scene-repair-directives.py" \
    "$OUTPUT_DIR/frames/reference-relative-depth/scene-repair-directives.json" \
    "$OUTPUT_DIR/frames/reference-relative-depth/scene-repair-candidates.json"
fi

REFERENCE_DEPTH_VIDEO_FOR_COMPARISON="${REFERENCE_RELATIVE_DEPTH_VIDEO_DIR:-}"
if [[ -n "${REFERENCE_RELATIVE_DEPTH_VIDEO:-}" ]]; then
  [[ -z "$REFERENCE_DEPTH_VIDEO_FOR_COMPARISON" ]] || { echo "Set only one of REFERENCE_RELATIVE_DEPTH_VIDEO_DIR or REFERENCE_RELATIVE_DEPTH_VIDEO." >&2; exit 64; }
  [[ -f "$REFERENCE_RELATIVE_DEPTH_VIDEO" ]] || { echo "REFERENCE_RELATIVE_DEPTH_VIDEO does not exist: $REFERENCE_RELATIVE_DEPTH_VIDEO" >&2; exit 66; }
  for DEPTH_RUNNER_VALUE in "${REFERENCE_VIDEO_DEPTH_PYTHON:-}" "${REFERENCE_VIDEO_DEPTH_REPOSITORY:-}" "${REFERENCE_VIDEO_DEPTH_MODEL_DIRECTORY:-}"; do
    [[ -n "$DEPTH_RUNNER_VALUE" ]] || { echo "REFERENCE_VIDEO_DEPTH_PYTHON, REFERENCE_VIDEO_DEPTH_REPOSITORY, and REFERENCE_VIDEO_DEPTH_MODEL_DIRECTORY are required with REFERENCE_RELATIVE_DEPTH_VIDEO." >&2; exit 64; }
  done
  VIDEO_DEPTH_FPS_ARGS=()
  if [[ -n "${REFERENCE_VIDEO_DEPTH_TARGET_FPS:-}" ]]; then
    VIDEO_DEPTH_FPS_ARGS=(--target-fps "$REFERENCE_VIDEO_DEPTH_TARGET_FPS")
  fi
  REFERENCE_DEPTH_VIDEO_FOR_COMPARISON="$OUTPUT_DIR/frames/reference-video-depth-anything"
  python3 "$ROOT_DIR/scripts/run-video-depth-anything-local.py" \
    "$REFERENCE_RELATIVE_DEPTH_VIDEO" "$REFERENCE_DEPTH_VIDEO_FOR_COMPARISON" \
    --python "$REFERENCE_VIDEO_DEPTH_PYTHON" \
    --repository "$REFERENCE_VIDEO_DEPTH_REPOSITORY" \
    --model-directory "$REFERENCE_VIDEO_DEPTH_MODEL_DIRECTORY" \
    --encoder "${REFERENCE_VIDEO_DEPTH_ENCODER:-vits}" \
    --max-res "${REFERENCE_VIDEO_DEPTH_MAX_RES:-1280}" \
    "${VIDEO_DEPTH_FPS_ARGS[@]}"
fi

if [[ -n "$REFERENCE_DEPTH_VIDEO_FOR_COMPARISON" ]]; then
  [[ -d "$REFERENCE_DEPTH_VIDEO_FOR_COMPARISON" ]] || { echo "REFERENCE_RELATIVE_DEPTH_VIDEO_DIR does not exist: $REFERENCE_DEPTH_VIDEO_FOR_COMPARISON" >&2; exit 66; }
  DEPTH_VIDEO_ARGS=()
  if [[ -n "${REFERENCE_DEPTH_VIDEO_SHOT_BOUNDARIES:-}" ]]; then
    [[ -f "$REFERENCE_DEPTH_VIDEO_SHOT_BOUNDARIES" ]] || { echo "REFERENCE_DEPTH_VIDEO_SHOT_BOUNDARIES does not exist: $REFERENCE_DEPTH_VIDEO_SHOT_BOUNDARIES" >&2; exit 66; }
    DEPTH_VIDEO_ARGS+=(--shot-boundaries "$REFERENCE_DEPTH_VIDEO_SHOT_BOUNDARIES")
  fi
  if [[ -n "${REFERENCE_SEMANTIC_VIDEO_DIR:-}" ]]; then
    DEPTH_VIDEO_ARGS+=(--reference-semantic-directory "$REFERENCE_SEMANTIC_VIDEO_DIR" --generated-semantic-directory "$OUTPUT_DIR/frames/semantic-video" "${SEMANTIC_PROFILE_ARGS[@]}")
  fi
  python3 "$ROOT_DIR/scripts/compare-relative-depth-video.py" \
    "$REFERENCE_DEPTH_VIDEO_FOR_COMPARISON" \
    "$OUTPUT_DIR/frames/relative-depth-video" \
    "$OUTPUT_DIR/frames/reference-relative-depth-video" \
    --alignment normalized \
    --minimum-rank-correlation "${REFERENCE_DEPTH_MINIMUM_RANK_CORRELATION:-0.75}" \
    --minimum-depth-edge-f1 "${REFERENCE_DEPTH_VIDEO_MINIMUM_EDGE_F1:-0.50}" \
    --maximum-rank-correlation-step "${REFERENCE_DEPTH_VIDEO_MAXIMUM_RANK_CORRELATION_STEP:-0.25}" \
    --minimum-class-depth-pixels "${REFERENCE_DEPTH_MINIMUM_CLASS_DEPTH_PIXELS:-16}" \
    --minimum-class-depth-separation "${REFERENCE_DEPTH_MINIMUM_CLASS_DEPTH_SEPARATION:-0.03}" \
    --minimum-class-depth-order-agreement "${REFERENCE_DEPTH_MINIMUM_CLASS_DEPTH_ORDER_AGREEMENT:-0.75}" \
    "${DEPTH_VIDEO_ARGS[@]}"
  DEPTH_MODEL_REPAIR_ALLOWED=1
  if [[ -n "${REFERENCE_DEPTH_MODEL_AGREEMENT_DIRECTORY:-}" ]]; then
    [[ -d "$REFERENCE_DEPTH_MODEL_AGREEMENT_DIRECTORY" ]] || { echo "REFERENCE_DEPTH_MODEL_AGREEMENT_DIRECTORY does not exist: $REFERENCE_DEPTH_MODEL_AGREEMENT_DIRECTORY" >&2; exit 66; }
    python3 "$ROOT_DIR/scripts/compare-depth-model-video-traces.py" \
      "$REFERENCE_DEPTH_VIDEO_FOR_COMPARISON" \
      "$REFERENCE_DEPTH_MODEL_AGREEMENT_DIRECTORY" \
      "$OUTPUT_DIR/frames/reference-depth-model-agreement" \
      --minimum-rank-correlation "${REFERENCE_DEPTH_MODEL_AGREEMENT_MINIMUM_RANK_CORRELATION:-0.75}"
    if [[ "${REFERENCE_DEPTH_REQUIRE_MODEL_AGREEMENT:-0}" == "1" ]]; then
      if ! python3 -c 'import json, sys; report=json.load(open(sys.argv[1], encoding="utf-8")); trusted=not report["recommendations"] and report.get("source_compatibility", {}).get("status") == "match"; sys.exit(0 if trusted else 1)' "$OUTPUT_DIR/frames/reference-depth-model-agreement/depth-model-agreement-review.json"; then
        DEPTH_MODEL_REPAIR_ALLOWED=0
        echo "Withholding depth repair directives: independent reference-depth evidence lacks agreement or matching source provenance." >&2
      fi
    fi
  elif [[ "${REFERENCE_DEPTH_REQUIRE_MODEL_AGREEMENT:-0}" == "1" ]]; then
    echo "REFERENCE_DEPTH_REQUIRE_MODEL_AGREEMENT=1 requires REFERENCE_DEPTH_MODEL_AGREEMENT_DIRECTORY." >&2; exit 64
  fi
  if [[ "$DEPTH_MODEL_REPAIR_ALLOWED" == "1" ]]; then
    python3 "$ROOT_DIR/scripts/synthesize-scene-repair-directives.py" \
      "$OUTPUT_DIR/frames/reference-relative-depth-video/relative-depth-video-repair-plan.json" \
      "$OUTPUT_DIR/frames/reference-relative-depth-video/scene-repair-directives.json"
    python3 "$ROOT_DIR/scripts/aggregate-scene-repair-directives.py" \
      "$OUTPUT_DIR/frames/reference-relative-depth-video/scene-repair-directives.json" \
      "$OUTPUT_DIR/frames/reference-relative-depth-video/scene-repair-candidates.json"
  fi
fi

if [[ -n "${REFERENCE_SEMANTIC_VIDEO_DIR:-}" ]]; then
  [[ -d "$REFERENCE_SEMANTIC_VIDEO_DIR" ]] || { echo "REFERENCE_SEMANTIC_VIDEO_DIR does not exist: $REFERENCE_SEMANTIC_VIDEO_DIR" >&2; exit 66; }
  if [[ -n "${REFERENCE_SEMANTIC_VIDEO_REVIEW:-}" ]]; then
    [[ -f "$REFERENCE_SEMANTIC_VIDEO_REVIEW" ]] || { echo "REFERENCE_SEMANTIC_VIDEO_REVIEW does not exist: $REFERENCE_SEMANTIC_VIDEO_REVIEW" >&2; exit 66; }
    python3 "$ROOT_DIR/scripts/validate-semantic-video-review.py" "$REFERENCE_SEMANTIC_VIDEO_REVIEW" "${SEMANTIC_PROFILE_ARGS[@]}"
  fi
  REFERENCE_VIDEO_ANALYSIS_ARGS=()
  if [[ -n "${REFERENCE_SEMANTIC_VIDEO_ANALYSIS_WIDTH:-}" ]]; then
    [[ "$REFERENCE_SEMANTIC_VIDEO_ANALYSIS_WIDTH" =~ ^[1-9][0-9]*$ ]] || { echo "REFERENCE_SEMANTIC_VIDEO_ANALYSIS_WIDTH must be a positive integer" >&2; exit 64; }
    REFERENCE_VIDEO_ANALYSIS_ARGS=(--analysis-width "$REFERENCE_SEMANTIC_VIDEO_ANALYSIS_WIDTH")
  fi
  REFERENCE_VIDEO_SHOT_ARGS=()
  if [[ -n "${REFERENCE_SEMANTIC_VIDEO_SHOT_BOUNDARIES:-}" || -n "${GENERATED_SEMANTIC_VIDEO_SHOT_BOUNDARIES:-}" ]]; then
    [[ -n "${REFERENCE_SEMANTIC_VIDEO_SHOT_BOUNDARIES:-}" && -n "${GENERATED_SEMANTIC_VIDEO_SHOT_BOUNDARIES:-}" ]] || { echo "REFERENCE_SEMANTIC_VIDEO_SHOT_BOUNDARIES and GENERATED_SEMANTIC_VIDEO_SHOT_BOUNDARIES must be set together" >&2; exit 64; }
    [[ -f "$REFERENCE_SEMANTIC_VIDEO_SHOT_BOUNDARIES" ]] || { echo "REFERENCE_SEMANTIC_VIDEO_SHOT_BOUNDARIES does not exist: $REFERENCE_SEMANTIC_VIDEO_SHOT_BOUNDARIES" >&2; exit 66; }
    [[ -f "$GENERATED_SEMANTIC_VIDEO_SHOT_BOUNDARIES" ]] || { echo "GENERATED_SEMANTIC_VIDEO_SHOT_BOUNDARIES does not exist: $GENERATED_SEMANTIC_VIDEO_SHOT_BOUNDARIES" >&2; exit 66; }
    REFERENCE_VIDEO_SHOT_ARGS=(--reference-shot-boundaries "$REFERENCE_SEMANTIC_VIDEO_SHOT_BOUNDARIES" --generated-shot-boundaries "$GENERATED_SEMANTIC_VIDEO_SHOT_BOUNDARIES")
  fi
  python3 "$ROOT_DIR/scripts/compare-semantic-videos.py" \
    "$REFERENCE_SEMANTIC_VIDEO_DIR" \
    "$OUTPUT_DIR/frames/semantic-video" \
    "$OUTPUT_DIR/frames/reference-semantic-video" \
    "${SEMANTIC_PROFILE_ARGS[@]}" \
    "${REFERENCE_VIDEO_ANALYSIS_ARGS[@]}" \
    "${REFERENCE_VIDEO_SHOT_ARGS[@]}"
  python3 "$ROOT_DIR/scripts/synthesize-scene-repair-directives.py" \
    "$OUTPUT_DIR/frames/reference-semantic-video/reference-semantic-video-repair-plan.json" \
    "$OUTPUT_DIR/frames/reference-semantic-video/scene-repair-directives.json"
  python3 "$ROOT_DIR/scripts/aggregate-scene-repair-directives.py" \
    "$OUTPUT_DIR/frames/reference-semantic-video/scene-repair-directives.json" \
    "$OUTPUT_DIR/frames/reference-semantic-video/scene-repair-candidates.json"
fi

if [[ -n "${REFERENCE_SEMANTIC_MASK:-}" ]]; then
  [[ -f "$REFERENCE_SEMANTIC_MASK" ]] || { echo "REFERENCE_SEMANTIC_MASK does not exist: $REFERENCE_SEMANTIC_MASK" >&2; exit 66; }
  if [[ -n "${REFERENCE_SEMANTIC_REVIEW:-}" ]]; then
    [[ -f "$REFERENCE_SEMANTIC_REVIEW" ]] || { echo "REFERENCE_SEMANTIC_REVIEW does not exist: $REFERENCE_SEMANTIC_REVIEW" >&2; exit 66; }
    python3 "$ROOT_DIR/scripts/validate-semantic-review.py" "$REFERENCE_SEMANTIC_REVIEW" "${SEMANTIC_PROFILE_ARGS[@]}"
  fi
  python3 "$ROOT_DIR/scripts/compare-semantic-reference.py" \
    "$REFERENCE_SEMANTIC_MASK" \
    "$OUTPUT_DIR/frames/semantic-video" \
    "$OUTPUT_DIR/frames/reference-semantic" \
    "${SEMANTIC_PROFILE_ARGS[@]}"
  python3 "$ROOT_DIR/scripts/synthesize-scene-repair-directives.py" \
    "$OUTPUT_DIR/frames/reference-semantic/reference-semantic-repair-plan.json" \
    "$OUTPUT_DIR/frames/reference-semantic/scene-repair-directives.json"
  python3 "$ROOT_DIR/scripts/aggregate-scene-repair-directives.py" \
    "$OUTPUT_DIR/frames/reference-semantic/scene-repair-directives.json" \
    "$OUTPUT_DIR/frames/reference-semantic/scene-repair-candidates.json"
fi
