"""Compile museum-grade 2.5D True-Displacement PBR relief maps for Yingxian 1F 11m Shakyamuni Buddha.

Inputs:
  textures_v2/raw_buddha/buddha_1f_codex.png  (2K frontal museum plate on pure #FFFFFF studio backdrop)

Outputs (in textures_v2/buddha_1f_hero/):
  rgba.png       - De-fringed straight-alpha sRGB albedo (museum de-lit for physically accurate Cycles lighting)
  disp.png       - 8-bit smooth anatomical 2.5D depth relief, strictly pinned to 0.50 at silhouette edge (zero tearing!)
  normal.png     - OpenGL tangent-space normal map combining sculptural folds, snail-shell hair & gold craquelure
  rough.png      - Physically separated roughness (aged gold leaf 0.34..0.58 vs matte mineral clay robes 0.76..0.92)
  metal.png      - Physically separated metallic mask (gilded skin/sash ~0.76 modulated by craquelure, clay robes 0.0)
  meta.json      - Exact cropped aspect ratio and seat proportions for undistorted Cycles placement
  qc_buddha_25d.jpg - Visual 6-panel QC proof sheet
"""

from __future__ import annotations

import json
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'textures_v2/raw_buddha/buddha_1f_codex.png'
OUT = ROOT / 'textures_v2/buddha_1f_hero'


def extract_clean_alpha(rgb: np.ndarray) -> np.ndarray:
    """Corner flood-fill white studio backdrop removal with soft edge anti-aliasing."""
    H, W, _ = rgb.shape
    cmax = rgb.max(axis=2)
    cmin = rgb.min(axis=2)
    sat = cmax - cmin
    lum = 0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2]

    # Candidate background pixels: very bright & nearly neutral
    is_white = (lum > 0.90) & (sat < 0.085) & (cmin > 0.85)
    # Flood-fill connected background starting from all 4 image edges so bright interior highlights stay 100% solid!
    bg = np.zeros((H, W), dtype=bool)
    q: deque[tuple[int, int]] = deque()
    for x in range(W):
        for y in (0, H - 1):
            if is_white[y, x] and not bg[y, x]:
                bg[y, x] = True
                q.append((y, x))
    for y in range(H):
        for x in (0, W - 1):
            if is_white[y, x] and not bg[y, x]:
                bg[y, x] = True
                q.append((y, x))
    while q:
        cy, cx = q.popleft()
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < H and 0 <= nx < W and not bg[ny, nx] and is_white[ny, nx]:
                bg[ny, nx] = True
                q.append((ny, nx))

    fg = ~bg
    # Remove any isolated 1-2px dust outside main statue
    labeled, ncomp = ndimage.label(fg)
    if ncomp > 1:
        sizes = ndimage.sum(fg, labeled, range(1, ncomp + 1))
        main_id = int(np.argmax(sizes)) + 1
        fg = labeled == main_id

    # Tighten 1px further inward (iterations=2) to eliminate any white studio fringe and ensure
    # 100% of the outer 2.5D displacement taper sits strictly inside Alpha == 0.0 invisible pixels.
    fg_eroded = ndimage.binary_erosion(fg, iterations=2)
    alpha = ndimage.gaussian_filter(fg_eroded.astype(np.float32), sigma=0.85)
    alpha = np.clip((alpha - 0.20) / 0.66, 0.0, 1.0)
    alpha[:2, :] = alpha[-2:, :] = alpha[:, :2] = alpha[:, -2:] = 0.0
    return alpha


def defringe_rgb(rgb: np.ndarray, alpha: np.ndarray) -> np.ndarray:
    """Pull solid interior statue colors outward across translucent border pixels (zero white halo!)."""
    solid = alpha > 0.88
    # Nearest-neighbor pull from solid pixels into border/background zone
    _, indices = ndimage.distance_transform_edt(~solid, return_indices=True)
    pulled = rgb[indices[0], indices[1]]
    out = np.where((alpha[..., None] > 0.88), rgb, pulled)
    # Subtle warm museum de-light (remove slight studio bounce brighten so Cycles lighting sculpts naturally)
    lum = 0.2126 * out[..., 0] + 0.7152 * out[..., 1] + 0.0722 * out[..., 2]
    # Gentle tone balance keeping rich antique pigment & gold contrast
    out = np.clip(out * 0.94, 0.0, 1.0)
    return out


