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
# A renderer can be interrupted while still leaving a valid-looking prefix of
# PNGs. Delivery callers set this expected count to make a gap or early stop a
# deterministic failure instead of an accidentally shortened video.
if [[ -n "${ENCODE_EXPECTED_FRAME_COUNT:-}" ]]; then
  [[ "$ENCODE_EXPECTED_FRAME_COUNT" =~ ^[1-9][0-9]*$ ]] || { echo 'ENCODE_EXPECTED_FRAME_COUNT must be a positive integer.' >&2; exit 64; }
  for ((FRAME_OFFSET=0; FRAME_OFFSET<ENCODE_EXPECTED_FRAME_COUNT; FRAME_OFFSET++)); do
    printf -v EXPECTED_FRAME "$FRAMES_PATTERN" "$((START_NUMBER + FRAME_OFFSET))"
    [[ -s "$EXPECTED_FRAME" ]] || { echo "FRAME_SEQUENCE_INCOMPLETE: missing or empty expected frame: $EXPECTED_FRAME" >&2; exit 65; }
  done
  printf -v UNEXPECTED_NEXT_FRAME "$FRAMES_PATTERN" "$((START_NUMBER + ENCODE_EXPECTED_FRAME_COUNT))"
  [[ ! -e "$UNEXPECTED_NEXT_FRAME" ]] || { echo "FRAME_SEQUENCE_COUNT_MISMATCH: found frame beyond ENCODE_EXPECTED_FRAME_COUNT: $UNEXPECTED_NEXT_FRAME" >&2; exit 65; }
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
if [[ -n "${ENCODE_EXPECTED_FRAME_COUNT:-}" ]]; then
  ENCODED_FRAME_COUNT="$(ffprobe -v error -select_streams v:0 -count_frames -show_entries stream=nb_read_frames -of default=nokey=1:noprint_wrappers=1 "$OUTPUT_FILE")"
  [[ "$ENCODED_FRAME_COUNT" == "$ENCODE_EXPECTED_FRAME_COUNT" ]] || {
    echo "ENCODED_VIDEO_FRAME_COUNT_MISMATCH: expected $ENCODE_EXPECTED_FRAME_COUNT decoded frames, got ${ENCODED_FRAME_COUNT:-none}." >&2
    exit 65
  }
fi
printf 'Encoded and verified: %s\n' "$OUTPUT_FILE"
