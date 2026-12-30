"""Build the 4 Final Contest Submission Masters in final_deliverables_submission/.

Strictly non-destructive:
- Reuses the locked V5.1 FINAL_CUT_EDL.json (73.000s / 1,752 frames) and native C++
  RGB48 -> Float32 per-shot DaVinci color grade + dual-scale halation + 35mm print
  kernel (tools/final_print_v51.cpp) + Mac h264_videotoolbox (-allow_sw 0, bt709/tv).
- Pairs Chinese & Bilingual editions with the locked CCTV senior historical baritone
  master (audio/yingxian_final_cn_deepvoice.wav, voice_q7ewtcmw1vie) and YC editions
  with the locked 17-J/L-cut cinema master (audio/yingxian_final_master.wav).
- Enforces the simplified "4-Highlight Only" 2-line visual packaging spec (zero
  eyebrow clutter, zero tiny 4th-line footnotes, zero boxes on Shots 10-14 Buddha
  & plaques) + high-readability single-CN and bilingual CN+EN subtitle pills +
  minimal hard-requirement-only closing title cards.
"""

from __future__ import annotations

import contextlib
import ctypes as C
import hashlib
import json
import math
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

TOOLS_DIR = Path(__file__).resolve().parent
ROOT = TOOLS_DIR.parent
for p in (str(ROOT), str(TOOLS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import add_titles_v5 as cad
import final_cut_v51 as fc
import final_print_v51 as fp

SUB_OUT = ROOT / 'final_deliverables_submission'
SUB_CACHE = ROOT / '.cache/v51_submission'
AUD = ROOT / 'audio'
EDL_PATH = ROOT / 'final_deliverables_final/FINAL_CUT_EDL.json'
DEEPVOICE_JSON = AUD / 'yingxian_final_cn_deepvoice_mastering.json'
MASTER_JSON = AUD / 'yingxian_final_mastering.json'

W, H = 1920, 1080
FRAMES = 1752

SUBMISSION_EDITIONS = (
    ('cn_final', '01_yingxian_1056_cn_final.mp4', True),
    ('cn_bilingual', '02_yingxian_1056_cn_bilingual_final.mp4', True),
    ('yc_showcase', '03_yingxian_1056_yc_showcase_final.mp4', False),
    ('yc_clean', '04_yingxian_1056_yc_clean_final.mp4', False),
    ('clean_purecode', '05_yingxian_1056_clean_purecode_final.mp4', False),
)

# Keep ONLY the 4 structural highlights (S01, S04, S07, S08-S09).
# Card 5 (1F Buddha & Caisson) and Card 6 (S12 Plaques) are completely removed!
HIGHLIGHT_CUES = (
    (12, 115, 'axis'),
    (305, 358, 'cheek'),
    (589, 675, 'truss'),
    (720, 781, 'saddle21'),
    (782, 825, 'saddle47'),
    (835, 885, 'saddle47'),
)
HIGHLIGHT_AT = {f: (a, b, key) for a, b, key in HIGHLIGHT_CUES for f in range(a, b + 1)}

GOLD_HI = (245, 210, 138, 255)      # #F5D28A luminous warm antique gold
GOLD_BAR = (242, 202, 122, 255)     # left/right accent bar
WHITE_HI = (255, 252, 245, 255)     # crisp high-contrast white
EN_SUB = (238, 231, 214, 255)       # warm champagne ivory for bilingual EN subtitle
SILVER_DIS = (212, 205, 190, 255)   # clean disclosure subline
GLASS_BG = (7, 10, 15, 186)         # alpha ~0.73 dark obsidian glass
SUB_BG = (6, 9, 14, 178)            # alpha ~0.70 high-legibility subtitle pill

# 1-to-1 museum-documentary English translations for all 16 spoken clauses (<= 66 chars, single line)
BILINGUAL_EN = {
    'CN01a': 'Does a wooden pagoda fear earthquakes?',
    'CN01b': 'Built in 1056 at 67 m tall, predating Notre-Dame by a century.',
    'CN02a': 'In this joint model, each mortise cheek leaves 1.92 mm of play.',
    'CN02b': '54 types and 480 dougong bracket sets cushion the tower together.',
    'CN03a': 'Sliced open: five stories outside, nine structural tiers within.',
    'CN03b': 'Four hidden diagonal truss rings brace the 7,000-ton timber tower.',
    'CN04a': 'Fifty-seven aged elm timbers interlock layer by layer.',
    'CN04b': 'Yielding softly, micro-sliding mortises dissipate seismic force.',
    'CN05a': 'Inside, an 11 m Liao Shakyamuni statue sits in quiet golden light.',
    'CN05b': 'Hengshan larch is carved into an octagonal caisson ceiling above.',
    'CN06a': 'From the Jin Dynasty plaque "Shakyamuni Pagoda,"',
    'CN06b': 'to Ming imperial plaques "Wonder of the World" and "Divine Craft,"',
    'CN06c': 'centuries of awe hang below; iron chains anchor the 11 m spire.',
    'CN07a': 'Tier by tier, five stories of lanterns come alive.',
    'CN07b': 'Through wind and snow, generations keep watch beneath its eaves.',
    'CN07c': 'North of Yanmen Pass, a thousand-year timber spine still breathes.',
}


def sha256_file(path: Path) -> str:
    with path.open('rb') as f_in:
        return hashlib.file_digest(f_in, 'sha256').hexdigest()


@lru_cache(None)
def _sub_face(role: str) -> tuple[str, int]:
    if role == 'pfs':
        pf_path = cad._discover_pingfang()
        if pf_path:
            for style in ('Semibold', 'Medium'):
                for idx in range(48):
                    try:
                        face = ImageFont.truetype(str(pf_path), 24, index=idx)
                    except OSError:
                        break
                    if face.getname() == ('PingFang SC', style):
                        return str(pf_path), idx
        return cad._face('pfm')
    return cad._face(role)


@lru_cache(128)
def _sfont(role: str, px: int) -> ImageFont.FreeTypeFont:
    path, idx = _sub_face(role)
    return ImageFont.truetype(path, px * 2, index=idx)


@lru_cache(2048)
def _smeasure(role: str, px: int, text: str) -> tuple[int, int, int, int]:
    return _sfont(role, px).getbbox(text, anchor='ls')


def _sfit(role: str, size: int, text: str, width: int) -> int:
    l, _, r, _ = _smeasure(role, size, text)
    if r - l > width * 2:
        size = max(1, math.floor(size * width * 2 / (r - l)))
        while size > 1 and _sfont(role, size).getlength(text) > width * 2:
            size -= 1
    return size


@lru_cache(1024)
def _sink(text: str, role: str, size: int, color: tuple[int, int, int, int], gold_glow: bool) -> Image.Image:
    font = _sfont(role, size)
    l, t, r, b = _smeasure(role, size, text)
    pad = 14  # Uniform 2x pad guarantees exact left-edge alignment across rows
    im = Image.new('RGBA', (r - l + 2 * pad, b - t + 2 * pad))
    xy = (pad - l, pad - t)
    # Crisp dark readability shadow
    sh = Image.new('RGBA', im.size)
    ImageDraw.Draw(sh).text(
        (xy[0] + 2, xy[1] + 4), text, font=font, anchor='ls', fill=(1, 3, 6, 238), stroke_width=3
    )
    im = sh.filter(ImageFilter.GaussianBlur(4))
    if gold_glow:
        # Subtle warm antique-gold halo so primary highlight numerals pop cleanly
        gl = Image.new('RGBA', im.size)
        ImageDraw.Draw(gl).text(
            xy, text, font=font, anchor='ls', fill=(245, 196, 98, 94), stroke_width=4
        )
        im.alpha_composite(gl.filter(ImageFilter.GaussianBlur(5)))
    ImageDraw.Draw(im).text(
        xy, text, font=font, anchor='ls', fill=color, stroke_width=1, stroke_fill=(6, 8, 10, 118)
    )
    return im


def _srow(
    im: Image.Image,
    box: tuple[int, int, int, int],
    text: str,
    role: str,
    px: int,
    color: tuple[int, int, int, int],
    progress: float = 1.0,
    align: str = 'left',
    gold_glow: bool = False,
    sample: str | None = None,
) -> None:
    if progress <= 0:
        return
    x, y, w, h = box
    size = _sfit(role, px, sample or text, w - 16)
    ink = _sink(text, role, size, color, gold_glow)
    dx = {'left': 0, 'right': 2 * w - ink.width, 'center': w - ink.width // 2}[align]
    vpad = 8
    dy = vpad + h - ink.height // 2 + round(22 * (1 - cad.ease(progress)))
    if sample:
        _, top, _, bottom = _smeasure(role, size, sample)
        _, atop, _, abot = _smeasure(role, size, text)
        dy += round((atop + abot - top - bottom) / 2)
    clip = Image.new('RGBA', (w * 2, h * 2 + 2 * vpad))
    cy = 2 * y - vpad
    if cy < 0:
        clip = clip.crop((0, -cy, clip.width, clip.height))
        dy += cy
        cy = 0
    if cy + clip.height > im.height:
        clip = clip.crop((0, 0, clip.width, im.height - cy))
    clip.paste(ink, (dx, dy))
    im.alpha_composite(cad._alpha(clip, cad.ease(progress)), (2 * x, cy))


@lru_cache(32)
def _highlight_pill_bg(w: int, h: int, right: bool) -> Image.Image:
    """Clean dark obsidian glass pill with subtle warm antique-gold accent bar & glow."""
    im = Image.new('RGBA', (2 * w, 2 * h))
    d = ImageDraw.Draw(im)
    W2, H2 = 2 * w - 1, 2 * h - 1
    d.rounded_rectangle(
        (0, 0, W2, H2),
        radius=22,
        fill=GLASS_BG,
        outline=(245, 210, 138, 76),
        width=2,
    )
    # Warm gold vertical accent bar on outer edge (left for left-cards, right for right-cards)
    bx0, bx1 = (W2 - 15, W2 - 7) if right else (7, 15)
    glow = Image.new('RGBA', im.size)
    gd = ImageDraw.Draw(glow)
    gd.rounded_rectangle((bx0 - 3, 20, bx1 + 3, H2 - 20), radius=6, fill=(245, 200, 108, 120))
    im.alpha_composite(glow.filter(ImageFilter.GaussianBlur(7)))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((bx0, 22, bx1, H2 - 22), radius=4, fill=GOLD_BAR)
    return im


def _highlight_spec(key: str, f: int, ed: str) -> tuple[cad.Card, str, str]:
    """Return geometry-compatible Card + (sample1, sample2) for baseline-locked rolling numbers."""
    right = key == 'truss' or (key == 'saddle47' and f >= 835)
    yc = ed == 'yc_showcase'
    bi = ed == 'cn_bilingual'

    if key == 'axis':
        r = cad.ease((f - 16) / 18)
        if yc:
            w = 398
            line1 = f'{67.31 * r:.2f} m · {round(970 * r)} YRS'
            samp1 = '67.31 m · 970 YRS'
            line2 = '1056 CE · ZERO IRON NAILS'
        elif bi:
            w = 428
            line1 = f'{67.31 * r:.2f} m · {round(970 * r)} 年'
            samp1 = '67.31 m · 970 年'
            line2 = '0 颗铁钉 · ZERO IRON NAILS'
        else:
            w = 382
            line1 = f'{67.31 * r:.2f} m · {round(970 * r)} 年'
            samp1 = '67.31 m · 970 年'
            line2 = '1056 年全木构 · 0 颗铁钉'
        samp2 = line2
        y = 264
    elif key == 'cheek':
        # Locked 100% at 1.92 mm / 54 / 480 by src F313 (well before hero F316!)
        r = 1.0 if f >= 313 else cad.ease((f - 305) / 8)
        if yc:
            w = 392
            line1 = f'{1.92 * r:.2f} mm'
            samp1 = '1.92 mm'
            line2 = f'{round(54 * r)} TYPES · {round(480 * r)} BRACKETS'
            samp2 = '54 TYPES · 480 BRACKETS'
        else:
            w = 352
            line1 = f'{1.92 * r:.2f} mm'
            samp1 = '1.92 mm'
            line2 = f'{round(54 * r)} 种 · {round(480 * r)} 朵斗拱'
            samp2 = '54 种 · 480 朵斗拱'
        y = 176
    elif key == 'truss':
        r = cad.ease((f - 592) / 16)
        if yc:
            w = 452
            line1 = '5 VISIBLE · 4 HIDDEN TRUSSES'
            samp1 = line1
            line2 = f'TIMBER DOUBLE-TUBE · {round(7400 * r):,} t'
            samp2 = 'TIMBER DOUBLE-TUBE · 7,400 t'
        else:
            w = 388
            line1 = '外五内九 · 4 道暗层'
            samp1 = line1
            line2 = f'全木双套筒 · {round(7400 * r):,} 吨'
            samp2 = '全木双套筒 · 7,400 吨'
        y = 248
    elif key in ('saddle21', 'saddle47'):
        r = 1.0 if f >= 740 else cad.ease((f - 722) / 16)
        if yc:
            w = 472
            line1 = f'{round(57 * r)}-PIECE INTERLOCKING JOINT'
            samp1 = '57-PIECE INTERLOCKING JOINT'
            line2 = 'SEISMIC SLIP · 40+ QUAKES'
            samp2 = line2
        else:
            w = 398
            line1 = f'{round(57 * r)} 件榫卯咬合'
            samp1 = '57 件榫卯咬合'
            line2 = '微滑移卸震 · 40+ 强震不倒'
            samp2 = line2
        y = 288
    else:
        raise ValueError(f'Unexpected highlight key: {key}')

    h = 112
    x = 1836 - w if right else 84
    card = cad.Card(x, y, w, h, right, '', line1, line2, '')
    return card, samp1, samp2


@lru_cache(256)
def _render_highlight_card(
    w: int,
    h: int,
    right: bool,
    key: str,
    line1: str,
    line2: str,
    samp1: str,
    samp2: str,
    yc: bool,
    age: int,
) -> Image.Image:
    im = _highlight_pill_bg(w, h, right).copy()
    pad_l = 22 if right else 26
    span = w - 46
    role1 = 'demi' if yc else 'pfs'
    role2 = 'aven' if yc else 'pfm'
    px1 = 42 if key == 'cheek' else (30 if yc and key in ('truss', 'saddle21', 'saddle47') else (34 if yc else 36))
    px2 = 23 if yc else 25
    p1 = cad.unit(age / 8)
    p2 = cad.unit((age - 2) / 9)
    _srow(im, (pad_l, 12, span, 48), line1, role1, px1, GOLD_HI, p1, 'left', gold_glow=True, sample=samp1)
    _srow(im, (pad_l, 62, span, 38), line2, role2, px2, WHITE_HI, p2, 'left', gold_glow=False, sample=samp2)
    return cad._down(im)


@lru_cache(64)
def _render_subtitle(cn_text: str, en_text: str | None) -> tuple[int, int, Image.Image]:
    max_w = 1580
    cn_px = _sfit('pfm', 41 if en_text is None else 38, cn_text, max_w)
    cn_len = math.ceil(_sfont('pfm', cn_px).getlength(cn_text) / 2)
    if en_text is None:
        w = cn_len + 74
        h = 66
        im = Image.new('RGBA', (w * 2, h * 2))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle(
            (0, 0, w * 2 - 1, h * 2 - 1),
            radius=24,
            fill=SUB_BG,
            outline=(245, 210, 138, 44),
            width=2,
        )
        _srow(im, (14, 9, w - 28, 48), cn_text, 'pfm', cn_px, WHITE_HI, 1.0, 'center')
        y_top = 1034 - h  # 46px safe bottom margin
    else:
        en_px = _sfit('aven', 25, en_text, max_w)
        en_len = math.ceil(_sfont('aven', en_px).getlength(en_text) / 2)
        w = max(cn_len, en_len) + 80
        h = 98
        im = Image.new('RGBA', (w * 2, h * 2))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle(
            (0, 0, w * 2 - 1, h * 2 - 1),
            radius=26,
            fill=SUB_BG,
            outline=(245, 210, 138, 46),
            width=2,
        )
        _srow(im, (16, 8, w - 32, 46), cn_text, 'pfm', cn_px, WHITE_HI, 1.0, 'center')
        _srow(im, (16, 56, w - 32, 34), en_text, 'aven', en_px, EN_SUB, 1.0, 'center')
        y_top = 1036 - h  # 44px safe bottom margin
    x_left = 960 - w // 2
    return x_left, y_top, cad._down(im)


@lru_cache(32)
def _gold_badge_pill(w: int, h: int) -> Image.Image:
    im = Image.new('RGBA', (2 * w, 2 * h))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle(
        (0, 0, 2 * w - 1, 2 * h - 1),
        radius=22,
        fill=(10, 13, 18, 192),
        outline=(245, 210, 138, 135),
        width=3,
    )
    return im


@lru_cache(128)
def _render_closing(ed: str, age: int) -> tuple[int, int, Image.Image]:
    w, h = 1440, 256
    x, y = (W - w) // 2, 792
    im = Image.new('RGBA', (w * 2, h * 2))
    count = round(cad.TRIANGLES * cad.ease((age - 2) / 20))

    if ed == 'cn_final':
        # Minimal CN: Title + Pure-Code Stack Gold Pill ONLY (zero GPT-6.3 / zero AI buzzwords!)
        _srow(
            im,
            (0, 14, w, 92),
            '应 县 木 塔  ·  1056',
            'song',
            76,
            WHITE_HI,
            cad.unit((age + 1) / 14),
            'center',
        )
        bw, bh = 940, 54
        pill = _gold_badge_pill(bw, bh).copy()
        line = f'{count:,} 面  ·  Python + Blender Cycles 纯代码 3D 复原'
        samp = '25,946,062 面  ·  Python + Blender Cycles 纯代码 3D 复原'
        _srow(
            pill,
            (18, 6, bw - 36, bh - 12),
            line,
            'pfs',
            26,
            GOLD_HI,
            cad.unit((age - 2) / 11),
            'center',
            gold_glow=True,
            sample=samp,
        )
        im.alpha_composite(cad._alpha(pill, cad.ease((age - 2) / 11)), (w - bw, 122 * 2))

    elif ed == 'cn_bilingual':
        # Bilingual CN+EN: Title + EN Sub-Header + Pure-Code Gold Pill + Clean Pure-Code EN Subline (zero GPT-6.3!)
        _srow(
            im,
            (0, 0, w, 82),
            '应 县 木 塔  ·  1056',
            'song',
            70,
            WHITE_HI,
            cad.unit((age + 1) / 14),
            'center',
        )
        _srow(
            im,
            (0, 82, w, 34),
            'YINGXIAN WOODEN PAGODA  ·  1056',
            'aven',
            23,
            EN_SUB,
            cad.unit((age - 1) / 13),
            'center',
        )
        bw, bh = 940, 52
        pill = _gold_badge_pill(bw, bh).copy()
        line = f'{count:,} 面  ·  Python + Blender Cycles 纯代码 3D 复原'
        samp = '25,946,062 面  ·  Python + Blender Cycles 纯代码 3D 复原'
        _srow(
            pill,
            (18, 5, bw - 36, bh - 10),
            line,
            'pfs',
            25,
            GOLD_HI,
            cad.unit((age - 3) / 11),
            'center',
            gold_glow=True,
            sample=samp,
        )
        im.alpha_composite(cad._alpha(pill, cad.ease((age - 3) / 11)), (w - bw, 126 * 2))
        _srow(
            im,
            (0, 188, w, 36),
            '25.9M Procedural Triangles  ·  Python + Blender Cycles  ·  Pure Code 3D',
            'aven',
            21,
            SILVER_DIS,
            cad.unit((age - 5) / 13),
            'center',
        )

    elif ed == 'yc_showcase':
        # Simplified YC Showcase: Title + Gold Craft Pill + Astra Credit (no extra bibliography paragraph)
        _srow(
            im,
            (0, 4, w, 88),
            'Y I N G X I A N   ·   1 0 5 6',
            'bask',
            74,
            WHITE_HI,
            cad.unit((age + 1) / 14),
            'center',
        )
        bw, bh = 880, 52
        pill = _gold_badge_pill(bw, bh).copy()
        line = f'{count:,} PROCEDURAL TRIANGLES  ·  ZERO VIDEO AI'
        samp = '25,946,062 PROCEDURAL TRIANGLES  ·  ZERO VIDEO AI'
        _srow(
            pill,
            (18, 5, bw - 36, bh - 10),
            line,
            'demi',
            25,
            GOLD_HI,
            cad.unit((age - 2) / 11),
            'center',
            gold_glow=True,
            sample=samp,
        )
        im.alpha_composite(cad._alpha(pill, cad.ease((age - 2) / 11)), (w - bw, 104 * 2))
        _srow(
            im,
            (0, 168, w, 42),
            'Built with GPT-6.3 Astra  ·  12 Days of Astra',
            'aven',
            25,
            WHITE_HI,
            cad.unit((age - 4) / 14),
            'center',
        )

    elif ed == 'yc_clean':
        _srow(
            im,
            (0, 18, w, 90),
            'Y I N G X I A N   ·   1 0 5 6',
            'bask',
            74,
            WHITE_HI,
            cad.unit((age + 1) / 14),
            'center',
        )
        _srow(
            im,
            (0, 114, w, 48),
            'Built with GPT-6.3 Astra  ·  12 Days of Astra',
            'aven',
            28,
            WHITE_HI,
            cad.unit((age - 3) / 14),
            'center',
        )

    elif ed == 'clean_purecode':
        # Pure-cinema zero-overlay edition with clean bilingual title + pure-code subline (zero GPT-6.3!)
        _srow(
            im,
            (0, 4, w, 84),
            '应 县 木 塔  ·  1056',
            'song',
            72,
            WHITE_HI,
            cad.unit((age + 1) / 14),
            'center',
        )
        _srow(
            im,
            (0, 92, w, 38),
            'Y I N G X I A N   ·   1 0 5 6',
            'bask',
            26,
            EN_SUB,
            cad.unit((age - 1) / 13),
            'center',
        )
        _srow(
            im,
            (0, 140, w, 44),
            'Python + Blender Cycles  ·  Pure Code 3D',
            'aven',
            25,
            GOLD_HI,
            cad.unit((age - 3) / 14),
            'center',
            gold_glow=True,
        )
    else:
        raise ValueError(ed)

    return x, y, cad._down(im)


def prepare_aac_feed(meta_path: Path, out_f32: Path) -> Path:
    """Prepare sub-ppm DC-nulled float32 stereo feed for AAC 192k hardware muxing."""
    SUB_CACHE.mkdir(parents=True, exist_ok=True)
    report = json.loads(meta_path.read_text())
    wav = AUD / report['master_wav']
    assert sha256_file(wav) == report['master_sha256'], f'WAV checksum mismatch: {wav}'
    raw = subprocess.check_output(
        ['ffmpeg', '-v', 'error', '-i', str(wav), '-map', '0:a:0', '-f', 'f32le', '-']
    )
    y = np.frombuffer(raw, '<f4').reshape(-1, 2).astype(float)
    assert len(y) == FRAMES * 2000, len(y)
    tmp_m4a = out_f32.with_suffix('.m4a')
    audio_flags = ['-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-ac', '2']
    for k in range(15):
        y.astype('<f4').tofile(out_f32)
        subprocess.run(
            ['ffmpeg', '-y', '-v', 'error', '-f', 'f32le', '-ar', '48000', '-ac', '2', '-i', str(out_f32), *audio_flags, str(tmp_m4a)],
            check=True,
        )
        dec = np.frombuffer(
            subprocess.check_output(['ffmpeg', '-v', 'error', '-i', str(tmp_m4a), '-map', '0:a:0', '-f', 'f32le', '-']),
            '<f4',
        ).reshape(-1, 2)
        dc = dec.mean(axis=0, dtype=float)
        if max(abs(dc)) < 0.49e-6:
            assert np.isfinite(dec).all() and abs(dec).max() < 1.0
            print(f'Prepared AAC feed {out_f32.name}: iter={k}, dc={dc.tolist()}', flush=True)
            return out_f32
        span = max(1.05, 3.72 - k * 0.31)
        n = round(span * 48000)
        window = np.sin(np.linspace(0, np.pi, n)) ** 2
        correction = -dc * len(dec) / window.sum()
        assert max(abs(correction)) < 0.003
        y[-n:] += window[:, None] * correction
    raise RuntimeError(f'AAC DC residual did not converge for {wav}')


def build_patch_generator(edl_data: dict, deepvoice_meta: dict):
    rows = edl_data['frame_map']
    extras = fp.extents(rows)
    cad._survey = lambda portrait: extras
    cad.HALO = (3, 6, 9, 192)
    cad.HAIR = (247, 214, 144, 250)
    cad._quartz()

    points = {(k, r['source_frame']): tuple(xy) for r in rows for k, xy in r.get('cad_px', {}).items()}
    assert set(points) == set(fc.POINTS)
    for key, f in fc.POINTS:
        row = next(t for t in rows if t['source_frame'] == f)
        assert math.dist(points[key, f], fc.project(*fc.POINTS[key, f], row['affine'])) < 1e-7

    # Build frame-accurate subtitle table from deepvoice sub_events (1..1752)
    subs: dict[int, tuple[str, str, str, float]] = {}
    events = deepvoice_meta['sub_events']
    assert len(events) == 16, len(events)
    for item in events:
        cid = item['id']
        cn_txt = item['text'].strip()
        en_txt = BILINGUAL_EN[cid]
        assert len(en_txt) <= 68, (cid, len(en_txt), en_txt)
        first = item['start_sample'] // 2000 + 1
        last = math.ceil(item['end_sample'] / 2000)
        # Ensure zero overlap with closing title card (src 1698 -> final_frame 1650)
        assert last < 1650, (cid, first, last)
        for n in range(first, last + 1):
            assert n not in subs, f'Overlapping subtitle frame {n} on {cid}'
            fade_a = min(1.0, (n - first + 1) / 3.0, (last - n + 1) / 3.0)
            subs[n] = (cid, cn_txt, en_txt, fade_a)

    def patches(row: dict, ed: str):
        f = row['source_frame']
        ff = row['final_frame']
        has_subs = ed in ('cn_final', 'cn_bilingual')
        bilingual = ed == 'cn_bilingual'
        yc = ed == 'yc_showcase'

        # 1. Closing Title Card (src 1698..1798 -> final 1650..1750)
        if 1698 <= f <= 1798:
            age = min(26, f - 1698)
            x, y, p_im = _render_closing(ed, age)
            op = min(1.0, (f - 1697) / 12.0, (1799 - f) / 13.0)
            yield x, y, cad._alpha(p_im, op)

        # 2. Simplified 4 Highlights ONLY (S01 axis, S04 cheek, S07 truss, S08-09 saddle)
        if ed not in ('yc_clean', 'clean_purecode') and f in HIGHLIGHT_AT:
            a, b, key = HIGHLIGHT_AT[f]
            if 720 <= f <= 825:
                a, b = 720, 825
            opacity = min(1.0, (f - a + 1) / 6.0, (b - f + 1) / 6.0)
            age = min(16, f - a + 1)
            card, samp1, samp2 = _highlight_spec(key, f, ed)
            if key == 'cheek' and f >= 313:
                assert card.number == '1.92 mm', (f, card.number)
            # CoreGraphics 2x affine-locked leader lines, projective scale bar, caliper & reticle
            yield from cad._leaders(f, points, card, False, has_subs, opacity)
            card_im = _render_highlight_card(
                card.w, card.h, card.right, key, card.number, card.detail, samp1, samp2, yc, age
            )
            yield card.x, card.y, cad._alpha(card_im, opacity)

        # 3. High-Readability Single-CN or Bilingual CN+EN Subtitles
        if has_subs and ff in subs:
            _, cn_txt, en_txt, sub_a = subs[ff]
            sx, sy, s_im = _render_subtitle(cn_txt, en_txt if bilingual else None)
            assert sx >= 60 and sx + s_im.width <= 1860 and sy + s_im.height <= 1044, (sx, sy, s_im.size)
            yield sx, sy, cad._alpha(s_im, sub_a)

    return patches


def make_encoder_cmd(feed_f32: Path, dst_mp4: Path) -> list[str]:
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
        '-f',
        'f32le',
        '-ar',
        '48000',
        '-ac',
        '2',
        '-i',
        str(feed_f32),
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
        '-c:a',
        'aac',
        '-b:a',
        '192k',
        '-ar',
        '48000',
        '-ac',
        '2',
        '-movflags',
        '+faststart',
        str(dst_mp4),
    ]


def build_all(active_editions: set[str] | None = None) -> None:
    t0 = time.monotonic()
    SUB_OUT.mkdir(parents=True, exist_ok=True)
    SUB_CACHE.mkdir(parents=True, exist_ok=True)

    selected = [
        item for item in SUBMISSION_EDITIONS if active_editions is None or item[0] in active_editions
    ]
    assert selected, f'No matching editions for {active_editions}'

    edl_data = json.loads(EDL_PATH.read_text())
    assert edl_data['frames'] == FRAMES
    deepvoice_meta = json.loads(DEEPVOICE_JSON.read_text())

    deep_feed = prepare_aac_feed(DEEPVOICE_JSON, SUB_CACHE / 'deepvoice.f32')
    inst_feed = prepare_aac_feed(MASTER_JSON, SUB_CACHE / 'master_inst.f32')

    # Compile/load native C++ RGB48 -> Float32 finishing dylib into isolated cache
    dylib_path = SUB_CACHE / 'print_sub.dylib'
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
            str(dylib_path),
        ],
        check=True,
    )
    lib = C.CDLL(str(dylib_path))
    vp = C.c_void_p
    for fn, argtypes in [
        ('init_print', []),
        ('grade', [vp, vp, vp, C.c_int, C.c_int]),
        ('begin_edition', []),
        ('over', [C.c_int, C.c_int, C.c_int, C.c_int, vp]),
        ('finish', [vp, C.c_float]),
    ]:
        getattr(lib, fn).argtypes = argtypes
        getattr(lib, fn).restype = None
    lib.init_print()

    patches = build_patch_generator(edl_data, deepvoice_meta)
    ids = {r['source_frame']: r for r in edl_data['frame_map']}
    grades = [np.array([c['grade'][k] for k in fc.FIELDS], 'f') for c in edl_data['clips']]

    tmp_targets = {ed: SUB_CACHE / fname for ed, fname, _ in selected}
    final_targets = {ed: SUB_OUT / fname for ed, fname, _ in selected}
    feeds = {ed: (deep_feed if use_deep else inst_feed) for ed, _, use_deep in selected}

    with contextlib.ExitStack() as stack:
        dec = stack.enter_context(subprocess.Popen(fp.decoder(None), stdout=subprocess.PIPE))
        encs = {
            ed: stack.enter_context(
                subprocess.Popen(make_encoder_cmd(feeds[ed], tmp_targets[ed]), stdin=subprocess.PIPE)
            )
            for ed, _, _ in selected
        }
        pool = stack.enter_context(ThreadPoolExecutor(len(selected)))
        pending = []
        try:
            raw = np.empty((H, W, 3), '<u2')
            for f in range(1, 1801):
                n = dec.stdout.readinto(raw)
                assert n == raw.nbytes, (f, n)
                if f not in ids:
                    continue
                r = ids[f]
                m = np.array(r['affine'], 'd')
                lib.grade(raw.ctypes.data, m.ctypes.data, grades[r['shot'] - 1].ctypes.data, r['shot'], f)

                has_closing = 1698 <= f <= 1798
                has_hi = f in HIGHLIGHT_AT
                need_base_clean = any(
                    ed in encs
                    for ed in ('yc_clean', 'clean_purecode', 'yc_showcase')
                )
                clean_yuv = fp.pack(lib, patches, r, 'yc_clean') if (need_base_clean and (not has_closing or 'yc_clean' in encs)) else None

                bufs = {}
                for ed, _, _ in selected:
                    if ed == 'yc_clean':
                        bufs[ed] = clean_yuv if not has_closing else fp.pack(lib, patches, r, 'yc_clean')
                    elif ed == 'clean_purecode':
                        bufs[ed] = clean_yuv if not has_closing else fp.pack(lib, patches, r, 'clean_purecode')
                    elif ed == 'yc_showcase':
                        bufs[ed] = (
                            fp.pack(lib, patches, r, 'yc_showcase')
                            if (has_hi or has_closing)
                            else clean_yuv
                        )
                    else:
                        bufs[ed] = fp.pack(lib, patches, r, ed)

                for task in pending:
                    assert task.result() == W * H * 3 // 2
                pending = [pool.submit(encs[ed].stdin.write, img) for ed, img in bufs.items()]

                if f % 200 == 0:
                    print(f'Rendered source frame {f}/1800 ({time.monotonic() - t0:.1f}s)', flush=True)

            for task in pending:
                assert task.result() == W * H * 3 // 2
            assert not dec.stdout.read(1) and dec.wait() == 0
            for p in encs.values():
                p.stdin.close()
            for ed, p in encs.items():
                rc = p.wait()
                assert rc == 0, (ed, rc)
        except BaseException:
            for p in [dec, *encs.values()]:
                if p.poll() is None:
                    p.terminate()
            raise

    for ed, tmp_p in tmp_targets.items():
        probe, _ = cad._probe(tmp_p)
        nb = int(probe['video']['nb_frames'])
        assert nb == FRAMES, (ed, nb)
        tmp_p.replace(final_targets[ed])

    sums = []
    for _, fname, _ in SUBMISSION_EDITIONS:
        fp_out = SUB_OUT / fname
        assert fp_out.is_file(), f'Missing deliverable: {fp_out}'
        sums.append(f'{sha256_file(fp_out)}  {fname}')
    (SUB_OUT / 'SHA256SUMS.txt').write_text('\n'.join(sums) + '\n', encoding='utf-8')
    print(f'BUILT {len(selected)} SUBMISSION FINALS (5/5 SHA256SUMS updated) in {time.monotonic() - t0:.2f}s!', flush=True)


if __name__ == '__main__':
    only = set(sys.argv[1].split(',')) if len(sys.argv) > 1 else None
    build_all(only)
