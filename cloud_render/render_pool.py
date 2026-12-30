"""V2: interleaved workers share the cut boundaries but never share a ledger."""

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.blender.cinematography import ASPECTS, LAST
from src.blender.render_cli import DEFAULTS, frames, output_root

FILE = ROOT / 'cloud_render/final_pool_v2.txt'


def schedule():
    return '# worker  first:last:stride (inclusive)\n' + ''.join(
        f'{i}  {i}:{LAST}:4\n' for i in range(1, 5)
    )


def queues():
    jobs = {}
    for line in FILE.read_text().splitlines():
        if not line or line.startswith('#'):
            continue
        worker, interval = line.split()
        w = int(worker)
        if w in jobs or not 1 <= w <= 4 or frames(interval) != list(range(w, LAST + 1, 4)):
            raise ValueError(line)
        jobs[w] = [interval]
    if sorted(jobs) != [1, 2, 3, 4]:
        raise ValueError('Missing workers')
    return jobs


def command(w, aspect):
    out = output_root('final', aspect) / f'w{w}'
    res = '1920x1080' if aspect == '16x9' else '1080x1920'
    return [
        'bash',
        'cloud_render/blender_g4.sh',
        '--python',
        'src/blender/render_cli.py',
        '--',
        '--mode',
        'final',
        '--aspect',
        aspect,
        '--res',
        res,
        '--samples',
        str(DEFAULTS['final'][2]),
        '--frames',
        queues()[w][0],
        '--out',
        str(out),
        '--resume',
    ]


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--aspect', choices=ASPECTS, default='16x9')
    p.add_argument('--worker', type=int, choices=range(1, 5))
    p.add_argument('--run', action='store_true')
    p.add_argument('--write-manifest', action='store_true')
    args = p.parse_args()
    if args.write_manifest:
        FILE.write_text(schedule())
    if args.run and not args.worker:
        p.error('Specify one worker')
    for w in queues():
        if args.worker and args.worker != w:
            continue
        cmd = command(w, args.aspect)
        if args.run:
            subprocess.run(cmd, cwd=ROOT, check=True)
        else:
            print('PLAN', w, cmd)
