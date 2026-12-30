"""Check receipts, PNG contents, low-motion high-frequency crawl. Optionally use NVENC."""

import argparse
import json
import subprocess
import sys
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.blender.cinematography import CUTS, FPS, LAST, MATCH
from src.blender.render_cli import DEFAULTS, frames, revision, safe_output, valid_png


def inventory(folder, mode):
    expect = frames(DEFAULTS[mode][0])
    matches = {}
    if not folder.is_dir():
        raise FileNotFoundError(folder)
    common = None
    digest = revision()
    for receipt in sorted(folder.rglob('settings.json')):
        data = json.loads(receipt.read_text())
        if data['mode'] != mode or (common and common != data) or data['revision'] != digest:
            raise ValueError('Mixed settings or source revisions in ' + str(receipt))
        if data['fps'] != FPS or data['detail'] != 'film' or data['samples'] <= 0:
            raise ValueError('Invalid V2 capture settings')
        w, h = data['res']
        if data.get('aspect') != ('16x9' if w > h else '9x16') or max(w, h) * 9 != min(w, h) * 16:
            raise ValueError('Bad frame gate')
        if folder.name.startswith('v2_') and not folder.name.endswith('_' + data['aspect']):
            raise ValueError('Output folder aspect mismatch')
        common = data
        by_id = {}
        with (receipt.parent / 'frames.jsonl').open() as src:
            for row in src:
                rec = json.loads(row)
                by_id[rec['frame']] = rec
        for path in sorted(receipt.parent.glob('*.png')):
            if not path.stem.isdecimal():
                continue
            f = int(path.stem)
            if f in matches:
                raise ValueError(f'Duplicate frame {f}')
            rec = by_id.get(f)
            if (
                not rec
                or rec['bytes'] != path.stat().st_size
                or rec['sha256'] != sha256(path.read_bytes()).hexdigest()
            ):
                raise ValueError('Missing or stale frame receipt ' + str(path))
            if not valid_png(path, data['res']):
                raise ValueError('Damaged PNG ' + str(path))
            matches[f] = path
    if sorted(matches) != expect:
        raise ValueError(
            f'Missing {sorted(set(expect) - matches.keys())[:15]}, extra {sorted(matches.keys() - set(expect))[:15]}'
        )
    return [matches[f] for f in expect], common


def inspect_sequence(paths):
    import numpy as np
    from PIL import Image, ImageFilter

    history = []
    errors = []
    crawl = []
    previous = 0
    for p in paths:
        if int(p.stem) in (*CUTS, MATCH) or history and int(p.stem) - previous > 2:
            history.clear()
        previous = int(p.stem)
        with Image.open(p) as im:
            small = im.convert('L').resize(
                (480, 270) if im.width > im.height else (270, 480), Image.Resampling.LANCZOS
            )
            lum = np.asarray(small, dtype=float)
            if lum.std() < 0.8 or lum.max() < 6:
                errors.append(p.name)
            low = np.asarray(small.filter(ImageFilter.GaussianBlur(1.28)), dtype=float)
        history.append((low, lum - low))
        if len(history) == 3:
            (a, x), (b, y), (c, z) = history
            mask = (np.abs(a - b) < 2) & (np.abs(b - c) < 2)
            if mask.mean() > 0.05:
                crawl.append((float(np.mean(np.abs(x[mask] - 2 * y[mask] + z[mask]))), int(p.stem)))
            history.pop(0)
    if errors:
        raise ValueError('Suspect black or uniform frames ' + str(errors[:20]))
    return dict(
        usable_triplets=len(crawl),
        mean_luma_delta=float(np.mean([v for v, f in crawl])) if crawl else None,
        highest=sorted(crawl, reverse=True)[:12],
        note='Low-motion high-pass second difference, 8-bit luma at 480 long-edge pixels. Review peaks in context.',
    )


def pack(paths, output, mode, audio=None, seconds=LAST / FPS):
    output = safe_output(output)
    if sys.platform != 'linux' or mode == 'lookdev':
        raise ValueError('NVENC packing only on Linux for an animatic or final')
    if output.exists():
        raise FileExistsError(output)
    audio = audio or ROOT / 'audio/yingxian_master.wav'
    if not audio.is_file():
        raise FileNotFoundError(audio)
    fps = FPS // 2 if mode == 'animatic' else FPS
    if len(paths) != round(fps * seconds):
        raise ValueError('Frame count and audio duration disagree')
    import os

    from PIL import Image

    with Image.open(paths[0]) as first:
        native = first.size
    temp = output.with_suffix(f'.{os.getpid()}.partial.mp4')
    cmd = [
        'ffmpeg',
        '-nostdin',
        '-n',
        '-loglevel',
        'error',
        '-f',
        'image2pipe',
        '-framerate',
        str(fps),
        '-vcodec',
        'png',
        '-i',
        'pipe:0',
        '-i',
        str(audio),
        '-vf',
        'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p',
        '-c:v',
        'h264_nvenc',
        '-preset',
        'p6',
        '-rc',
        'vbr',
        '-cq',
        '17',
        '-b:v',
        '0',
        '-colorspace',
        'bt709',
        '-color_primaries',
        'bt709',
        '-color_trc',
        'bt709',
        '-color_range',
        'tv',
        '-c:a',
        'aac',
        '-b:a',
        '320k',
        '-ar',
        '48000',
        '-movflags',
        '+faststart',
        str(temp),
    ]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
        for p in paths:
            proc.stdin.write(p.read_bytes())
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError('NVENC packing failed')
    streams = json.loads(
        subprocess.check_output(['ffprobe', '-v', 'error', '-show_streams', '-of', 'json', str(temp)])
    )['streams']
    video = next(st for st in streams if st['codec_type'] == 'video')
    sound = next(st for st in streams if st['codec_type'] == 'audio')
    if int(video['nb_frames']) != len(paths) or video['color_space'] != 'bt709' or sound['channels'] != 2:
        raise ValueError('Unexpected output streams')
    from fractions import Fraction

    if (video['width'], video['height']) != native or Fraction(video['avg_frame_rate']) != fps:
        raise ValueError('Encoded frame gate or playback rate changed')
    if sound['sample_rate'] != '48000' or video['pix_fmt'] != 'yuv420p':
        raise ValueError('Unexpected output format')
    for stream in [video, sound]:
        if abs(float(stream['duration']) - seconds) > 0.045:
            raise ValueError('Duration mismatch')
    temp.replace(output)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('folder', type=Path)
    p.add_argument('--mode', choices=DEFAULTS, default='final')
    p.add_argument('--pack', type=Path)
    args = p.parse_args()
    args.folder = safe_output(args.folder)
    sequence, settings = inventory(args.folder, args.mode)
    report = dict(settings=settings, frames=len(sequence), crawl=inspect_sequence(sequence))
    (args.folder / 'verified.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report))
    if args.pack:
        pack(sequence, args.pack, args.mode)
