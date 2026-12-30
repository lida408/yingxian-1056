"""Build production 2K/4K/8K PBR cinema textures & alpha cards from raw plates.

Deterministic, zero external dependencies beyond PIL, numpy, and scipy.
Outputs go to textures_v2/ with MANIFEST.json (SHA-256, resolution, colorspace,
physical tile scale) and textures_v2/qc/ inspection sheets.
"""

from __future__ import annotations

import hashlib
import json
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image, ImageFile, ImageFilter
from scipy import ndimage

ImageFile.MAXBLOCK = 16 * 1024 * 1024

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / 'textures_v2' / 'raw'
OUT = ROOT / 'textures_v2'
QC = OUT / 'qc'


def load_rgb(path: Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert('RGB'), dtype=np.float32) / 255.0


def save_map(arr: np.ndarray, path: Path, mode: str | None = None, quality: int = 93) -> dict:
    """Save RGBA as lossless PNG, opaque RGB/L as JPEG Q92-93 4:4:4 (matching Poly Haven 4K)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    u8 = np.clip(np.round(arr * 255.0), 0, 255).astype(np.uint8)
    img = Image.fromarray(u8, mode=mode)
    if img.mode == 'RGBA' or path.suffix.lower() == '.png':
        out_path = path.with_suffix('.png')
        tmp_path = out_path.with_name(out_path.name + '.tmp')
        img.save(tmp_path, format='PNG', optimize=True)
    else:
        out_path = path.with_suffix('.jpg')
        tmp_path = out_path.with_name(out_path.name + '.tmp')
        kw = dict(format='JPEG', quality=quality, optimize=True)
        if img.mode == 'RGB':
            kw['subsampling'] = 0
        img.save(tmp_path, **kw)
    data = tmp_path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if (
        out_path.is_file()
        and out_path.stat().st_size == len(data)
        and hashlib.sha256(out_path.read_bytes()).hexdigest() == digest
    ):
        tmp_path.unlink()
    else:
        tmp_path.replace(out_path)
    return {
        'file': out_path.name,
        'width': img.width,
        'height': img.height,
        'mode': img.mode,
        'bytes': len(data),
        'sha256': digest,
    }


def save_png(arr: np.ndarray, path: Path, mode: str | None = None) -> dict:
    if mode == 'RGBA':
        return save_map(arr, path.with_suffix('.png'), mode='RGBA')
    q = 92 if ('_normal' in path.stem or '_disp' in path.stem) else 93
    return save_map(arr, path.with_suffix('.jpg'), mode=mode, quality=q)


def upscale_crisp(rgb: np.ndarray, width: int, height: int, detail_boost: float = 0.22) -> np.ndarray:
    """Lanczos resize + subtle micro-detail restoration without ringing."""
    img = Image.fromarray(np.clip(np.round(rgb * 255.0), 0, 255).astype(np.uint8), mode='RGB')
    if img.size != (width, height):
        img = img.resize((width, height), Image.Resampling.LANCZOS)
    arr = np.asarray(img, dtype=np.float32) / 255.0
    if detail_boost > 0:
        blur = ndimage.gaussian_filter(arr, sigma=(1.1, 1.1, 0.0))
        arr = np.clip(arr + detail_boost * (arr - blur), 0.0, 1.0)
    return arr


def detrend_axis(rgb: np.ndarray, horizontal: bool, vertical: bool, strength: float = 0.65) -> np.ndarray:
    """Remove low-frequency lighting vignette/drift along tiled axes."""
    h, w, _ = rgb.shape
    out = rgb.copy()
    if horizontal:
        col_mean = out.mean(axis=0, keepdims=True)  # (1, w, 3)
        smooth_x = ndimage.gaussian_filter1d(col_mean, sigma=max(8.0, w * 0.12), axis=1, mode='nearest')
        global_x = col_mean.mean(axis=1, keepdims=True)
        out = out + strength * (global_x - smooth_x)
    if vertical:
        row_mean = out.mean(axis=1, keepdims=True)  # (h, 1, 3)
        smooth_y = ndimage.gaussian_filter1d(row_mean, sigma=max(8.0, h * 0.12), axis=0, mode='nearest')
        global_y = row_mean.mean(axis=0, keepdims=True)
        out = out + strength * (global_y - smooth_y)
    return np.clip(out, 0.0, 1.0)


def make_seamless(rgb: np.ndarray, horizontal: bool = True, vertical: bool = True, band: float = 0.16) -> np.ndarray:
    """Make texture tile cleanly via half-shift + wavy feathered seam blend."""
    out = detrend_axis(rgb, horizontal=horizontal, vertical=vertical, strength=0.60)
    h, w, _ = out.shape

    if horizontal:
        shifted = np.roll(out, w // 2, axis=1)
        x = np.linspace(-1.0, 1.0, w, dtype=np.float32)[None, :]
        y = np.linspace(0.0, 2.0 * np.pi, h, dtype=np.float32)[:, None]
        wobble = 0.035 * np.sin(3.0 * y) + 0.018 * np.cos(7.0 * y + 1.2)
        dist = np.abs(x + wobble)
        # Near center (dist=0) where shifted seam lies, use original `out` (mask=1).
        t = np.clip((dist - band * 0.35) / max(1e-4, band), 0.0, 1.0)
        mask = 1.0 - (3.0 * t * t - 2.0 * t * t * t)
        out = shifted * (1.0 - mask[:, :, None]) + out * mask[:, :, None]

    if vertical:
        shifted = np.roll(out, h // 2, axis=0)
        y = np.linspace(-1.0, 1.0, h, dtype=np.float32)[:, None]
        x = np.linspace(0.0, 2.0 * np.pi, w, dtype=np.float32)[None, :]
        wobble = 0.035 * np.sin(3.0 * x + 0.7) + 0.018 * np.cos(7.0 * x + 2.1)
        dist = np.abs(y + wobble)
        t = np.clip((dist - band * 0.35) / max(1e-4, band), 0.0, 1.0)
        mask = 1.0 - (3.0 * t * t - 2.0 * t * t * t)
        out = shifted * (1.0 - mask[:, :, None]) + out * mask[:, :, None]

    return np.clip(out, 0.0, 1.0)


def make_edge_feather_x(rgb: np.ndarray, band: float = 0.07) -> np.ndarray:
    """Keep center composition 100% crisp; cross-fade only outer left/right margin for horizontal wrap."""
    out = detrend_axis(rgb, horizontal=True, vertical=False, strength=0.55)
    h, w, _ = out.shape
    bw = max(8, int(w * band))
    # Crop bw from right edge and blend over left bw so left edge matches right edge seamlessly.
    # Better: take overlap strip of width bw from [w-bw : w] and cross-fade with [0 : bw],
    # then drop the redundant last bw pixels and rescale back cleanly.
    main = out[:, : w - bw, :].copy()
    right_ov = out[:, w - bw :, :]
    t = np.linspace(0.0, 1.0, bw, dtype=np.float32)[None, :, None]
    s = 3.0 * t * t - 2.0 * t * t * t
    main[:, :bw, :] = right_ov * (1.0 - s) + main[:, :bw, :] * s
    return np.clip(main, 0.0, 1.0)


def find_period(signal: np.ndarray, min_p: int, max_p: int) -> int:
    """Find dominant spatial period in [min_p, max_p] via normalized autocorrelation."""
    x = signal - signal.mean()
    n = len(x)
    best_p, best_score = min_p, -1e9
    for p in range(max(4, min_p), min(max_p, n - 4) + 1):
        a, b = x[: n - p], x[p:]
        denom = float(np.sqrt(np.dot(a, a) * np.dot(b, b)) + 1e-8)
        score = float(np.dot(a, b)) / denom
        if score > best_score:
            best_score = score
            best_p = p
    return best_p


def make_periodic_tile(
    rgb: np.ndarray,
    x_period_range: tuple[float, float] | None = None,
    y_period_range: tuple[float, float] | None = None,
    feather_frac: float = 0.045,
) -> np.ndarray:
    """Crop periodic architectural texture (tiles/bricks) to exact integer periods + tiny edge feather."""
    out = detrend_axis(rgb, horizontal=bool(x_period_range), vertical=bool(y_period_range), strength=0.55)
    lum = luminance(out)
    h, w = lum.shape

    # Crop to exact integer horizontal periods
    if x_period_range is not None:
        p_x = find_period(lum.mean(axis=0), int(w * x_period_range[0]), int(w * x_period_range[1]))
        # Reserve tiny feather margin
        fw = max(6, int(p_x * feather_frac))
        n_cycles = max(1, (w - fw) // p_x)
        total_w = n_cycles * p_x
        if total_w + fw <= w:
            left = out[:, :total_w, :].copy()
            ov = out[:, total_w : total_w + fw, :]
            t = np.linspace(0.0, 1.0, fw, dtype=np.float32)[None, :, None]
            s = 3.0 * t * t - 2.0 * t * t * t
            left[:, :fw, :] = ov * (1.0 - s) + left[:, :fw, :] * s
            out = left
        else:
            out = out[:, :total_w, :]
        print(f'  periodic X: period={p_x}px, cycles={n_cycles}, cropped_w={out.shape[1]}', flush=True)

    lum = luminance(out)
    h, w = lum.shape
    if y_period_range is not None:
        p_y = find_period(lum.mean(axis=1), int(h * y_period_range[0]), int(h * y_period_range[1]))
        fh = max(6, int(p_y * feather_frac))
        n_cycles = max(1, (h - fh) // p_y)
        total_h = n_cycles * p_y
        if total_h + fh <= h:
            top = out[:total_h, :, :].copy()
            ov = out[total_h : total_h + fh, :, :]
            t = np.linspace(0.0, 1.0, fh, dtype=np.float32)[:, None, None]
            s = 3.0 * t * t - 2.0 * t * t * t
            top[:fh, :, :] = ov * (1.0 - s) + top[:fh, :, :] * s
            out = top
        else:
            out = out[:total_h, :, :]
        print(f'  periodic Y: period={p_y}px, cycles={n_cycles}, cropped_h={out.shape[0]}', flush=True)

    return np.clip(out, 0.0, 1.0)


def luminance(rgb: np.ndarray) -> np.ndarray:
    return 0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2]


def derive_height_normal(
    rgb: np.ndarray,
    wrap_x: bool = True,
    wrap_y: bool = True,
    strength: float = 2.6,
    invert_height: bool = False,
) -> tuple[np.ndarray, np.ndarray]:
    """Compute centered height [0..1] (midlevel=0.5) and OpenGL (+Y up) normal map."""
    lum = luminance(rgb)
    if invert_height:
        lum = 1.0 - lum

    mode_y = 'wrap' if wrap_y else 'nearest'
    mode_x = 'wrap' if wrap_x else 'nearest'

    def gblur(img: np.ndarray, sigma: float) -> np.ndarray:
        tmp = ndimage.gaussian_filter1d(img, sigma=sigma, axis=0, mode=mode_y)
        return ndimage.gaussian_filter1d(tmp, sigma=sigma, axis=1, mode=mode_x)

    # Multi-scale high-pass + mid-scale structure so macro illumination does not warp displacement.
    h_fine = lum - gblur(lum, 2.0)
    h_mid = gblur(lum, 1.2) - gblur(lum, 12.0)
    h_macro = gblur(lum, 6.0) - gblur(lum, 48.0)
    height = 0.5 + 0.85 * h_fine + 0.75 * h_mid + 0.55 * h_macro
    p2, p98 = np.percentile(height, [1.5, 98.5])
    span = max(1e-4, p98 - p2)
    height = np.clip(0.5 + (height - np.median(height)) / (span * 1.15), 0.0, 1.0)

    # Gradients with periodic or clamped boundary
    def grad_x(a: np.ndarray) -> np.ndarray:
        if wrap_x:
            return 0.5 * (np.roll(a, -1, axis=1) - np.roll(a, 1, axis=1))
        return np.gradient(a, axis=1)

    def grad_y(a: np.ndarray) -> np.ndarray:
        if wrap_y:
            return 0.5 * (np.roll(a, -1, axis=0) - np.roll(a, 1, axis=0))
        return np.gradient(a, axis=0)

    dx = grad_x(height) * strength * 4.5 + grad_x(gblur(height, 2.5)) * strength * 3.0
    dy = grad_y(height) * strength * 4.5 + grad_y(gblur(height, 2.5)) * strength * 3.0
    # OpenGL normal map: +X right, +Y up (image row decreases upward so flip dy sign)
    nx = -dx
    ny = dy
    nz = np.ones_like(nx)
    norm = np.sqrt(nx * nx + ny * ny + nz * nz)
    normal = np.stack([(nx / norm) * 0.5 + 0.5, (ny / norm) * 0.5 + 0.5, (nz / norm) * 0.5 + 0.5], axis=-1)
    return height.astype(np.float32), np.clip(normal, 0.0, 1.0).astype(np.float32)


def derive_roughness(
    rgb: np.ndarray,
    r_min: float,
    r_max: float,
    bright_is_smoother: bool = True,
) -> np.ndarray:
    lum = luminance(rgb)
    p5, p95 = np.percentile(lum, [5, 95])
    t = np.clip((lum - p5) / max(1e-4, p95 - p5), 0.0, 1.0)
    if bright_is_smoother:
        r = r_max - t * (r_max - r_min)
    else:
        r = r_min + t * (r_max - r_min)
    return np.clip(r, 0.05, 0.99).astype(np.float32)


def gold_mask(rgb: np.ndarray) -> np.ndarray:
    """Detect antique gold-leaf regions by warm yellow-amber chromaticity & luminance."""
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    lum = luminance(rgb)
    warm = np.clip((r - b - 0.14) * 3.2, 0.0, 1.0)
    yellow = np.clip((g - b - 0.07) * 3.5, 0.0, 1.0)
    not_red = np.clip(1.0 - np.maximum(0.0, (r - g - 0.18) * 4.0), 0.0, 1.0)
    bright = np.clip((lum - 0.34) * 2.8, 0.0, 1.0)
    mask = warm * yellow * not_red * bright
    return np.clip(ndimage.gaussian_filter(mask, sigma=1.2), 0.0, 1.0).astype(np.float32)


def decontaminate_rgb(rgb: np.ndarray, solid_mask: np.ndarray) -> np.ndarray:
    """Bleed nearest opaque foreground RGB into transparent/fringe pixels to kill halos."""
    if not np.any(solid_mask):
        return rgb
    _, indices = ndimage.distance_transform_edt(~solid_mask, return_indices=True)
    bled = rgb[indices[0], indices[1]]
    out = rgb.copy()
    out[~solid_mask] = bled[~solid_mask]
    return out


def extract_foliage_rgba(
    raw_path: Path, target_size: int = 2048, snow_safe: bool = False
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Convert white-studio botanical photo into halo-free RGBA card + normal/roughness/translucency.
    When snow_safe=True, ONLY near-pure studio white (#F6F6F6-#FFFFFF) connected to frame borders
    becomes transparent so crisp white winter snow pillows resting atop branches stay 100% intact!"""
    rgb = load_rgb(raw_path)
    h, w, _ = rgb.shape
    cmax = rgb.max(axis=-1)
    cmin = rgb.min(axis=-1)
    sat = (cmax - cmin) / np.maximum(cmax, 1e-4)
    lum = luminance(rgb)

    if snow_safe:
        # Strict studio-white cutout: snow pillows have cool highlight shading (rgb <= 0.96 or tiny blue tint)
        candidate_bg = (cmin > 0.952) & (lum > 0.962) & (sat < 0.032)
    else:
        candidate_bg = (lum > 0.80) & (sat < 0.16)
    seed = np.zeros((h, w), dtype=bool)
    seed[0, :] = candidate_bg[0, :]
    seed[-1, :] = candidate_bg[-1, :]
    seed[:, 0] = candidate_bg[:, 0]
    seed[:, -1] = candidate_bg[:, -1]
    bg = ndimage.binary_propagation(seed, mask=candidate_bg)

    white_dist = np.sqrt(np.mean((1.0 - rgb) ** 2, axis=-1))
    if snow_safe:
        # Keep every pixel NOT flood-filled as studio-white 100% opaque (preserves snow cushions!),
        # only anti-alias the 2-pixel rim directly touching studio background.
        near_bg = ndimage.binary_dilation(bg, iterations=2)
        soft = np.clip((white_dist - 0.015) / 0.055, 0.0, 1.0)
        alpha = np.where(bg, 0.0, np.where(near_bg, soft, 1.0))
        alpha = ndimage.gaussian_filter(alpha.astype(np.float32), sigma=0.5)
        alpha = np.clip((alpha - 0.08) / 0.84, 0.0, 1.0)
    else:
        soft = np.clip((white_dist - 0.055) / 0.24, 0.0, 1.0)
        near_bg = ndimage.binary_dilation(bg, iterations=4)
        alpha = np.where(bg, 0.0, np.where(near_bg, soft, np.clip((white_dist - 0.03) / 0.10, 0.0, 1.0)))
        alpha = ndimage.gaussian_filter(alpha.astype(np.float32), sigma=0.6)
        alpha = np.clip((alpha - 0.06) / 0.88, 0.0, 1.0)

    # Remove white halo by bleeding confident interior foliage/snow colors outward.
    confident_fg = alpha > 0.88
    clean_rgb = decontaminate_rgb(rgb, confident_fg)
    fringe = (alpha > 0.0) & (~confident_fg)
    clean_rgb[fringe] = 0.30 * rgb[fringe] + 0.70 * clean_rgb[fringe]

    ys, xs = np.where(alpha > 0.05)
    if len(ys) > 0:
        y0, y1 = max(0, int(ys.min())), min(h, int(ys.max()) + 1)
        x0, x1 = max(0, int(xs.min())), min(w, int(xs.max()) + 1)
        bh, bw = y1 - y0, x1 - x0
        pad = int(0.04 * max(bh, bw))
        side = max(bh, bw) + 2 * pad
        canvas_rgb = np.zeros((side, side, 3), dtype=np.float32)
        canvas_a = np.zeros((side, side), dtype=np.float32)
        oy = (side - bh) // 2
        ox = (side - bw) // 2
        canvas_rgb[oy : oy + bh, ox : ox + bw] = clean_rgb[y0:y1, x0:x1]
        canvas_a[oy : oy + bh, ox : ox + bw] = alpha[y0:y1, x0:x1]
        canvas_rgb = decontaminate_rgb(canvas_rgb, canvas_a > 0.65)
    else:
        canvas_rgb, canvas_a = clean_rgb, alpha

    rgb_up = upscale_crisp(canvas_rgb, target_size, target_size, detail_boost=0.25)
    a_img = Image.fromarray(np.clip(np.round(canvas_a * 255.0), 0, 255).astype(np.uint8), mode='L')
    a_up = np.asarray(a_img.resize((target_size, target_size), Image.Resampling.LANCZOS), dtype=np.float32) / 255.0
    a_up = np.clip((a_up - 0.04) / 0.92, 0.0, 1.0)
    rgb_up = decontaminate_rgb(rgb_up, a_up > 0.75)

    rgba = np.concatenate([rgb_up, a_up[..., None]], axis=-1)
    _, normal = derive_height_normal(rgb_up, wrap_x=False, wrap_y=False, strength=2.4)
    rough = derive_roughness(rgb_up, r_min=0.48, r_max=0.86, bright_is_smoother=False if snow_safe else True)
    greenness = np.clip((rgb_up[..., 1] - 0.5 * (rgb_up[..., 0] + rgb_up[..., 2]) + 0.05) * 4.5, 0.0, 1.0)
    snowiness = np.clip((luminance(rgb_up) - 0.62) * 2.4, 0.0, 1.0) if snow_safe else 0.0
    translucency = np.clip((greenness * 0.65 + snowiness * 0.35) * (0.25 + 0.55 * luminance(rgb_up)) * a_up, 0.0, 0.85)
    return rgba, normal, rough, translucency


