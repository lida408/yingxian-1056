"""Wave 2B. One-based, 24 fps CAD and typography for the two native V5 camera gates.

    .venv/bin/python3 -B tools/add_titles_v5.py clean.mp4 review.mp4 --edition yc_showcase

A short48 input may already be conformed or be the full master with --short48.
Tracks and subtitle cues always use master time. Preview and encoder share the
same patch renderer. Only the encoder adds temporal grain.
"""

from __future__ import annotations

import argparse
import ctypes as C
import json
import math
import os
import re
import subprocess
import sys
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
TRACKS = ROOT / 'docs/v5_cad_tracks.json'
EDL = ROOT / 'cloud_render/short45_edl.json'
EDITIONS = ('yc', 'yc_showcase', 'cn_award')
FPS = 24
SUBTITLE_WINDOWS = ((1, 825), (835, 1044), (1080, 1692))
GOLD = (232, 198, 122, 255)
IVORY = (255, 245, 223, 255)
SILVER = (184, 176, 160, 255)
CHROME = (8, 11, 16, 152)
HAIR = (236, 204, 130, 238)
HALO = (6, 9, 14, 135)
TRIANGLES = 25_946_062
# Each interval has its own entry and exit. The two 47s must never be joined.
CUES = (
    (12, 115, 'axis'),
    (305, 358, 'cheek'),
    (589, 675, 'truss'),
    (720, 781, 'saddle21'),
    (782, 825, 'saddle47'),
    (835, 885, 'saddle47'),
    (972, 1044, 'buddha'),
    (1080, 1126, 'caisson'),
    (1132, 1156, 'sign2'),
    (1188, 1199, 'sign4'),
    (1223, 1243, 'sign5'),
)
CUE_AT = {f: (a, b, key) for a, b, key in CUES for f in range(a, b + 1)}
Point = tuple[float, float]


def unit(x):
    return min(1.0, max(0.0, x))


def ease(x):
    return 1 - (1 - unit(x)) ** 3


def trim(f, a, b, attack=14, release=10):
    return min(ease((f - a) / attack), ease((b - f) / release))


def _file(path):
    p = Path(path).resolve()
    stat = p.stat()
    return p, stat.st_mtime_ns, stat.st_size


@lru_cache(4)
def _tracks(file, portrait):
    data = json.loads(file[0].read_text(encoding='utf-8'))
    aspect = '9x16' if portrait else '16x9'
    w, h = (1080, 1920) if portrait else (1920, 1080)
    if (
        data['fps'] != FPS
        or data['frame_origin'] != 1
        or data['fields'] != ['f', 'u_right', 'v_up', 'px_right', 'py_down']
    ):
        raise ValueError('Expected V5 one-based CAD tracks at 24 fps')
    required = set(CUES) | {(12, 115, 'foot'), (12, 115, 'spire')}
    points = {}
    for row in data['tracks']:
        a, b, key = row['first'], row['last'], row['target']
        if (a, b, key) not in required:
            raise ValueError(f'Unexpected trajectory {key} F{a}–{b}')
        required.remove((a, b, key))
        for n, (f, u, v, _, _) in zip(range(a, b + 1), row[aspect], strict=True):
            if type(f) is not int or f != n or not (0 < u < 1 and 0 < v < 1):
                raise ValueError(f'Invalid {aspect} {key} sample at F{n}')
            points[key, f] = (w * u, h * (1 - v))
    if required or len(points) != 788:
        raise ValueError(f'Incomplete {aspect} track table: {required}')
    return points


@lru_cache(4)
def _edit(file):
    edl = json.loads(file[0].read_text(encoding='utf-8'))
    if (edl['fps'], edl['frames'], edl['frame_origin']) != (FPS, 1152, 1):
        raise ValueError('Expected the 1,152-frame short48 EDL')
    frames = [0]
    clips = []
    for clip in edl['clips']:
        a, b = clip['first_frame'], clip['last_frame']
        start, end = clip['output_first'], clip['output_last']
        if start != len(frames) or b - a != end - start or not 1 <= a <= b <= 1800:
            raise ValueError(f'Non-contiguous or invalid edit at output F{start}')
        frames.extend(a + (f - start) for f in range(start, end + 1))
        clips.append((a, b))
    if len(frames) != 1153:
        raise ValueError('Incomplete short48')
    return tuple(frames), tuple(clips)


def _short(short48, duration_s, total_frames):
    return short48 or total_frames == 1152 or abs(duration_s - 48) < 2


def _sub_file(sub_json, sub_ass):
    if sub_json and sub_ass:
        raise ValueError('Select one subtitle source')
    if sub_json or sub_ass:
        return _file(sub_json or sub_ass)
    for name in (
        'yingxian_v5_cn_mastering.json',
        'yingxian_v5_cn_16x9.ass',
        'yingxian_v4_cn_mastering.json',
    ):
        path = ROOT / 'audio' / name
        if path.is_file():
            return _file(path)
    return None


def _seconds(stamp):
    h, m, s = stamp.strip().split(':')
    return int(h) * 3600 + int(m) * 60 + float(s)


def _events(path):
    text = path.read_text(encoding='utf-8-sig')
    if path.suffix.lower() == '.json':
        for ev in json.loads(text)['sub_events']:
            yield float(ev['start_s']), float(ev['end_s']), ev['text']
    else:
        for line in text.splitlines():
            if not line.lstrip().startswith('Dialogue:'):
                continue
            _, start, end, style, *rest = line.split(':', 1)[1].split(',', 9)
            if style.strip().lower() == 'goldtag':
                continue
            yield _seconds(start), _seconds(end), rest[-1]


@lru_cache(6)
def _subtitles(file):
    # A half-open time interval includes exactly the frame starts inside it.
    result = {}
    if file:
        for start, end, text in _events(file[0]):
            text = (
                re.sub(r'\{[^}]*\}', '', text)
                .replace(r'\N', '\n')
                .replace(r'\n', '\n')
                .replace(r'\h', ' ')
                .strip()
            )
            if not text:
                continue
            a = max(1, 1 + math.ceil(start * FPS - 1e-8))
            b = min(1692, math.ceil(end * FPS - 1e-8))
            for lo, hi in SUBTITLE_WINDOWS:
                i, j = max(lo, a), min(hi, b)
                # Do not flash the tail of CN04b for four frames after the clean reverse cut.
                if i > a and j - i + 1 < 6:
                    continue
                for f in range(i, j + 1):
                    result[f] = text, min(6, f - i + 1, j - f + 1)
    return result


