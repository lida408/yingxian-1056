"""Native 1080p picture conform. No scene evaluation, frame synthesis or software encoder."""

import contextlib
import ctypes as C
import json
import math
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor

import final_aac_v51 as aac
import numpy as np
from final_cut_v51 import (
    AUD,
    CACHE,
    EDITIONS,
    FIELDS,
    FRAMES,
    POINTS,
    ROOT,
    SRC,
    H,
    W,
    cad,
    project,
    sha,
    target,
    write,
)


# Only decorative extents, measured in screen space from V5.0b at native size.
# None of these offsets replaces a survey target. No geometry imports.
def extents(rows):
    out = {}
    for row in rows:
        f = row['source_frame']
        z = row['affine'][0]
        if f not in cad.CUE_AT:
            continue
        key = cad.CUE_AT[f][2]
        if key == 'cheek':
            # Distances from the symmetric centre to the outside ink, less the
            # original animated clearance so the paired tips inherit the zoom.
            margin = 26 + 66 * (1 - cad.ease((f - 316) / 22))
            gap = np.interp(
                f,
                [305, 310, 313, 316, 319, 322, 325, 328, 331, 334, 337, 340, 343, 346, 349, 352, 355, 358],
                [
                    93.5,
                    93.8,
                    95.4,
                    96,
                    72,
                    55.5,
                    44,
                    37,
                    33.5,
                    32.5,
                    33,
                    33.5,
                    35.5,
                    36.5,
                    38.5,
                    41.5,
                    46,
                    52,
                ],
            )
            out[f] = float(gap * z - margin)
        if key == 'truss':
            # V5 compresses the three off-target ticks into an 854px register.
            # Restore their displayed proportions relative to the tracked ring.
            y = row['cad_px'][key][1]
            frames = [589, 595, 598, 607, 616, 628, 640, 652, 664, 675]
            top = np.interp(f, frames, [206, 201, 199, 226, 250, 269, 286, 299, 305, 311])
            third = np.interp(f, frames, [398, 400, 399, 418, 433, 448, 462, 469, 476, 482])
            orig = POINTS[key, f][1]
            out[f] = tuple(
                float(y + (h - orig) * z) for h in (min(854, 837 + (f - 589) * 2.5), orig, third, top)
            )
        if key == 'sign2':
            dx = np.interp(
                f, [1132, 1135, 1138, 1141, 1144, 1148, 1156], [-247, -253, -260, -266, -269, -270, -270]
            )
            out[f] = (float(dx + 14) * z, 0, 0, 0)
        if key == 'sign4':
            top = np.interp(f, [1188, 1193, 1199], [-205.4, -205, -202.4])
            out[f] = (0, 0, 0, float(top + 15) * z)
        if key == 'sign5':
            side = np.interp(
                f,
                [1223, 1226, 1230, 1233, 1237, 1239, 1241, 1243],
                [465, 464, 462, 460, 457, 450, 438, 420],
            )
            out[f] = (float(side - 14) * z, 0, 0, 0)
    return out


