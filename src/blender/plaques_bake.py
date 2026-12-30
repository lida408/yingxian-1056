"""Bake calligraphy locally once, no font dependency at render time."""

import os
import sys
from pathlib import Path
from random import Random

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from src.geometry_kernel.plaques import BOARDS, text
from src.geometry_kernel.specs import ROOT

DEST = ROOT / 'web/public/assets/signs'


def bake():
    DEST.mkdir(parents=True, exist_ok=True)
    font_path = os.getenv('YINGXIAN_FONT', str(ROOT / 'tools/MaShanZheng-Regular.ttf'))
    font = ImageFont.truetype(font_path, 560, index=int(os.getenv('YINGXIAN_FONT_INDEX', '0')))
    rng = Random(1056)
    proof = Image.new('RGB', (1260, 1060), '#29231e')
    for j, (_, _, _, w, h) in enumerate(
        BOARDS
        + [
            (0, 0, None, 2.51, 0.539),
            (4, 0, None, 2.27, 0.556),
            (0, 4, None, 0.426, 1.21),
            (0, 4, None, 0.426, 1.21),
        ]
    ):
        W, H = [round(t * 2240 / max(w, h)) for t in (w, h)]
        mask = Image.new('L', (W, H))
        string = text(j) if h > w else text(j)[::-1]
        for n, c in enumerate(string):
            if bytes(font.getmask(c)) == bytes(font.getmask(chr(0x10FFFF))):
                raise ValueError('Font lacks ' + c)
            glyph = Image.new('L', (850, 850))
            ImageDraw.Draw(glyph).text((425, 425), c, 255, font=font, anchor='mm')
            glyph = glyph.crop(glyph.getbbox())
            if glyph.width < 16:
                raise ValueError(c)
            glyph = glyph.resize(
                (int(W * (0.74 if h > w else 0.197)), int(H * ((0.81 / len(string)) if h > w else 0.7))),
                Image.Resampling.LANCZOS,
            )
            glyph = glyph.rotate(rng.uniform(-2.4, 2.4), Image.Resampling.BICUBIC, expand=True)
            t = 0.06 + 0.88 * (n + 0.5) / len(string)
            x, y = (0.5, t) if h > w else (t, 0.5)
            mask.paste(glyph, (int(W * x - glyph.width / 2), int(H * y - glyph.height / 2)))
        grain = Image.new('L', (W, H), 182)
        g = ImageDraw.Draw(grain)
        for _ in range(W * 6):
            x = rng.randrange(W)
            y = rng.randrange(H)
            g.line(
                (x, y, x + rng.choice([-2, 0, 1]), y + rng.randint(7, 550)),
                rng.randrange(116, 221),
                rng.choice([1, 1, 1, 2, 3]),
            )
        for x in range(W // 10, W, W // 10):
            g.line((x, 0, x, H), 95, 4)
            g.line((x + 4, 0, x + 4, H), 238, 2)
        g.rectangle((13, 13, W - 14, H - 14), outline=75, width=6)
        g.rectangle((25, 25, W - 26, H - 26), outline=105, width=2)
        for x in [42, W - 42]:
            for y in [42, H - 42]:
                g.ellipse((x - 12, y - 12, x + 12, y + 12), 44)
        dark, light = ('#61554b', '#eee0c1') if j not in (2, 3, 5) else ('#3e4855', '#d7ded8')
        board = ImageOps.colorize(grain.filter(ImageFilter.GaussianBlur(1.12)), dark, light)
        board.paste(ImageOps.colorize(grain, '#0d0e10', '#302b26'), mask=mask)
        board.save(DEST / f'sign{j}.png', optimize=True)
        ImageOps.invert(mask).save(DEST / f'sign{j}_height.png')
        board.thumbnail((490, 176) if h < w else (230, 475))
        if j in (10, 11):
            board.thumbnail((90, 230))
            proof.paste(board, (1025 + (j - 10) * 106, 736))
        elif j == 2:
            proof.paste(board, (1010, 179))
        else:
            idx = j - (j > 2)
            proof.paste(board, (10 + idx % 2 * 500, 20 + idx // 2 * 202))
    proof.save(ROOT / 'renders_local_check/plaques.png')


if __name__ == '__main__':
    bake()
