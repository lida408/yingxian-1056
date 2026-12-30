"""G4-only preview exports. Keep the original PNGs in place."""

import argparse
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.blender.cinematography import STILLS_V2
from src.blender.render_cli import safe_output


def jpeg(image, path, quality):
    for q in range(quality, 19, -5):
        image.save(path, 'JPEG', quality=q, optimize=True, subsampling=2)
        if path.stat().st_size < 600000:
            return
    raise ValueError(f'Preview exceeds bandwidth cap: {path.name}')


def preview(src, dest, v2=False, width=1024, quality=81):
    dest = safe_output(dest)
    dest.mkdir(parents=True, exist_ok=True)
    paths = sorted(p for p in src.glob('*.png') if p.stem.isdecimal())
    if not paths or v2 and tuple(int(p.stem) for p in paths) != STILLS_V2:
        raise ValueError('Unexpected frames')
    with Image.open(paths[0]) as first:
        w, h = first.size
    portrait = w < h
    cols = 4 if portrait else 2 if v2 else 3
    tile = (324, 576) if portrait else (640, 360)
    sheet = Image.new('RGB', (tile[0] * cols, tile[1] * ((len(paths) + cols - 1) // cols)), (17, 17, 16))
    draw = ImageDraw.Draw(sheet)
    for idx, p in enumerate(paths):
        with Image.open(p) as im:
            if im.size != (w, h):
                raise ValueError('Mixed aspect')
            rgb = im.convert('RGB')
        row, col = divmod(idx, cols)
        x, y = col * tile[0], row * tile[1]
        sheet.paste(rgb.resize(tile, Image.Resampling.LANCZOS), (x, y))
        draw.rectangle((x + 6, y + 6, x + 79, y + 31), fill='#171512')
        draw.text((x + 12, y + 10), 'F' + p.stem, fill='#fdecd8')
        if v2:
            cw, ch = (360, 640) if portrait else (640, 360)
            if cw > w or ch > h:
                raise ValueError('Insufficient native crop')
            x = (w - cw) // 2
            y = (h - ch) // 2
            jpeg(rgb.crop((x, y, x + cw, y + ch)), dest / f'crop_{p.stem}.jpg', 91)
        else:
            jpeg(
                rgb.resize((width, round(h * width / w)), Image.Resampling.LANCZOS),
                dest / (p.stem + '.jpg'),
                quality,
            )
    jpeg(sheet, dest / 'contact_sheet.jpg', 84)
    print(dest, 'sheet bytes', (dest / 'contact_sheet.jpg').stat().st_size)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('src_dir', type=Path)
    parser.add_argument('--out-dir', type=Path, required=True)
    parser.add_argument('--v2', action='store_true')
    parser.add_argument('--width', type=int, default=1024)
    parser.add_argument('--quality', type=int, default=81)
    args = parser.parse_args()
    preview(args.src_dir, args.out_dir, args.v2, args.width, args.quality)