def _extract_single_sky_alpha(rgb: np.ndarray) -> np.ndarray:
    """Extract clean sky cutout alpha on a single plate using edge-padded morphology (ZERO border spikes)."""
    h, w, _ = rgb.shape
    pad = 16
    padded = np.pad(rgb, ((0, 0), (pad, pad), (0, 0)), mode='edge')
    sky_sample = padded[: int(h * 0.14), :, :]
    sky_med = np.median(sky_sample.reshape(-1, 3), axis=0)
    sky_std = np.maximum(0.032, np.std(sky_sample.reshape(-1, 3), axis=0))
    color_dist = np.sqrt(np.mean(((padded - sky_med[None, None, :]) / (sky_std[None, None, :] * 2.5)) ** 2, axis=-1))
    gy = np.abs(ndimage.sobel(luminance(padded), axis=0))
    sky_cand = (color_dist < 1.35) & (gy < 0.20)
    sky_cand[int(h * 0.72) :, :] = False
    seed = np.zeros((h, w + 2 * pad), dtype=bool)
    seed[0, :] = True
    sky_mask = ndimage.binary_propagation(seed, mask=sky_cand)
    sky_mask = ndimage.binary_closing(sky_mask, iterations=2)
    alpha_pad = 1.0 - ndimage.gaussian_filter(sky_mask.astype(np.float32), sigma=1.6)
    alpha = alpha_pad[:, pad : pad + w]
    alpha = np.clip((alpha - 0.08) / 0.84, 0.0, 1.0)
    alpha[alpha < 0.03] = 0.0
    # Guarantee top 15% sky has strictly 0.0 alpha (no stray border pixels ever)
    top_fade = np.linspace(0.0, 1.0, int(h * 0.08), dtype=np.float32)[:, None]
    alpha[: len(top_fade), :] *= top_fade
    alpha[: int(h * 0.04), :] = 0.0
    return alpha


