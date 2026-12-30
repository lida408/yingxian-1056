"""Triple-Edition Anti-Aliased Subtitle, Museum Blueprint Spotlight Callout & Academic Colophon Compositor
(Mac hardware h264_videotoolbox — zero libass dependency, 2x supersampled PIL RGBA typography!).

Takes clean textless 1st-gen HEVC archival masters (16:9, 9:16, short48) and outputs:
  - 'yc':          Pure clean international contest edition (closing title card only, zero mid-film overlays)
  - 'yc_showcase': OpenAI x YC '12 Days of Astra' Judge Technical Telemetry & Scholarship Edition:
      * 6 obsidian-lacquer & antique-gold L-bracket architectural blueprint telemetry cards in English
        with subtle antique-silver (#B8B0A0) primary-source academic citations
      * Closing title card featuring the '25,946,062 PROCEDURAL TRIANGLES · 100% PYTHON + CYCLES CODE · ZERO AI VIDEO'
        craft badge + academic primary-source colophon
  - 'cn_award':    Domestic Cultural-Tourism & UNESCO Award Edition:
      * 2x supersampled broadcast Chinese subtitles (true PingFang SC Medium, feathered obsidian pill + crisp shadow)
      * 6 antique-gold (#E8C67A) museum blueprint spotlight plaques (4-corner L-brackets, surveyor scale rule,
        Songti/PingFang hierarchy + antique-silver #B8B0A0 archival survey provenance footnote)
      * Narrated V4.0 broadcast master audio (-14.3 LUFS / <= -1.8 dBTP AAC)
      * Museum closing title card with '25,946,062 面纯代码程序化 3D 复原 · 零 AI 视频生成' craft badge
        + Palace-Museum-grade academic survey colophon
Zero GPU re-render required.
"""

from __future__ import annotations

import argparse
import functools
import json
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]

# (start_s, end_s, eyebrow, line1, line2, footnote)
CN_GOLD_CALLOUTS: tuple[tuple[float, float, str, str, str, str], ...] = (
    (
        0.55,
        4.80,
        'LIAO DYNASTY · 辽清宁二年',
        '公元 1056 年 · 通高 67.31 米',
        '全塔 0 颗铁钉 · 早于巴黎圣母院 107 年',
        '出处：1933 梁思成营造学社实测 · 陈明达《应县木塔》(1966)',
    ),
    (
        10.85,
        17.65,
        'SEISMIC JOINERY · 斗拱博物馆',
        '54 种 · 480 朵全木斗拱',
        '1.92 mm 榫卯抗震弹性余量',
        '出处：陈明达 54 种斗拱谱系 · 山西古建测绘与辽宋材分制',
    ),
    (
        21.00,
        27.85,
        'ARCHITECTURAL SECTION · 剖面透视',
        '外五内九 · 4 层暗层斜撑环',
        '全木八角双套筒 · 承重逾 7,400 吨',
        '出处：梁思成·莫宗江实测剖面 · 中国文研院三维激光测绘',
    ),
    (
        29.15,
        36.20,
        'CODE DISASSEMBLY · 纯代码拆解',
        '57 件老榆木构件逐层凌空咬合',
        '扛过 40+ 强震 · 200+ 炮弹轰击不倒',
        '出处：《应州志》元顺帝大震七日不倾记载 · 1926 弹痕实勘',
    ),
    (
        38.20,
        45.80,
        '1F SANCTUM · 一层大殿',
        '11 米辽代彩塑释迦牟尼 · 八角斗八藻井',
        '历时九百七十年辽构原物留存',
        '出处：佛宫寺释迦塔辽代彩塑与一层斗八藻井文物建档',
    ),
    (
        48.05,
        52.30,
        'IMPERIAL CALLIGRAPHY · 历代题匾',
        '金明昌《释迦塔》· 明武宗《天下奇观》',
        '明成祖御笔《峻极神工》',
        '出处：金明昌(1194)·明永乐(1406)·明正德(1508)实拍碑匾矫正',
    ),
)

