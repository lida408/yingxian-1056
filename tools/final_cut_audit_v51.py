"""Measure the archival HEVC, without decoding its AAC as a production source."""

import json
import re
import subprocess
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'final_deliverables_v5/yingxian_v50_16x9_textless_hevc.mp4'
CACHE = ROOT / '.cache/v51_lock'
PLAN = (ROOT / 'docs/V5_ASTRA63_10X_PLAN.md').read_text()
SHOTS = [
    (int(a), int(b), name)
    for a, b, name in re.findall(r"\((\d+), (\d+), '(\w+)'\)", PLAN.split('ACTS = [')[1].split(']')[0])
]
assert len(SHOTS) == 15


def scan():
    CACHE.mkdir(exist_ok=True, parents=True)
    proc = subprocess.Popen(
        [
            'ffmpeg',
            '-v',
            'error',
            '-hwaccel',
            'videotoolbox',
            '-i',
            str(SRC),
            '-an',
            '-vf',
            'scale=384:216:flags=area:in_range=tv:out_range=full,format=gray16le',
            '-f',
            'rawvideo',
            '-',
        ],
        stdout=subprocess.PIPE,
    )
    last = None
    frames = []
    for a, b, name in SHOTS:
        stats = []
        for f in range(a, b + 1):
            y = np.frombuffer(proc.stdout.read(384 * 216 * 2), '<u2').astype('f').reshape(216, 384) * (
                255 / 65535
            )
            delta = np.abs(y - last) if last is not None else y * 0
            row = [
                f,
                *map(
                    lambda x: round(float(x), 5),
                    [
                        y.mean(),
                        y.std(),
                        *np.percentile(y, [1, 50, 95, 99.9]),
                        delta.mean(),
                        delta[54:162, 96:288].mean(),
                    ],
                ),
            ]
            stats.append(row)
            last = y
        frames.extend(stats)
        mat = np.array(stats)[1:]
        print(
            name,
            a,
            b,
            'Y(avg p1 p50 p95 p99.9)',
            mat[:, [1, 3, 4, 5, 6]].mean(0).round(1),
            'MAD head/mid/tail',
            *[round(z[:, 7].mean(), 2) for z in np.array_split(mat, 3)],
            'in',
            stats[0][7],
            'slowest 10f start',
            a + 1 + np.convolve(mat[:, 7], np.ones(10), 'valid').argmin(),
            flush=True,
        )
    assert proc.stdout.read() == b'' and proc.wait() == 0
    (CACHE / 'stats.json').write_text(
        json.dumps(
            dict(
                fields=[
                    'source_frame',
                    'mean',
                    'SD',
                    'p1',
                    'p50',
                    'p95',
                    'p99.9',
                    'frame_MAD',
                    'central_MAD',
                ],
                units='full-range 0-255, 384x216 area, gray16',
                values=frames,
            )
        )
    )


if __name__ == '__main__':
    scan()
