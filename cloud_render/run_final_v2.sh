#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ $# != 2 || $1 != --aspect || ! $2 =~ ^(16x9|9x16)$ ]]; then
  echo 'Usage: bash cloud_render/run_final_v2.sh --aspect 16x9|9x16' >&2; exit 2
fi
aspect="$2"
case "$aspect" in
  16x9) OUT=cloud_render/output/v2_final_16x9 ;;
  9x16) OUT=cloud_render/output/v2_final_9x16 ;;
esac
if [[ "$(uname -s)" != Linux ]]; then echo 'Linux G4 only' >&2; exit 2; fi
python3 -c 'import sys;from pathlib import Path;from src.blender.render_cli import safe_output; safe_output(Path(sys.argv[1]))' "$OUT"
mkdir -p "$OUT"
exec 9>"$OUT/workers.lock"
flock -n 9 || { echo "An existing batch holds $OUT" >&2; exit 2; }
# Sample just this device. Never stop the driver, a renderer or another session.
nvidia-smi -i 0 --query-gpu=memory.used --format=csv,noheader,nounits -l 2 >>"$OUT/gpu-mib.log" 9>&- &
sampler=$!
stop_sampler() {
  kill "$sampler" 2>/dev/null || :
  wait "$sampler" 2>/dev/null || :
}
trap stop_sampler EXIT
pids=()
for worker in 1 2 3 4; do
  # One persistent OptiX process per stride. Never merge different aspect receipts.
  python3 cloud_render/render_pool.py --worker "$worker" --aspect "$aspect" --run >>"$OUT/worker-$worker.log" 2>&1 &
  pids+=("$!")
  if (( worker < 4 )); then sleep 20; fi
done
failed=0
for pid in "${pids[@]}"; do
  if ! wait "$pid"; then failed=1; fi
done
stop_sampler
trap - EXIT
python3 cloud_render/perf_v2.py "$OUT"
if ((failed)); then echo "Inspect $OUT/worker-*.log before resuming" >&2; exit 1; fi
movie="$OUT/yingxian_v2_$aspect.mp4"
if [[ -e "$movie" ]]; then
  python3 cloud_render/pack_and_verify.py "$OUT" --mode final
  echo 'Existing movie retained.'
else
  python3 cloud_render/pack_and_verify.py "$OUT" --mode final --pack "$movie"
fi
