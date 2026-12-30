#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
exec bash cloud_render/blender_g4.sh --python src/blender/render_cli.py -- --mode animatic --resume "$@"