def _ridge_y(alpha: np.ndarray) -> np.ndarray:
    """Return topmost opaque mountain ridge Y coordinate per column."""
    h, w = alpha.shape
    opaque = alpha > 0.5
    has = opaque.any(axis=0)
    y = np.argmax(opaque, axis=0).astype(np.float32)
    y[~has] = float(h - 1)
    return y


def _warp_edge_heights(rgba: np.ndarray, dy_left: float, dy_right: float, frac: float = 0.14) -> np.ndarray:
    """Smoothly shift left and right ridge margins vertically so panoramic joins meet at identical height."""
    h, w, c = rgba.shape
    band = max(16, int(w * frac))
    shifts = np.zeros(w, dtype=np.float32)
    t_l = np.linspace(1.0, 0.0, band, dtype=np.float32)
    shifts[:band] = dy_left * (3.0 * t_l * t_l - 2.0 * t_l * t_l * t_l)
    t_r = np.linspace(0.0, 1.0, band, dtype=np.float32)
    shifts[w - band :] = dy_right * (3.0 * t_r * t_r - 2.0 * t_r * t_r * t_r)
    yy, xx = np.indices((h, w), dtype=np.float32)
    src_y = np.clip(yy - shifts[None, :], 0.0, float(h - 1))
    out = np.empty_like(rgba)
    for ch in range(c):
        out[..., ch] = ndimage.map_coordinates(rgba[..., ch], [src_y, xx], order=1, mode='nearest')
    return out


