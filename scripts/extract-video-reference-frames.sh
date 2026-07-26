#!/usr/bin/env bash
# Extract a reproducible, non-overwriting PNG sequence for reference/video critics.
set -euo pipefail

usage() {
  echo "Usage: $0 <source-video> <new-output-directory> [--fps N | --frame-count N] [--width PX] [--start-seconds N] [--duration-seconds N]" >&2
  exit 64
}

[[ $# -ge 2 ]] || usage
SOURCE="$1"
OUTPUT="$2"
shift 2
FPS=""
FRAME_COUNT=""
WIDTH="540"
START_SECONDS="0"
DURATION_SECONDS=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --fps) [[ $# -ge 2 ]] || usage; FPS="$2"; shift 2 ;;
    --frame-count) [[ $# -ge 2 ]] || usage; FRAME_COUNT="$2"; shift 2 ;;
    --width) [[ $# -ge 2 ]] || usage; WIDTH="$2"; shift 2 ;;
    --start-seconds) [[ $# -ge 2 ]] || usage; START_SECONDS="$2"; shift 2 ;;
    --duration-seconds) [[ $# -ge 2 ]] || usage; DURATION_SECONDS="$2"; shift 2 ;;
    *) usage ;;
  esac
done

[[ -f "$SOURCE" ]] || { echo "source video does not exist: $SOURCE" >&2; exit 66; }
[[ ! -e "$OUTPUT" ]] || { echo "Refusing to overwrite existing output directory: $OUTPUT" >&2; exit 73; }
[[ "$WIDTH" =~ ^[1-9][0-9]*$ ]] || { echo "--width must be a positive integer" >&2; exit 64; }
[[ "$START_SECONDS" =~ ^[0-9]+([.][0-9]+)?$ ]] || { echo "--start-seconds must be a non-negative decimal number" >&2; exit 64; }
if [[ -n "$FPS" && -n "$FRAME_COUNT" ]]; then echo "--fps and --frame-count are mutually exclusive" >&2; exit 64; fi
if [[ -n "$FPS" ]]; then
  [[ "$FPS" =~ ^[0-9]+([.][0-9]+)?$ ]] || { echo "--fps must be a non-negative decimal number" >&2; exit 64; }
  awk -v value="$FPS" 'BEGIN { exit !(value > 0) }' || { echo "--fps must be greater than zero" >&2; exit 64; }
fi
if [[ -n "$FRAME_COUNT" ]]; then [[ "$FRAME_COUNT" =~ ^[1-9][0-9]*$ ]] || { echo "--frame-count must be a positive integer" >&2; exit 64; }; fi
if [[ -n "$DURATION_SECONDS" ]]; then
  [[ "$DURATION_SECONDS" =~ ^[0-9]+([.][0-9]+)?$ && "$DURATION_SECONDS" != "0" ]] || { echo "--duration-seconds must be a positive decimal number" >&2; exit 64; }
fi
command -v ffmpeg >/dev/null 2>&1 || { echo "ffmpeg is required" >&2; exit 69; }
command -v ffprobe >/dev/null 2>&1 || { echo "ffprobe is required" >&2; exit 69; }

if [[ -n "$FRAME_COUNT" ]]; then
  if [[ -z "$DURATION_SECONDS" ]]; then
    SOURCE_DURATION="$(ffprobe -v error -show_entries format=duration -of default=nokey=1:noprint_wrappers=1 "$SOURCE")"
    DURATION_SECONDS="$(awk -v duration="$SOURCE_DURATION" -v start="$START_SECONDS" 'BEGIN { value=duration-start; if (value <= 0) exit 1; printf "%.12g", value }')" || { echo "--start-seconds is outside source duration" >&2; exit 64; }
  fi
  FPS="$(awk -v count="$FRAME_COUNT" -v duration="$DURATION_SECONDS" 'BEGIN { printf "%.12g", count/duration }')"
else
  FPS="${FPS:-0.25}"
fi

mkdir "$OUTPUT"
FFMPEG_ARGS=(-v error -ss "$START_SECONDS" -i "$SOURCE")
if [[ -n "$DURATION_SECONDS" ]]; then FFMPEG_ARGS+=(-t "$DURATION_SECONDS"); fi
FFMPEG_ARGS+=(-vf "fps=$FPS,scale=$WIDTH:-2" -start_number 0 "$OUTPUT/%04d.png")
ffmpeg "${FFMPEG_ARGS[@]}"

shopt -s nullglob
FRAMES=("$OUTPUT"/*.png)
[[ ${#FRAMES[@]} -gt 0 ]] || { echo "frame extraction produced no PNG files" >&2; exit 65; }
SOURCE_ABSOLUTE="$(readlink -f "$SOURCE")"
SHA256="$(sha256sum "$SOURCE" | awk '{print $1}')"
DIMENSIONS="$(ffprobe -v error -select_streams v:0 -show_entries stream=width,height -of csv=p=0:s=x "$SOURCE")"
SOURCE_JSON="${SOURCE_ABSOLUTE//\\/\\\\}"
SOURCE_JSON="${SOURCE_JSON//\"/\\\"}"
printf '{\n  "source_video": "%s",\n  "source_sha256": "%s",\n  "source_dimensions": "%s",\n  "sample_fps": %s,\n  "requested_frame_count": %s,\n  "sample_width": %s,\n  "start_seconds": %s,\n  "duration_seconds": %s,\n  "frame_count": %s\n}\n' "$SOURCE_JSON" "$SHA256" "$DIMENSIONS" "$FPS" "${FRAME_COUNT:-null}" "$WIDTH" "$START_SECONDS" "${DURATION_SECONDS:-null}" "${#FRAMES[@]}" > "$OUTPUT/reference-video-sampling.json"
printf 'Extracted %s reference frame(s) with provenance: %s\n' "${#FRAMES[@]}" "$OUTPUT/reference-video-sampling.json"
