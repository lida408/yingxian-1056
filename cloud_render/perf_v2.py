"""Summarise G4 receipts and sampled VRAM. Missing timings stay unknown."""

import json
import sys
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.blender.render_cli import safe_output


def stats(folder):
    records = {}
    for log in sorted(folder.rglob('frames.jsonl')):
        for row in log.read_text().splitlines():
            item = json.loads(row)
            if item.get('seconds') is not None:
                records[item['frame']] = item['seconds']
    gpu = folder / 'gpu-mib.log'
    vram = (
        [int(x.strip()) for x in gpu.read_text().splitlines() if x.strip().isdigit()]
        if gpu.exists()
        else []
    )
    return dict(
        timed_frames=len(records),
        mean_seconds_per_frame=mean(records.values()) if records else None,
        peak_sampled_MiB=max(vram) if vram else None,
        vram_samples=len(vram),
        under_45_GiB=max(vram) < 45 * 1024 if vram else None,
        within_9_seconds=mean(records.values()) <= 9 if records else None,
        within_18_seconds=mean(records.values()) <= 18 if records else None,
    )


if __name__ == '__main__':
    folder = safe_output(Path(sys.argv[1]))
    report = stats(folder)
    (folder / 'performance.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report))