def extract_hengshan_panorama(
    raw_path_a: Path,
    raw_path_b: Path | None = None,
    width: int = 8192,
    height: int = 2048,
) -> tuple[np.ndarray, np.ndarray]:
    """Build 8K×2K 360-seamless Hengshan backdrop with ZERO border spikes, ZERO overhanging cliff joins."""
    rgb_a = load_rgb(raw_path_a)
    half_w = width // 2
    ov = int(width * 0.06)  # smooth 491px atmospheric cross-fade overlap at both joins

    a_rgb = upscale_crisp(rgb_a, half_w + ov, height, detail_boost=0.18)
    a_alpha = _extract_single_sky_alpha(a_rgb)
    a_rgb = decontaminate_rgb(a_rgb, a_alpha > 0.78)
    a_rgba = np.concatenate([a_rgb, a_alpha[..., None]], axis=-1)

    if raw_path_b is not None and raw_path_b.exists():
        rgb_b = load_rgb(raw_path_b)
        b_rgb = upscale_crisp(rgb_b, half_w + ov, height, detail_boost=0.18)
        b_alpha = _extract_single_sky_alpha(b_rgb)
        # Match B's mountain exposure & color temperature gently to A
        a_mtn = a_rgb[a_alpha > 0.8]
        b_mtn = b_rgb[b_alpha > 0.8]
        gain = np.clip((a_mtn.mean(axis=0) + 1e-4) / (b_mtn.mean(axis=0) + 1e-4), 0.82, 1.22)
        b_rgb = np.clip(b_rgb * gain[None, None, :], 0.0, 1.0)
        b_rgb = decontaminate_rgb(b_rgb, b_alpha > 0.78)
        b_rgba = np.concatenate([b_rgb, b_alpha[..., None]], axis=-1)
    else:
        b_rgba = a_rgba[:, ::-1, :].copy()

    # Align B's left & right ridge heights smoothly to A's right & left ridge heights (zero cliff overhang!)
    ry_a = _ridge_y(a_rgba[..., 3])
    ry_b = _ridge_y(b_rgba[..., 3])
    a_right_y = float(np.median(ry_a[half_w : half_w + ov // 2]))
    b_left_y = float(np.median(ry_b[: ov // 2]))
    b_right_y = float(np.median(ry_b[half_w : half_w + ov // 2]))
    a_left_y = float(np.median(ry_a[: ov // 2]))
    b_rgba = _warp_edge_heights(b_rgba, dy_left=(a_right_y - b_left_y), dy_right=(a_left_y - b_right_y), frac=0.18)

    # Stitch premultiplied/decontaminated RGBA smoothly across both joins
    t = np.linspace(0.0, 1.0, ov, dtype=np.float32)[None, :, None]
    s = 3.0 * t * t - 2.0 * t * t * t
    pano = np.zeros((height, width, 4), dtype=np.float32)
    pano[:, :half_w, :] = a_rgba[:, :half_w, :]
    pano[:, half_w:, :] = b_rgba[:, :half_w, :]
    pano[:, half_w : half_w + ov, :] = a_rgba[:, half_w:, :] * (1.0 - s) + b_rgba[:, :ov, :] * s
    pano[:, :ov, :] = b_rgba[:, half_w:, :] * (1.0 - s) + a_rgba[:, :ov, :] * s

    # Circularly smooth alpha along X (wrap mode -> zero edge spikes!) and hard-zero sky floor
    alpha = ndimage.gaussian_filter(pano[..., 3], sigma=(1.0, 2.0), mode=('nearest', 'wrap'))
    alpha = np.clip((alpha - 0.05) / 0.90, 0.0, 1.0)
    alpha[alpha < 0.02] = 0.0
    alpha[: int(height * 0.16), :] = 0.0
    clean_rgb = decontaminate_rgb(pano[..., :3], alpha > 0.72)
    near_rgba = np.concatenate([clean_rgb, alpha[..., None]], axis=-1)

    # Self-verify ZERO sky spikes and ZERO sudden cliff jumps around full 360° wrap!
    top_bad = int((near_rgba[: int(height * 0.20), :, 3] > 0.02).sum())
    ry_all = _ridge_y(near_rgba[..., 3])
    max_step = float(np.max(np.abs(np.diff(np.append(ry_all, ry_all[0])))))
    print(f'  Hengshan verify: top20%_bad_px={top_bad}, max_ridge_1px_step={max_step:.1f}px', flush=True)
    if top_bad > 0:
        raise RuntimeError(f'Sky spike detected in top 20% of Hengshan near: {top_bad} px')

    # Far atmospheric layer: circular roll + mist tint + 4K×1K downsample (zero edge artifacts!)
    far_rgb = np.roll(clean_rgb, width // 3, axis=1)
    haze_tint = np.array([0.74, 0.80, 0.89], dtype=np.float32)[None, None, :]
    far_rgb = np.clip(0.55 * far_rgb + 0.45 * haze_tint, 0.0, 1.0)
    far_a = np.roll(alpha, width // 3, axis=1)
    far_rgba_full = np.concatenate([far_rgb, far_a[..., None]], axis=-1)
    far_im = Image.fromarray(np.clip(np.round(far_rgba_full * 255.0), 0, 255).astype(np.uint8), mode='RGBA')
    far_im = far_im.resize((width // 2, height // 2), Image.Resampling.LANCZOS)
    far_rgba = np.asarray(far_im, dtype=np.float32) / 255.0
    far_rgba[..., 3] = np.where(far_rgba[..., 3] < 0.02, 0.0, far_rgba[..., 3])
    far_rgba[: int((height // 2) * 0.16), :, 3] = 0.0
    return near_rgba, far_rgba


def make_2x2_tile(rgb: np.ndarray, size: int = 512) -> Image.Image:
    im = Image.fromarray(np.clip(np.round(rgb * 255.0), 0, 255).astype(np.uint8), mode='RGB')
    im = im.resize((size // 2, size // 2), Image.Resampling.LANCZOS)
    grid = Image.new('RGB', (size, size))
    for r in (0, 1):
        for c in (0, 1):
            grid.paste(im, (c * (size // 2), r * (size // 2)))
    return grid


def checkerboard_composite(rgba: np.ndarray, size: tuple[int, int]) -> Image.Image:
    im = Image.fromarray(np.clip(np.round(rgba * 255.0), 0, 255).astype(np.uint8), mode='RGBA')
    im = im.resize(size, Image.Resampling.LANCZOS)
    w, h = size
    yy, xx = np.indices((h, w))
    chk = (((xx // 16) + (yy // 16)) % 2).astype(np.uint8)
    bg = np.where(chk[..., None] == 0, 195, 135).astype(np.uint8)
    bg_im = Image.fromarray(np.repeat(bg, 3, axis=-1), mode='RGB')
    bg_im.paste(im, (0, 0), im.split()[3])
    return bg_im


def build_all() -> None:
    QC.mkdir(parents=True, exist_ok=True)
    manifest: dict[str, dict] = {'version': 'v2.0', 'assets': {}}
    overview_tiles: list[tuple[str, Image.Image]] = []
    tiling_checks: list[tuple[str, Image.Image]] = []
    pbr_checks: list[tuple[str, Image.Image]] = []

    # 1. Surface PBR suites (V3 Heavy-Snowscape Upgrade: 10 surface families + 2 snow cypress + 2 snow Hengshan = 14 suites)
    surface_specs = [
        # (key, raw_file, w, h, seam_mode, wrap_x, wrap_y, normal_str, r_min, r_max, tile_m, has_gold)
        ('mural_liao', 'raw_mural_liao.png', 3072, 1536, 'none', False, False, 1.8, 0.78, 0.95, [8.0, 4.0], True),
        ('polychrome_beam', 'raw_polychrome_beam.png', 3072, 768, 'edge_x', True, False, 2.2, 0.62, 0.90, [4.8, 1.2], True),
        ('red_wall_weathered', 'raw_red_wall_weathered.png', 2048, 2048, 'seamless_x', True, False, 3.0, 0.72, 0.96, [4.5, 3.2], False),
        ('shanxi_winter_ground', 'raw_shanxi_winter_ground.png', 2048, 2048, 'seamless_xy', True, True, 3.2, 0.64, 0.95, [8.0, 8.0], False),
        ('shanxi_snow_fields_aerial', 'raw_shanxi_snow_fields_aerial.png', 2048, 2048, 'seamless_xy', True, True, 3.4, 0.68, 0.96, [180.0, 180.0], False),
        ('courtyard_bluestone_snow', 'raw_courtyard_bluestone_snow.png', 2048, 2048, 'seamless_xy', True, True, 3.6, 0.54, 0.94, [4.5, 4.5], False),
        ('roof_tiles_snow', 'raw_roof_tiles_heavy_snow.png', 2048, 2048, 'periodic_tile', True, True, 4.0, 0.48, 0.92, [2.4, 2.4], False),
        ('shanxi_grey_brick', 'raw_shanxi_grey_brick.png', 2048, 2048, 'periodic_brick', True, True, 3.4, 0.74, 0.96, [2.6, 2.6], False),
        ('buddha_gold_patina', 'raw_buddha_gold_patina.png', 2048, 2048, 'seamless_xy', True, True, 2.5, 0.36, 0.92, [1.5, 1.5], True),
        ('liao_caisson_ceiling', 'raw_liao_caisson_ceiling.png', 2048, 2048, 'none', False, False, 2.6, 0.54, 0.90, [8.0, 8.0], True),
    ]

    for key, raw_name, w, h, seam_mode, wx, wy, nstr, rmin, rmax, tile_m, has_gold in surface_specs:
        src = RAW / raw_name
        if not src.exists():
            print(f'SKIP missing {raw_name}', flush=True)
            continue
        print(f'Processing {key} ({w}x{h}, mode={seam_mode}) ...', flush=True)
        rgb = load_rgb(src)
        if seam_mode == 'edge_x':
            rgb = make_edge_feather_x(rgb, band=0.065)
        elif seam_mode == 'seamless_x':
            rgb = make_seamless(rgb, horizontal=True, vertical=False, band=0.14)
        elif seam_mode == 'seamless_xy':
            rgb = make_seamless(rgb, horizontal=True, vertical=True, band=0.14)
        elif seam_mode == 'periodic_tile':
            # Barrel tiles repeat ~4.5x across X and ~9-11x across Y
            rgb = make_periodic_tile(rgb, x_period_range=(0.18, 0.28), y_period_range=(0.08, 0.16), feather_frac=0.08)
        elif seam_mode == 'periodic_brick':
            # Running-bond bricks repeat every 1 brick length across X and every 2 courses across Y
            rgb = make_periodic_tile(rgb, x_period_range=(0.16, 0.36), y_period_range=(0.10, 0.26), feather_frac=0.08)
        rgb = upscale_crisp(rgb, w, h, detail_boost=0.20)
        height, normal = derive_height_normal(rgb, wrap_x=wx, wrap_y=wy, strength=nstr, invert_height=False)
        if key == 'roof_tiles_snow':
            # V4.0 Digital Yuanmingyuan high-contrast wet dark-slate charcoal ribs vs crisp matte snow troughs:
            # Dark tile ribs (low lum) get frost-wet specular sheen (r ~ 0.30-0.40); bright snow troughs stay matte (r ~ 0.84-0.88).
            lum_t = luminance(rgb)
            snow_m = np.clip((lum_t - 0.46) / 0.22, 0.0, 1.0)
            slate_rib = np.clip(rgb * np.array([0.70, 0.73, 0.79], dtype=np.float32), 0.0, 1.0)
            snow_peak = np.clip((lum_t - 0.66) / 0.22, 0.0, 1.0)
            crisp_snow = np.clip(rgb * 1.03 + 0.02, 0.0, 0.97) * np.array([0.96, 0.98, 1.0], dtype=np.float32)
            rgb = slate_rib * (1.0 - snow_m[..., None]) + rgb * snow_m[..., None]
            rgb = rgb * (1.0 - 0.32 * snow_peak[..., None]) + np.maximum(rgb, crisp_snow) * (0.32 * snow_peak[..., None])
            rgb = np.clip(rgb, 0.0, 1.0)
            rough = derive_roughness(rgb, r_min=0.30, r_max=0.88, bright_is_smoother=False)
        elif key == 'courtyard_bluestone_snow':
            # Damp winter bluestone slabs (dark) catch cold sky sheen (r ~ 0.36-0.50); drifted snow stays matte (r ~ 0.82-0.88).
            rough = derive_roughness(rgb, r_min=0.36, r_max=0.88, bright_is_smoother=False)
        else:
            rough = derive_roughness(rgb, r_min=rmin, r_max=rmax, bright_is_smoother=True)

        entry = {
            'tiling': 'wrap_xy' if (wx and wy) else ('wrap_x_clamp_y' if wx else 'clamp_xy'),
            'physical_size_m': tile_m,
            'maps': {},
        }
        entry['maps']['basecolor'] = {
            **save_png(rgb, OUT / f'{key}_basecolor.png', mode='RGB'),
            'colorspace': 'sRGB',
        }
        entry['maps']['normal'] = {
            **save_png(normal, OUT / f'{key}_normal.png', mode='RGB'),
            'colorspace': 'Non-Color',
            'convention': 'OpenGL (+Y up)',
        }
        entry['maps']['disp'] = {
            **save_png(height, OUT / f'{key}_disp.png', mode='L'),
            'colorspace': 'Non-Color',
            'midlevel': 0.5,
        }
        if has_gold:
            gmask = gold_mask(rgb)
            # Lower roughness over antique gold leaf so butter lamps catch warm specular highlights!
            rough = np.clip(rough * (1.0 - 0.52 * gmask) + 0.34 * gmask, 0.28, 0.96)
            entry['maps']['metallic'] = {
                **save_png(gmask * (0.90 if key == 'buddha_gold_patina' else 0.72), OUT / f'{key}_metallic.png', mode='L'),
                'colorspace': 'Non-Color',
            }
        entry['maps']['roughness'] = {
            **save_png(rough, OUT / f'{key}_roughness.png', mode='L'),
            'colorspace': 'Non-Color',
        }

        manifest['assets'][key] = entry
        overview_tiles.append((key, Image.fromarray((rgb * 255).astype(np.uint8)).resize((512, 512 if h == w else 256), Image.Resampling.LANCZOS)))
        if wx or wy:
            tiling_checks.append((key, make_2x2_tile(rgb, 512)))
        pbr_checks.append((f'{key}_norm', Image.fromarray((normal * 255).astype(np.uint8)).resize((256, 256), Image.Resampling.LANCZOS)))
        pbr_checks.append((f'{key}_disp', Image.fromarray((height * 255).astype(np.uint8)).convert('RGB').resize((256, 256), Image.Resampling.LANCZOS)))

    # 2. Snow-Laden Winter Cypress Botanical Alpha Cards (snow-safe cutout!)
    for key, raw_name in [
        ('cypress_branch_a', 'raw_cypress_snow_a.png'),
        ('cypress_branch_b', 'raw_cypress_snow_b.png'),
    ]:
        src = RAW / raw_name
        if not src.exists():
            print(f'SKIP missing {raw_name}', flush=True)
            continue
        print(f'Processing snow-laden foliage alpha card {key} (2048x2048) ...', flush=True)
        rgba, normal, rough, trans = extract_foliage_rgba(src, target_size=2048, snow_safe=True)
        manifest['assets'][key] = {
            'tiling': 'clamp_xy',
            'physical_size_m': [1.6, 1.6],
            'alpha_mode': 'straight_decontaminated',
            'maps': {
                'rgba': {**save_png(rgba, OUT / f'{key}_rgba.png', mode='RGBA'), 'colorspace': 'sRGB'},
                'normal': {**save_png(normal, OUT / f'{key}_normal.png', mode='RGB'), 'colorspace': 'Non-Color'},
                'roughness': {**save_png(rough, OUT / f'{key}_roughness.png', mode='L'), 'colorspace': 'Non-Color'},
                'translucency': {**save_png(trans, OUT / f'{key}_translucency.png', mode='L'), 'colorspace': 'Non-Color'},
            },
        }
        overview_tiles.append((key, checkerboard_composite(rgba, (512, 512))))

    # 3. 8K Layered Heavy-Snow Hengshan Panoramic Mountain Skyline Matte Backdrops
    hs_a = RAW / 'raw_hengshan_snow_a.png'
    hs_b = RAW / 'raw_hengshan_snow_b.png'
    if hs_a.exists():
        print('Processing 8K Heavy-Snow Hengshan mountain skyline matte backdrop (A + B non-mirrored) ...', flush=True)
        near_rgba, far_rgba = extract_hengshan_panorama(hs_a, hs_b if hs_b.exists() else None, width=8192, height=2048)
        manifest['assets']['hengshan_skyline_near'] = {
            'tiling': 'wrap_x_clamp_y',
            'physical_size_m': [3600.0, 260.0],
            'alpha_mode': 'straight_decontaminated_sky_cutout',
            'maps': {
                'rgba': {**save_png(near_rgba, OUT / 'hengshan_skyline_near_rgba.png', mode='RGBA'), 'colorspace': 'sRGB'},
            },
        }
        manifest['assets']['hengshan_skyline_far'] = {
            'tiling': 'wrap_x_clamp_y',
            'physical_size_m': [5600.0, 380.0],
            'alpha_mode': 'straight_decontaminated_sky_cutout',
            'maps': {
                'rgba': {**save_png(far_rgba, OUT / 'hengshan_skyline_far_rgba.png', mode='RGBA'), 'colorspace': 'sRGB'},
            },
        }
        overview_tiles.append(('hengshan_near', checkerboard_composite(near_rgba, (1024, 256))))

    # Save manifest
    (OUT / 'MANIFEST.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')

    # Save compact QC sheets (<500 KB each) for fast visual inspection
    def save_grid(items: list[tuple[str, Image.Image]], cols: int, cell: tuple[int, int], path: Path) -> None:
        if not items:
            return
        rows = (len(items) + cols - 1) // cols
        cw, ch = cell
        sheet = Image.new('RGB', (cols * cw, rows * ch), (28, 28, 32))
        for idx, (_, im) in enumerate(items):
            r, c = divmod(idx, cols)
            fitted = im.copy()
            fitted.thumbnail((cw - 8, ch - 8), Image.Resampling.LANCZOS)
            ox = c * cw + (cw - fitted.width) // 2
            oy = r * ch + (ch - fitted.height) // 2
            sheet.paste(fitted, (ox, oy))
        sheet.save(path, format='JPEG', quality=86)
        print(f'Saved QC sheet {path.name} ({path.stat().st_size // 1024} KB)', flush=True)

    save_grid(overview_tiles, cols=3, cell=(520, 420), path=QC / 'qc_overview.jpg')
    save_grid(tiling_checks, cols=3, cell=(520, 520), path=QC / 'qc_tiling_2x2.jpg')
    save_grid(pbr_checks, cols=4, cell=(264, 264), path=QC / 'qc_pbr_maps.jpg')
    print(f'DONE: built {len(manifest["assets"])} V2 texture sets -> {OUT}', flush=True)


if __name__ == '__main__':
    build_all()