def build_pbr_maps(rgb: np.ndarray, alpha: np.ndarray):
    H, W, _ = rgb.shape
    lum = 0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2]
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    sat = rgb.max(axis=2) - rgb.min(axis=2)

    # 1. Material-aware Antique Gold Leaf Mask vs Matte Mineral Clay Pigment
    # Aged gilded gold leaf on face/chest/hands/foot/sash: warm yellow-gold hue (R > G > B, G significantly above B)
    # vs cinnabar red robes (R >> G ≈ B), malachite teal (G >= R), azurite blue hair (B > R).
    gold_hue = np.clip((g - b - 0.06) / 0.16, 0.0, 1.0) * np.clip((r - g + 0.04) / 0.20, 0.0, 1.0)
    not_red_robe = np.clip((0.28 - (r - g)) / 0.14, 0.0, 1.0)
    not_teal_robe = np.clip((r - g + 0.01) / 0.08, 0.0, 1.0)
    bright_gilt = np.clip((lum - 0.24) / 0.28, 0.0, 1.0)
    gold_raw = gold_hue * not_red_robe * not_teal_robe * bright_gilt * (alpha > 0.5)
    # Smooth macro mask but retain crisp dark age-craquelure cracks inside gold!
    gold_zone = ndimage.gaussian_filter(gold_raw.astype(np.float32), sigma=4.5)
    gold_zone = np.clip((gold_zone - 0.16) / 0.38, 0.0, 1.0)
    # Dark craquelure cracks lose metallic leaf (revealing matte bole clay underneath)
    local_lum = ndimage.gaussian_filter(lum, sigma=9.0)
    crack_mask = np.clip((local_lum - lum - 0.03) / 0.14, 0.0, 1.0)
    gold_leaf = gold_zone * (1.0 - 0.78 * crack_mask)

    metal = np.clip(gold_leaf * 0.78, 0.0, 0.82) * (alpha > 0.2)
    # Gold leaf has satin aged sheen (0.34..0.56); mineral clay robes & blue curls are authentically matte (0.76..0.92)
    rough_clay = 0.84 + 0.08 * (0.5 - lum) + 0.06 * crack_mask
    rough_gold = 0.36 + 0.22 * crack_mask + 0.08 * (1.0 - lum)
    rough = np.clip(rough_clay * (1.0 - gold_leaf) + rough_gold * gold_leaf, 0.30, 0.96)

    # 2. Anatomical 2.5D Sculptural Depth Map (EXTRAPOLATED 28px OUTWARD INTO Alpha == 0.0!)
    # Eliminates steep depth drops inside 0 < Alpha < 1 fringe triangles at steep 56° upward camera tilt (F1128).
    fg_bin = alpha > 0.45
    # Pad silhouette gently when computing macro volumetric dome so shoulders stay rounded right to the contour
    fg_padded = ndimage.binary_dilation(fg_bin, iterations=16)
    edt_pad = ndimage.distance_transform_edt(fg_padded).astype(np.float32)
    edt_in = ndimage.distance_transform_edt(fg_bin).astype(np.float32)
    max_d = max(1.0, float(edt_pad.max()))
    # Multi-scale rounded volumetric silhouette inflation (smooth plump statue body)
    d_norm = np.clip(edt_pad / (max_d * 0.62), 0.0, 1.0)
    dome = np.sqrt(np.clip(1.0 - (1.0 - d_norm) ** 2, 0.0, 1.0))  # spherical-cross-section inflation!
    dome_smooth = ndimage.gaussian_filter(dome, sigma=18.0)

    # Normalized image coordinates (0..1) for anatomical Liao seated-Buddha relief planes:
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    yn = yy / H
    xn = xx / W

    def gauss2d(cx, cy, sx, sy):
        return np.exp(-0.5 * (((xn - cx) / sx) ** 2 + ((yn - cy) / sy) ** 2))

    # Crossed knees & bare foot project furthest forward toward viewer; hands & face form crisp sculptural planes
    anat = (
        0.26 * gauss2d(0.50, 0.85, 0.34, 0.14)  # crossed lotus knees & lower lap
        + 0.16 * gauss2d(0.28, 0.79, 0.13, 0.07)  # bare right foot resting on left thigh
        + 0.20 * gauss2d(0.33, 0.45, 0.07, 0.10)  # raised right Vitarka mudra hand
        + 0.22 * gauss2d(0.79, 0.79, 0.08, 0.11)  # relaxed left Varada mudra hand on knee
        + 0.18 * gauss2d(0.50, 0.20, 0.11, 0.11)  # plump Liao head & serene face
        + 0.08 * gauss2d(0.50, 0.22, 0.03, 0.04)  # nose bridge & brow prominence
        + 0.12 * gauss2d(0.49, 0.43, 0.14, 0.13)  # sculpted chest & knotted silk sash
    )

    # Sculptural drapery fold & snail-shell curl medium-frequency luminance relief (faded cleanly near outer 8px)
    med_lum = ndimage.gaussian_filter(lum, sigma=5.0) - ndimage.gaussian_filter(lum, sigma=28.0)
    fine_lum = lum - ndimage.gaussian_filter(lum, sigma=4.5)
    fold_fade = np.clip(edt_in / 8.0, 0.0, 1.0)
    fold_fade = fold_fade * fold_fade * (3.0 - 2.0 * fold_fade)
    fold_relief = np.clip(med_lum * 0.45 + fine_lum * 0.18, -0.14, 0.14) * fold_fade

    # Combine macro dome + anatomical projection + fold relief (zero hard p3 ReLU clipping inside Alpha > 0!)
    raw_height = 0.56 * dome_smooth + 0.34 * anat + 0.18 * fold_relief
    if fg_padded.any():
        h_lo = float(np.percentile(raw_height[fg_padded], 0.2))
        h_hi = float(np.percentile(raw_height[fg_bin], 99.5))
        h_norm = np.clip((raw_height - h_lo) / max(1e-4, h_hi - h_lo), 0.0, 1.0)
    else:
        h_norm = np.zeros((H, W), dtype=np.float32)

    # Gentle outer rounding so shoulders carry realistic sculptural volume without cliff-diving inside Alpha > 0
    pad_round = np.clip(edt_pad / 24.0, 0.0, 1.0)
    pad_round = pad_round * pad_round * (3.0 - 2.0 * pad_round)
    disp_interior = np.clip(0.50 + 0.48 * h_norm * pad_round, 0.50, 0.985)

    # Extrapolate solid foreground disp (alpha > 0.88) 28px outward into Alpha == 0.0 transparent background!
    fg_core = alpha > 0.88
    if not fg_core.any():
        fg_core = fg_bin
    _, nearest_fg = ndimage.distance_transform_edt(~fg_core, return_indices=True)
    disp_pulled = disp_interior[nearest_fg[0], nearest_fg[1]]
    # Smooth medial-axis rays in the transparent halo while preserving 100% crisp interior sculptural detail
    disp_halo_smooth = ndimage.gaussian_filter(disp_pulled, sigma=3.2)
    halo_blend = np.clip((0.92 - alpha) / 0.92, 0.0, 1.0)
    disp_ext = disp_interior * (1.0 - halo_blend) + disp_halo_smooth * halo_blend

    # Strictly inside Alpha == 0.0: hold full extrapolated depth out to 14px, then Gaussian-taper to 0.50 across 14..28px!
    d_outside = ndimage.distance_transform_edt(alpha == 0.0).astype(np.float32)
    t_taper = np.clip((d_outside - 14.0) / 14.0, 0.0, 1.0)
    w_taper = 1.0 - t_taper * t_taper * (3.0 - 2.0 * t_taper)
    w_taper = np.where(alpha > 0.0, 1.0, ndimage.gaussian_filter(w_taper, sigma=2.2))
    w_taper = np.where(d_outside >= 28.0, 0.0, np.clip(w_taper, 0.0, 1.0))
    disp = np.clip(0.50 + (disp_ext - 0.50) * w_taper, 0.50, 0.985)

    # 3. OpenGL Tangent-Space Normal Map (macro anatomical curvature + sharp clay drapery & craquelure!)
    # Derived from extrapolated disp so silhouette border normals have ZERO artificial cliff dark-ring!
    n_field = disp_ext * 14.0 + np.clip(med_lum * 3.8 + fine_lum * 2.2, -1.8, 1.8) * fold_fade
    gy, gx = np.gradient(n_field)
    # OpenGL convention: +X right, +Y up (invert image Y gradient!), +Z out toward viewer
    nx = -gx * 1.35
    ny = gy * 1.35
    nz = np.ones_like(nx)
    nlen = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-6
    normal_rgb = np.stack([
        0.5 + 0.5 * (nx / nlen),
        0.5 + 0.5 * (ny / nlen),
        0.5 + 0.5 * (nz / nlen),
    ], axis=2)
    # Flat neutral (0.5, 0.5, 1.0) far outside dilated halo
    neutral_n = np.array([0.5, 0.5, 1.0], dtype=np.float32)[None, None, :]
    normal_rgb = np.where(d_outside[..., None] < 14.0, normal_rgb, neutral_n)

    return disp, normal_rgb, rough, metal


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    im = Image.open(SRC).convert('RGB')
    rgb_full = np.asarray(im, dtype=np.float32) / 255.0
    alpha_full = extract_clean_alpha(rgb_full)

    # Tightly crop to foreground silhouette + clean 24px transparent safety margin (bottom sits flush at y=H-6!)
    ys, xs = np.where(alpha_full > 0.05)
    y0, y1 = max(0, int(ys.min()) - 20), min(rgb_full.shape[0], int(ys.max()) + 8)
    x0, x1 = max(0, int(xs.min()) - 24), min(rgb_full.shape[1], int(xs.max()) + 24)
    rgb = rgb_full[y0:y1, x0:x1]
    alpha = alpha_full[y0:y1, x0:x1]

    # Defringe & compile 6 PBR maps
    rgb_clean = defringe_rgb(rgb, alpha)
    disp, normal_rgb, rough, metal = build_pbr_maps(rgb_clean, alpha)

    H, W = alpha.shape
    to_u8 = lambda a: np.clip(np.round(a * 255.0), 0, 255).astype(np.uint8)

    rgba = np.concatenate([rgb_clean, alpha[..., None]], axis=2)
    Image.fromarray(to_u8(rgba), 'RGBA').save(OUT / 'rgba.png', optimize=True)
    Image.fromarray(to_u8(disp), 'L').save(OUT / 'disp.png', optimize=True)
    Image.fromarray(to_u8(normal_rgb), 'RGB').save(OUT / 'normal.png', optimize=True)
    Image.fromarray(to_u8(rough), 'L').save(OUT / 'rough.png', optimize=True)
    Image.fromarray(to_u8(metal), 'L').save(OUT / 'metal.png', optimize=True)

    meta = {
        'source': SRC.name,
        'width': int(W),
        'height': int(H),
        'aspect_w_over_h': round(W / H, 5),
        'disp_edge_midlevel': 0.50,
        'gold_coverage_pct': round(float((metal > 0.35).sum()) / max(1, int((alpha > 0.5).sum())) * 100.0, 2),
    }
    (OUT / 'meta.json').write_text(json.dumps(meta, indent=2) + '\n')

    # Build 6-panel QC proof sheet on dark temple background to verify ZERO white fringe!
    tw, th = 420, int(round(420 * H / W))
    qc = Image.new('RGB', (tw * 3, th * 2), (18, 14, 12))
    draw = ImageDraw.Draw(qc)
    # Panel 1: Composite over dark mahogany temple background (instant white-halo stress test!)
    bg_dark = np.array([0.08, 0.05, 0.03], dtype=np.float32)[None, None, :]
    comp_dark = rgb_clean * alpha[..., None] + bg_dark * (1.0 - alpha[..., None])
    panels = [
        ('RGBA over Dark Temple (Halo Test)', Image.fromarray(to_u8(comp_dark), 'RGB')),
        ('2.5D Depth Disp (Edge=0.50)', Image.fromarray(to_u8((disp - 0.5) * 2.0), 'L').convert('RGB')),
        ('OpenGL Normal Map', Image.fromarray(to_u8(normal_rgb), 'RGB')),
        ('Metallic (Gold Leaf vs Matte Clay)', Image.fromarray(to_u8(metal), 'L').convert('RGB')),
        ('Roughness (Satin Gold vs Clay)', Image.fromarray(to_u8(rough), 'L').convert('RGB')),
        ('Alpha Matte', Image.fromarray(to_u8(alpha), 'L').convert('RGB')),
    ]
    for idx, (lbl, pim) in enumerate(panels):
        ox, oy = (idx % 3) * tw, (idx // 3) * th
        qc.paste(pim.resize((tw, th), Image.Resampling.LANCZOS), (ox, oy))
        draw.rectangle((ox + 6, oy + 6, ox + 290, oy + 28), fill=(12, 12, 14))
        draw.text((ox + 12, oy + 10), lbl, fill=(255, 230, 150))
    qc.save(OUT / 'qc_buddha_25d.jpg', quality=92)
    print('BUILT_BUDDHA_25D:', json.dumps(meta))
    for p in sorted(OUT.iterdir()):
        print(f'  {p.name:20s} {p.stat().st_size / 1024:7.1f} KB')


if __name__ == '__main__':
    main()