@lru_cache(2)
def _survey(portrait):
    """Extra extents only. Use the physical boards and three *other* ring heights.
    Centres always come from the supplied track, including on the moving plaques.
    """
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from src.blender.cinematography import CHEEK, local, timeline
    from src.geometry_kernel import plaques, timber_frame
    from src.geometry_kernel.core import Scene
    from tools.camera_gate import inner_rings, project

    scene = Scene('film')
    timber_frame.build(scene)
    plaques.build(scene)
    rings = inner_rings(scene)
    w, h = (1080, 1920) if portrait else (1920, 1080)
    out = {}
    for k in timeline(scene.anchors, '9x16' if portrait else '16x9'):
        f = k.frame
        if f not in CUE_AT:
            continue
        key = CUE_AT[f][2]
        if key == 'truss':
            out[f] = tuple(h * (1 - project(k, p)[1]) for p in rings)
        elif key.startswith('sign'):
            j = int(key[-1])
            x, y, z = scene.anchors[key]
            _, _, _, bw, bh = plaques.BOARDS[j]
            tilt = 0.286 if j == 2 else 0.176
            # Top crossbar extends 110 mm past either end, 62 mm above the board.
            side = (-1 if j == 2 else 1) * (bw / 2 + 0.11)
            top = bh / 2 + 0.062
            u, v = project(k, (x, y, z))
            us, vs = project(k, (x + side, y, z))
            ut, vt = project(k, (x, y - top * math.sin(tilt), z + top * math.cos(tilt)))
            out[f] = ((us - u) * w, (v - vs) * h, (ut - u) * w, (v - vt) * h)
        elif key == 'cheek':
            # Half the projected lip opening, so even the final macro leaves the seam open.
            u, _ = project(k, local(scene.anchors['hero'], *CHEEK))
            v, _ = project(k, local(scene.anchors['hero'], 0.08192, *CHEEK[1:]))
            out[f] = abs(v - u) * w
    return out


@lru_cache(1)
def _discover_pingfang():
    direct = Path('/System/Library/Fonts/PingFang.ttc')
    if direct.is_file():
        return str(direct)
    root = Path('/System/Library/AssetsV2')
    matches = sorted(root.glob('*Font*/*/AssetData/PingFang.ttc')) or sorted(root.rglob('PingFang.ttc'))
    return str(matches[-1]) if matches else None


@lru_cache(None)
def _face(role):
    fonts = Path('/System/Library/Fonts')
    path, family, style = {
        'pf': (_discover_pingfang(), 'PingFang SC', 'Regular'),
        'pfm': (_discover_pingfang(), 'PingFang SC', 'Medium'),
        'song': (fonts / 'Supplemental/Songti.ttc', 'Songti SC', 'Bold'),
        'bask': (fonts / 'Supplemental/Baskerville.ttc', 'Baskerville', 'SemiBold'),
        'aven': (fonts / 'Avenir Next.ttc', 'Avenir Next', 'Medium'),
        'demi': (fonts / 'Avenir Next.ttc', 'Avenir Next', 'Demi Bold'),
    }[role]
    if path:
        for index in range(48):
            try:
                face = ImageFont.truetype(str(path), 24, index=index)
            except OSError:
                break
            if face.getname() == (family, style):
                return str(path), index
    raise RuntimeError(f'Missing {family} {style}. Install the macOS supplemental fonts.')


@lru_cache(96)
def _font(role, px):
    path, index = _face(role)
    return ImageFont.truetype(path, px * 2, index=index)


@lru_cache(2048)
def _measure(role, px, text):
    return _font(role, px).getbbox(text, anchor='ls')


def _fit(role, size, text, width):
    left, _, right, _ = _measure(role, size, text)
    if right - left > width * 2:
        size = max(1, math.floor(size * width * 2 / (right - left)))
        while size > 1 and _font(role, size).getlength(text) > width * 2:
            size -= 1
    return size


