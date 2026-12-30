"""Local finishing only. Run .venv/bin/python3 -B tools/final_cut_v51.py all.
All frame numbers 1-based inclusive. PCM offsets 0-based half-open.
"""

import hashlib
import json
import math
import sys

import add_titles_v5 as cad
import numpy as np
from final_cut_audit_v51 import CACHE, ROOT, SHOTS, SRC, scan

OUT = ROOT / 'final_deliverables_final'
AUD = ROOT / 'audio'
EDL = OUT / 'FINAL_CUT_EDL.json'
EDITIONS = ('cn_award', 'yc_showcase', 'yc_clean')
FRAMES = 1752
W, H = 1920, 1080
TRIMS = (5, 0, 6, 0, 11, 6, 8, 0, 0, 0, 0, 0, 12, 0, 0)
POINTS = cad._tracks(cad._file(cad.TRACKS), False)
# Contrast around anchored black/white, chroma, cool neutrals, warm key, gated
# unsharp, red return, high-light source threshold, low mid density trim.
FIELDS = 'contrast saturation cool warm clarity bloom threshold density'.split()
GRADES = [
    (1.096, 1.045, 0.032, 0.029, 0, 0, 1, 0.002),
    (1.071, 1.030, 0.027, 0.024, 0.065, 0, 1, 0.006),
    (1.066, 1.038, 0.003, 0.014, 0.210, 0, 1, -0.012),
    (1.105, 1.046, 0.002, 0.017, 0.255, 0, 1, -0.019),
    (1.104, 1.027, 0.017, 0.013, 0.185, 0, 1, -0.012),
    (1.063, 1.055, 0.028, 0.024, 0.061, 0, 1, 0.000),
    (1.054, 1.033, 0.032, 0.021, 0.090, 0, 1, 0.003),
    (1.032, 1.015, 0.000, 0.028, 0.045, 0, 1, 0.018),
    (1.027, 1.018, 0.000, 0.032, 0.055, 0, 1, 0.019),
    (1.046, 1.018, 0.004, 0.016, 0, 0.158, 0.536, 0.006),
    (1.052, 1.013, 0.006, 0.012, 0, 0.138, 0.480, 0.004),
    (1.046, 1.018, 0.009, 0.008, 0.180, 0, 1, 0.002),
    (1.073, 1.024, 0.021, 0.012, 0.152, 0, 1, 0.005),
    (1.028, 0.973, 0.025, 0.016, 0, 0.184, 0.470, 0.013),
    (1.032, 0.975, 0.035, 0.009, 0, 0.205, 0.409, 0.016),
]
DECISIONS = [
    'Leave on the completed height rule. Shorten the low-motion gate tail.',
    'Keep the sweep through the complete spire and chain.',
    'Exit on moving wood before the focus stop.',
    'Keep full jaw closure and the seam match.',
    'Carry the 1.032x seam framing into the pullback and release over 41 frames. Cut on the lifting eave.',
    'Keep the 120 degree reveal and 27 frames to inspect the open tower.',
    'Exit after the ring leader clears, before the arc stalls.',
    'Let the still suspension anticipate the first four seats.',
    'Keep reverse, fifth seat, both dust fronts and all shear frames.',
    'Do not shorten the approach, footsteps or the still face.',
    'Hold the full arc from face to painted ceiling.',
    'Preserve all three inscriptions including their short reading windows.',
    'Leave the chain in motion. Carry the high bell across dusk.',
    'Keep the five ascending lights and spire glint.',
    'Preserve the complete pullback, a speech-free interval and the colophon.',
]


def write(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + '\n')


def sha(path):
    with open(path, 'rb') as fp:
        return hashlib.file_digest(fp, 'sha256').hexdigest()


def target(edition):
    return OUT / f'yingxian_1056_final_{edition}.mp4'


def smooth(u):
    u = min(1, max(0, u))
    return u * u * (3 - 2 * u)


def transform(f, i, u):
    z = 1 + {4: 0.032, 7: 0.024, 10: 0.026, 14: 0.018}.get(i, 0) * smooth(u)
    if i == 5:
        z += 0.032 * (1 - smooth((f - 361) / 40))
    dx = dy = 0.0
    if i == 1 and 36 <= f <= 68:
        # The camera negative already has a sharp 9 Hz kick. Stabilize part
        # of the opposite excursion before adding the two pressure accents.
        z += 0.008 * smooth((f - 36) / 6) * smooth((68 - f) / 11)
        if 42 <= f <= 62:
            x, y = POINTS['axis', f]
            dy = -0.64 * (y - np.interp(f, [42, 62], [POINTS['axis', j][1] for j in (42, 62)]))
            dx = -0.50 * (x - 960)
        for start, amp, sign in [(42, 0.0042, 1), (47, 0.0031, -1)]:
            dt = f - start
            if 0 <= dt < 17:
                e = math.exp(-0.234 * dt) * smooth((17 - dt) / 5)
                z += amp * e * (0.65 + 0.35 * math.cos(1.16 * dt))
                dx += sign * 0.92 * e * math.cos(1.48 * dt)
                dy += sign * 0.72 * e * math.cos(1.71 * dt)
    if i == 9 and 0 <= f - 850 < 12:
        t = f - 850
        e = math.exp(-0.30 * t) * smooth((12 - t) / 5)
        z += 0.012 * e * (0.75 + 0.25 * math.cos(1.64 * t))
        dy += 1.22 * e * math.cos(1.64 * t)
        dx -= 0.44 * e * math.sin(1.64 * t)
    assert 1 <= z <= 1.045 and abs(dx) <= 960 * (z - 1) + 1e-8 and abs(dy) <= 540 * (z - 1) + 1e-8
    return [z, 0.0, 960 * (1 - z) + dx, 0.0, z, 540 * (1 - z) + dy]


