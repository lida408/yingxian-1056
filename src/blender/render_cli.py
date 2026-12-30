"""Blender background render entry. --dry-run is portable and never imports bpy."""

import argparse
import json
import os
import struct
import sys
import time
import zlib
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src.blender.cinematography import ACTS, ASPECTS, CUTS, FPS, LAST, MATCH, STILLS, gate, timeline
from src.blender.texture_library import DIRECTORY, checked_files

DEFAULTS = {
    'lookdev': (','.join(map(str, STILLS)), (1920, 1080), 32, 'film'),
    'animatic': ('1:1800:2', (960, 540), 12, 'film'),
    'final': ('1:1800', (1920, 1080), 32, 'film'),
}


def frames(value):
    out = []
    for interval in value.split(','):
        parts = [int(v) for v in interval.split(':')]
        if len(parts) == 1:
            out.extend(parts)
        elif len(parts) in (2, 3):
            start, end = parts[:2]
            step = parts[2] if len(parts) == 3 else 1
            if start > end or step < 1:
                raise ValueError(interval)
            out.extend(range(start, end + 1, step))
        else:
            raise ValueError(interval)
    if len(set(out)) != len(out) or not out or min(out) < 1 or max(out) > LAST:
        raise ValueError('Require unique frames from 1 to 1800')
    return out