YC_SHOWCASE_CALLOUTS: tuple[tuple[float, float, str, str, str, str], ...] = (
    (
        0.60,
        4.80,
        'LIAO DYNASTY · SHANXI, CHINA',
        '1056 AD · 67.31m TALL · ZERO IRON NAILS',
        "Built 107 Years Before Notre-Dame · World's Tallest Wooden Pagoda",
        'Ref: Liang Sicheng 1933 Survey · Chen Mingda Monograph (1966)',
    ),
    (
        10.90,
        17.65,
        'PARAMETRIC JOINERY · 54 CATALOG TYPES',
        '54 DOUGONG TYPES · 480 BRACKETS · 1.92mm CLEARANCE',
        'Engineered Mortise-Tenon Seismic Friction Damping',
        'Ref: Chen Mingda 54-Type Dougong Taxonomy · Shanxi Heritage Inst.',
    ),
    (
        21.00,
        27.85,
        '120° BOOLEAN SECTION · OUTER 5 / INNER 9',
        '4 CONCEALED DIAGONAL TRUSS MEZZANINES',
        'Octagonal Double-Tube Timber Core · 7,400-Ton Load',
        'Ref: Liang & Mo 1933 Section · CACH 3D LiDAR Elevation Survey',
    ),
    (
        29.15,
        36.20,
        'PROCEDURAL KINEMATICS · ZERO COLLISIONS',
        '57-PIECE D05 CORNER BRACKET DISASSEMBLY',
        'Survived 40+ Major Earthquakes & 200+ Artillery Hits',
        'Ref: Yingzhou Annals Quake Record · D05 Zero-Clash Kinematic Solver',
    ),
    (
        38.20,
        45.80,
        '1F SANCTUM · CYCLES VOLUMETRIC OPTICS',
        '11m LIAO GILDED SHAKYAMUNI · TRUE 2.5D RELIEF',
        'Octagonal Caisson Ceiling · Dual-Lobe Mie Tyndall Shafts',
        'Ref: Fogong Temple Liao Polychrome & Octagonal Caisson Archive',
    ),
    (
        48.05,
        52.30,
        'HISTORICAL EPIGRAPHY · 1194–1508 AD',
        '1:1 CARVED IMPERIAL CALLIGRAPHY PLAQUES',
        '11m Forged Wrought-Iron Lotus Spire & Wind-Chains',
        'Ref: Perspective-Rectified 1194 Jin & 1406–1508 Ming Archival Plates',
    ),
)

# Remapped timing windows when compositing the 48.0s short48 EDL cut
SHORT48_WINDOWS: tuple[tuple[float, float], ...] = (
    (0.45, 3.80),
    (8.30, 11.80),
    (12.35, 17.65),
    (18.35, 24.55),
    (25.35, 30.55),
    (31.35, 36.20),
)

# Backwards-compatible alias
GOLD_CALLOUTS = CN_GOLD_CALLOUTS


@functools.lru_cache(maxsize=1)
def _discover_pingfang() -> str | None:
    direct = Path('/System/Library/Fonts/PingFang.ttc')
    if direct.is_file():
        return str(direct)
    assets = Path('/System/Library/AssetsV2')
    if assets.is_dir():
        matches = sorted(assets.rglob('PingFang.ttc'))
        if matches:
            return str(matches[-1])
    return None


@functools.lru_cache(maxsize=64)
def _find_named_face(font_path: str, family_substr: str, style_exact: str | None = None) -> int | None:
    if not Path(font_path).is_file():
        return None
    fallback_idx = None
    for idx in range(32):
        try:
            f = ImageFont.truetype(font_path, 24, index=idx)
            fam, sty = f.getname()
        except Exception:
            break
        if family_substr.lower() in fam.lower():
            if fallback_idx is None:
                fallback_idx = idx
            if style_exact is None or sty.lower() == style_exact.lower():
                return idx
    return fallback_idx


def _load_role_font(role: str, size: int) -> ImageFont.FreeTypeFont:
    """Resolve authentic macOS typography across Sequoia AssetsV2 and classic /System/Library/Fonts."""
    pf = _discover_pingfang()
    specs: list[tuple[str | None, str, str | None]]
    if role == 'cn_sans_reg':
        specs = [
            (pf, 'PingFang SC', 'Regular'),
            (pf, 'PingFang SC', 'Medium'),
            ('/System/Library/Fonts/Hiragino Sans GB.ttc', 'Hiragino Sans GB', 'W3'),
            ('/System/Library/Fonts/STHeiti Light.ttc', 'Heiti SC', 'Light'),
        ]
    elif role == 'cn_sans_med':
        specs = [
            (pf, 'PingFang SC', 'Medium'),
            (pf, 'PingFang SC', 'Regular'),
            ('/System/Library/Fonts/Hiragino Sans GB.ttc', 'Hiragino Sans GB', 'W6'),
            ('/System/Library/Fonts/STHeiti Medium.ttc', 'Heiti SC', 'Medium'),
        ]
    elif role == 'cn_sans_semi':
        specs = [
            (pf, 'PingFang SC', 'Semibold'),
            (pf, 'PingFang SC', 'Medium'),
            ('/System/Library/Fonts/Hiragino Sans GB.ttc', 'Hiragino Sans GB', 'W6'),
            ('/System/Library/Fonts/STHeiti Medium.ttc', 'Heiti SC', 'Medium'),
        ]
    elif role == 'cn_serif_bold':
        specs = [
            ('/System/Library/Fonts/Supplemental/Songti.ttc', 'Songti SC', 'Bold'),
            ('/System/Library/Fonts/Supplemental/Songti.ttc', 'Songti SC', 'Black'),
            (pf, 'PingFang SC', 'Semibold'),
        ]
    elif role == 'cn_serif_reg':
        specs = [
            ('/System/Library/Fonts/Supplemental/Songti.ttc', 'Songti SC', 'Regular'),
            ('/System/Library/Fonts/Supplemental/Songti.ttc', 'STSong', 'Regular'),
            (pf, 'PingFang SC', 'Regular'),
        ]
    elif role == 'en_serif':
        specs = [
            ('/System/Library/Fonts/Supplemental/Baskerville.ttc', 'Baskerville', 'SemiBold'),
            ('/System/Library/Fonts/Supplemental/Baskerville.ttc', 'Baskerville', 'Regular'),
            ('/System/Library/Fonts/Palatino.ttc', 'Palatino', 'Regular'),
            ('/System/Library/Fonts/Times.ttc', 'Times', 'Regular'),
        ]
    elif role == 'en_sans_demi':
        specs = [
            ('/System/Library/Fonts/Avenir Next.ttc', 'Avenir Next', 'Demi Bold'),
            ('/System/Library/Fonts/Optima.ttc', 'Optima', 'Bold'),
            ('/System/Library/Fonts/HelveticaNeue.ttc', 'Helvetica Neue', 'Medium'),
        ]
    elif role == 'en_sans_med':
        specs = [
            ('/System/Library/Fonts/Avenir Next.ttc', 'Avenir Next', 'Medium'),
            ('/System/Library/Fonts/Avenir Next.ttc', 'Avenir Next', 'Regular'),
            ('/System/Library/Fonts/HelveticaNeue.ttc', 'Helvetica Neue', 'Regular'),
        ]
    elif role == 'en_sans_reg':
        specs = [
            ('/System/Library/Fonts/Avenir Next.ttc', 'Avenir Next', 'Regular'),
            ('/System/Library/Fonts/Avenir Next.ttc', 'Avenir Next', 'Medium'),
            ('/System/Library/Fonts/HelveticaNeue.ttc', 'Helvetica Neue', 'Regular'),
        ]
    else:
        raise ValueError(f'Unknown font role: {role}')

    for fp, fam, sty in specs:
        if not fp:
            continue
        idx = _find_named_face(fp, fam, sty)
        if idx is not None:
            try:
                return ImageFont.truetype(fp, size, index=idx)
            except Exception:
                continue
    return ImageFont.load_default()


