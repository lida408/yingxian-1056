#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
[[ "$(uname -s)" == Linux ]] || { echo 'Linux G4 only' >&2; exit 2; }
OUT=cloud_render/output
python3 -c 'from pathlib import Path;from src.blender.render_cli import safe_output; safe_output(Path("cloud_render/output"))'
mkdir -p "$OUT"
exec 9>"$OUT/v2-lookdev.lock"
flock -n 9 || { echo 'LookDev already active in this tree' >&2; exit 2; }
review=()
for aspect in 16x9 9x16; do
  root="$OUT/v2_lookdev_$aspect"
  python3 -c 'import sys;from pathlib import Path;from src.blender.render_cli import safe_output; safe_output(Path(sys.argv[1]))' "$root"
  mkdir -p "$root"
  nvidia-smi -i 0 --query-gpu=memory.used --format=csv,noheader,nounits -l 2 >>"$root/gpu-mib.log" 9>&- &
  sampler=$!
  stop_sampler() {
    kill "$sampler" 2>/dev/null || :
    wait "$sampler" 2>/dev/null || :
  }
  trap stop_sampler EXIT
  bash cloud_render/blender_g4.sh --python src/blender/render_cli.py -- --mode lookdev --aspect "$aspect" --out "$root" --resume
  stop_sampler
  trap - EXIT
  python3 cloud_render/perf_v2.py "$root"
  python3 cloud_render/pack_and_verify.py "$root" --mode lookdev
  python3 cloud_render/make_tiny_previews.py "$root" --out-dir "$root/tiny" --v2
  review+=("v2_lookdev_$aspect/tiny/contact_sheet.jpg")
  for frame in 0048 0316 0476 0636 0780 0875 1040 1680; do
    review+=("v2_lookdev_$aspect/tiny/crop_$frame.jpg")
  done
done
# Explicit allowlist. No original PNG, ledger, or unrelated file goes to the review bundle.
(cd "$OUT" && tar -cf v2_review_jpeg.tar "${review[@]}")
