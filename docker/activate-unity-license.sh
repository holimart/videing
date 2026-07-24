#!/usr/bin/env bash
# Apply a Unity manual activation response to the persistent Docker Unity home.
# Usage: ./docker/activate-unity-license.sh /absolute/path/to/Unity_lic.ulf
set -euo pipefail

if [[ $# -ne 1 || ! -f "$1" ]]; then
  echo "Usage: $0 /absolute/path/to/Unity_lic.ulf" >&2
  exit 64
fi

LICENSE_FILE="$(realpath "$1")"
docker run --rm \
  --user "$(id -u):$(id -g)" \
  -e HOME=/workspace/home \
  -v /mnt/rest5/videing/cache/docker-unity-home:/workspace/home \
  -v "$(dirname "$LICENSE_FILE"):/workspace/license:ro" \
  unityci/editor:ubuntu-6000.3.20f1-base-3.2.2 \
  unity-editor -batchmode -nographics -quit \
  -manualLicenseFile "/workspace/license/$(basename "$LICENSE_FILE")" \
  -logFile /workspace/home/license-activation.log