def _wrap_cn(text: str, max_chars: int) -> list[str]:
    if len(text) <= max_chars:
        return [text]
    mid = len(text) // 2
    best = None
    for i, ch in enumerate(text):
        if ch in '，。：；？！、' and abs(i - mid) <= 9:
            if best is None or abs(i - mid) < abs(best - mid):
                best = i
    if best is not None and 4 < best < len(text) - 3:
        return [text[: best + 1], text[best + 1 :]]
    return [text[:mid], text[mid:]]


def _draw_l_brackets(
    draw: ImageDraw.ImageDraw,
    x0: int,
    y0: int,
    x1: int,
    y1: int,
    arm: int,
    thick: int,
    color: tuple[int, int, int, int],
) -> None:
    """Draw razor-sharp 4-corner architectural CAD L-brackets."""
    draw.rectangle((x0, y0, x0 + arm, y0 + thick - 1), fill=color)
    draw.rectangle((x0, y0, x0 + thick - 1, y0 + arm), fill=color)
    draw.rectangle((x1 - arm, y0, x1, y0 + thick - 1), fill=color)
    draw.rectangle((x1 - thick + 1, y0, x1, y0 + arm), fill=color)
    draw.rectangle((x0, y1 - thick + 1, x0 + arm, y1), fill=color)
    draw.rectangle((x0, y1 - arm, x0 + thick - 1, y1), fill=color)
    draw.rectangle((x1 - arm, y1 - thick + 1, x1, y1), fill=color)
    draw.rectangle((x1 - thick + 1, y1 - arm, x1, y1), fill=color)


def _draw_craft_badge(
    shadow_draw: ImageDraw.ImageDraw,
    glass_draw: ImageDraw.ImageDraw,
    fg_draw: ImageDraw.ImageDraw,
    cx: int,
    cy: int,
    text: str,
    font: ImageFont.FreeTypeFont,
) -> None:
    """Draw a centered museum obsidian-glass & gold L-bracket procedural engineering badge."""
    bb = fg_draw.textbbox((0, 0), text, font=font)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    pad_x = int(th * 1.15)
    pad_y = int(th * 0.54)
    x0, x1 = cx - tw // 2 - pad_x, cx + tw // 2 + pad_x
    y0, y1 = cy - th // 2 - pad_y, cy + th // 2 + pad_y

    shadow_draw.rounded_rectangle((x0 + 2, y0 + 5, x1 + 4, y1 + 7), radius=6, fill=(4, 6, 10, 150))
    glass_draw.rounded_rectangle(
        (x0, y0, x1, y1),
        radius=5,
        fill=(9, 12, 18, 178),
        outline=(232, 198, 122, 74),
        width=2,
    )
    _draw_l_brackets(fg_draw, x0, y0, x1, y1, arm=14, thick=2, color=(238, 206, 134, 236))
    fg_draw.text((cx, cy), text, font=font, fill=(242, 212, 142, 248), anchor='mm')