def graphic_layers(d):
    rows = d['frame_map']
    extras = extents(rows)
    cad._survey = lambda portrait: extras
    cad.CHROME = (7, 10, 15, 175)
    cad.HALO = (3, 6, 9, 188)
    cad.HAIR = (247, 214, 144, 250)
    cad.SILVER = (211, 205, 189, 255)
    cad._quartz()
    points = {(k, r['source_frame']): tuple(xy) for r in rows for k, xy in r.get('cad_px', {}).items()}
    assert set(points) == set(POINTS)
    for key, f in POINTS:
        row = next(t for t in rows if t['source_frame'] == f)
        assert math.dist(points[key, f], project(*POINTS[key, f], row['affine'])) < 1e-7
    subs = {}
    for item in d['dialogue']:
        first = item['start_sample'] // 2000 + 1
        last = math.ceil(item['end_sample'] / 2000)
        for n in range(first, last + 1):
            assert n not in subs
            subs[n] = (item['text'], min(1, (n - first + 1) / 3, (last - n + 1) / 3))

    def patches(row, ed):
        f = row['source_frame']
        cn = ed == 'cn_award'
        if 1698 <= f <= 1798:
            x, y, p = cad._closing('yc' if ed == 'yc_clean' else ed, False, min(26, f - 1698))
            yield x, y, cad._alpha(p, min(1, (f - 1697) / 12, (1799 - f) / 13))
        if ed != 'yc_clean' and f in cad.CUE_AT:
            a, b, key = cad.CUE_AT[f]
            if 720 <= f <= 825:
                a, b = 720, 825
            quick = key.startswith('sign')
            ramp = 2 if quick else 6
            opacity = min(1, (f - a + 1) / ramp, (b - f + 1) / ramp)
            age = 15 if quick else min(15, f - a + 1)
            # V5 begins the formula at age 8. Resolve both 54 and 480 before
            # its first nonzero alpha, including the possible 479 at F312.
            card = cad._card(key, 313 if key == 'cheek' and 311 <= f <= 312 else f, cn, False)
            if key == 'cheek' and age >= 8:
                assert card.number == '1.92 mm' and card.detail == (
                    '54 种  ·  480 朵' if cn else '54 TYPES  ·  480 SETS'
                )
            yield from cad._leaders(f, points, card, False, cn, opacity)
            yield card.x, card.y, cad._alpha(cad._typeset(card, cn, False, key, age), opacity)
        if cn and row['final_frame'] in subs:
            text, a = subs[row['final_frame']]
            x, y, im = cad._caption(text, False)
            assert y >= 919 and x >= 80 and y + im.height <= 1040 and x + im.width <= 1840
            # Slightly denser backing on snow and cutaway, preserving the 2x ink.
            if f < 685 or 1129 <= f <= 1392:
                im = im.copy()
                im.putalpha(
                    im.getchannel('A').point(
                        [min(255, round(v + 0.55 * v * (1 - v / 255))) for v in range(256)]
                    )
                )
            yield x, y, cad._alpha(im, a)

    return patches


def library():
    dest = CACHE / 'print.dylib'
    subprocess.run(
        [
            'clang++',
            '-std=c++17',
            '-O3',
            '-ffast-math',
            '-fblocks',
            '-dynamiclib',
            str(ROOT / 'tools/final_print_v51.cpp'),
            '-o',
            str(dest),
        ],
        check=True,
    )
    lib = C.CDLL(str(dest))
    p = C.c_void_p
    for fn, args in [
        ('init_print', []),
        ('grade', [p, p, p, C.c_int, C.c_int]),
        ('begin_edition', []),
        ('over', [C.c_int] * 4 + [p]),
        ('finish', [p, C.c_float]),
    ]:
        getattr(lib, fn).argtypes = args
        getattr(lib, fn).restype = None
    lib.init_print()
    return lib


def decoder(select=None):
    vf = 'scale=in_range=tv:out_range=full:in_color_matrix=bt709:flags=bicubic+accurate_rnd+full_chroma_int,format=rgb48le'
    if select:
        vf = "select='" + '+'.join(f'eq(n,{i - 1})' for i in select) + "'," + vf
    return [
        'ffmpeg',
        '-v',
        'error',
        '-nostdin',
        '-hwaccel',
        'videotoolbox',
        '-i',
        str(SRC),
        '-an',
        '-filter_threads',
        '2',
        '-vf',
        vf,
        '-fps_mode',
        'passthrough',
        '-pix_fmt',
        'rgb48le',
        '-f',
        'rawvideo',
        '-',
    ]


def encoder(ed, dst):
    return [
        'ffmpeg',
        '-v',
        'error',
        '-nostdin',
        '-y',
        '-f',
        'rawvideo',
        '-pixel_format',
        'yuv420p',
        '-video_size',
        '1920x1080',
        '-framerate',
        '24',
        '-i',
        'pipe:0',
        *aac.args(ed == 'cn_award'),
        '-map',
        '0:v:0',
        '-map',
        '1:a:0',
        '-c:v',
        'h264_videotoolbox',
        '-allow_sw',
        '0',
        '-profile:v',
        'high',
        '-b:v',
        '14000k',
        '-maxrate',
        '20000k',
        '-bufsize',
        '28000k',
        '-g',
        '48',
        '-pix_fmt',
        'yuv420p',
        '-colorspace',
        'bt709',
        '-color_primaries',
        'bt709',
        '-color_trc',
        'bt709',
        '-color_range',
        'tv',
        '-bsf:v',
        'h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1:video_full_range_flag=0',
        *aac.AUDIO,
        '-movflags',
        '+faststart',
        str(dst),
    ]