def _down(im):
    return im.resize((im.width // 2, im.height // 2), Image.Resampling.LANCZOS)


def _alpha(im, opacity):
    if opacity >= 1:
        return im
    out = im.copy()
    out.putalpha(im.getchannel('A').point([round(a * unit(opacity)) for a in range(256)]))
    return out


@lru_cache(640)
def _ink(text, role, size, color, shadow):
    """Render a single row once, with a stable baseline for rolling numerals."""
    font = _font(role, size)
    l, t, r, b = _measure(role, size, text)
    pad = 12 if shadow else 5
    im = Image.new('RGBA', (r - l + 2 * pad, b - t + 2 * pad))
    xy = (pad - l, pad - t)
    if shadow:
        ImageDraw.Draw(im).text(
            (xy[0] + 2, xy[1] + 4), text, font=font, anchor='ls', fill=(1, 3, 6, 242), stroke_width=3
        )
        im = im.filter(ImageFilter.GaussianBlur(4))
    ImageDraw.Draw(im).text(
        xy, text, font=font, anchor='ls', fill=color, stroke_width=1, stroke_fill=(6, 8, 10, 128)
    )
    return im


def _row(im, box, text, role, px, color, progress=1.0, align='left', shadow=False, sample=None):
    """Each row slides inside a separate clip, with no bleed into its neighbours."""
    if progress <= 0:
        return
    x, y, w, h = box
    size = _fit(role, px, sample or text, w - 6)
    ink = _ink(text, role, size, color, shadow)
    dx = {'left': 0, 'right': 2 * w - ink.width, 'center': w - ink.width // 2}[align]
    dy = h - ink.height // 2 + round(28 * (1 - ease(progress)))
    if sample:
        # Align by baseline, including when thousands separators first appear.
        _, top, _, bottom = _measure(role, size, sample)
        _, actual_top, _, actual_bottom = _measure(role, size, text)
        dy += round((actual_top + actual_bottom - top - bottom) / 2)
    clip = Image.new('RGBA', (w * 2, h * 2))
    clip.paste(ink, (dx, dy))
    im.alpha_composite(_alpha(clip, ease(progress)), (2 * x, 2 * y))


@lru_cache(40)
def _plate(w, h, right=False, badge=False):
    im = Image.new('RGBA', (2 * w, 2 * h), CHROME)
    d = ImageDraw.Draw(im)
    W, H = 2 * w - 1, 2 * h - 1
    d.rectangle((0, 0, W, H), outline=(232, 198, 122, 54), width=2)
    arm = 16 if badge else 22
    for x, sx in ((0, 1), (W, -1)):
        for y, sy in ((0, 1), (H, -1)):
            d.line([(x + sx * arm, y + sy), (x + sx, y + sy), (x + sx, y + sy * arm)], fill=GOLD, width=3)
    if not badge:
        x, sign = (W - 22, -1) if right else (22, 1)
        d.line((x, 24, x, H - 24), fill=(*GOLD[:3], 144), width=2)
        for i in range(13):
            y = round(24 + (H - 48) * i / 12)
            d.line((x, y, x + sign * (10 if i % 3 == 0 else 5), y), fill=(*GOLD[:3], 184), width=2)
    return im


class Card(NamedTuple):
    x: int
    y: int
    w: int
    h: int
    right: bool
    head: str
    number: str
    detail: str
    source: str


def _card(key, f, cn, p):
    """Stable dimensions and edges throughout a reveal, including the reverse cut."""
    right = key in ('truss', 'sign5') or (key == 'saddle47' and f >= 835)
    number = detail = ''
    if key == 'axis':
        w = 320 if p else (408 if cn else 428)
        r = ease((f - 16) / 22)
        head = '通高   /   辽清宁二年   ·   1056 年' if cn else 'HEIGHT   /   LIAO   ·   1056 AD'
        number = f'{67.31 * r:.2f} m'
        detail = f'{round(970 * r)} ' + ('年' if cn else 'YRS')
        source = (
            (
                '梁思成实测 1933  ·  陈明达 1966'
                if p
                else '1933 梁思成营造学社实测  ·  陈明达《应县木塔》(1966)'
            )
            if cn
            else 'Liang Sicheng 1933  ·  Chen Mingda 1966'
        )
    elif key == 'cheek':
        w = 442 if cn else 506
        r = ease((f - 305) / 8)
        head = 'D05 榫卯单侧净隙' if cn else 'D05  /  SINGLE-SIDE MORTISE CHEEK CLEARANCE'
        number = f'{1.92 * r:.2f} mm'
        detail = (
            f'{round(54 * r)} 种  ·  {round(480 * r)} 朵'
            if cn
            else f'{round(54 * r)} TYPES  ·  {round(480 * r)} SETS'
        )
        source = (
            'D05 模型  (163.84 − 160) / 2   ·   陈明达斗拱谱系'
            if cn
            else 'Model  (163.84 − 160) / 2    ·    Types after Chen, 1966'
        )
    elif key == 'truss':
        w = 376 if cn else 470
        head = '外五内九   ·   4 道暗层斜撑环' if cn else 'OUTER 5 / INNER 9   ·   4 CONCEALED TRUSS RINGS'
        number = f'{round(7400 * ease((f - 593) / 20)):,} t'
        detail = '木材估重' if cn else 'EST. TIMBER MASS'
        source = '中国文研院与山西古建院测绘' if cn else 'CACH  ·  Shanxi architectural survey'
    elif key in ('saddle21', 'saddle47'):
        w = 330 if cn else 398
        head = 'D05 转角铺作' if cn else 'D05  /  CORNER BRACKET'
        number = f'{round(57 * ease((f - 724) / 17))}' + (' 件' if cn else ' PIECES')
        detail = ('交互斗' if cn else 'BLOCK  21') if f < 782 else ('下昂' if cn else 'SADDLE  47')
        source = '陈明达《应县木塔》  ·  D05 装配模型' if cn else 'Chen Mingda 1966  ·  D05 assembly model'
    elif key == 'buddha':
        w = 244 if p else (344 if cn else 354)
        head = '一层   ·   辽代彩塑释迦牟尼' if cn else '1F   /   LIAO SHAKYAMUNI'
        number = f'{11 * ease((f - 976) / 18):.1f} m'
        source = '佛宫寺释迦塔彩塑档案' if cn else 'Fogong Temple  ·  Sculpture archive'
        if p:
            # Outside the projected 1F relief even at the end of the dolly.
            head = '辽代彩塑释迦牟尼' if cn else 'LIAO SHAKYAMUNI'
            source = '一层  ·  佛宫寺彩塑档案' if cn else '1F  /  Fogong Temple archive'
    elif key == 'caisson':
        w = 336 if cn else 394
        head = '一层   ·   仰视' if cn else '1F   /   CEILING'
        number = '八角斗八藻井' if cn else 'OCTAGONAL CAISSON'
        source = '佛宫寺释迦塔藻井档案' if cn else 'Fogong Temple  ·  Ceiling archive'
    else:
        w = 216 if key == 'sign4' and not p else 264 if cn else 310
        year, era, en, title, translation = {
            'sign2': (1194, '金明昌五年', 'JIN  /  MINGCHANG 5', '释迦塔', 'Shakyamuni Pagoda'),
            'sign4': (1508, '明正德三年', 'MING  /  ZHENGDE 3', '天下奇观', 'Wonder of the World'),
            'sign5': (1406, '明永乐四年', 'MING  /  YONGLE 4', '峻极神工', 'Divine Craftsmanship'),
        }[key]
        head = f'{year}   ·   {era if cn else en}'
        number = f'《{title}》' if cn else translation
        source = ''
    h = (148 if p else 134) if source else (104 if p else 94)
    if p:
        x = 896 - w if right else (138 if key == 'axis' else 66)
        y = 268
    else:
        x = 1836 - w if right else 52 if key == 'sign4' else 84
        y = {
            'axis': 262,
            'cheek': 168,
            'truss': 242,
            'saddle21': 286,
            'saddle47': 286,
            'buddha': 134,
            'caisson': 154,
            'sign2': 244,
            'sign4': 64,
            'sign5': 132,
        }[key]
    return Card(x, y, w, h, right, head, number, detail, source)


@lru_cache(160)
def _typeset(card, cn, p, key, age):
    x, y, w, h, right, head, num, detail, source = card
    im = _plate(w, h, right).copy()
    wide = not key.startswith('sign')
    sans, medium = ('pf', 'pfm') if cn else ('aven', 'demi')
    left = 20 if right else 27
    span = w - 47
    enter = (
        (lambda i: (unit(age / 7), unit((age - 1) / 8), unit((age - 7) / 4))[i])
        if key == 'cheek'
        else (lambda i: unit((age - 2 * i) / 11))
    )
    # The vector diamond and cross-rule are independent of installed symbol fonts.
    d = ImageDraw.Draw(im)
    dx, dy = left * 2 + 10, 52 if p else 47
    d.polygon(((dx - 8, dy), (dx, dy - 8), (dx + 8, dy), (dx, dy + 8)), fill=GOLD)
    _row(
        im,
        (left + 13, 7, span - 13, 38 if p else 33),
        head,
        medium,
        22 if cn else 19,
        IVORY if wide else SILVER,
        enter(0),
    )
    div = 92 if p else 83
    d.line((left * 2, div, 2 * (left + span), div), fill=(*GOLD[:3], 84), width=1)
    d.line((left * 2, div, 2 * (left + 28), div), fill=GOLD, width=2)
    mid = div // 2 + 1
    mh = h - mid - (43 if p else 40) if source else h - mid - 5
    role = 'song' if cn and (key == 'caisson' or not wide or key.startswith('saddle')) else 'bask'
    # Keep numerals on one baseline. Reserve the maximum width of both fields.
    nw = {'axis': 157, 'cheek': 186, 'truss': 180, 'saddle21': 187, 'saddle47': 187}.get(key, span)
    if cn and key.startswith('saddle'):
        nw = 141
    nw = min(nw, span)
    px = (50 if p else 47) if wide else (34 if cn else 27)
    if key == 'caisson':
        px = 36 if cn else 29
    if not cn and key.startswith('saddle'):
        px = 33
    sample = {'axis': '67.31 m', 'cheek': '1.92 mm', 'truss': '7,400 t'}.get(key)
    _row(im, (left, mid, nw, mh), num, role, px, GOLD, enter(1), sample=sample)
    if detail:
        sample = ('54 种  ·  480 朵' if cn else '54 TYPES  ·  480 SETS') if key == 'cheek' else None
        _row(
            im,
            (left + nw, mid + 4, span - nw, mh - 4),
            detail,
            medium,
            23 if cn else 20,
            IVORY,
            enter(1),
            'right',
            sample=sample,
        )
    if source:
        _row(im, (left, mid + mh, span, h - mid - mh - 6), source, sans, 18 if p else 17, SILVER, enter(2))
    return _down(im)


def _cut(points, progress):
    """Trim by accumulated screen-space length, including the diagonal."""
    lengths = [math.dist(p, q) for p, q in zip(points, points[1:])]
    left = sum(lengths) * unit(progress)
    out = [points[0]]
    for a, b, n in zip(points, points[1:], lengths):
        if left <= 0:
            break
        if n > left:
            out.append((a[0] + (b[0] - a[0]) * left / n, a[1] + (b[1] - a[1]) * left / n))
            break
        out.append(b)
        left -= n
    return out


def _elbow(start, end, vertical=False):
    x, y = start
    u, v = end
    # A 45 degree chamfer between orthogonal runs. Keep a straight landing.
    sx, sy = math.copysign(1, u - x), math.copysign(1, v - y)
    bevel = max(0, min(abs(u - x) - 22, abs(v - y) - 26, 164))
    if vertical:
        return [start, (x, v - sy * bevel), (x + sx * bevel, v), end]
    shoulder = max(0, min(68, abs(u - x) - bevel - 22))
    xx = x + sx * shoulder
    return [start, (xx, y), (xx, v - sy * bevel), (xx + sx * bevel, v), end]


def _arc(x, y, r, a, b):
    n = max(5, math.ceil(r * math.radians(b - a) / 3))
    return [
        (x + r * math.cos(t), y + r * math.sin(t))
        for t in (math.radians(a + (b - a) * i / n) for i in range(n + 1))
    ]


@lru_cache(1)
def _quartz():
    """Native macOS subpixel strokes, without a PyObjC or Cairo dependency."""
    cg = C.CDLL('/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics')
    ptr, dbl, size = C.c_void_p, C.c_double, C.c_size_t
    for name, result, args in [
        ('CGColorSpaceCreateDeviceRGB', ptr, []),
        ('CGColorSpaceRelease', None, [ptr]),
        ('CGBitmapContextCreate', ptr, [ptr, size, size, size, size, ptr, C.c_uint32]),
        ('CGContextSetRGBStrokeColor', None, [ptr, dbl, dbl, dbl, dbl]),
        ('CGContextSetLineWidth', None, [ptr, dbl]),
        ('CGContextSetLineJoin', None, [ptr, C.c_int]),
        ('CGContextAddLines', None, [ptr, ptr, size]),
        ('CGContextStrokePath', None, [ptr]),
        ('CGContextRelease', None, [ptr]),
    ]:
        fn = getattr(cg, name)
        fn.restype = result
        fn.argtypes = args
    return cg


def _strokes(paths, opacity=1.0, weight=1.6):
    """A local 2x premultiplied patch per line group, with a 5.5 px backing stroke."""
    xs, ys = zip(*(pt for path in paths for pt in path))
    x, y = math.floor(min(xs)) - 4, math.floor(min(ys)) - 4
    w, h = 2 * (math.ceil(max(xs)) + 4 - x), 2 * (math.ceil(max(ys)) + 4 - y)
    pixels = C.create_string_buffer(w * h * 4)
    cg = _quartz()
    rgb = cg.CGColorSpaceCreateDeviceRGB()
    ctx = cg.CGBitmapContextCreate(pixels, w, h, 8, w * 4, rgb, 1)  # kCGImageAlphaPremultipliedLast
    cg.CGColorSpaceRelease(rgb)
    if not ctx:
        raise RuntimeError('CoreGraphics bitmap creation failed')
    try:
        coords = [
            (C.c_double * (len(path) * 2))(*(v for u, t in path for v in (2 * (u - x), h - 2 * (t - y))))
            for path in paths
        ]
        cg.CGContextSetLineJoin(ctx, 1)
        for color, thickness in ((HALO, 5.5), (HAIR, 2 * weight)):
            r, g, b, a = color
            cg.CGContextSetRGBStrokeColor(ctx, r / 255, g / 255, b / 255, a * unit(opacity) / 255)
            cg.CGContextSetLineWidth(ctx, thickness)
            for line in coords:
                cg.CGContextAddLines(ctx, line, len(line) // 2)
            cg.CGContextStrokePath(ctx)
    finally:
        cg.CGContextRelease(ctx)
    im = Image.frombytes('RGBa', (w, h), pixels.raw)
    return x, y, im.resize((w // 2, h // 2), Image.Resampling.BOX).convert('RGBA')


def _tick_snap(f):
    dt = f - 850
    return 5 * math.exp(-0.58 * dt) * math.cos(1.18 * dt) if 0 <= dt < 6 else 0


def _reticle(x, y, f):
    pulse = math.sin(2 * math.pi * f / 36)
    outer = 16 + 1.15 * pulse
    paths = []
    for angle in range(0, 360, 90):
        paths.append(_arc(x, y, 10.5, angle + 9, angle + 81))
        paths.append(_arc(x, y, outer, angle + 16, angle + 74))
        t = math.radians(angle)
        paths.append(
            [
                (x + r * math.cos(t), y + r * math.sin(t))
                for r in (outer + 2 + _tick_snap(f), outer + 9 + _tick_snap(f))
            ]
        )
    return paths


def _ruler(f, points, c, p, protect, opacity):
    """Use a projective scale, exact at 0, 33.655 and 67.31 metres.
    Break the scale where the true endpoint falls under captions or phone UI.
    """
    mid = points['axis', f][1]
    sx, top = points['spire', f]
    fx, foot = points['foot', f]
    x = 98 if p else c.x + c.w + 36
    lo, hi = (254, 1472) if p else (30, 854 if protect else 1044)
    first, last = max(top, lo), min(foot, hi)
    q = trim(f, 12, 115)
    upper, lower = mid - (mid - first) * q, mid + (last - mid) * q
    marks = [[(x, upper), (x, lower)], [(x - 18, mid), (x + 18, mid)]]
    cy = c.y + c.h / 2
    if upper <= cy <= lower:
        marks.append([(c.x if p else c.x + c.w, cy), (x, cy)])
    ratio = (mid - top) / (foot - mid)
    for i in range(41):
        part = i / 40
        y = top + (foot - top) * ratio * part / (1 + (ratio - 1) * part)
        if i != 20 and upper <= y <= lower:
            n = 14 if i % 10 == 0 else 9 if i % 5 == 0 else 5
            marks.append([(x - n, y), (x + 3, y)])
    yield _strokes(marks, opacity, 1.22)
    gate = 44 if p else 45
    length = trim(f, gate, 115)
    for tx, real, datum, direction in ((sx, top, first, -1), (fx, foot, last, 1)):
        if real != datum and q > 0.97:
            yield _strokes([[(x - 7, datum + dy + 4), (x + 7, datum + dy - 4)] for dy in (-4, 4)], opacity)
        if length <= 0:
            continue
        stop = tx - (36 if p else 44)
        path = [(x + 4, datum), (stop, datum)]
        if real != datum:
            # Offset extension with an open arrow, never a fictitious datum at the crop.
            path.append((stop + 17, datum + 17 * direction))
        yield _strokes([_cut(path, length)], opacity, 1.4)
        if length > 0.92:
            u, v = path[-1]
            if real == datum:
                ticks = [[(u, v - 10), (u, v + 10)], [(u + 5, v - 5), (u + 5, v + 5)]]
            else:
                ticks = [[(u - 10, v), (u, v), (u, v - 10 * direction)]]
            yield _strokes(ticks, opacity * unit((length - 0.92) / 0.08))


def _leaders(f, points, c, p, protect, opacity):
    a, b, key = CUE_AT[f]
    if key == 'axis':
        yield from _ruler(f, points, c, p, protect, opacity)
        return
    t = trim(f, a, b, *({'sign2': (7, 5), 'sign4': (3, 3), 'sign5': (6, 5)}.get(key, (14, 10))))
    if t <= 0:
        return
    x, y = points[key, f]
    side = 1 if c.right else -1
    start = (
        (c.x + (c.w - 32 if c.right else 32), c.y + c.h)
        if p
        else (c.x if c.right else c.x + c.w, c.y + c.h / 2)
    )
    end = (x + side * 30, y)
    shapes = []
    if key == 'cheek':
        # Close both jaws as focus settles at F338. Leave breathing room
        # on each side of the projected lip even at maximum magnification.
        gap = _survey(p)[f] + 26 + 66 * (1 - ease((f - 316) / 22))
        end = (x - gap - 52, y)
        for sign in (-1, 1):
            u = x + gap * sign
            shapes.extend(
                [
                    [(u + sign * 60, y), (u, y)],
                    [(u, y - 16), (u, y + 16)],
                    [(u + sign * 9, y - 7), (u, y), (u + sign * 9, y + 7)],
                ]
            )
            for j in range(1, 5):
                v = u + sign * (12 + j * 7)
                shapes.append([(v, y - 4), (v, y + (8 if j == 4 else 4))])
    elif key in ('buddha', 'caisson'):
        # Only a small sector on the camera-left side. Nothing crosses the icon.
        r = (370 if p else 316) if key == 'buddha' else (306 if p else 262)
        angle = 161 if p and key == 'buddha' else 180
        theta = math.radians(angle)
        end = (x + (r + 10) * math.cos(theta), y + (r + 10) * math.sin(theta))
        for lo, hi in ((-10, -2), (2, 10)):
            shapes.append(_arc(x, y, r, angle + lo, angle + hi))
        shapes.append(_arc(x, y, r + 8, angle - 4, angle + 4))
        if p:
            start = (c.x + 30, c.y + c.h)
    elif key.startswith('sign'):
        dx, dy, ux, uy = _survey(p)[f]
        if (p and key != 'sign2') or key == 'sign4':
            # Land above the top rail, avoiding both satellite boards on sign4.
            u, v = x + ux, y + uy - 15
            end = (u, v - 7)
            shapes = [[(u - 26, v - 7), (u - 26, v), (u + 26, v), (u + 26, v - 7)]]
        else:
            u, v = x + dx + side * 14, y + dy
            end = (u + side * 7, v)
            shapes = [[(u + side * 7, v - 26), (u, v - 26), (u, v + 26), (u + side * 7, v + 26)]]
    else:
        shapes = _reticle(x, y, f)
    path = _elbow(start, end, p)
    if key == 'sign4' or (p and key == 'sign5'):
        # Approach from above to keep the entire path outside the lettering.
        bend_y = end[1] - 14
        if p:
            path = [start, (start[0], bend_y), (end[0] + side * 14, bend_y), end]
        else:
            path = [start, (405, start[1]), (405, bend_y), (end[0] - 14, bend_y), end]
    if key == 'buddha' and p:
        path = [start, (start[0], end[1] - 24), (start[0] + 24, end[1]), end]
    yield _strokes([_cut(path, t)], opacity)
    focus = unit((t - 0.68) / 0.32) * opacity
    if focus:
        yield _strokes(shapes, focus, 1.45)
    if key == 'truss':
        edge = 882 if p else 1870
        levels = _survey(p)[f]
        # Edge index is compressed into its own register to keep all four
        # graduations in view as the lowest physical ring passes under captions.
        upper, lower = (522, 1452) if p else (94, 854)
        fac = min(1, (lower - y) / (levels[0] - y), (y - upper) / (y - levels[-1]))
        for i, level in enumerate(levels):
            at = y + (level - y) * fac
            arm = 30 if i == 1 else 16
            yield _strokes(
                [[(edge - arm, at), (edge, at), (edge, at - 7)]],
                opacity * t * (1 if i == 1 else 0.72),
                1.35,
            )


@lru_cache(48)
def _caption(text, p):
    role = 'pfm'
    maxcol = 17 if p else 33
    lines = []
    for ln in text.splitlines():
        ln = ln.strip()
        while len(ln) > maxcol:
            hint = round(len(ln) / math.ceil(len(ln) / maxcol))
            cuts = [
                i + 1
                for i, ch in enumerate(ln[:maxcol])
                if ch in '、，。！？： ' and abs(i + 1 - hint) <= 4
            ]
            n = min(cuts, key=lambda i: abs(i - hint)) if cuts else hint
            lines.append(ln[:n].strip())
            ln = ln[n:].strip()
        if ln:
            lines.append(ln)
    size = min(43 if p else 42, int((246 if p else 124) / len(lines) / 1.27))
    size = min(_fit(role, size, line, 763 if p else 1500) for line in lines)
    step = round(size * 1.29)
    w = math.ceil(max(_font(role, size).getlength(ln) for ln in lines) / 2) + 68
    h = step * len(lines) + 21
    im = Image.new('RGBA', (w * 2, h * 2))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle(
        (0, 0, w * 2 - 1, h * 2 - 1), radius=19, fill=(6, 9, 14, 155), outline=(255, 243, 212, 35), width=2
    )
    for i, line in enumerate(lines):
        _row(
            im,
            (8, 10 + i * step, w - 16, step),
            line,
            role,
            size,
            (255, 253, 246, 255),
            align='center',
            shadow=True,
        )
    return (482 if p else 960) - w // 2, (1608 if p else 991) - h // 2, _down(im)


@lru_cache(64)
def _closing(edition, p, age):
    cn = edition == 'cn_award'
    clean = edition == 'yc'
    w, h = (830, 388) if p else (1420, 248)
    x, y = (66, 1412) if p else (250, 806)
    im = Image.new('RGBA', (w * 2, h * 2))
    title = '应 县 木 塔  ·  1056' if cn else 'Y I N G X I A N   ·   1 0 5 6'
    _row(
        im,
        (0, 0, w, 91),
        title,
        'song' if cn else 'bask',
        76 if cn else 74,
        IVORY,
        unit((age + 1) / 15),
        'center',
        True,
    )
    built = 'Built with GPT-6.3 Astra  ·  12 Days of Astra'
    if clean:
        _row(im, (0, 98, w, 50), built, 'aven', 29, IVORY, unit((age - 3) / 15), 'center', True)
        return x, y, _down(im)
    count = round(TRIANGLES * ease((age - 3) / 23))
    if cn:
        suffix = ' 面纯代码程序化 3D 复原  ·  零 AI 视频生成'
        lines = [f'{count:,}' + suffix]
        sources = ['1933 梁思成营造学社实测  ·  陈明达《应县木塔》(1966)', '中国文研院与山西古建院测绘']
        credit = '佛 宫 寺 释 迦 塔    /    YINGXIAN WOODEN PAGODA'
        badge_width = 756 if p else 822
    else:
        suffix = ' PROCEDURAL TRIANGLES'
        code = '100% PYTHON + CYCLES CODE  ·  ZERO AI VIDEO'
        lines = [f'{count:,}' + suffix, code] if p else [f'{count:,}' + suffix + '  ·  ' + code]
        sources = [
            'Liang Sicheng  ·  Survey of 1933     /     Chen Mingda  ·  1966',
            'CACH  ·  Shanxi Heritage Archives',
        ]
        credit = built
        badge_width = 762 if p else 1136
    by = 108 if p else 96
    bh = 90 if len(lines) == 2 else 54 if p else 49
    glass = _plate(badge_width, bh, badge=True).copy()
    for i, line in enumerate(lines):
        sample = line.replace(f'{count:,}', '25,946,062', 1) if i == 0 else line
        rh = (bh - 6) // len(lines)
        _row(
            glass,
            (15, 3 + i * rh, badge_width - 30, rh),
            line,
            'pfm' if cn else 'demi',
            26 if cn else 24,
            GOLD,
            unit((age - 2 - i) / 11),
            'center',
            sample=sample,
        )
    im.alpha_composite(_alpha(glass, ease((age - 2) / 11)), (w - badge_width, by * 2))
    _row(
        im,
        (0, by + bh + 7, w, 42),
        credit,
        'pf' if cn else 'aven',
        24 if cn else 25,
        IVORY,
        unit((age - 4) / 14),
        'center',
        True,
    )
    if not p:
        sources = ['   ·   '.join(sources)]
    for i, line in enumerate(sources):
        _row(
            im,
            (0, by + bh + 55 + 34 * i, w, 34),
            line,
            'pf' if cn else 'aven',
            22 if p else 20,
            SILVER,
            unit((age - 7 - i) / 15),
            'center',
            True,
        )
    return x, y, _down(im)


class _Renderer:
    def __init__(
        self,
        width,
        height,
        edition,
        sub_json=None,
        duration_s=75.0,
        *,
        sub_ass=None,
        tracks=None,
        edl=None,
        short48=False,
        total_frames=None,
    ):
        if edition not in EDITIONS:
            raise ValueError(f'Unknown edition {edition!r}')
        self.width, self.height, self.edition = width, height, edition
        self.p = height > width
        self.w, self.h = (1080, 1920) if self.p else (1920, 1080)
        self.short = _short(short48, duration_s, total_frames)
        self.mapping, self.clips = _edit(_file(edl or EDL)) if self.short else (range(1801), ())
        self.cn = edition == 'cn_award'
        self.source = _sub_file(sub_json, sub_ass) if self.cn else None
        self.subs = _subtitles(self.source)
        self.protect = any(f in self.subs for f in range(12, 116))
        self.points = _tracks(_file(tracks or TRACKS), self.p) if edition != 'yc' else {}

    def master(self, frame):
        if not isinstance(frame, int) or not 1 <= frame < len(self.mapping):
            raise ValueError(f'Frame must be in 1..{len(self.mapping) - 1}')
        return self.mapping[frame]

    def patches(self, f):
        if 1698 <= f <= 1798:
            x, y, plate = _closing(self.edition, self.p, min(26, f - 1698))
            yield x, y, _alpha(plate, min(unit((f - 1697) / 12), unit((1799 - f) / 17)))
        elif self.points and f in CUE_AT:
            a, b, key = CUE_AT[f]
            c = _card(key, f, self.cn, self.p)
            # Hold the same D05 plate across both Shot 8 targets. At the cut
            # re-enter on the opposite edge and settle before F850.
            if 720 <= f <= 825:
                a, b = 720, 825
            brief = key.startswith('sign')
            fade = min(unit((f - a + 1) / (2 if brief else 6)), unit((b - f + 1) / (2 if brief else 6)))
            age = 15 if brief else min(15, f - a + 1)
            yield from _leaders(f, self.points, c, self.p, self.protect, fade)
            yield c.x, c.y, _alpha(_typeset(c, self.cn, self.p, key, age), fade)
        if f in self.subs:
            txt, alpha = self.subs[f]
            x, y, im = _caption(txt, self.p)
            yield x, y, _alpha(im, alpha / 6)

    def paint(self, frame):
        return self.compose(self.patches(self.master(frame)))

    def compose(self, patches):
        layer = Image.new('RGBA', (self.width, self.height))
        for x, y, patch in patches:
            if layer.size != (self.w, self.h):
                sx, sy = self.width / self.w, self.height / self.h
                x, y = round(x * sx), round(y * sy)
                patch = patch.resize(
                    (max(1, round(patch.width * sx)), max(1, round(patch.height * sy))),
                    Image.Resampling.LANCZOS,
                )
            layer.alpha_composite(patch, (x, y))
        return layer


def render_overlay_frame(
    frame_1based: int,
    width: int,
    height: int,
    edition: str,
    sub_json: Path | None = None,
    duration_s: float = 75.0,
    *,
    sub_ass: Path | None = None,
    tracks: Path | None = None,
    edl: Path | None = None,
    short48: bool = False,
    total_frames: int | None = None,
) -> Image.Image:
    """Straight-alpha RGBA at an exact one-based output frame."""
    return _Renderer(
        width,
        height,
        edition,
        sub_json,
        duration_s,
        sub_ass=sub_ass,
        tracks=tracks,
        edl=edl,
        short48=short48,
        total_frames=total_frames,
    ).paint(frame_1based)


def composite_frame_preview(
    bg_image_path: Path,
    t_sec_or_frame: float,
    edition: str,
    out_path: Path,
    sub_json: Path | None = None,
    duration_s: float = 75.0,
    *,
    frame: int | None = None,
    **kwargs,
) -> None:
    """Pass seconds as float or a one-based int frame. Explicit frame wins."""
    if frame is None:
        frame = (
            t_sec_or_frame
            if isinstance(t_sec_or_frame, int)
            else math.floor(t_sec_or_frame * FPS + 1e-8) + 1
        )
    with Image.open(bg_image_path) as bg:
        base = bg.convert('RGBA')
    overlay = render_overlay_frame(frame, *base.size, edition, sub_json, duration_s, **kwargs)
    base.alpha_composite(overlay)
    path = Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    base.convert('RGB').save(
        path, **({'quality': 96} if path.suffix.lower() in ('.jpg', '.jpeg') else {'compress_level': 2})
    )


def _probe(path):
    doc = json.loads(
        subprocess.check_output(
            [
                'ffprobe',
                '-v',
                'error',
                '-show_entries',
                'stream=width,height,codec_type,avg_frame_rate,nb_frames,duration:format=duration',
                '-of',
                'json',
                str(path),
            ]
        )
    )
    return {s['codec_type']: s for s in reversed(doc['streams'])}, float(doc['format']['duration'])


def _packets(renderer, nframes, workers):
    """Bounded, ordered prefetch. Do not rasterize holds, empty frames or subtitle repeats."""
    clear = bytes(renderer.width * renderer.height * 4)

    @lru_cache(3)
    def caption_hold(text):
        # Never reuse a frame with a live leader as a subtitle-only hold.
        return renderer.compose([_caption(text, renderer.p)]).tobytes()

    @lru_cache(1)
    def title_hold():
        return renderer.compose(renderer.patches(1724)).tobytes()

    def submit(pool, n):
        f = renderer.master(n)
        if 1724 <= f <= 1782:
            return pool.submit(title_hold)
        if (f in CUE_AT and renderer.points) or 1698 <= f <= 1798:
            return pool.submit(lambda: renderer.paint(n).tobytes())
        if f not in renderer.subs:
            return None
        text, opacity = renderer.subs[f]
        if opacity == 6:
            return pool.submit(caption_hold, text)
        return pool.submit(lambda: renderer.paint(n).tobytes())

    with ThreadPoolExecutor(max_workers=workers, thread_name_prefix='CAD') as pool:
        queue = deque()
        for n in range(1, nframes + 1):
            queue.append(submit(pool, n))
            if len(queue) >= workers * 2:
                future = queue.popleft()
                yield clear if future is None else future.result()
        for future in queue:
            yield clear if future is None else future.result()


def _audio_cut(clips, stream):
    """Reassemble exactly 2,000 samples per frame, only for long-form audio."""
    nodes = [
        f'[{stream}]aresample=48000,asplit={len(clips)}' + ''.join(f'[a{i}]' for i in range(len(clips)))
    ]
    for i, (a, b) in enumerate(clips):
        nodes.append(
            f'[a{i}]atrim=start_sample={(a - 1) * 2000}:end_sample={b * 2000},asetpts=PTS-STARTPTS[c{i}]'
        )
    nodes.append(''.join(f'[c{i}]' for i in range(len(clips))) + f'concat=n={len(clips)}:v=0:a=1[audio]')
    return nodes


def composite_video(
    src_mp4: Path,
    dst_mp4: Path,
    edition: str,
    duration_s: float = 75.0,
    audio_override: Path | None = None,
    sub_json: Path | None = None,
    *,
    sub_ass: Path | None = None,
    tracks: Path | None = None,
    edl: Path | None = None,
    short48: bool = False,
    grain_strength: float = 2.4,
    workers: int | None = None,
) -> None:
    start = time.perf_counter()
    src, dst = Path(src_mp4), Path(dst_mp4)
    if dst.resolve() == src.resolve() or (
        audio_override and dst.resolve() == Path(audio_override).resolve()
    ):
        raise ValueError('Choose a separate MP4 destination')
    if not 0 <= grain_strength <= 100 or (workers is not None and workers < 1) or duration_s <= 0:
        raise ValueError('Expected 0..100 grain, positive workers and duration')
    streams, runtime = _probe(src)
    video = streams['video']
    if Fraction(video['avg_frame_rate']) != FPS:
        raise ValueError('CAD tracks require an exact 24 fps input')
    w, h = video['width'], video['height']
    total = int(video.get('nb_frames') or round(float(video.get('duration', runtime)) * FPS))
    render = _Renderer(
        w,
        h,
        edition,
        sub_json,
        duration_s,
        sub_ass=sub_ass,
        tracks=tracks,
        edl=edl,
        short48=short48,
        total_frames=total,
    )
    if render.short and total not in (1152, 1800):
        raise ValueError('short48 requires a 1,152-frame edit or 1,800-frame master')
    n = 1152 if render.short else min(total, round(duration_s * FPS))
    if n < 1 or n > 1800:
        raise ValueError('Expected 1..1800 output frames')
    workers = workers or min(4, os.cpu_count() or 1)
    if render.source:
        print(f'Subtitles: {render.source[0].name}', flush=True)
    if render.points:
        _quartz()
        _survey(render.p)
    inputs = [
        '-hwaccel',
        'videotoolbox',
        '-i',
        str(src),
        '-f',
        'rawvideo',
        '-pixel_format',
        'rgba',
        '-video_size',
        f'{w}x{h}',
        '-framerate',
        '24',
        '-i',
        'pipe:0',
    ]
    pre = ''
    if render.short and total == 1800:
        keep = '+'.join(f'between(n,{a - 1},{b - 1})' for a, b in render.clips)
        pre = f"select='{keep}',"
    grain = f'noise=c0s={grain_strength:g}:c0f=t+u,' if grain_strength else ''
    nodes = [
        f'[0:v:0]{pre}setpts=N/(24*TB),format=yuv420p[bg]',
        '[1:v:0]scale=out_color_matrix=bt709:out_range=tv,format=yuva420p[ink]',
        f'[bg][ink]overlay=shortest=1:format=yuv420:alpha=straight,{grain}format=yuv420p[out]',
    ]
    audio = []
    if audio_override:
        streams, runtime = _probe(audio_override)
        if 'audio' not in streams:
            raise ValueError('No audio stream in override')
        inputs += ['-i', str(audio_override)]
    if 'audio' in streams:
        stream = '2:a:0' if audio_override else '0:a:0'
        if render.short and float(streams['audio'].get('duration', runtime)) >= 75 - 1 / FPS:
            nodes += _audio_cut(render.clips, stream)
            stream = '[audio]'
        audio = ['-map', stream, '-c:a', 'aac', '-b:a', '192k', '-ar', '48000']
    dst.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        'ffmpeg',
        '-nostdin',
        '-y',
        '-v',
        'error',
        '-filter_complex_threads',
        '4',
        *inputs,
        '-filter_complex',
        ';'.join(nodes),
        '-map',
        '[out]',
        *audio,
        '-t',
        f'{n / FPS:.9f}',
        '-c:v',
        'h264_videotoolbox',
        '-allow_sw',
        '0',
        '-profile:v',
        'high',
        '-b:v',
        '11000k',
        '-maxrate',
        '16500k',
        '-bufsize',
        '22000k',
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
        '-movflags',
        '+faststart',
        str(dst),
    ]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as enc:
        try:
            with enc.stdin as pipe:
                for packet in _packets(render, n, workers):
                    pipe.write(packet)
        except BrokenPipeError:
            raise subprocess.CalledProcessError(enc.wait(), cmd) from None
        except BaseException:
            enc.terminate()
            raise
        if enc.wait():
            raise subprocess.CalledProcessError(enc.returncode, cmd)
    result, _ = _probe(dst)
    frames = int(result['video']['nb_frames'])
    if frames != n:
        raise RuntimeError(f'Encoded {frames} frames, expected {n}')
    print(f'{dst.name}  {edition}  {n} frames  {time.perf_counter() - start:.3f}s wall', flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('src', type=Path)
    p.add_argument('dst', type=Path)
    p.add_argument('--edition', choices=EDITIONS, required=True)
    p.add_argument('--duration', type=float, default=75.0)
    p.add_argument('--audio', type=Path)
    group = p.add_mutually_exclusive_group()
    group.add_argument('--sub-json', type=Path)
    group.add_argument('--sub-ass', type=Path)
    p.add_argument('--tracks', type=Path)
    p.add_argument('--edl', type=Path)
    p.add_argument('--short48', action='store_true')
    p.add_argument('--grain-strength', type=float, default=2.4)
    p.add_argument('--workers', type=int)
    a = p.parse_args()
    composite_video(
        a.src,
        a.dst,
        a.edition,
        a.duration,
        a.audio,
        a.sub_json,
        sub_ass=a.sub_ass,
        tracks=a.tracks,
        edl=a.edl,
        short48=a.short48,
        grain_strength=a.grain_strength,
        workers=a.workers,
    )


if __name__ == '__main__':
    main()
