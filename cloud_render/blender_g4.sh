#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
[[ "$(uname -s)" == Linux ]] || { echo 'Linux G4 only' >&2; exit 2; }
exec cloud_render/cache/blender-5.2.2-linux-x64/blender -b --factory-startup --python-exit-code 1 "$@"