def fade(u):
    # Preserve the slope at black so the dimmest exposure survives the final AVC quantizer.
    return 0.76 * math.sin(math.pi * 0.5 * u) + 0.24 * smooth(u)


def opacity(f):
    if f <= 14:
        return fade((f - 1) / 13)
    if f >= 1780:
        return fade((1800 - f) / 20)
    if 886 <= f <= 896:
        assert f not in cad.CUE_AT
        return 1 - 0.44 * smooth((f - 885) / 4) * smooth((897 - f) / 8)
    return 1.0


def project(x, y, m):
    return [x * m[0] + m[2], y * m[4] + m[5]]


def plan():
    if not (CACHE / 'stats.json').exists():
        scan()
    stats = json.loads((CACHE / 'stats.json').read_text())
    assert (
        len(stats['values']) == 1800 and sha(SRC) == (SRC.parent / 'SHA256SUMS.txt').read_text().split()[0]
    )
    rows = []
    clips = []
    points = {}
    for (key, f), pt in POINTS.items():
        points.setdefault(f, {})[key] = pt
    for i, ((a, b, name), n, g, why) in enumerate(zip(SHOTS, TRIMS, GRADES, DECISIONS, strict=True), 1):
        end = b - n
        data = np.array(stats['values'][a:b])
        clips.append(
            dict(
                shot=i,
                name=name,
                source_first=a,
                source_last=end,
                trim_tail=n,
                final_first=len(rows) + 1,
                final_last=len(rows) + end - a + 1,
                mean_MAD_by_thirds=[round(float(t.mean()), 4) for t in np.array_split(data[:, 7], 3)],
                reason=why,
                grade=dict(zip(FIELDS, g)),
            )
        )
        for f in range(a, end + 1):
            m = transform(f, i, (f - a) / (end - a))
            row = dict(final_frame=len(rows) + 1, source_frame=f, shot=i, affine=m, opacity=opacity(f))
            if f in points:
                row['cad_px'] = {k: project(*pt, m) for k, pt in points[f].items()}
            rows.append(row)
    ids = {r['source_frame']: r['final_frame'] for r in rows}
    assert len(ids) == len(rows) == FRAMES and all(f in ids for key, f in POINTS)
    assert (
        set(
            [
                42,
                47,
                316,
                716,
                740,
                764,
                805,
                850,
                *range(862, 889),
                1417,
                1446,
                1475,
                1504,
                1533,
                *range(1698, 1799),
            ]
        )
        <= ids.keys()
    )
    d = dict(
        version='5.1',
        source=str(SRC.relative_to(ROOT)),
        source_sha256=sha(SRC),
        cad_sha256=sha(cad.TRACKS),
        fps=24,
        frame_origin=1,
        frames=FRAMES,
        duration_s=FRAMES / 24,
        samples_per_frame=2000,
        clips=clips,
        frame_map=rows,
        affine_spec='Row-major [a,b,c,d,e,f] on continuous top-left image edges. x=1920u, y=1080(1-v). Output pixel centers (x+.5,y+.5) inverse mapped before sampling. All 788 targets transformed forward. Graphics fixed to screen except physical anchors.',
        transitions='14f head and 21f tail, 76% sine 24% smoothstep. Partial dip at source 886..896 after CAD, minimum 56%. Other boundaries straight cuts including the matched mortise.',
        finishing=dict(
            decode='limited BT.709 HEVC Main10 to rgb48le, float32 RGB',
            resample='bilinear in linear light (2.2 power)',
            clarity='3x3 luma, midtone and edge-gated, no overshoot outside local extrema',
            highlight='red-weighted high radiance key, 1/4-scale dual Gaussian diffusion sigma 6 and 22 px, 62:38',
            toe='S08/09 Y < .02 locked black',
            vignette_corner_attenuation=0.054,
            grain='Seeded per source frame. Luma amplitude 0.69 + 1.02 * 4Y(1-Y) legal codes times a spatially filtered triangular field. Independent TPDF +/-1 code. Both tapered to zero at the toe.',
            cad='Screen-space jaw clearance, plaque margins and compressed auxiliary tick positions sampled from V5.0b. Main anchor centres always taken from v5_cad_tracks.json.',
            hardware='h264_videotoolbox -allow_sw 0 High 14M max 20M buffer 28M, BT.709 TV, AAC stereo 192k',
            print='2x CAD and type, premultiplied over float, radial vignette, spatially correlated luma grain and triangular dither at 8-bit legal-range quantization',
        ),
        motion_audit=stats,
    )
    return d


def main(mode):
    OUT.mkdir(exist_ok=True)
    CACHE.mkdir(exist_ok=True, parents=True)
    if mode in ('plan', 'all', 'audio', 'picture'):
        d = plan()
        if mode == 'picture':
            previous = json.loads(EDL.read_text())
            assert [r['source_frame'] for r in previous['frame_map']] == [
                r['source_frame'] for r in d['frame_map']
            ]
            for name in ('dialogue', 'title_gap_s', 'audio_overlaps'):
                d[name] = previous[name]
        elif mode != 'plan':
            from final_mix_v51 import mix

            mix(d)
        write(EDL, d)
        print('Edit', [(c['name'], c['final_first'], c['final_last']) for c in d['clips']], flush=True)
    else:
        d = json.loads(EDL.read_text())
    if mode in ('video', 'all', 'preview', 'picture'):
        from final_print_v51 import print_film

        print_film(d, mode == 'preview')
    if mode in ('qc', 'all', 'picture'):
        from final_qc_v51 import verify

        verify(d)


if __name__ == '__main__':
    sys.modules['final_cut_v51'] = sys.modules[__name__]
    main(sys.argv[1] if len(sys.argv) > 1 else 'all')
