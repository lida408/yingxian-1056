#!/usr/bin/env bash
set -euo pipefail

cd /content/Yingxian1056
OUT=/content/Yingxian1056/cloud_render/output/final_v1
BLENDER=cloud_render/cache/blender-5.2.2-linux-x64/blender
mkdir -p "$OUT"

echo "=== FINAL_V1 START $(date -u) ==="

run_worker() {
  local idx="$1"
  local spec="$2"
  local wout="$OUT/w$idx"
  local wlog="/content/final_w${idx}.log"
  local attempt
  for attempt in 1 2 3; do
    echo "[w$idx] attempt $attempt ($spec) start $(date -u)" >> "$wlog"
    if "$BLENDER" -b --factory-startup --python-exit-code 1 \
        --python src/blender/render_cli.py -- \
        --mode final --frames "$spec" --out "$wout" --resume >> "$wlog" 2>&1; then
      echo "[w$idx] DONE $(date -u)" >> "$wlog"
      return 0
    fi
    echo "[w$idx] attempt $attempt failed ($?) at $(date -u), retrying in 15s" >> "$wlog"
    sleep 15
  done
  echo "[w$idx] FAILED after 3 attempts $(date -u)" >> "$wlog"
  return 1
}

run_worker 1 "1:1800:4" &
PID1=$!
sleep 25
run_worker 2 "2:1800:4" &
PID2=$!
sleep 25
run_worker 3 "3:1800:4" &
PID3=$!
sleep 25
run_worker 4 "4:1800:4" &
PID4=$!

echo "Spawned workers: $PID1 $PID2 $PID3 $PID4 at $(date -u)"

FAIL=0
for pid in $PID1 $PID2 $PID3 $PID4; do
  if ! wait "$pid"; then
    FAIL=1
  fi
done

if [ "$FAIL" -ne 0 ]; then
  echo "FINAL_V1_WORKER_FAILED $(date -u)"
  exit 1
fi

echo "=== ALL 4 WORKERS DONE $(date -u) — PACKING & VERIFYING ==="
rm -f /content/yingxian1056_1080p_master.mp4 /content/yingxian1056_1080p_master.partial.mp4
python3 cloud_render/pack_and_verify.py "$OUT" --mode final --pack /content/yingxian1056_1080p_master.mp4

echo "=== ENCODING WEB H264, REVIEW 540P, AND 1ST-GEN ARCHIVAL HEVC ==="
ffmpeg -y -v error -i /content/yingxian1056_1080p_master.mp4 \
  -c:v h264_nvenc -preset p6 -rc vbr -cq 22 -maxrate 6M -bufsize 12M \
  -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv \
  -c:a aac -b:a 192k -ar 48000 -movflags +faststart \
  /content/yingxian1056_1080p_web.mp4

ffmpeg -y -v error -i /content/yingxian1056_1080p_master.mp4 \
  -vf "scale=960:540:flags=lanczos" \
  -c:v h264_nvenc -preset p5 -rc vbr -cq 25 -b:v 0 \
  -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv \
  -c:a aac -b:a 128k -ar 48000 -movflags +faststart \
  /content/yingxian1056_review_540p.mp4

python3 - <<'PY'
import subprocess
from pathlib import Path

out_root = Path('/content/Yingxian1056/cloud_render/output/final_v1')
audio = Path('/content/Yingxian1056/audio/yingxian-1056.wav')
paths = {}
for p in out_root.rglob('*.png'):
    if p.stem.isdecimal():
        paths[int(p.stem)] = p
ordered = [paths[i] for i in range(1, 1801)]
cmd = [
    'ffmpeg', '-y', '-nostdin', '-loglevel', 'error',
    '-f', 'image2pipe', '-framerate', '24', '-vcodec', 'png', '-i', 'pipe:0',
    '-i', str(audio),
    '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p',
    '-c:v', 'hevc_nvenc', '-preset', 'p6', '-rc', 'vbr', '-cq', '19', '-b:v', '0',
    '-tag:v', 'hvc1',
    '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv',
    '-c:a', 'aac', '-b:a', '320k', '-ar', '48000', '-movflags', '+faststart',
    '/content/yingxian1056_1080p_hevc.mp4',
]
with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
    for p in ordered:
        proc.stdin.write(p.read_bytes())
    proc.stdin.close()
    if proc.wait():
        raise RuntimeError('HEVC NVENC packing failed')
print('HEVC_1STGEN_OK')
PY

echo "=== GENERATING TINY 1:1 CROPS & MOTION CONTACT SHEET ==="
python3 - <<'PY'
from pathlib import Path
from PIL import Image
import tarfile

out_root = Path('/content/Yingxian1056/cloud_render/output/final_v1')
qc_dir = Path('/content/final_qc_dir')
qc_dir.mkdir(parents=True, exist_ok=True)

def find_frame(f):
    for w in ('w1', 'w2', 'w3', 'w4'):
        p = out_root / w / f'{f:04d}.png'
        if p.is_file():
            return p
    raise FileNotFoundError(f)

# 12-frame full-arc contact sheet (4x3 @ 480x270 each = 1920x810)
picks = [48, 148, 323, 414, 528, 671, 792, 969, 1098, 1346, 1508, 1746]
sheet = Image.new('RGB', (1920, 810))
for i, f in enumerate(picks):
    with Image.open(find_frame(f)) as im:
        tile = im.resize((480, 270), Image.Resampling.LANCZOS)
        sheet.paste(tile, ((i % 4) * 480, (i // 4) * 270))
sheet.save(qc_dir / 'contact_sheet_12.jpg', quality=86, optimize=True)

# 6 native 1:1 center-interest crops (640x360 pixels untouched from 1920x1080)
crops = [
    (148, 640, 220, 'crop_0148_facade.jpg'),
    (414, 640, 360, 'crop_0414_mortise.jpg'),
    (671, 560, 120, 'crop_0671_cutaway.jpg'),
    (1098, 640, 280, 'crop_1098_buddha.jpg'),
    (1414, 640, 260, 'crop_1414_plaque5f.jpg'),
    (1746, 640, 420, 'crop_1746_aerial_title.jpg'),
]
for f, x0, y0, name in crops:
    with Image.open(find_frame(f)) as im:
        im.crop((x0, y0, x0 + 640, y0 + 360)).save(qc_dir / name, quality=90, optimize=True)

# 6 compact full-frame 1280x720 stills for README / submission thumbnails
for f in (148, 414, 671, 1098, 1508, 1746):
    with Image.open(find_frame(f)) as im:
        im.resize((1280, 720), Image.Resampling.LANCZOS).save(
            qc_dir / f'still_{f:04d}.jpg', quality=88, optimize=True
        )

with tarfile.open('/content/final_qc_tiny.tar', 'w') as tf:
    for p in sorted(qc_dir.glob('*.jpg')):
        tf.add(p, arcname=p.name)
print('QC_TAR_OK', Path('/content/final_qc_tiny.tar').stat().st_size)
PY

ls -lh /content/yingxian1056_*.mp4 /content/final_qc_tiny.tar
echo "FINAL_V1_ALL_DONE $(date -u)"
