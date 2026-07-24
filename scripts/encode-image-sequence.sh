#!/usr/bin/env bash
# Encode a completed numbered image sequence. It never overwrites a delivery file.
set -euo pipefail

if [[ $# -ne 5 ]]; then
  echo "Usage: $0 <frames-pattern> <fps> <audio-or--> <output.mp4> <start-number>" >&2
  echo "Example: $0 '/path/frame_%06d.png' 30 - /path/final.mp4 0" >&2
  exit 64
fi

FRAMES_PATTERN="$1"
FPS="$2"
AUDIO_INPUT="$3"
OUTPUT_FILE="$4"
START_NUMBER="$5"

if ! command -v ffmpeg >/dev/null 2>&1; then
  echo 'ffmpeg is required but was not found on PATH.' >&2
  exit 69
fi
if [[ -e "$OUTPUT_FILE" ]]; then
  echo "Refusing to overwrite existing output: $OUTPUT_FILE" >&2
  exit 73
fi

mkdir -p "$(dirname "$OUTPUT_FILE")"
if [[ "$AUDIO_INPUT" == '-' ]]; then
  ffmpeg -hide_banner -y -framerate "$FPS" -start_number "$START_NUMBER" \
    -i "$FRAMES_PATTERN" -c:v libx264 -pix_fmt yuv420p -movflags +faststart "$OUTPUT_FILE"
else
  ffmpeg -hide_banner -y -framerate "$FPS" -start_number "$START_NUMBER" \
    -i "$FRAMES_PATTERN" -i "$AUDIO_INPUT" -c:v libx264 -pix_fmt yuv420p \
    -c:a aac -shortest -movflags +faststart "$OUTPUT_FILE"
fi

ffmpeg -v error -i "$OUTPUT_FILE" -f null -
printf 'Encoded and verified: %s\n' "$OUTPUT_FILE"