def render_title_png(width: int, height: int, edition: str, out_png: Path) -> None:
    portrait = height > width
    W, H = width * 2, height * 2
    shadow = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    glass = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    fg = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    ds = ImageDraw.Draw(shadow)
    dg = ImageDraw.Draw(glass)
    dl = ImageDraw.Draw(fg)

    if edition == 'yc':
        f_main = _load_role_font('en_serif', int(W * (0.072 if portrait else 0.044)))
        f_sub = _load_role_font('en_sans_med', int(W * (0.027 if portrait else 0.0172)))
        lines = (
            [
                ('Y I N G X I A N  ·  1 0 5 6', f_main, int(H * 0.775), (255, 244, 224, 248)),
                ('Built with GPT-6.3 Astra', f_sub, int(H * 0.818), (242, 232, 214, 232)),
                ('12 Days of Astra', f_sub, int(H * 0.844), (226, 216, 198, 218)),
            ]
            if portrait
            else [
                ('Y I N G X I A N  ·  1 0 5 6', f_main, int(H * 0.785), (255, 244, 224, 248)),
                ('Built with GPT-6.3 Astra  ·  12 Days of Astra', f_sub, int(H * 0.848), (238, 228, 210, 232)),
            ]
        )
        for text, font, cy, col in lines:
            ds.text((W // 2 + 4, cy + 6), text, font=font, fill=(8, 10, 14, 220), anchor='mm')
            dl.text((W // 2, cy), text, font=font, fill=col, anchor='mm')

    elif edition == 'yc_showcase':
        f_main = _load_role_font('en_serif', int(W * (0.068 if portrait else 0.042)))
        f_badge = _load_role_font('en_sans_demi', int(W * (0.0212 if portrait else 0.0130)))
        f_sub = _load_role_font('en_sans_med', int(W * (0.0225 if portrait else 0.0142)))
        f_col = _load_role_font('en_sans_reg', int(W * (0.0176 if portrait else 0.0108)))

        main_y = int(H * (0.744 if portrait else 0.748))
        badge_y = int(H * (0.798 if portrait else 0.818))

        ds.text((W // 2 + 4, main_y + 6), 'Y I N G X I A N  ·  1 0 5 6', font=f_main, fill=(8, 10, 14, 225), anchor='mm')
        dl.text((W // 2, main_y), 'Y I N G X I A N  ·  1 0 5 6', font=f_main, fill=(255, 245, 226, 250), anchor='mm')

        badge_txt = (
            '25,946,062 PROCEDURAL TRIS  ·  100% CODE  ·  ZERO AI VIDEO'
            if portrait
            else '25,946,062 PROCEDURAL TRIANGLES  ·  100% PYTHON + CYCLES CODE  ·  ZERO AI VIDEO'
        )
        _draw_craft_badge(ds, dg, dl, W // 2, badge_y, badge_txt, f_badge)

        if portrait:
            col_lines = [
                ('Primary Sources: Liang Sicheng (1933) · Chen Mingda (1966)', f_col, int(H * 0.842), (196, 188, 174, 226)),
                ('CACH & Shanxi Heritage Archives · 12 Days of Astra (GPT-6.3 Astra)', f_col, int(H * 0.864), (184, 176, 160, 214)),
            ]
        else:
            col_lines = [
                ('Built with GPT-6.3 Astra  ·  12 Days of Astra', f_sub, int(H * 0.872), (234, 226, 210, 232)),
                (
                    'Primary Sources: Liang Sicheng (1933 Survey)  ·  Chen Mingda (1966 Monograph)  ·  CACH & Shanxi Heritage Archives',
                    f_col,
                    int(H * 0.914),
                    (192, 184, 170, 222),
                ),
            ]
        for text, font, cy, col in col_lines:
            ds.text((W // 2 + 2, cy + 4), text, font=font, fill=(6, 8, 12, 220), anchor='mm')
            dl.text((W // 2, cy), text, font=font, fill=col, anchor='mm')

    elif edition == 'cn_award':
        f_main = _load_role_font('cn_serif_bold', int(W * (0.075 if portrait else 0.045)))
        f_sub = _load_role_font('cn_serif_reg', int(W * (0.028 if portrait else 0.0174)))
        f_en = _load_role_font('en_serif', int(W * (0.0215 if portrait else 0.0142)))
        f_badge = _load_role_font('cn_sans_med', int(W * (0.0230 if portrait else 0.0135)))
        f_col = _load_role_font('cn_sans_reg', int(W * (0.0182 if portrait else 0.0108)))

        if portrait:
            lines = [
                ('应 县 木 塔 · 1056', f_main, int(H * 0.736), (255, 245, 226, 250)),
                ('佛 宫 寺 释 迦 塔', f_sub, int(H * 0.783), (244, 234, 216, 238)),
                ('YINGXIAN WOODEN PAGODA', f_en, int(H * 0.810), (224, 214, 196, 218)),
            ]
            badge_y = int(H * 0.854)
            badge_txt = '25,946,062 面纯代码 3D 复原 · 零 AI 视频生成'
            colophons = [
                ('测绘与文献参照：梁思成《营造学社汇刊》· 陈明达《应县木塔》', int(H * 0.896)),
                ('中国文化遗产研究院与山西省古建院测绘档案', int(H * 0.918)),
            ]
        else:
            lines = [
                ('应 县 木 塔 · 1056', f_main, int(H * 0.746), (255, 245, 226, 250)),
                ('佛 宫 寺 释 迦 塔  ·  YINGXIAN WOODEN PAGODA', f_sub, int(H * 0.808), (242, 232, 214, 236)),
            ]
            badge_y = int(H * 0.866)
            badge_txt = '25,946,062 面纯代码程序化 3D 复原  ·  零 AI 视频生成'
            colophons = [
                (
                    '测绘与文献参照：梁思成《营造学社汇刊》(1933)  ·  陈明达《应县木塔》(1966)  ·  中国文研院与山西省古建院测绘档案',
                    int(H * 0.920),
                ),
            ]

        for text, font, cy, col in lines:
            ds.text((W // 2 + 4, cy + 6), text, font=font, fill=(8, 10, 14, 225), anchor='mm')
            dl.text((W // 2, cy), text, font=font, fill=col, anchor='mm')
        _draw_craft_badge(ds, dg, dl, W // 2, badge_y, badge_txt, f_badge)
        for ctxt, cy in colophons:
            ds.text((W // 2 + 2, cy + 4), ctxt, font=f_col, fill=(6, 8, 12, 220), anchor='mm')
            dl.text((W // 2, cy), ctxt, font=f_col, fill=(192, 184, 170, 224), anchor='mm')

    else:
        raise ValueError(edition)

    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=12))
    comp = Image.alpha_composite(Image.alpha_composite(shadow, glass), fg)
    comp.resize((width, height), Image.Resampling.LANCZOS).save(out_png, 'PNG')


def render_subtitle_png(width: int, height: int, text: str, out_png: Path) -> None:
    """Crisp 2x supersampled broadcast Chinese subtitle bar with sleek obsidian pill & crisp shadow."""
    portrait = height > width
    W, H = width * 2, height * 2
    shadow = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    glass = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    fg = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    ds = ImageDraw.Draw(shadow)
    dg = ImageDraw.Draw(glass)
    dl = ImageDraw.Draw(fg)

    fs = int(W * (0.0405 if portrait else 0.0228))
    font = _load_role_font('cn_sans_med', fs)
    lines = _wrap_cn(text, 18 if portrait else 31)
    line_gap = int(fs * 1.32)
    base_y = int(H * (0.896 if portrait else 0.916)) - (len(lines) - 1) * (line_gap // 2)

    max_w = 0
    for ln in lines:
        bb = dl.textbbox((0, 0), ln, font=font)
        max_w = max(max_w, bb[2] - bb[0])
    pad_x, pad_y = int(fs * 0.88), int(fs * 0.42)
    box_x0, box_x1 = W // 2 - max_w // 2 - pad_x, W // 2 + max_w // 2 + pad_x
    box_top = base_y - fs // 2 - pad_y
    box_bot = base_y + (len(lines) - 1) * line_gap + fs // 2 + pad_y

    ds.rounded_rectangle(
        (box_x0 - 4, box_top + 4, box_x1 + 4, box_bot + 8),
        radius=int(fs * 0.34),
        fill=(4, 6, 10, 138),
    )
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=14))
    ds = ImageDraw.Draw(shadow)

    dg.rounded_rectangle(
        (box_x0, box_top, box_x1, box_bot),
        radius=int(fs * 0.30),
        fill=(9, 12, 17, 146),
        outline=(232, 198, 122, 34),
        width=2,
    )

    for idx, ln in enumerate(lines):
        cy = base_y + idx * line_gap
        ds.text((W // 2 + 2, cy + 3), ln, font=font, fill=(4, 6, 10, 215), anchor='mm')
        dl.text(
            (W // 2, cy),
            ln,
            font=font,
            fill=(248, 245, 238, 253),
            anchor='mm',
            stroke_width=2,
            stroke_fill=(12, 10, 8, 205),
        )

    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=3))
    comp = Image.alpha_composite(Image.alpha_composite(shadow, glass), fg)
    comp.resize((width, height), Image.Resampling.LANCZOS).save(out_png, 'PNG')


def render_gold_callout_png(
    width: int,
    height: int,
    line1: str,
    line2: str,
    out_png: Path,
    eyebrow: str = '',
    lang: str = 'cn',
    footnote: str = '',
) -> None:
    """Museum-grade obsidian-lacquer & antique-gold (#E8C67A) architectural blueprint spotlight plaque
    with subtle antique-silver (#B8B0A0) academic/archival provenance micro-footnote.
    Safe zones: 16:9 upper-left margin (x=3.6%, y=5.0%); 9:16 lower-third shelf (x=5.5%, y=74.0%) above subtitles.
    """
    portrait = height > width
    W, H = width * 2, height * 2
    shadow = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    glass = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    fg = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    ds = ImageDraw.Draw(shadow)
    dg = ImageDraw.Draw(glass)
    dl = ImageDraw.Draw(fg)

    x0 = int(W * (0.055 if portrait else 0.036))
    y0 = int(H * ((0.740 if footnote else 0.753) if portrait else 0.050))
    # Cap card right edge on 9:16 at 84.5% W so Douyin/XHS right-hand icons never overlap!
    max_card_w = int(W * (0.790 if portrait else 0.465))

    fn_label = footnote.strip()
    scale = 1.0
    for _ in range(5):
        if lang == 'en':
            fs_eb = max(18, int(W * (0.0172 if portrait else 0.0094) * scale))
            fs1 = max(24, int(W * (0.0262 if portrait else 0.0150) * scale))
            fs2 = max(20, int(W * (0.0208 if portrait else 0.0120) * scale))
            fs_fn = max(16, int(fs2 * 0.74))
            f_eb = _load_role_font('en_sans_demi', fs_eb)
            f1 = _load_role_font('en_sans_demi', fs1)
            f2 = _load_role_font('en_sans_med', fs2)
            f_fn = _load_role_font('en_sans_reg', fs_fn)
        else:
            fs_eb = max(18, int(W * (0.0178 if portrait else 0.0096) * scale))
            fs1 = max(26, int(W * (0.0290 if portrait else 0.0165) * scale))
            fs2 = max(22, int(W * (0.0230 if portrait else 0.0132) * scale))
            fs_fn = max(16, int(fs2 * 0.74))
            f_eb = _load_role_font('cn_sans_semi', fs_eb)
            f1 = _load_role_font('cn_serif_bold', fs1)
            f2 = _load_role_font('cn_sans_med', fs2)
            f_fn = _load_role_font('cn_sans_reg', fs_fn)

        eb_label = eyebrow.strip()
        dia_adv = int(fs_eb * 0.92) if eb_label else 0
        w_eb = (
            dia_adv + (dl.textbbox((0, 0), eb_label, font=f_eb)[2] - dl.textbbox((0, 0), eb_label, font=f_eb)[0])
            if eb_label
            else 0
        )
        bb1 = dl.textbbox((0, 0), line1, font=f1)
        bb2 = dl.textbbox((0, 0), line2, font=f2)
        w_fn = (dl.textbbox((0, 0), fn_label, font=f_fn)[2] - dl.textbbox((0, 0), fn_label, font=f_fn)[0]) if fn_label else 0
        text_w = max(w_eb, bb1[2] - bb1[0], bb2[2] - bb2[0], w_fn)

        pad_l = int(fs1 * 0.76)
        rule_gap = int(fs1 * 0.54)
        pad_r = int(fs1 * 0.82)
        card_w = pad_l + 10 + rule_gap + text_w + pad_r
        if card_w <= max_card_w:
            break
        scale *= max_card_w / card_w * 0.98

    pad_top = int(fs1 * 0.46)
    pad_bot = int(fs1 * 0.48)
    tx = x0 + pad_l + 10 + rule_gap

    cur_y = y0 + pad_top
    if eb_label:
        eb_y = cur_y
        div_y = eb_y + int(fs_eb * 1.34)
        l1_y = div_y + int(fs1 * 0.28)
    else:
        eb_y = cur_y
        div_y = None
        l1_y = cur_y
    l2_y = l1_y + int(fs1 * 1.30)
    if fn_label:
        fn_sep_y = l2_y + int(fs2 * 1.24)
        fn_y = fn_sep_y + int(fs_fn * 0.26)
        card_h = (fn_y + int(fs_fn * 1.20) + pad_bot) - y0
    else:
        fn_sep_y = None
        fn_y = None
        card_h = (l2_y + int(fs2 * 1.18) + pad_bot) - y0

    x1 = x0 + card_w
    y1 = y0 + card_h

    # 1. Soft dark ambient drop shadow
    ds.rounded_rectangle((x0 + 4, y0 + 8, x1 + 8, y1 + 12), radius=8, fill=(4, 6, 10, 155))
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=15))
    ds = ImageDraw.Draw(shadow)

    # 2. Crisp translucent obsidian-lacquer glass scrim + hairline antique-gold border
    dg.rounded_rectangle(
        (x0, y0, x1, y1),
        radius=4,
        fill=(9, 12, 18, 178),
        outline=(232, 198, 122, 62),
        width=2,
    )

    # 3. 4-corner antique-gold CAD L-brackets
    arm = max(14, int(fs1 * 0.42))
    _draw_l_brackets(dl, x0, y0, x1, y1, arm=arm, thick=3, color=(238, 206, 134, 246))

    # 4. Left vertical graduated surveyor scale rule with major/minor ticks
    rx = x0 + pad_l
    ry0 = y0 + pad_top + 3
    ry1 = y1 - pad_bot - 2
    dl.rectangle((rx, ry0, rx + 2, ry1), fill=(234, 200, 126, 228))
    tick_rows = [
        (ry0, 9, (244, 214, 144, 246)),
        (div_y if div_y is not None else (ry0 + ry1) // 2, 8, (238, 206, 134, 225)),
        (((div_y if div_y is not None else ry0) + (fn_sep_y if fn_sep_y is not None else ry1)) // 2, 5, (232, 198, 122, 150)),
        (ry1 - 1, 9, (244, 214, 144, 246)),
    ]
    if fn_sep_y is not None:
        tick_rows.insert(3, (fn_sep_y, 7, (184, 176, 160, 195)))
    for ty, tlen, tcol in tick_rows:
        dl.rectangle((rx, int(ty), rx + tlen, int(ty) + 1), fill=tcol)

    # 5. Eyebrow micro-header (with pure vector antique-gold diamond — zero missing-glyph tofu!) + hairline rule
    if eb_label and div_y is not None:
        eb_bb = dl.textbbox((0, 0), eb_label, font=f_eb)
        dr = max(4, int(fs_eb * 0.23))
        dx = tx + dr + 1
        dy = eb_y + (eb_bb[1] + eb_bb[3]) // 2
        dl.polygon([(dx, dy - dr), (dx + dr, dy), (dx, dy + dr), (dx - dr, dy)], fill=(242, 212, 142, 240))
        dl.text((tx + dia_adv, eb_y), eb_label, font=f_eb, fill=(218, 186, 116, 228))
        dl.rectangle((tx, div_y, x1 - pad_r, div_y + 1), fill=(232, 198, 122, 58))
        dl.rectangle((tx, div_y, tx + int(fs1 * 0.85), div_y + 1), fill=(242, 212, 142, 215))

    # 6. Primary antique-gold headline + crisp warm-ivory engineering telemetry line
    ds.text((tx + 2, l1_y + 3), line1, font=f1, fill=(4, 6, 10, 210))
    ds.text((tx + 2, l2_y + 3), line2, font=f2, fill=(4, 6, 10, 205))
    dl.text((tx, l1_y), line1, font=f1, fill=(246, 216, 146, 253))
    dl.text((tx, l2_y), line2, font=f2, fill=(238, 233, 223, 246))

    # 7. Subtle antique-silver (#B8B0A0) academic/archival provenance micro-footnote
    if fn_label and fn_sep_y is not None and fn_y is not None:
        dl.rectangle((tx, fn_sep_y, x1 - pad_r, fn_sep_y), fill=(184, 176, 160, 42))
        ds.text((tx + 1, fn_y + 2), fn_label, font=f_fn, fill=(4, 6, 10, 195))
        dl.text((tx, fn_y), fn_label, font=f_fn, fill=(184, 176, 160, 224))

    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=2))
    comp = Image.alpha_composite(Image.alpha_composite(shadow, glass), fg)
    comp.resize((width, height), Image.Resampling.LANCZOS).save(out_png, 'PNG')


def _callouts_for_edition(edition: str, duration_s: float) -> tuple[list[tuple[float, float, str, str, str, str]], str]:
    if edition == 'cn_award':
        base = list(CN_GOLD_CALLOUTS)
        lang = 'cn'
    elif edition == 'yc_showcase':
        base = list(YC_SHOWCASE_CALLOUTS)
        lang = 'en'
    else:
        return [], 'en'

    if abs(duration_s - 48.0) < 2.0 and len(base) == len(SHORT48_WINDOWS):
        return [(w0, w1, eb, l1, l2, fn) for (w0, w1), (_, _, eb, l1, l2, fn) in zip(SHORT48_WINDOWS, base)], lang
    return base, lang


def composite_frame_preview(
    bg_image_path: Path,
    t_sec: float,
    edition: str,
    out_path: Path,
    sub_json: Path | None = None,
    duration_s: float = 75.0,
) -> None:
    """Composite exact 1:1 V4.0 overlays onto a single LookDev still frame at timestamp `t_sec` for visual QC."""
    base = Image.open(bg_image_path).convert('RGBA')
    w, h = base.size

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        if edition == 'cn_award':
            sj = sub_json or (ROOT / 'audio/yingxian_v4_cn_mastering.json')
            if sj.is_file():
                meta = json.loads(sj.read_text(encoding='utf-8'))
                for ev in meta.get('sub_events', []):
                    s0, s1, txt = float(ev['start_s']), float(ev['end_s']), ev['text']
                    if s0 <= t_sec <= min(s1, duration_s - 4.34):
                        spng = tmp / 'sub.png'
                        render_subtitle_png(w, h, txt, spng)
                        base = Image.alpha_composite(base, Image.open(spng).convert('RGBA'))
                        break

        callouts, lang = _callouts_for_edition(edition, duration_s)
        for g0, g1, eb, l1, l2, fn in callouts:
            if g0 <= t_sec <= min(g1, duration_s - 4.40):
                gpng = tmp / 'gold.png'
                render_gold_callout_png(w, h, l1, l2, gpng, eyebrow=eb, lang=lang, footnote=fn)
                base = Image.alpha_composite(base, Image.open(gpng).convert('RGBA'))
                break

        if t_sec >= duration_s - 4.30:
            tpng = tmp / 'title.png'
            render_title_png(w, h, edition, tpng)
            base = Image.alpha_composite(base, Image.open(tpng).convert('RGBA'))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_path.suffix.lower() in ('.jpg', '.jpeg'):
        base.convert('RGB').save(out_path, 'JPEG', quality=95)
    else:
        base.save(out_path, 'PNG')


def composite_video(
    src_mp4: Path,
    dst_mp4: Path,
    edition: str,
    duration_s: float,
    audio_override: Path | None = None,
    sub_json: Path | None = None,
) -> None:
    dims = (
        subprocess.check_output(
            [
                'ffprobe',
                '-v',
                'error',
                '-select_streams',
                'v:0',
                '-show_entries',
                'stream=width,height',
                '-of',
                'csv=p=0',
                str(src_mp4),
            ]
        )
        .decode()
        .strip()
        .split(',')
    )
    w, h = int(dims[0]), int(dims[1])
    # Closing title sits cleanly in final 4.3s (after c07 finishes <= 70.68s!)
    t0 = max(0.0, duration_s - 4.30)
    t1 = t0 + 0.95
    t2 = duration_s - 0.85
    t3 = duration_s - 0.10

    if edition == 'cn_award' and sub_json is None:
        default_v4_json = ROOT / 'audio/yingxian_v4_cn_mastering.json'
        if default_v4_json.is_file():
            sub_json = default_v4_json

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        inputs = ['-i', str(src_mp4)]
        filters = []
        cur_v = '[0:v]'
        in_idx = 1

        # 1. Narrated Chinese broadcast subtitles (cn_award only)
        if edition == 'cn_award' and sub_json and sub_json.is_file():
            meta = json.loads(sub_json.read_text(encoding='utf-8'))
            for k, ev in enumerate(meta.get('sub_events', [])):
                s0, s1, txt = float(ev['start_s']), float(ev['end_s']), ev['text']
                if s0 >= duration_s - 4.40:
                    continue
                s1 = min(s1, duration_s - 4.34)
                png = tmp / f'sub_{k:02d}.png'
                render_subtitle_png(w, h, txt, png)
                inputs += ['-i', str(png)]
                nxt = f'[sv{k}]'
                filters.append(f"{cur_v}[{in_idx}:v]overlay=0:0:enable='between(t,{s0:.3f},{s1:.3f})'{nxt}")
                cur_v = nxt
                in_idx += 1

        # 2. Museum Blueprint Spotlight Callouts (cn_award & yc_showcase) with smooth alpha fades
        callouts, lang = _callouts_for_edition(edition, duration_s)
        for k, (g0, g1, eb, l1, l2, fn) in enumerate(callouts):
            if g0 >= duration_s - 4.50:
                continue
            g1 = min(g1, duration_s - 4.40)
            if g1 - g0 < 0.80:
                continue
            png = tmp / f'gold_{k:02d}.png'
            render_gold_callout_png(w, h, l1, l2, png, eyebrow=eb, lang=lang, footnote=fn)
            inputs += ['-loop', '1', '-t', f'{g1 + 0.05:.3f}', '-i', str(png)]
            g_lbl = f'[gfade{k}]'
            nxt = f'[gv{k}]'
            fi_d = min(0.30, (g1 - g0) * 0.25)
            fo_d = min(0.36, (g1 - g0) * 0.25)
            filters.append(
                f"[{in_idx}:v]format=rgba,fade=t=in:st={g0:.3f}:d={fi_d:.3f}:alpha=1,"
                f"fade=t=out:st={g1 - fo_d:.3f}:d={fo_d:.3f}:alpha=1{g_lbl}"
            )
            filters.append(f"{cur_v}{g_lbl}overlay=0:0:enable='between(t,{g0:.3f},{g1:.3f})'{nxt}")
            cur_v = nxt
            in_idx += 1

        # 3. Closing Title Card with smooth fade-in / fade-out
        title_png = tmp / f'title_{edition}.png'
        render_title_png(w, h, edition, title_png)
        inputs += ['-loop', '1', '-t', f'{duration_s:.3f}', '-i', str(title_png)]
        title_idx = in_idx
        in_idx += 1
        filters.append(
            f"[{title_idx}:v]format=rgba,fade=t=in:st={t0:.2f}:d={t1 - t0:.2f}:alpha=1,"
            f"fade=t=out:st={t2:.2f}:d={t3 - t2:.2f}:alpha=1[tovr]"
        )
        filters.append(f'{cur_v}[tovr]overlay=0:0:shortest=1,format=yuv420p[vout]')

        if audio_override and audio_override.is_file():
            inputs += ['-i', str(audio_override)]
            a_map = f'{in_idx}:a:0'
        else:
            a_map = '0:a:0'

        dst_mp4.parent.mkdir(parents=True, exist_ok=True)
        cmd = [
            'ffmpeg',
            '-y',
            '-loglevel',
            'error',
            *inputs,
            '-filter_complex',
            ';'.join(filters),
            '-map',
            '[vout]',
            '-map',
            a_map,
            '-c:v',
            'h264_videotoolbox',
            '-b:v',
            '8200k',
            '-maxrate',
            '12500k',
            '-bufsize',
            '16000k',
            '-profile:v',
            'high',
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
            '-shortest',
            '-movflags',
            '+faststart',
            str(dst_mp4),
        ]
        subprocess.run(cmd, check=True)
    print(f'OK {dst_mp4.name} ({edition}, {dst_mp4.stat().st_size / 1048576:.1f} MB)')


def main():
    p = argparse.ArgumentParser()
    p.add_argument('src', type=Path)
    p.add_argument('dst', type=Path)
    p.add_argument('--edition', choices=['yc', 'yc_showcase', 'cn_award'], required=True)
    p.add_argument('--duration', type=float, default=75.0)
    p.add_argument('--audio', type=Path, default=None)
    p.add_argument('--sub-json', type=Path, default=None)
    args = p.parse_args()
    composite_video(args.src, args.dst, args.edition, args.duration, args.audio, args.sub_json)


if __name__ == '__main__':
    main()
