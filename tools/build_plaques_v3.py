"""Build V3 museum-authentic 2K PBR historical plaques rectified from real photographs.

- Photographed boards are perspective-rectified directly from high-resolution photographs
  of the real Liao/Jin/Ming/Qing plaques on Fogong Temple Sakyamuni Pagoda, preserving
  authentic Traditional Chinese imperial calligraphy, variant glyphs (釋/觀/極/聳),
  emperor colophons (武宗毅皇帝御題 / 萬曆四十一年), and the 236-character Jin Dynasty
  side inscriptions on 《釋迦塔》.
- sign0 (1F South 《天柱地軸》, Ming Wanli 1575 Tian Hui) is reconstructed to match
  14_detail_2013_c.jpg: weathered pale stone-cream gesso board with bold carved
  Traditional black-ink Kaiti calligraphy (軸地柱天), plank seams, and micro-craquelure.
- sign5 (5F South 《峻極神工》, Ming Yongle) features realistic vertical 5-plank weathering
  seams and aged lime-gesso micro-craquelure so it blends seamlessly with photographed plaques.
- sign10 (《鴈塔》) & sign11 (《金城》) eliminate the hollow raised-outline photo artifact by
  restoring solid weathered antique dark-ink characters on the real rectified 4F wooden boards.
- 4F pillar couplets (couplet_l, couplet_r) are authored on weathered azurite-blue wood
  (#4B5F7A -> #3D5068) with crisp carved pale-gold-rimmed aged-ink Traditional Kaiti.ttc
  calligraphy matching 13_detail_2013_b.jpg.
- Outputs basecolor (.png), carved chisel height (_height.png), roughness (_rough.png),
  and metallic (_metal.png) maps into web/public/assets/signs/, plus a 1:1 QC proof sheet.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.geometry_kernel.plaques import BOARDS

REF = ROOT / 'reference_pack/photos'
DEST = ROOT / 'web/public/assets/signs'
QC_OUT = ROOT / 'renders_local_check/plaques_v3.png'

KAITI_ASSET = (
    '/System/Library/AssetsV2/com_apple_MobileAsset_Font8/'
    '88d6cc32a907955efa1d014207889413890573be.asset/AssetData/Kaiti.ttc'
)

ALL_DIMS = [
    (w, h)
    for _, _, _, w, h in (
        BOARDS
        + [
            (0, 0, None, 2.51, 0.539),   # sign8: 浮圖寶剎 (gate)
            (4, 0, None, 2.27, 0.556),   # sign9: 法海慈運 (1F north lintel)
            (0, 4, None, 0.426, 1.21),   # sign10: 鴈塔 (4F south left)
            (0, 4, None, 0.426, 1.21),   # sign11: 金城 (4F south right)
        ]
    )
]

# Exact 4-corner (TL, TR, BR, BL) pixel coordinates verified from reference_pack/photos/
PHOTO_SPECS = {
    1: ('11_exterior_2025_alt2.jpg', [(845, 1199), (1062, 1196), (1062, 1265), (846, 1267)], 'light_wood'),
    2: ('13_detail_2013_b.jpg',      [(411, 932),  (602, 916),   (672, 1171),  (467, 1189)], 'blue_framed'),
    3: ('13_detail_2013_b.jpg',      [(1343, 1064),(1647, 1106), (1592, 1191), (1299, 1151)], 'light_wood'),
    4: ('13_detail_2013_b.jpg',      [(366, 180),  (773, 141),   (793, 279),   (398, 308)],  'blue_framed'),
    5: ('12_detail_2013_a.jpg',      [(834, 1028), (1084, 1030), (1084, 1091), (834, 1087)], 'shadow_heavy'),
    6: ('10_exterior_2025_alt1.jpg', [(751, 1916), (1246, 1906), (1252, 2036), (755, 2046)], 'light_wood'),
    7: ('10_exterior_2025_alt1.jpg', [(888, 1071), (1075, 1069), (1076, 1126), (889, 1128)], 'light_wood'),
    8: ('09_gate_and_courtyard.jpg', [(444, 278),  (580, 278),   (580, 322),   (444, 322)],  'blue_framed'),
    9: ('10_exterior_2025_alt1.jpg', [(883, 2054), (1116, 2052), (1116, 2110), (883, 2111)], 'light_wood'),
    10:('13_detail_2013_b.jpg',      [(275, 178),  (326, 171),   (364, 303),   (311, 309)],  'light_wood'),
    11:('13_detail_2013_b.jpg',      [(787, 132),  (843, 127),   (874, 260),   (817, 266)],  'light_wood'),
}


def resolve_kaiti_font(prefer_black: bool = True) -> tuple[str, int]:
    """Select Traditional Chinese Kaiti.ttc face (Black index 6 or Bold index 4) with fallbacks."""
    candidates = [
        (KAITI_ASSET, 6 if prefer_black else 4),
        (KAITI_ASSET, 4),
        (KAITI_ASSET, 2),
        ('/System/Library/Fonts/Supplemental/Songti.ttc', 6),
        (str(ROOT / 'tools/MaShanZheng-Regular.ttf'), 0),
    ]
    for fp, fi in candidates:
        if Path(fp).is_file():
            try:
                ft = ImageFont.truetype(fp, 160, index=fi)
                if all(bytes(ft.getmask(ch)) != bytes(ft.getmask(chr(0x10FFFF))) for ch in '軸極嶮鴈瓏'):
                    return fp, fi
            except Exception:
                continue
    return candidates[-2]


def find_perspective_coeffs(dst_pts: list[tuple[float, float]], src_pts: list[tuple[float, float]]) -> list[float]:
    """Solve PIL Image.Transform.PERSPECTIVE coefficients mapping dst (x,y) -> src (X,Y)."""
    matrix = []
    rhs = []
    for (x, y), (X, Y) in zip(dst_pts, src_pts):
        matrix.append([x, y, 1.0, 0.0, 0.0, 0.0, -X * x, -X * y])
        rhs.append(X)
        matrix.append([0.0, 0.0, 0.0, x, y, 1.0, -Y * x, -Y * y])
        rhs.append(Y)
    A = np.array(matrix, dtype=np.float64)
    B = np.array(rhs, dtype=np.float64)
    return np.linalg.solve(A, B).tolist()


def wood_micro_grain(h: int, w: int, seed: int, vertical: bool = False, seams: bool = True) -> np.ndarray:
    """High-res procedural ancient cedar plank grain & optional join seams in [0..1]."""
    rng = np.random.default_rng(seed)
    gh, gw = (h // 2, w // 16) if vertical else (h // 16, w // 2)
    base = rng.normal(0.5, 0.14, size=(max(8, gh), max(8, gw))).astype(np.float32)
    im = Image.fromarray(np.clip(base * 255, 0, 255).astype(np.uint8), mode='L').resize(
        (w, h), Image.Resampling.BICUBIC
    )
    arr = np.asarray(im, dtype=np.float32) / 255.0
    fine = rng.normal(0.0, 0.035, size=(h, w)).astype(np.float32)
    fine = ndimage.gaussian_filter(fine, sigma=(3.0, 0.5) if vertical else (0.5, 3.0))
    arr = np.clip(arr + fine, 0.0, 1.0)
    if seams:
        n_planks = 3
        for k in range(1, n_planks):
            if not vertical:
                y = int(h * k / n_planks)
                arr[max(0, y - 2) : min(h, y + 2), :] *= 0.72
            else:
                x = int(w * k / n_planks)
                arr[:, max(0, x - 2) : min(w, x + 2)] *= 0.72
    return arr


def plank_seams_and_craquelure(
    h: int,
    w: int,
    seed: int,
    n_planks: int = 5,
    vertical_planks: bool = True,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Generate realistic multi-plank join seams, per-plank gesso weathering shift,
    seam edge flaking, and multi-scale lime-gesso micro-craquelure in [0..1]."""
    rng = np.random.default_rng(seed)

    # 1. Multi-scale ridged hairline gesso craquelure network
    c_med = ndimage.gaussian_filter(rng.normal(0.0, 1.0, (max(16, h // 2), max(16, w // 2))).astype(np.float32), sigma=2.4)
    c_med = (
        np.asarray(
            Image.fromarray(np.clip((c_med * 0.25 + 0.5) * 255, 0, 255).astype(np.uint8), 'L').resize(
                (w, h), Image.Resampling.BICUBIC
            ),
            dtype=np.float32,
        )
        / 255.0
        - 0.5
    )
    ridge_med = np.clip(1.0 - np.abs(c_med) * 36.0, 0.0, 1.0) ** 2.3

    c_fine = ndimage.gaussian_filter(rng.normal(0.0, 1.0, (h, w)).astype(np.float32), sigma=1.5)
    ridge_fine = np.clip(1.0 - np.abs(c_fine) * 17.0, 0.0, 1.0) ** 2.7

    patch = ndimage.gaussian_filter(
        rng.normal(0.5, 0.28, (max(8, h // 18), max(8, w // 18))).astype(np.float32), sigma=1.8
    )
    patch = (
        np.asarray(
            Image.fromarray(np.clip(patch * 255, 0, 255).astype(np.uint8), 'L').resize(
                (w, h), Image.Resampling.BICUBIC
            ),
            dtype=np.float32,
        )
        / 255.0
    )
    craquelure = np.clip((0.66 * ridge_med + 0.40 * ridge_fine) * np.clip(patch * 1.45, 0.22, 1.0), 0.0, 1.0)

    # 2. Organic hand-joined plank seams + per-plank weathering patina shift
    seams = np.zeros((h, w), dtype=np.float32)
    plank_tint = np.zeros((h, w), dtype=np.float32)
    if vertical_planks:
        cuts = [0] + [int(w * k / n_planks + rng.integers(-16, 17)) for k in range(1, n_planks)] + [w]
        for p in range(n_planks):
            plank_tint[:, cuts[p] : cuts[p + 1]] = rng.uniform(-0.048, 0.048)
        for sx in cuts[1:-1]:
            wobble = ndimage.gaussian_filter(rng.normal(0.0, 1.5, h).astype(np.float32), sigma=20.0)
            for y in range(h):
                cx = sx + wobble[y]
                x0, x1 = max(0, int(cx) - 8), min(w, int(cx) + 9)
                d = np.abs(np.arange(x0, x1, dtype=np.float32) - cx)
                seams[y, x0:x1] = np.maximum(seams[y, x0:x1], np.exp(-(d * d) / 3.0))
    else:
        cuts = [0] + [int(h * k / n_planks + rng.integers(-7, 8)) for k in range(1, n_planks)] + [h]
        for p in range(n_planks):
            plank_tint[cuts[p] : cuts[p + 1], :] = rng.uniform(-0.038, 0.038)
        for sy in cuts[1:-1]:
            wobble = ndimage.gaussian_filter(rng.normal(0.0, 1.2, w).astype(np.float32), sigma=26.0)
            for x in range(w):
                cy = sy + wobble[x]
                y0, y1 = max(0, int(cy) - 7), min(h, int(cy) + 8)
                d = np.abs(np.arange(y0, y1, dtype=np.float32) - cy)
                seams[y0:y1, x] = np.maximum(seams[y0:y1, x], np.exp(-(d * d) / 2.6))

    plank_tint = ndimage.gaussian_filter(plank_tint, sigma=4.0)
    seam_flake = np.clip(ndimage.gaussian_filter(seams, sigma=5.5) * np.clip(patch * 1.7 - 0.32, 0.0, 1.0), 0.0, 1.0)
    return craquelure, seams, plank_tint, seam_flake


def organic_chisel_warp(mask: np.ndarray, seed: int, amp_px: float = 1.6) -> np.ndarray:
    """Subtle low-frequency hand-carved brush/chisel contour variation so reconstructed
    calligraphy matches centuries-old hand-carved wooden plaques without digital rigidity."""
    h, w = mask.shape
    rng = np.random.default_rng(seed)
    dx = ndimage.gaussian_filter(rng.normal(0.0, 1.0, (max(16, h // 8), max(16, w // 8))).astype(np.float32), sigma=2.2)
    dy = ndimage.gaussian_filter(rng.normal(0.0, 1.0, (max(16, h // 8), max(16, w // 8))).astype(np.float32), sigma=2.2)
    dx = np.asarray(
        Image.fromarray(np.clip((dx * 0.25 + 0.5) * 255, 0, 255).astype(np.uint8), 'L').resize((w, h), Image.Resampling.BICUBIC),
        dtype=np.float32,
    ) / 255.0 - 0.5
    dy = np.asarray(
        Image.fromarray(np.clip((dy * 0.25 + 0.5) * 255, 0, 255).astype(np.uint8), 'L').resize((w, h), Image.Resampling.BICUBIC),
        dtype=np.float32,
    ) / 255.0 - 0.5
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    coords = np.array([np.clip(yy + dy * 4.0 * amp_px, 0, h - 1), np.clip(xx + dx * 4.0 * amp_px, 0, w - 1)])
    return ndimage.map_coordinates(mask, coords, order=1, mode='nearest')


def normalize_height(height: np.ndarray) -> np.ndarray:
    """Normalize height map strictly to [0..1] so uint8 extrema is guaranteed (0, 255)."""
    lo, hi = float(height.min()), float(height.max())
    return np.clip((height - lo) / max(1e-5, hi - lo), 0.0, 1.0)


def restore_photographed_plaque(
    idx: int,
    photo_name: str,
    corners: list[tuple[float, float]],
    style: str,
    W: int,
    H: int,
) -> tuple[Image.Image, Image.Image, Image.Image, Image.Image]:
    """Perspective-rectify, de-light, restore carved strokes, and derive height/rough/metal maps."""
    src = Image.open(REF / photo_name).convert('RGB')
    dst_pts = [(0, 0), (W, 0), (W, H), (0, H)]
    coeffs = find_perspective_coeffs(dst_pts, corners)
    warped = src.transform((W, H), Image.Transform.PERSPECTIVE, coeffs, resample=Image.Resampling.BICUBIC)
    rgb = np.asarray(warped, dtype=np.float32) / 255.0
    to_img = lambda a, m: Image.fromarray(np.clip(np.round(a * 255), 0, 255).astype(np.uint8), mode=m)

    # Dedicated fix for sign10 (《鴈塔》) & sign11 (《金城》):
    # In 13_detail_2013_b.jpg (~54x133 px), raised relief characters have sun-bleached pale faces
    # and dark shadow perimeters, creating hollow ghost outlines under luminance thresholding.
    # Seamlessly reconstruct clean weathered board tone over the central character zone while
    # preserving the real photographed border/hardware, and fill solid carved antique dark-ink
    # Traditional characters (鴈塔 / 金城) so frame 1193 reads solidly and crisply at 1:1.
    if idx in (10, 11):
        sh, sw = max(32, H // 4), max(32, W // 4)
        rgb_s = np.asarray(warped.resize((sw, sh), Image.Resampling.BILINEAR), dtype=np.float32) / 255.0
        margin = np.zeros((sh, sw), dtype=bool)
        margin[:, int(sw * 0.06) : int(sw * 0.18)] = True
        margin[:, int(sw * 0.82) : int(sw * 0.94)] = True
        margin[int(sh * 0.04) : int(sh * 0.10), int(sw * 0.06) : int(sw * 0.94)] = True
        margin[int(sh * 0.46) : int(sh * 0.52), int(sw * 0.06) : int(sw * 0.94)] = True
        margin[int(sh * 0.87) : int(sh * 0.93), int(sw * 0.06) : int(sw * 0.94)] = True

        w_m = ndimage.gaussian_filter(margin.astype(np.float32), sigma=(sh * 0.08, sw * 0.20))
        board_s = np.zeros_like(rgb_s)
        for c in range(3):
            board_s[..., c] = ndimage.gaussian_filter(
                rgb_s[..., c] * margin, sigma=(sh * 0.08, sw * 0.20)
            ) / np.maximum(w_m, 1e-4)
        board_bg = (
            np.asarray(
                Image.fromarray(np.clip(board_s * 255, 0, 255).astype(np.uint8), 'RGB').resize(
                    (W, H), Image.Resampling.BICUBIC
                ),
                dtype=np.float32,
            )
            / 255.0
        )
        blum = 0.2126 * board_bg[..., 0] + 0.7152 * board_bg[..., 1] + 0.0722 * board_bg[..., 2]
        gain = np.clip(0.72 / np.maximum(blum, 0.18), 0.55, 1.85)
        delit = np.clip(rgb * gain[..., None], 0.0, 1.0)
        board_delit = np.clip(board_bg * gain[..., None], 0.0, 1.0)

        # Feather clean board strictly over the two ghost-character zones; keep 100% real photo edges & nails
        zone = np.zeros((H, W), dtype=np.float32)
        zone[int(H * 0.09) : int(H * 0.87), int(W * 0.15) : int(W * 0.85)] = 1.0
        zone = ndimage.gaussian_filter(zone, sigma=28.0)

        rng = np.random.default_rng(1193 + idx * 37)
        patina = ndimage.gaussian_filter(rng.normal(0.0, 0.032, (H // 6, W // 6)).astype(np.float32), sigma=2.4)
        patina = np.asarray(
            Image.fromarray(np.clip((patina + 0.5) * 255, 0, 255).astype(np.uint8), 'L').resize(
                (W, H), Image.Resampling.BICUBIC
            ),
            dtype=np.float32,
        ) / 255.0 - 0.5
        craq, _, _, _ = plank_seams_and_craquelure(H, W, seed=1193 + idx, n_planks=2, vertical_planks=True)
        grain = wood_micro_grain(H, W, seed=1056 + idx * 31, vertical=True, seams=False)

        inpainted = np.clip(board_delit + patina[..., None] * 0.85, 0.0, 1.0)
        clean_board = inpainted * zone[..., None] + delit * (1.0 - zone[..., None])
        clean_board = np.clip(clean_board * (0.90 + 0.20 * grain[..., None]) * (1.0 - 0.14 * craq[..., None]), 0.0, 1.0)

        # Render solid carved antique dark-ink characters (鴈塔 / 金城) aligned to the real plaque layout
        fp, fi = resolve_kaiti_font(prefer_black=True)
        f_big = ImageFont.truetype(fp, 520, index=fi)
        chars = '鴈塔' if idx == 10 else '金城'
        boxes = (
            [(0.50, 0.275, 0.63, 0.315), (0.51, 0.692, 0.63, 0.315)]
            if idx == 10
            else [(0.495, 0.265, 0.65, 0.310), (0.508, 0.682, 0.63, 0.310)]
        )
        mask_im = Image.new('L', (W, H), 0)
        for ch, (cx_f, cy_f, w_f, h_f) in zip(chars, boxes):
            g_im = Image.new('L', (820, 820), 0)
            ImageDraw.Draw(g_im).text((410, 410), ch, 255, font=f_big, anchor='mm')
            g_im = g_im.crop(g_im.getbbox()).resize((int(W * w_f), int(H * h_f)), Image.Resampling.LANCZOS)
            g_im = g_im.filter(ImageFilter.MaxFilter(5))
            mask_im.paste(g_im, (int(W * cx_f) - g_im.width // 2, int(H * cy_f) - g_im.height // 2))

        stroke = np.asarray(mask_im, dtype=np.float32) / 255.0
        stroke = organic_chisel_warp(stroke, seed=1450 + idx, amp_px=1.8)
        stroke = ndimage.gaussian_filter(stroke, sigma=1.0)

        # Solid weathered dark-ink/patina tone with subtle darker carved perimeter bevel
        edge_ring = np.clip(ndimage.gaussian_filter(stroke, sigma=3.5) - stroke * 0.65, 0.0, 1.0)
        ink_core = np.array([0.135, 0.128, 0.120], dtype=np.float32)[None, None, :]
        ink_deep = np.array([0.072, 0.068, 0.064], dtype=np.float32)[None, None, :]
        ink_tone = ink_core * (0.88 + 0.22 * grain[..., None])
        wear = np.clip(0.90 + 0.45 * patina - 0.18 * craq, 0.74, 1.0)
        s_eff = stroke * wear

        restored = clean_board * (1.0 - 0.90 * s_eff[..., None]) + ink_tone * (0.90 * s_eff[..., None])
        restored = restored * (1.0 - 0.35 * edge_ring[..., None]) + ink_deep * (0.35 * edge_ring[..., None])

        border = np.zeros((H, W), dtype=np.float32)
        bw = max(10, int(min(W, H) * 0.022))
        border[:bw, :] = 1.0
        border[-bw:, :] = 1.0
        border[:, :bw] = 1.0
        border[:, -bw:] = 1.0
        border_soft = ndimage.gaussian_filter(border, sigma=2.0)
        restored = np.clip(restored * (1.0 - 0.24 * border_soft[..., None]), 0.0, 1.0)

        bevel = ndimage.gaussian_filter(stroke, sigma=2.8)
        # Raised-relief carved profile matching the real 陽刻 side tablets
        height = normalize_height(0.46 + 0.36 * (0.68 * stroke + 0.32 * bevel) + 0.12 * border_soft + 0.07 * (grain - 0.5) - 0.04 * craq)
        rough = np.clip(0.86 - 0.32 * s_eff + 0.06 * (grain - 0.5) + 0.04 * craq, 0.38, 0.96)
        metal = np.zeros((H, W), dtype=np.float32)
        return to_img(restored, 'RGB'), to_img(height, 'L'), to_img(rough, 'L'), to_img(metal, 'L')

    # Dedicated authentic extraction for sign5 (5F South 《峻極神工》, 12_detail_2013_a.jpg):
    # Preserve 100% of the real photographed Ming Yongle brushwork (工 神 極 峻), both side colophons,
    # weathered white gesso over vertical cedar planks, and faded azurite-blue lower trim,
    # gently de-lighting under-eave shadow & cleaning low-res JPEG speckles without artificial fonts!
    if idx == 5:
        # Rectify at native 2x intermediate scale first, clean 8x8 JPEG mosquito noise gently, then upsample to (W, H)
        w_mid, h_mid = max(520, W // 3), max(152, H // 3)
        mid_pts = [(0, 0), (w_mid, 0), (w_mid, h_mid), (0, h_mid)]
        mid_im = src.transform(
            (w_mid, h_mid),
            Image.Transform.PERSPECTIVE,
            find_perspective_coeffs(mid_pts, corners),
            resample=Image.Resampling.BICUBIC,
        )
        # Edge-preserving 3x3 median blend removes 2013 JPEG chroma/mosquito blocks while keeping brush edges sharp
        med_im = mid_im.filter(ImageFilter.MedianFilter(3))
        clean_mid = (
            0.62 * np.asarray(mid_im, dtype=np.float32) + 0.38 * np.asarray(med_im, dtype=np.float32)
        ) / 255.0
        rgb = (
            np.asarray(
                Image.fromarray(np.clip(clean_mid * 255, 0, 255).astype(np.uint8), 'RGB').resize(
                    (W, H), Image.Resampling.LANCZOS
                ),
                dtype=np.float32,
            )
            / 255.0
        )

        # Smooth 2D illumination envelope removes under-eave top shadow & gently balances dark weathered left planks
        lum = 0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2]
        sh, sw = max(32, H // 4), max(32, W // 4)
        lum_s = (
            np.asarray(
                Image.fromarray(np.clip(lum * 255, 0, 255).astype(np.uint8), 'L').resize(
                    (sw, sh), Image.Resampling.BILINEAR
                ),
                dtype=np.float32,
            )
            / 255.0
        )
        bg_s = ndimage.percentile_filter(lum_s, percentile=88, size=(max(11, sh // 4), max(13, sw // 5)))
        bg_s = ndimage.gaussian_filter(bg_s, sigma=(sh * 0.10, sw * 0.10))
        bg_smooth = (
            np.asarray(
                Image.fromarray(np.clip(bg_s * 255, 0, 255).astype(np.uint8), 'L').resize(
                    (W, H), Image.Resampling.BICUBIC
                ),
                dtype=np.float32,
            )
            / 255.0
        )
        gain = np.clip(0.68 / np.maximum(bg_smooth, 0.24), 0.78, 1.92)
        delit = np.clip(rgb * gain[..., None], 0.0, 1.0)
        # Soften extreme dark red-brown cedar contrast slightly so black calligraphy strokes read with museum clarity
        dlum = 0.2126 * delit[..., 0] + 0.7152 * delit[..., 1] + 0.0722 * delit[..., 2]
        warm_cedar = np.clip((delit[..., 0] - delit[..., 1] - 0.035) * 5.0, 0.0, 1.0) * np.clip(
            (dlum - 0.14) / 0.18, 0.0, 1.0
        )
        aged_gesso_wood = np.array([0.56, 0.50, 0.43], dtype=np.float32)[None, None, :]
        delit = delit * (1.0 - 0.32 * warm_cedar[..., None]) + aged_gesso_wood * (0.32 * warm_cedar[..., None])
        dlum = 0.2126 * delit[..., 0] + 0.7152 * delit[..., 1] + 0.0722 * delit[..., 2]

        # Isolate authentic carved black-ink calligraphy (dark AND neutral chroma, strictly inside board face)
        dlum_s = (
            np.asarray(
                Image.fromarray(np.clip(dlum * 255, 0, 255).astype(np.uint8), 'L').resize(
                    (sw, sh), Image.Resampling.BILINEAR
                ),
                dtype=np.float32,
            )
            / 255.0
        )
        lbg_s = ndimage.gaussian_filter(
            ndimage.percentile_filter(dlum_s, percentile=86, size=(max(9, sh // 6), max(9, sw // 8))),
            sigma=(sh * 0.04, sw * 0.04),
        )
        local_bg = (
            np.asarray(
                Image.fromarray(np.clip(lbg_s * 255, 0, 255).astype(np.uint8), 'L').resize(
                    (W, H), Image.Resampling.BICUBIC
                ),
                dtype=np.float32,
            )
            / 255.0
        )
        neutral_dark = 1.0 - np.clip((delit[..., 0] - delit[..., 1] - 0.03) * 6.5, 0.0, 0.80)
        ink_raw = np.clip((local_bg - dlum) / np.maximum(local_bg * 0.75, 0.20), 0.0, 1.0) * neutral_dark
        inner_box = np.zeros((H, W), dtype=np.float32)
        inner_box[int(H * 0.05) : int(H * 0.81), int(W * 0.015) : int(W * 0.985)] = 1.0
        inner_box = ndimage.gaussian_filter(inner_box, sigma=6.0)
        stroke_mask = np.clip((ink_raw - 0.30) / 0.34, 0.0, 1.0) * inner_box
        # Remove tiny isolated <25px wood-pit specks from stroke_mask while preserving colophon characters
        s_bin = stroke_mask > 0.35
        lbl_s, n_s = ndimage.label(s_bin)
        if n_s > 0:
            sz_s = ndimage.sum(s_bin, lbl_s, range(1, n_s + 1))
            keep_s = np.isin(lbl_s, np.where(np.asarray(sz_s) >= 24)[0] + 1)
            stroke_mask = ndimage.gaussian_filter(stroke_mask * keep_s, sigma=1.1)

        # Gentle medium-scale clarity (never amplify fine JPEG noise!) + authentic vertical 5-plank wood micro-grain
        blur_med = ndimage.gaussian_filter(delit, sigma=(3.2, 3.2, 0.0))
        sharp = np.clip(delit + 0.28 * (delit - blur_med), 0.0, 1.0)

        ink_col = np.array([0.070, 0.067, 0.064], dtype=np.float32)[None, None, :]
        restored = sharp * (1.0 - 0.80 * stroke_mask[..., None]) + ink_col * (0.80 * stroke_mask[..., None])

        grain = wood_micro_grain(H, W, seed=1056 + 5 * 31, vertical=True, seams=False)
        restored = np.clip(restored * (0.91 + 0.18 * grain[..., None]), 0.0, 1.0)

        border = np.zeros((H, W), dtype=np.float32)
        bw = max(10, int(min(W, H) * 0.020))
        border[:bw, :] = 1.0
        border[-bw:, :] = 1.0
        border[:, :bw] = 1.0
        border[:, -bw:] = 1.0
        border_soft = ndimage.gaussian_filter(border, sigma=2.0)
        restored = np.clip(restored * (1.0 - 0.22 * border_soft[..., None]), 0.0, 1.0)

        bevel_stroke = ndimage.gaussian_filter(stroke_mask, sigma=2.6)
        carved_groove = 0.66 * stroke_mask + 0.34 * bevel_stroke
        height = normalize_height(0.55 - 0.38 * carved_groove + 0.13 * border_soft + 0.07 * (grain - 0.5))
        rough = np.clip(0.86 - 0.36 * stroke_mask + 0.06 * (grain - 0.5), 0.36, 0.96)
        metal = np.zeros((H, W), dtype=np.float32)
        return to_img(restored, 'RGB'), to_img(height, 'L'), to_img(rough, 'L'), to_img(metal, 'L')

    # 1. Remove uneven outdoor sunlight/eave shadows using fast 4x-downsampled upper brightness envelope.
    lum = 0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2]
    sh, sw = max(32, H // 4), max(32, W // 4)
    lum_s = np.asarray(
        Image.fromarray(np.clip(lum * 255, 0, 255).astype(np.uint8), 'L').resize((sw, sh), Image.Resampling.BILINEAR),
        dtype=np.float32,
    ) / 255.0
    bg_s = ndimage.percentile_filter(lum_s, percentile=85, size=(max(9, sh // 6), max(9, sw // 6)))
    bg_s = ndimage.gaussian_filter(bg_s, sigma=(sh * 0.08, sw * 0.08))
    bg_smooth = np.asarray(
        Image.fromarray(np.clip(bg_s * 255, 0, 255).astype(np.uint8), 'L').resize((W, H), Image.Resampling.BICUBIC),
        dtype=np.float32,
    ) / 255.0
    target_bg = 0.72 if style != 'shadow_heavy' else 0.70
    gain = np.clip(target_bg / np.maximum(bg_smooth, 0.16), 0.55, 2.8 if style == 'shadow_heavy' else 1.85)
    delit = np.clip(rgb * gain[..., None], 0.0, 1.0)

    # 2. Separate ink/stroke mask cleanly from weathered board ground & mineral-blue border.
    dlum = 0.2126 * delit[..., 0] + 0.7152 * delit[..., 1] + 0.0722 * delit[..., 2]
    dlum_s = np.asarray(
        Image.fromarray(np.clip(dlum * 255, 0, 255).astype(np.uint8), 'L').resize((sw, sh), Image.Resampling.BILINEAR),
        dtype=np.float32,
    ) / 255.0
    lbg_s = ndimage.gaussian_filter(
        ndimage.percentile_filter(dlum_s, percentile=82, size=(max(7, sh // 12), max(7, sw // 12))),
        sigma=(sh * 0.03, sw * 0.03),
    )
    local_bg = np.asarray(
        Image.fromarray(np.clip(lbg_s * 255, 0, 255).astype(np.uint8), 'L').resize((W, H), Image.Resampling.BICUBIC),
        dtype=np.float32,
    ) / 255.0
    stroke_delta = np.clip((local_bg - dlum) / np.maximum(local_bg * 0.72, 0.18), 0.0, 1.0)
    stroke_mask = np.clip((stroke_delta - 0.24) / 0.44, 0.0, 1.0)
    stroke_mask = ndimage.gaussian_filter(stroke_mask, sigma=0.7)

    # 3. Crisp edge-preserving sharpen + inject genuine high-res wood micro-grain.
    blur = ndimage.gaussian_filter(delit, sigma=(2.2, 2.2, 0.0))
    sharp = np.clip(delit + 0.45 * (delit - blur), 0.0, 1.0)

    b_excess = np.clip((sharp[..., 2] - 0.5 * (sharp[..., 0] + sharp[..., 1]) - 0.02) * 5.0, 0.0, 1.0)
    if style == 'blue_framed':
        blue_col = np.array([0.28, 0.36, 0.54], dtype=np.float32)[None, None, :]
        sharp = sharp * (1.0 - 0.28 * b_excess[..., None]) + blue_col * (0.28 * b_excess[..., None])

    ink_col = np.array([0.075, 0.072, 0.068], dtype=np.float32)[None, None, :]
    restored = sharp * (1.0 - 0.78 * stroke_mask[..., None]) + ink_col * (0.78 * stroke_mask[..., None])

    grain = wood_micro_grain(H, W, seed=1056 + idx * 31, vertical=(H > W))
    restored = np.clip(restored * (0.89 + 0.22 * grain[..., None]), 0.0, 1.0)

    border = np.zeros((H, W), dtype=np.float32)
    bw = max(10, int(min(W, H) * 0.022))
    border[:bw, :] = 1.0
    border[-bw:, :] = 1.0
    border[:, :bw] = 1.0
    border[:, -bw:] = 1.0
    border_soft = ndimage.gaussian_filter(border, sigma=2.0)
    restored = np.clip(restored * (1.0 - 0.28 * border_soft[..., None]), 0.0, 1.0)

    bevel_stroke = ndimage.gaussian_filter(stroke_mask, sigma=2.4)
    carved_groove = 0.65 * stroke_mask + 0.35 * bevel_stroke
    height = normalize_height(0.54 - 0.36 * carved_groove + 0.14 * border_soft + 0.07 * (grain - 0.5))
    rough = np.clip(0.86 - 0.36 * stroke_mask - 0.08 * b_excess + 0.06 * (grain - 0.5), 0.36, 0.96)
    metal = np.zeros((H, W), dtype=np.float32)
    return to_img(restored, 'RGB'), to_img(height, 'L'), to_img(rough, 'L'), to_img(metal, 'L')


def build_sign0_tianzhu_dizhou(W: int, H: int) -> tuple[Image.Image, Image.Image, Image.Image, Image.Image]:
    """Historically authentic 1F South 《天柱地軸》 (Ming Wanli 1575, Tian Hui) matching
    real pagoda photo 14_detail_2013_c.jpg (where crop is only 126x48 px):
    weathered pale stone-cream gesso board with horizontal cedar plank seams, aged micro-craquelure,
    bold carved Traditional black-ink Kaiti calligraphy (軸地柱天), and vertical Wanli colophons."""
    fp_main, fi_main = resolve_kaiti_font(prefer_black=True)
    fp_col, fi_col = resolve_kaiti_font(prefer_black=False)
    big_font = ImageFont.truetype(fp_main, 480, index=fi_main)
    small_font = ImageFont.truetype(fp_col, 50, index=fi_col)

    # 1. Main Traditional calligraphy mask: right-to-left 軸 地 柱 天 (matching 14_detail_2013_c.jpg proportions)
    mask_main = Image.new('L', (W, H), 0)
    for n, ch in enumerate('軸地柱天'):
        glyph = Image.new('L', (720, 720), 0)
        ImageDraw.Draw(glyph).text((360, 360), ch, 255, font=big_font, anchor='mm')
        glyph = glyph.crop(glyph.getbbox())
        gw = int(W * 0.166)
        gh = int(H * 0.65)
        glyph = glyph.resize((gw, gh), Image.Resampling.LANCZOS)
        glyph = glyph.filter(ImageFilter.MaxFilter(5))
        cx = int(W * (0.145 + 0.71 * (n + 0.5) / 4.0))
        cy = int(H * 0.50)
        mask_main.paste(glyph, (cx - gw // 2, cy - gh // 2))

    # 2. Historical Ming Wanli vertical black-ink colophons (matching 14_detail_2013_c.jpg layout)
    mask_col = Image.new('L', (W, H), 0)
    dc = ImageDraw.Draw(mask_col)
    for col_text, x_frac, y0_frac, dy_frac in [
        ('萬曆三年歲次乙亥', 0.934, 0.15, 0.090),
        ('應州田蕙敬書',     0.068, 0.24, 0.098),
    ]:
        for k, ch in enumerate(col_text):
            dc.text((int(W * x_frac), int(H * (y0_frac + k * dy_frac))), ch, 232, font=small_font, anchor='mm')

    stroke_raw = np.maximum(
        organic_chisel_warp(np.asarray(mask_main, dtype=np.float32) / 255.0, seed=1575, amp_px=1.5),
        np.asarray(mask_col, dtype=np.float32) / 255.0 * 0.84,
    )
    stroke = ndimage.gaussian_filter(stroke_raw, sigma=0.8)

    # 3. Weathered pale stone-cream gesso board calibrated to 14_detail_2013_c.jpg + plank seams & craquelure
    grain = wood_micro_grain(H, W, seed=1575, vertical=False, seams=False)
    craq, seams, plank_tint, seam_flake = plank_seams_and_craquelure(
        H, W, seed=1575, n_planks=4, vertical_planks=False
    )
    rng = np.random.default_rng(1575)
    patina = ndimage.gaussian_filter(rng.normal(0.5, 0.22, (H // 8, W // 8)).astype(np.float32), sigma=2.8)
    patina = (
        np.asarray(
            Image.fromarray(np.clip(patina * 255, 0, 255).astype(np.uint8), 'L').resize(
                (W, H), Image.Resampling.BICUBIC
            ),
            dtype=np.float32,
        )
        / 255.0
    )

    gesso_light = np.array([0.76, 0.725, 0.655], dtype=np.float32)[None, None, :]
    gesso_aged = np.array([0.62, 0.575, 0.505], dtype=np.float32)[None, None, :]
    under_wood = np.array([0.43, 0.365, 0.295], dtype=np.float32)[None, None, :]

    board = gesso_light * (1.0 - 0.46 * patina[..., None]) + gesso_aged * (0.46 * patina[..., None])
    board = np.clip(board + plank_tint[..., None] * 0.85, 0.0, 1.0)
    board *= 0.90 + 0.20 * grain[..., None]
    expose = np.clip(0.30 * craq + 0.46 * seams + 0.34 * seam_flake, 0.0, 0.82)
    board = board * (1.0 - expose[..., None]) + under_wood * expose[..., None]

    # Subtle top-eave weather stain & recessed dark perimeter frame shadow
    y_grad = np.linspace(1.0, 0.0, H, dtype=np.float32)[:, None]
    eave_stain = (y_grad ** 3.2) * (0.5 + 0.5 * patina)
    board *= 1.0 - 0.12 * eave_stain[..., None]

    border = np.zeros((H, W), dtype=np.float32)
    bw = max(12, int(min(W, H) * 0.028))
    border[:bw, :] = 1.0
    border[-bw:, :] = 1.0
    border[:, :bw] = 1.0
    border[:, -bw:] = 1.0
    border_soft = ndimage.gaussian_filter(border, sigma=2.4)
    trim_col = np.array([0.32, 0.28, 0.24], dtype=np.float32)[None, None, :]
    board = board * (1.0 - 0.48 * border_soft[..., None]) + trim_col * (0.48 * border_soft[..., None])

    # Carved antique black-ink brushwork with subtle gesso craquelure & seam wear
    ink_col = np.array([0.074, 0.070, 0.066], dtype=np.float32)[None, None, :]
    wear = np.clip(0.86 + 0.22 * patina - 0.22 * craq - 0.25 * seams, 0.68, 1.0)
    s_eff = stroke * wear
    rgb = np.clip(board * (1.0 - 0.90 * s_eff[..., None]) + ink_col * (0.90 * s_eff[..., None]), 0.0, 1.0)

    bevel = ndimage.gaussian_filter(stroke, sigma=2.6)
    height = normalize_height(
        0.55 - 0.36 * (0.65 * stroke + 0.35 * bevel) + 0.14 * border_soft + 0.06 * (grain - 0.5) - 0.07 * seams - 0.04 * craq
    )
    rough = np.clip(0.86 - 0.34 * s_eff + 0.06 * (grain - 0.5) + 0.05 * (craq + seams), 0.38, 0.96)
    metal = np.zeros((H, W), dtype=np.float32)
    to_img = lambda a, m: Image.fromarray(np.clip(np.round(a * 255), 0, 255).astype(np.uint8), mode=m)
    return to_img(rgb, 'RGB'), to_img(height, 'L'), to_img(rough, 'L'), to_img(metal, 'L')


def build_sign5_junjishengong(W: int, H: int) -> tuple[Image.Image, Image.Image, Image.Image, Image.Image]:
    """Historically authentic 5F South 《峻極神工》 (Ming Emperor Chengzu Yongle):
    weathered pale stone-cream 5-plank vertical wooden board with realistic vertical plank join
    weathering seams, aged lime-gesso micro-craquelure, faded azurite-blue trim & bold carved
    Traditional Kaiti brush calligraphy (工 神 極 峻) + historical Ming colophons."""
    fp_main, fi_main = resolve_kaiti_font(prefer_black=True)
    fp_col, fi_col = resolve_kaiti_font(prefer_black=False)
    big_font = ImageFont.truetype(fp_main, 480, index=fi_main)
    small_font = ImageFont.truetype(fp_col, 50, index=fi_col)

    # 1. Bold imperial RTL calligraphy: 工 神 極 峻
    mask_main = Image.new('L', (W, H), 0)
    for n, ch in enumerate('工神極峻'):
        glyph = Image.new('L', (720, 720), 0)
        ImageDraw.Draw(glyph).text((360, 360), ch, 255, font=big_font, anchor='mm')
        glyph = glyph.crop(glyph.getbbox())
        gw = int(W * (0.165 if ch != '工' else 0.172))
        gh = int(H * (0.64 if ch != '工' else 0.56))
        glyph = glyph.resize((gw, gh), Image.Resampling.LANCZOS)
        glyph = glyph.filter(ImageFilter.MaxFilter(7))
        cx = int(W * (0.155 + 0.69 * (n + 0.5) / 4.0))
        cy = int(H * 0.49)
        mask_main.paste(glyph, (cx - gw // 2, cy - gh // 2))

    # 2. Historical vertical Ming colophons (matching 12_detail_2013_a.jpg layout)
    mask_col = Image.new('L', (W, H), 0)
    dc = ImageDraw.Draw(mask_col)
    for col_text, x_frac, y0_frac, dy_frac in [
        ('大明永樂四年御題', 0.942, 0.16, 0.088),
        ('欽賜佛宮寺',       0.062, 0.25, 0.095),
    ]:
        for k, ch in enumerate(col_text):
            dc.text((int(W * x_frac), int(H * (y0_frac + k * dy_frac))), ch, 230, font=small_font, anchor='mm')

    stroke_raw = np.maximum(
        organic_chisel_warp(np.asarray(mask_main, dtype=np.float32) / 255.0, seed=1406, amp_px=1.5),
        np.asarray(mask_col, dtype=np.float32) / 255.0 * 0.82,
    )
    stroke = ndimage.gaussian_filter(stroke_raw, sigma=0.75)

    # 3. Authentic 5-plank vertical joined cedar board + micro-craquelure & eave-drip patina
    grain = wood_micro_grain(H, W, seed=1406, vertical=True, seams=False)
    craq, seams, plank_tint, seam_flake = plank_seams_and_craquelure(
        H, W, seed=1406, n_planks=5, vertical_planks=True
    )
    rng = np.random.default_rng(1406)
    patina = ndimage.gaussian_filter(rng.normal(0.5, 0.22, (H // 6, W // 6)).astype(np.float32), sigma=2.8)
    patina = (
        np.asarray(
            Image.fromarray(np.clip(patina * 255, 0, 255).astype(np.uint8), 'L').resize(
                (W, H), Image.Resampling.BICUBIC
            ),
            dtype=np.float32,
        )
        / 255.0
    )

    board_a = np.array([0.76, 0.728, 0.665], dtype=np.float32)[None, None, :]
    board_b = np.array([0.61, 0.565, 0.500], dtype=np.float32)[None, None, :]
    cedar_under = np.array([0.41, 0.335, 0.268], dtype=np.float32)[None, None, :]

    board = board_a * (1.0 - 0.46 * patina[..., None]) + board_b * (0.46 * patina[..., None])
    board = np.clip(board + plank_tint[..., None] * 0.95, 0.0, 1.0)
    board *= 0.90 + 0.20 * grain[..., None]

    # Blend 5-plank vertical join crevices, gentle cedar flaking near seams, and gesso micro-craquelure
    expose = np.clip(0.32 * craq + 0.54 * seams + 0.40 * seam_flake, 0.0, 0.85)
    board = board * (1.0 - expose[..., None]) + cedar_under * expose[..., None]

    # Top-eave shadow/rain-streak weathering matching 5F under-eave exposure
    y_grad = np.linspace(1.0, 0.0, H, dtype=np.float32)[:, None]
    board *= 1.0 - 0.13 * ((y_grad ** 2.8) * (0.45 + 0.55 * patina))[..., None]

    # Weathered azurite-blue inner perimeter border (matching the real 5F board!)
    border = np.zeros((H, W), dtype=np.float32)
    bw = max(14, int(min(W, H) * 0.032))
    border[:bw, :] = 1.0
    border[-int(bw * 1.4) :, :] = 1.0
    border[:, :bw] = 1.0
    border[:, -bw:] = 1.0
    border_soft = ndimage.gaussian_filter(border, sigma=2.5)
    blue_trim = np.array([0.31, 0.385, 0.535], dtype=np.float32)[None, None, :]
    board = board * (1.0 - 0.52 * border_soft[..., None]) + blue_trim * (0.52 * border_soft[..., None])

    # Carved black ink broken subtly across the 5 vertical plank seams & micro-craquelure
    ink_col = np.array([0.072, 0.068, 0.065], dtype=np.float32)[None, None, :]
    wear = np.clip(0.86 + 0.22 * patina - 0.24 * craq - 0.32 * seams, 0.64, 1.0)
    s_eff = stroke * wear
    rgb = np.clip(board * (1.0 - 0.90 * s_eff[..., None]) + ink_col * (0.90 * s_eff[..., None]), 0.0, 1.0)

    bevel = ndimage.gaussian_filter(stroke, sigma=2.5)
    height = normalize_height(
        0.56 - 0.36 * (0.65 * stroke + 0.35 * bevel) + 0.14 * border_soft + 0.06 * (grain - 0.5) - 0.10 * seams - 0.04 * craq
    )
    rough = np.clip(0.86 - 0.35 * s_eff + 0.06 * (grain - 0.5) + 0.06 * (seams + craq), 0.38, 0.96)
    metal = np.zeros((H, W), dtype=np.float32)
    to_img = lambda a, m: Image.fromarray(np.clip(np.round(a * 255), 0, 255).astype(np.uint8), mode=m)
    return to_img(rgb, 'RGB'), to_img(height, 'L'), to_img(rough, 'L'), to_img(metal, 'L')


def build_couplets() -> dict[str, Image.Image]:
    """Author museum-grade 2K (512x2048) carved 4F South pillar couplets (楹聯) on authentic
    weathered azurite-blue wood (#4B5F7A -> #3D5068) with crisp carved pale-gold-rimmed aged-ink
    Traditional Kaiti.ttc calligraphy matching 13_detail_2013_b.jpg:
      - Right pillar (上聯, couplet_r): 點嶮透雲霞西望雁門丹岫小
      - Left pillar  (下聯, couplet_l): 玲瓏侵碧漢南瞻龍首翠峰低
    Outputs basecolor (.png), carved chisel relief (_height.png), and roughness (_rough.png)."""
    fp, fi = resolve_kaiti_font(prefer_black=True)
    W, H = 512, 2048
    char_font = ImageFont.truetype(fp, 148, index=fi)
    to_img = lambda a, m: Image.fromarray(np.clip(np.round(a * 255), 0, 255).astype(np.uint8), mode=m)
    built = {}

    for seed_off, name, verse in [
        (1, 'couplet_r', '點嶮透雲霞西望雁門丹岫小'),
        (2, 'couplet_l', '玲瓏侵碧漢南瞻龍首翠峰低'),
    ]:
        mask = Image.new('L', (W, H), 0)
        n_ch = len(verse)
        y_top, y_bot = int(H * 0.058), int(H * 0.942)
        step = (y_bot - y_top) / n_ch
        for k, ch in enumerate(verse):
            glyph = Image.new('L', (260, 260), 0)
            ImageDraw.Draw(glyph).text((130, 130), ch, 255, font=char_font, anchor='mm')
            bbox = glyph.getbbox()
            if bbox:
                glyph = glyph.crop(bbox)
                max_w, max_h = int(W * 0.60), int(step * 0.82)
                scale = min(max_w / max(1, glyph.width), max_h / max(1, glyph.height))
                gw, gh = max(1, int(glyph.width * scale)), max(1, int(glyph.height * scale))
                glyph = glyph.resize((gw, gh), Image.Resampling.LANCZOS)
                glyph = glyph.filter(ImageFilter.MaxFilter(3))
                cy = int(y_top + (k + 0.5) * step)
                mask.paste(glyph, (W // 2 - gw // 2, cy - gh // 2))

        stroke_raw = organic_chisel_warp(np.asarray(mask, dtype=np.float32) / 255.0, seed=4096 + seed_off, amp_px=1.0)
        stroke = ndimage.gaussian_filter(stroke_raw, sigma=0.65)
        grain = wood_micro_grain(H, W, seed=4096 + seed_off * 17, vertical=True, seams=False)
        craq, _, _, _ = plank_seams_and_craquelure(H, W, seed=4200 + seed_off, n_planks=2, vertical_planks=True)
        rng = np.random.default_rng(4096 + seed_off * 17)
        patina = ndimage.gaussian_filter(rng.normal(0.5, 0.20, (H // 8, W // 8)).astype(np.float32), sigma=2.5)
        patina = (
            np.asarray(
                Image.fromarray(np.clip(patina * 255, 0, 255).astype(np.uint8), 'L').resize(
                    (W, H), Image.Resampling.BICUBIC
                ),
                dtype=np.float32,
            )
            / 255.0
        )

        # Authentic weathered azurite-blue wood (#4B5F7A -> #3D5068) matching 13_detail_2013_b.jpg
        azurite_hi = np.array([0x4B, 0x5F, 0x7A], dtype=np.float32)[None, None, :] / 255.0
        azurite_lo = np.array([0x3D, 0x50, 0x68], dtype=np.float32)[None, None, :] / 255.0
        chalk_bloom = np.array([0x63, 0x77, 0x92], dtype=np.float32)[None, None, :] / 255.0
        wood_under = np.array([0.32, 0.27, 0.23], dtype=np.float32)[None, None, :]

        y_grad = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None]
        grad_mix = np.clip(0.35 * y_grad + 0.65 * patina, 0.0, 1.0)
        board = azurite_hi * (1.0 - grad_mix[..., None]) + azurite_lo * grad_mix[..., None]
        # Subtle mineral-chalk sun bloom + wood grain + hairline craquelure revealing dark wood beneath
        bloom = np.clip((patina - 0.58) * 1.8, 0.0, 0.35)
        board = board * (1.0 - bloom[..., None]) + chalk_bloom * bloom[..., None]
        board *= 0.88 + 0.24 * grain[..., None]
        board = board * (1.0 - 0.24 * craq[..., None]) + wood_under * (0.24 * craq[..., None])

        # Carved pale-gold/aged-wood inner border line + dark outer rebate matching 13_detail_2013_b.jpg
        border_outer = np.zeros((H, W), dtype=np.float32)
        border_outer[:18, :] = 1.0
        border_outer[-18:, :] = 1.0
        border_outer[:, :18] = 1.0
        border_outer[:, -18:] = 1.0
        border_inner = np.zeros((H, W), dtype=np.float32)
        border_inner[24:30, 24:-24] = 1.0
        border_inner[-30:-24, 24:-24] = 1.0
        border_inner[24:-24, 24:30] = 1.0
        border_inner[24:-24, -30:-24] = 1.0
        outer_soft = ndimage.gaussian_filter(border_outer, sigma=2.0)
        inner_soft = ndimage.gaussian_filter(border_inner, sigma=1.2)

        pale_gold = np.array([0.74, 0.67, 0.50], dtype=np.float32)[None, None, :]
        board = board * (1.0 - 0.42 * outer_soft[..., None])
        board = board * (1.0 - 0.46 * inner_soft[..., None]) + pale_gold * (0.46 * inner_soft[..., None])

        # Crisp carved V-groove: subtle pale-gold chiseled bevel rim around deep aged-ink stroke core
        bevel = ndimage.gaussian_filter(stroke, sigma=2.1)
        chisel_rim = np.clip((bevel - stroke * 0.78) * 1.65, 0.0, 0.55)
        board = board * (1.0 - 0.45 * chisel_rim[..., None]) + pale_gold * (0.45 * chisel_rim[..., None])

        aged_ink = np.array([0.072, 0.078, 0.092], dtype=np.float32)[None, None, :]
        gold_trace = np.array([0.62, 0.55, 0.38], dtype=np.float32)[None, None, :]
        # Trace antique gilt patina flecks (~10%) inside deep aged-ink grooves
        gilt_fleck = np.clip((patina - 0.68) * 2.2, 0.0, 0.18) * (1.0 - craq)
        stroke_col = aged_ink * (1.0 - gilt_fleck[..., None]) + gold_trace * gilt_fleck[..., None]
        wear = np.clip(0.90 + 0.18 * patina - 0.16 * craq, 0.76, 1.0)
        s_eff = stroke * wear
        rgb = np.clip(board * (1.0 - 0.91 * s_eff[..., None]) + stroke_col * (0.91 * s_eff[..., None]), 0.0, 1.0)

        height = normalize_height(
            0.56 - 0.38 * (0.65 * stroke + 0.35 * bevel) + 0.12 * outer_soft + 0.05 * inner_soft + 0.06 * (grain - 0.5) - 0.04 * craq
        )
        rough = np.clip(0.84 - 0.34 * s_eff + 0.06 * (grain - 0.5) + 0.04 * craq, 0.38, 0.95)

        col_im = to_img(rgb, 'RGB')
        col_im.save(DEST / f'{name}.png', optimize=True)
        to_img(height, 'L').save(DEST / f'{name}_height.png', optimize=True)
        to_img(rough, 'L').save(DEST / f'{name}_rough.png', optimize=True)
        built[name] = col_im
        print(f'Built 2K azurite-blue carved {name} ({verse}) -> {W}x{H}', flush=True)
    return built


def main():
    DEST.mkdir(parents=True, exist_ok=True)
    QC_OUT.parent.mkdir(parents=True, exist_ok=True)
    proof = Image.new('RGB', (1780, 1320), '#1c1916')
    pdraw = ImageDraw.Draw(proof)

    labels = [
        'sign0 天柱地軸 (1F南·明萬曆白灰底墨書)',
        'sign1 天宮高聳 (2F南·實拍真跡)',
        'sign2 釋迦塔 (3F南·金明昌實拍+236字題記)',
        'sign3 峻極于天 (3F東南·實拍真跡)',
        'sign4 天下奇觀 (4F南·明武宗御題實拍)',
        'sign5 峻極神工 (5F南·明永樂實拍真跡)',
        'sign6 永鎮金城 (1F北·實拍真跡)',
        'sign7 中立不倚 (2F北·實拍真跡)',
        'sign8 浮圖寶剎 (山門·實拍真跡)',
        'sign9 法海慈運 (1F北門額·實拍真跡)',
        'sign10 鴈塔 (4F南左·實心陽刻墨色修復)',
        'sign11 金城 (4F南右·實心陽刻墨色修復)',
    ]

    for j, (w, h) in enumerate(ALL_DIMS):
        W, H = [round(t * 2240 / max(w, h)) for t in (w, h)]
        if j == 0:
            col, hgt, rgh, met = build_sign0_tianzhu_dizhou(W, H)
        else:
            fn, corners, style = PHOTO_SPECS[j]
            col, hgt, rgh, met = restore_photographed_plaque(j, fn, corners, style, W, H)

        col.save(DEST / f'sign{j}.png', optimize=True)
        hgt.save(DEST / f'sign{j}_height.png', optimize=True)
        rgh.save(DEST / f'sign{j}_rough.png', optimize=True)
        met.save(DEST / f'sign{j}_metal.png', optimize=True)
        print(f'Built {labels[j]} -> {W}x{H} (height extrema={hgt.getextrema()})', flush=True)

        # Layout on QC proof sheet
        thumb = col.copy()
        if j == 2:
            thumb.thumbnail((310, 560), Image.Resampling.LANCZOS)
            proof.paste(thumb, (1250, 40))
            pdraw.text((1250, 18), 'sign2 釋迦塔 (Real 1194 Jin)', fill=(255, 225, 140))
        elif j in (10, 11):
            thumb.thumbnail((140, 420), Image.Resampling.LANCZOS)
            ox = 1250 + (j - 10) * 165
            proof.paste(thumb, (ox, 660))
            pdraw.text((ox, 638), f'sign{j}', fill=(255, 225, 140))
        else:
            idx = j - (j > 2)
            thumb.thumbnail((580, 195), Image.Resampling.LANCZOS)
            col_i = idx % 2
            row_i = idx // 2
            ox = 24 + col_i * 605
            oy = 40 + row_i * 255
            proof.paste(thumb, (ox, oy))
            pdraw.text((ox, oy - 20), f'sign{j}', fill=(255, 225, 140))

    couplets = build_couplets()
    for k, cname in enumerate(('couplet_l', 'couplet_r')):
        ct = couplets[cname].copy()
        ct.thumbnail((90, 1180), Image.Resampling.LANCZOS)
        ox = 1585 + k * 95
        proof.paste(ct, (ox, 40))
        pdraw.text((ox, 18), cname, fill=(170, 215, 255))

    proof.save(QC_OUT)
    print(f'Saved V3 authentic plaques QC proof -> {QC_OUT}')


if __name__ == '__main__':
    main()