def pack(lib, patches, frame, ed):
    lib.begin_edition()
    for x, y, im in patches(frame, ed):
        lib.over(x, y, im.width, im.height, im.convert('RGBa').tobytes())
    out = np.empty(W * H * 3 // 2, 'u1')
    lib.finish(out.ctypes.data, frame['opacity'])
    return out


def print_film(d, preview):
    assert d['frames'] == FRAMES
    lib = library()
    patches = graphic_layers(d)
    ids = {r['source_frame']: r for r in d['frame_map']}
    select = (
        [
            44,
            180,
            270,
            312,
            316,
            341,
            476,
            556,
            636,
            780,
            850,
            875,
            1040,
            1112,
            1148,
            1193,
            1233,
            1320,
            1446,
            1533,
            1650,
            1750,
        ]
        if preview
        else None
    )
    grades = [np.array([c['grade'][k] for k in FIELDS], 'f') for c in d['clips']]
    outputs = {ed: CACHE / (ed + '.mp4') for ed in EDITIONS}
    if not preview:
        for cn in (False, True):
            report = json.loads(
                (AUD / ('yingxian_final_' + ('cn_' if cn else '') + 'mastering.json')).read_text()
            )
            if not aac.feed(cn).exists() or sha(aac.feed(cn)) != report.get('aac_encode_feed', {}).get(
                'sha256'
            ):
                aac.prepare(cn)
        write(CACHE / 'encoders.json', {e: encoder(e, p) for e, p in outputs.items()})
    t = time.monotonic()
    with contextlib.ExitStack() as stack:
        dec = stack.enter_context(subprocess.Popen(decoder(select), stdout=subprocess.PIPE))
        enc = (
            {}
            if preview
            else {
                e: stack.enter_context(subprocess.Popen(encoder(e, p), stdin=subprocess.PIPE))
                for e, p in outputs.items()
            }
        )
        pool = stack.enter_context(ThreadPoolExecutor(3))
        pending = []
        try:
            raw = np.empty((H, W, 3), '<u2')
            for f in select or range(1, 1801):
                n = dec.stdout.readinto(raw)
                assert n == raw.nbytes, (f, n)
                if f not in ids:
                    continue
                if f == 316:
                    unique = [int(np.unique(raw[::5, ::5, i]).size) for i in range(3)]
                    assert min(unique) > 256, unique
                    print('F316 RGB48 sampled distinct values', unique, flush=True)
                r = ids[f]
                m = np.array(r['affine'], 'd')
                lib.grade(raw.ctypes.data, m.ctypes.data, grades[r['shot'] - 1].ctypes.data, r['shot'], f)
                clean = pack(lib, patches, r, 'yc_clean')
                bufs = {'yc_clean': clean}
                for ed in EDITIONS[:2]:
                    bufs[ed] = (
                        pack(lib, patches, r, ed)
                        if ed == 'cn_award' or f in cad.CUE_AT or 1698 <= f <= 1798
                        else clean
                    )
                for task in pending:
                    assert task.result() == W * H * 3 // 2
                pending = []
                if preview:
                    for ed, img in bufs.items():
                        img.tofile(CACHE / f'{ed}_{f}.yuv')
                else:
                    pending = [pool.submit(enc[ed].stdin.write, img) for ed, img in bufs.items()]
                if f % 100 == 0:
                    print(f, 'of 1800, elapsed', round(time.monotonic() - t, 2), flush=True)
            for task in pending:
                assert task.result() == W * H * 3 // 2
            assert not dec.stdout.read(1) and dec.wait() == 0
            for p in enc.values():
                p.stdin.close()
            for p in enc.values():
                assert p.wait() == 0
        except BaseException:
            for p in [dec, *enc.values()]:
                if p.poll() is None:
                    p.terminate()
            raise
    if preview:
        for ed in EDITIONS[:2]:
            cmd = [
                'ffmpeg',
                '-v',
                'error',
                '-y',
                '-f',
                'rawvideo',
                '-s',
                '1920x1080',
                '-pix_fmt',
                'yuv420p',
                '-i',
                'pipe:0',
                '-vf',
                'scale=528:298:in_color_matrix=bt709:flags=area,tile=4x6',
                '-frames:v',
                '1',
                '-q:v',
                '2',
                str(CACHE / (ed + '_proof.jpg')),
            ]
            with subprocess.Popen(cmd, stdin=subprocess.PIPE) as p:
                for f in select:
                    p.stdin.write((CACHE / f'{ed}_{f}.yuv').read_bytes())
                p.stdin.close()
                assert p.wait() == 0
    else:
        for ed, p in outputs.items():
            assert int(cad._probe(p)[0]['video']['nb_frames']) == FRAMES
        for ed, p in outputs.items():
            p.replace(target(ed))
    print('elapsed', time.monotonic() - t, flush=True)