def resolution(value):
    text = value.strip().lower()
    if text.endswith(('p', 'v')):
        n = int(text[:-1])
        w, h = (n * 16 // 9, n) if text.endswith('p') else (n, n * 16 // 9)
    else:
        w, h = map(int, text.split('x'))
    if min(w, h) < 64 or w % 2 or h % 2 or max(w, h) * 9 != min(w, h) * 16:
        raise ValueError('Expected even native 16:9 or 9:16 pixels')
    return w, h


def output_root(mode, aspect):
    if aspect not in ASPECTS or mode not in DEFAULTS:
        raise ValueError((mode, aspect))
    return ROOT / 'cloud_render/output' / f'v2_{mode}_{aspect}'


def safe_output(path):
    path = path.resolve()
    for name in (
        'final_deliverables',
        'final_deliverables_v2',
        'final_deliverables_v3',
        'final_deliverables_v4',
        'backups',
        'web',
        'textures_v2',
        'reference_pack',
        'src',
        'audio',
    ):
        protected = (ROOT / name).resolve()
        if path == protected or protected in path.parents:
            raise ValueError('Protected path: ' + str(path))
    return path


def valid_png(path, size):
    """Read through the PNG stream, checking critical dimensions and all CRCs."""
    try:
        with path.open('rb') as f:
            if f.read(8) != b'\x89PNG\r\n\x1a\n':
                return False
            header = image = False
            stream = zlib.decompressobj()
            raw = 0
            while True:
                n, kind = struct.unpack('>I4s', f.read(8))
                if n > 128 * 1024 * 1024:
                    return False
                data = f.read(n)
                if zlib.crc32(kind + data) != struct.unpack('>I', f.read(4))[0]:
                    return False
                if kind == b'IHDR':
                    if (
                        header
                        or n != 13
                        or struct.unpack('>II', data[:8]) != tuple(size)
                        or data[8:] != bytes((8, 2, 0, 0, 0))
                    ):
                        return False
                    header = True
                elif kind == b'IDAT':
                    image = True
                    raw += len(stream.decompress(data))
                elif kind == b'IEND':
                    return (
                        header
                        and image
                        and stream.eof
                        and n == 0
                        and not f.read(1)
                        and raw == size[1] * (size[0] * 3 + 1)
                    )
    except (OSError, struct.error, zlib.error):
        return False


def revision():
    # Read and hash every texture on *each* check, even during resume.
    maps = checked_files()
    h = sha256()
    files = (
        sorted((ROOT / 'src').rglob('*.py'))
        + [
            ROOT / 'docs/dougong_54_catalog.json',
            ROOT / 'reference_pack/yingxian_measurements.json',
            ROOT / 'reference_pack/polyhaven_cc0_catalog.json',
            ROOT / 'cloud_render/assets.py',
            DIRECTORY / 'MANIFEST.json',
            ROOT / 'audio/cues.json',
            ROOT / 'audio/yingxian_master.wav',
            ROOT / 'cloud_render/short45_edl.json',
        ]
        + sorted((ROOT / 'web/public/assets/signs').glob('*.png'))
    )
    for path in files:
        h.update(path.relative_to(ROOT).as_posix().encode())
        h.update(path.read_bytes())
    hashes = {
        m['file']: m['sha256']
        for a in json.loads((DIRECTORY / 'MANIFEST.json').read_bytes())['assets'].values()
        for m in a['maps'].values()
    }
    for p in maps:
        h.update(p.name.encode())
        h.update(bytes.fromhex(hashes[p.name]))
    return h.hexdigest()


def parse(argv):
    p = argparse.ArgumentParser()
    p.add_argument('--mode', choices=DEFAULTS, required=True)
    p.add_argument('--aspect', choices=ASPECTS, help='default 16x9, inferred from explicit pixel size')
    p.add_argument('--frames')
    p.add_argument('--res', type=resolution)
    p.add_argument('--samples', type=int)
    p.add_argument('--out', type=Path)
    p.add_argument('--save-blend', action='store_true')
    p.add_argument('--resume', action='store_true')
    p.add_argument('--dry-run', action='store_true')
    args = p.parse_args(argv)
    fs, size, samples, detail = DEFAULTS[args.mode]
    args.frames = frames(args.frames or fs)
    if args.res is not None:
        native = '16x9' if args.res[0] > args.res[1] else '9x16'
        if args.aspect is not None and args.aspect != native:
            p.error('Pixel dimensions do not match --aspect')
        args.aspect = native
    args.aspect = args.aspect or '16x9'
    args.res = args.res or (size if args.aspect == '16x9' else size[::-1])
    if args.samples is None:
        args.samples = samples
    if args.samples <= 0:
        p.error('Samples must be positive')
    args.detail = detail
    args.out = safe_output(args.out or output_root(args.mode, args.aspect))
    return args


def record(folder, event):
    with (folder / 'frames.jsonl').open('a') as log:
        log.write(json.dumps(event) + '\n')
        log.flush()
        os.fsync(log.fileno())


def pending_frames(args, params):
    receipt = args.out / 'settings.json'
    if receipt.exists() and json.loads(receipt.read_text()) != params:
        raise RuntimeError('Settings or source changed. Use a fresh --out directory.')
    receipts = {}
    log = args.out / 'frames.jsonl'
    if log.is_file():
        for row in log.read_text().splitlines():
            event = json.loads(row)
            receipts[event['frame']] = event
    pending = []
    for f in args.frames:
        path = args.out / f'{f:04d}.png'
        if path.exists():
            if not (args.resume and receipt.exists()):
                raise FileExistsError(f'Output exists without a matching --resume receipt: {path}')
            if valid_png(path, args.res):
                digest = sha256(path.read_bytes()).hexdigest()
                if f not in receipts:
                    # A failure between rename and log append leaves a complete
                    # frame. Preserve it and annotate the recovered receipt.
                    record(
                        args.out,
                        dict(
                            frame=f, sha256=digest, bytes=path.stat().st_size, seconds=None, recovered=True
                        ),
                    )
                    continue
                if digest == receipts[f]['sha256'] and path.stat().st_size == receipts[f]['bytes']:
                    continue
                raise RuntimeError(f'Valid PNG {path} differs from its ledger. Inspect before resuming.')
            path.rename(path.with_suffix(f'.rejected-{time.time_ns()}.png'))
        pending.append((f, path))
    return pending


def main(argv):
    args = parse(argv)
    params = dict(
        revision=revision(),
        mode=args.mode,
        aspect=args.aspect,
        res=list(args.res),
        samples=args.samples,
        detail=args.detail,
        fps=FPS,
    )
    print(
        json.dumps(dict(params, frames=len(args.frames), first=args.frames[0], last=args.frames[-1])),
        flush=True,
    )
    if args.dry_run:
        from src.geometry_kernel import plaques, timber_frame
        from src.geometry_kernel.core import Scene

        s = Scene('film')
        timber_frame.build(s)
        plaques.build(s)
        keys = list(timeline(s.anchors, args.aspect))
        assert len(keys) == LAST and len(ACTS) == 15
        assert len(CUTS) == len(ACTS) - 1 and MATCH is None
        assert [k.frame for k, prev in zip(keys[1:], keys) if k.shot != prev.shot] == list(CUTS)
        assert (keys[1258].shot, keys[1259].shot) == (12, 13)
        assert len({keys[f - 1].shot for f in STILLS}) == len(STILLS) == 8
        print(
            json.dumps(
                dict(
                    status='PASS',
                    aspect=args.aspect,
                    sensor=gate(args.aspect),
                    shots=len(ACTS),
                    cuts=CUTS,
                    match=MATCH,
                    stills=STILLS,
                    verified_maps=len(checked_files()),
                    out=str(args.out),
                    lookdev_shots=[keys[f - 1].shot for f in STILLS],
                )
            )
        )
        return
    if sys.platform != 'linux':
        raise RuntimeError('Rendering is enabled only in the Linux G4 kit')
    import bpy

    from src.blender.build_pagoda_cycles import build, shutter_at

    if bpy.app.version[:3] != (5, 2, 2):
        raise RuntimeError('Expected Blender 5.2.2')
    args.out.mkdir(parents=True, exist_ok=True)
    receipt = args.out / 'settings.json'
    pending = pending_frames(args, params)
    if not pending and not args.save_blend:
        print('All requested frames verified')
        return
    if not receipt.exists():
        temp = receipt.with_suffix(f'.{os.getpid()}.part')
        temp.write_text(json.dumps(params, indent=2) + '\n')
        temp.replace(receipt)
    scene = build(args.res, args.samples, args.detail, aspect=args.aspect)
    if args.save_blend:
        target = args.out / f'yingxian_v2_{args.aspect}.blend'
        if not target.exists():
            bpy.ops.file.pack_all()
            bpy.ops.wm.save_as_mainfile(filepath=str(target))
    for f, path in pending:
        temp = path.with_name(f'.{f:04d}-{os.getpid()}.part.png')
        start = time.monotonic()
        scene.frame_set(f)
        if not scene.render.use_motion_blur or abs(scene.render.motion_blur_shutter - shutter_at(f)) > 1e-6:
            raise RuntimeError(f'Unsafe motion blur at F{f:04d}')
        scene.render.filepath = str(temp)
        bpy.ops.render.render(write_still=True, scene=scene.name)
        if not valid_png(temp, args.res):
            raise RuntimeError('Failed frame verification ' + str(temp))
        temp.replace(path)
        event = dict(
            frame=f,
            seconds=round(time.monotonic() - start, 3),
            bytes=path.stat().st_size,
            sha256=sha256(path.read_bytes()).hexdigest(),
        )
        record(args.out, event)
        print('FRAME_OK', json.dumps(event), flush=True)


if __name__ == '__main__':
    main(sys.argv[sys.argv.index('--') + 1 :] if '--' in sys.argv else sys.argv[1:])
