"""Dressed stone podium and architectural context. The original web model and a separate film environment."""

from functools import lru_cache
from math import cos, pi, sin, tau
from random import Random

from .core import box, cylinder, face, lathe, loft, sphere
from .specs import COS, PODIUM
from .timber_frame import T, sector, slab

A = pi / 4


def terrace(s, rng):
    h = PODIUM['lower_square_height']
    H = PODIUM['total_podium_height']
    d = PODIUM['upper_oct_diameter'] * COS / 2
    w = PODIUM['lower_square_width'] / 2
    block = box(1, 1, 1, 0.017)
    kw = dict(group='site')
    s.add(box(2 * w - 0.28, 2 * w - 0.28, h - 0.04), 'stone', (0, 0, h / 2 - 0.02), name='下台', **kw)
    s.add(slab(d - 0.32, H - h - 0.11), 'stone', (0, 0, H - 0.11), name='月台', **kw)
    for i in range(8):
        rot = (0, 0, i * A)
        for k in range(8):
            width = (d - 0.18) * 2 * T
            count = 11 + k % 2
            step = width / count
            dz = (H - h - 0.18) / 8
            for j in range(count):
                x = step * (j - (count - 1) / 2)
                s.add(
                    block,
                    rng.choice(('ashlar', 'ashlar', 'stone')),
                    face(i, x, d - 0.183 + rng.uniform(-0.018, 0.018), h + (k + 0.5) * dz),
                    rot,
                    (step - 0.008, 0.406, dz - 0.006),
                    name='须弥座石',
                    **kw,
                )
        for j in range(3):
            z = H - 0.18 + 0.06 * j
            s.add(
                sector(d - 0.64, d + 0.015 + j * 0.047, 0.06),
                'ashlar',
                (0, 0, z + 0.06),
                rot,
                name='压顶石',
                **kw,
            )
        if i % 2:
            # Low carved curb to keep the open gallery visible.
            s.add(sector(d - 0.21, d + 0.026, 0.148), 'stone', (0, 0, H + 0.148), rot, name='台沿', **kw)
            for x in (-0.94, 0.94):
                s.add(
                    lathe([(0.18, 0), (0.16, 0.21), (0.19, 0.24), (0.13, 0.27), (0.04, 0.34)], 8),
                    'ashlar',
                    face(i, x * d * T, d - 0.09, H + 0.14),
                    name='石莲',
                    **kw,
                )
            continue
        # Pale raised kerb follows the terraced cross, breaking at each stair.
        for side in (-1, 1):
            for m in range(12):
                x = side * (7 + (w - 7) * (m + 0.5) / 12)
                s.add(
                    block,
                    'ashlar',
                    face(i, x, w - 0.115, h + 0.055),
                    rot,
                    ((w - 7) / 12 - 0.012, 0.28, 0.153),
                    name='台缘',
                    **kw,
                )
            s.add(
                block,
                'ashlar',
                face(i, side * 6.86, w + 1.9, h + 0.06),
                rot,
                (0.288, 3.8, 0.136),
                name='台缘',
                **kw,
            )
            s.add(
                block,
                'ashlar',
                face(i, side * 5.45, w + 3.68, h + 0.06),
                rot,
                (3.08, 0.28, 0.136),
                name='台缘',
                **kw,
            )
        for q in (-1, 1):
            for j in range(8):
                x = q * (3.63 + 0.4 * j)
                s.add(
                    block,
                    'stone' if j % 3 else 'ashlar',
                    face(i, x, w + 3.64, h - 0.134),
                    rot,
                    (0.392, 0.386, 0.298),
                    name='月台边石',
                    **kw,
                )
        for k in range(4):
            for j in range(36):
                s.add(
                    block,
                    'stone' if (j + k) % 5 else 'ashlar',
                    face(i, (j - 17.5) * w / 18, w - 0.085, (k + 0.5) * h / 4),
                    rot,
                    (w / 18 - 0.014, 0.193, h / 4 - 0.006),
                    name='砌石',
                    **kw,
                )
        s.add(box(14, 3.86, h, 0.06), 'stone', face(i, 0, w + 1.89, h / 2), rot, name='抱厦台', **kw)
        for start, end, z0, z1, width, n in [
            (w + 6.67, w + 3.78, 0, h, 7, 9),
            (d + 5.85, d - 0.02, h, H, 5.56, 17),
        ]:
            step = (start - end) / n
            for j in range(n):
                dz = (j + 1) * (z1 - z0) / n
                s.add(
                    block,
                    'ashlar',
                    face(i, 0, start - step * (j + 0.5), z0 + dz / 2),
                    rot,
                    (width, step - 0.003, dz),
                    name='踏跺',
                    **kw,
                )
            for x in (-width / 2, width / 2):
                s.beam(
                    face(i, x, start, z0 + 0.26),
                    face(i, x, end, z1 + 0.26),
                    0.31,
                    0.68,
                    'stone',
                    bevel=0.02,
                    name='垂带',
                    **kw,
                )
                for k in (0, 1):
                    s.add(
                        lathe([(0.23, 0), (0.20, 0.58), (0.23, 0.65), (0.15, 0.7), (0.09, 0.77)], 8),
                        'ashlar',
                        face(i, x, (start, end)[k], (z0, z1)[k]),
                        name='石柱',
                        **kw,
                    )
    s.add(slab(d, 0.13), 'ashlar', (0, 0, H), name='上台面', **kw)


def gate(s):
    """Axial timber gate. Terraced three-part roof as in plate 09."""
    kw = dict(group='site')
    y = -77
    for j in (-1, 1):
        for x in (3.6 * j, 10 * j):
            for v in (1.13, 1.34, 2.48):
                s.add(box(1.331, 1.381, 0.097, 0.016), 'ashlar', (x, y, v), name='石带', **kw)
            s.add(box(1.26, 1.28, 2.6, 0.048), 'stone', (x, y, 1.3), name='夹柱石', **kw)
            s.rod((x, y, 0), (x, y, 8.68 if abs(x) < 4 else 6.12), 0.38, 'lacquer', n=16, name='门柱', **kw)
            for side in (-1, 1):
                s.beam((x, y + side * 1.7, 0), (x, y, 4.5), 0.23, 0.23, 'timberGrey', name='斜撑', **kw)
        s.add(box(85, 0.72, 3.04), 'plaster', (53 * j, y, 1.52), name='围墙', **kw)
        s.add(box(85, 1.13, 0.29), 'tile', (53 * j, y, 3.14), name='墙瓦', **kw)
        s.add(box(0.6, 168, 3.15), 'plaster', (95 * j, 7, 1.575), name='围墙', **kw)
    s.add(box(190, 0.7, 3.11), 'plaster', (0, 91, 1.555), name='北墙', **kw)
    s.add(box(190, 1.05, 0.32), 'tile', (0, 91, 3.17), name='北墙压顶', **kw)
    for n in range(6):
        s.add(
            box(23.4, 4.9 - 0.69 * n, 0.147, 0.019),
            'stone',
            (0, y, 0.147 * (n + 0.5)),
            name='山门台阶',
            **kw,
        )
    for x in (-10.5, -3.6, 3.6, 10.5):
        s.beam(
            (x, y - 2.64, 0.15), (x, y - 0.35, 1.04), 0.45, 0.36, 'ashlar', bevel=0.035, name='垂带', **kw
        )
    for j in (0, -1, 1):
        c, w, h = (0, 9.82, 9.76) if not j else (j * 6.96, 8.03, 6.92)
        for z in (h - 2.53, h - 1.77, h - 0.44):
            s.add(box(w - 1.6, 0.49, 0.37, 0.027), 'elmRed', (c, y, z), name='门枋', **kw)
        s.add(box(w - 1.76, 0.53, 0.162, 0.012), 'timber', (c, y, h - 2.87), name='门楣下缘', **kw)
        if j == 0:
            s.add(box(w - 1.75, 0.344, 1.68), 'lacquer', (c, y, h - 2.155), name='门心', **kw)
            s.add(
                box(1, 1, 1),
                'sign8',
                (c, y - 0.281, h - 2.155),
                scale=(2.51, 0.128, 0.539),
                name='浮图宝刹',
                **kw,
            )
            for side in (-1, 1):
                s.add(
                    box(2.85, 0.21, 0.084, 0.013),
                    'elmLight',
                    (c, y - 0.281, h - 2.155 + side * 0.304),
                    name='门额边',
                    **kw,
                )
                s.add(
                    box(0.098, 0.21, 0.758, 0.012),
                    'elmLight',
                    (c + side * 1.36, y - 0.281, h - 2.155),
                    name='门额立边',
                    **kw,
                )
        else:
            s.add(box(w - 1.64, 0.42, 0.42, 0.022), 'elmRed', (c, y, h - 1.56), name='额枋', **kw)
        for dz in (1.35, 2.985):
            s.add(box(w - 1.49, 0.57, 0.223, 0.021), 'elmRed', (c, y, h - dz), name='山门深枋', **kw)
            s.add(
                box(w - 1.47, 0.636, 0.067, 0.012), 'timber', (c, y, h - dz - 0.11), name='山门边线', **kw
            )
        for dx in (-1, 1):
            s.add(
                box(0.142, 0.473, 1.395, 0.026),
                'timber',
                (c + dx * (w / 2 - 1.43), y, h - 2.154),
                name='额枋边带',
                **kw,
            )
        # The lattice above each gate lintel is an independent set of
        # rolled spreading brackets. Timber templates reuse the tower's
        # joinery machinery without counting the gate as another tower level.
        from .core import Scene
        from .dougong_54 import build_cluster, height
        from .specs import DOUGONG_TAXONOMY

        template = DOUGONG_TAXONOMY['D02']
        piece_set = build_cluster(Scene(s.detail), template)
        count = 6 if not j else 5
        scale = 1.017 if not j else 0.965
        zbase = h - 0.217 - height(template) * scale
        step = (w - 2.26) / (count - 1)
        for k in range(count):
            x = c + (k - (count - 1) / 2) * step
            if s.detail == 'film':
                # The rear purlin needs a return on the courtyard side of the gate.
                s.beam(
                    (x, y + 0.19, h - 0.52),
                    (x, y + 1.27, h - 0.492),
                    0.178,
                    0.194,
                    'timber',
                    bevel=0.012,
                    name='门檩后托',
                    **kw,
                )
                s.beam(
                    (x, y + 0.24, h - 1.359),
                    (x, y + 1.125, h - 0.565),
                    0.134,
                    0.139,
                    'elm',
                    bevel=0.012,
                    name='门檩斜撑',
                    **kw,
                )
                s.rod(
                    (x, y + 1.29, h - 0.163),
                    (x, y + 0.05, h + 0.474),
                    0.094,
                    'elm',
                    n=12,
                    name='门后椽',
                    **kw,
                )
            for part in piece_set:
                dx, dy, dz = part.pos
                s.add(
                    part.mesh,
                    part.mat,
                    (x + scale * dx, y + scale * dy, zbase + scale * dz),
                    part.rot,
                    tuple(scale * v for v in part.scale),
                    name='山门' + part.name,
                    **kw,
                )
            # Open herringbone returns with their own necks and seats.
            for tier in range(3):
                for q in (-1, 1):
                    if (q < 0 and not k) or (q > 0 and k == count - 1):
                        continue
                    offset = 0.245 + 0.473 * tier
                    z = zbase + 0.346 + 0.34 * tier
                    for n in range(2):
                        t = (0.32 if n == 0 else 0.49) * q * step
                        s.add(
                            box(0.203, 0.246, 0.121, 0.018),
                            'elmLight',
                            (x + t, y - offset, z + 0.147 * n),
                            name='山门散斗',
                            **kw,
                        )
                        s.beam(
                            (x + q * step * (0.15 + 0.17 * n), y - offset + 0.103, z - 0.11 + 0.147 * n),
                            (x + t, y - offset - 0.044, z + 0.147 * n),
                            0.19,
                            0.155,
                            'elm',
                            bevel=0.013,
                            name='山门斜栱',
                            **kw,
                        )
        for tier in range(3):
            s.add(
                box(w - 1.33, 0.227, 0.161, 0.01),
                'timber',
                (c, y + 0.256, zbase + 0.339 + 0.34 * tier),
                name='门头枋',
                **kw,
            )
        for n in range(40):
            x = c + (n - 19.5) * (w - 0.18) / 40
            lift = 0.32 * (2 * (x - c) / w) ** 6
            s.rod(
                (x, y - 1.85, h - 0.248 + lift),
                (x, y + 0.27, h + 0.391 + lift),
                0.079,
                'elm',
                n=9,
                name='山门椽',
                **kw,
            )
            s.beam(
                (x, y - 2.094, h - 0.125 + lift),
                (x, y - 1.31, h + 0.069 + lift),
                0.105,
                0.121,
                'timber',
                bevel=0.006,
                name='门飞椽',
                **kw,
            )
        for side in (-1, 1):
            s.add(box(w - 1.04, 0.3, 0.27), 'elmRed', (c, y + 1.28 * side, h - 0.29), name='门檩', **kw)
            for off in (-0.5, 0.5):
                foot = c + off * (w - 0.18)
                s.add(
                    cylinder(0.168, 0.44, 7, 0.078),
                    'tileDark',
                    (foot, y + side * 1.81, h + 0.61),
                    name='门脊兽',
                    **kw,
                )
                s.add(
                    sphere(0.14, 0.17, 0.1, 10, 6),
                    'tileDark',
                    (foot, y + side * 1.885, h + 0.854),
                    name='门脊首',
                    **kw,
                )
                s.beam(
                    (foot, y, h + 1.16),
                    (foot, y + side * 1.82, h + 0.63),
                    0.21,
                    0.22,
                    'tileDark',
                    name='山脊',
                    **kw,
                )
        for side in (-1, 1):
            for k in range(32):
                f = -1 + (k + 0.5) / 16
                z = h + 0.33 * f**6
                x = c + w * f / 2
                for b in (0, 1):
                    s.beam(
                        (x, y + b * side, z + 0.97 - 0.64 * b),
                        (x, y + (b + 1) * side, z + 0.33 - 0.33 * b),
                        w / 32 + 0.02,
                        0.16,
                        'tile',
                        name='门瓦',
                        **kw,
                    )
                    s.rod(
                        (x, y + b * side, z + 1.08 - 0.64 * b),
                        (x, y + (b + 1) * side, z + 0.44 - 0.33 * b),
                        0.081,
                        'tileLight',
                        n=7,
                        name='门筒瓦',
                        **kw,
                    )
        s.add(box(w, 0.29, 0.31, 0.018), 'tileDark', (c, y, h + 1.19), name='门脊', **kw)
        for side in (-1, 1):
            s.add(
                lathe([(0.225, 0), (0.161, 0.17), (0.25, 0.45), (0.086, 0.59)], 10),
                'tileDark',
                (c + side * (w / 2 - 0.29), y, h + 1.33),
                name='鸱尾',
                **kw,
            )
            for k in range(4):
                u = c + side * (w / 2 - 0.09 - k * 0.16)
                s.add(
                    cylinder(0.074, 0.22 + 0.065 * k, 7, 0.054),
                    'tileDark',
                    (u, y, h + 1.45 + 0.028 * k),
                    name='山门脊饰',
                    **kw,
                )
        for t in range(27):
            x = c + (0.5 - (t + 0.5) / 27) * w
            s.add(
                cylinder(0.105, 0.102, 10),
                'tileLight',
                (x, y - 2.02, h + 0.096 + 0.33 * ((x - c) * 2 / w) ** 6),
                (pi / 2, 0, 0),
                name='门瓦当',
                **kw,
            )


@lru_cache(None)
def spray(variation, film):
    """An irregular, lobed cypress spray with a split, fringed outline."""
    rng = Random(213 + variation)
    n = 32 if film else 17
    rings = []
    rays = [
        (cos(tau * i / n), sin(tau * i / n), rng.uniform(0.66, 1.25), rng.uniform(-0.29, 0.35))
        for i in range(n)
    ]
    for f, h in ((0.16, -0.62), (1, 0), (0.74, 0.47), (0.13, 0.85)):
        rings.append([(x * r * f, y * r * f, h + k * f) for x, y, r, k in rays])
    # Tiny central flat at each pole.
    for k, h in ((0, -0.62), (-1, 0.85)):
        rings[k] = [(0.13 * x, 0.13 * y, h) for x, y, _, _ in rays]
    return loft(rings)


def tree(s, rng, x, y, H):
    """Irregular leaning trunk, ascending boughs and flattened cypress sprays."""
    kw = dict(group='tree')
    p = (x, y, 0)
    phase = rng.uniform(0, tau)
    for j in range(8):
        q = (p[0] + rng.uniform(-0.061, 0.055) * H, p[1] + rng.uniform(-0.036, 0.052) * H, H * (j + 1) / 8)
        s.rod(
            p, q, H * (0.044 - 0.0048 * j), 'bark', 9, r2=H * (0.044 - 0.0048 * (j + 1)), name='柏干', **kw
        )
        p = q
        if j < 2:
            continue
        for k in range(4):
            a = phase + 2.399 * (4 * j + k)
            r = H * (0.31 - 0.026 * j) * rng.uniform(0.62, 1.12)
            t = (p[0] + cos(a) * r, p[1] + sin(a) * r, p[2] + r * rng.uniform(-0.23, 0.56))
            s.rod(p, t, r * 0.064, 'bark', 6, r2=r * 0.019, name='柏枝', **kw)
            for m in range(6 if s.detail == 'web' else 18):
                b = a + rng.uniform(-1.8, 1.8)
                r2 = r * rng.uniform(0.07, 0.47)
                u = t[0] + cos(b) * r2, t[1] + sin(b) * r2, t[2] + rng.uniform(0.01, 0.19) * r
                s.rod(t, u, r * 0.019, 'bark', 5, r2=r * 0.006, name='梢', **kw)
                s.add(
                    spray(m % 4, s.detail == 'film'),
                    rng.choice(['pine', 'pine', 'green']),
                    u,
                    (0, rng.uniform(-0.6, -0.08), b),
                    (r * 0.526, r * 0.322, r * 0.269),
                    name='柏叶',
                    **kw,
                )


def precinct(s, rng):
    # Outlying roofs and shaded halls give architectural scale to the court.
    kw = dict(group='site')
    for i, x, d, w in [
        (4, 0, 60, 34),
        (4, -37, 63, 19),
        (4, 37, 63, 19),
        (2, 12, 60, 26),
        (6, -10, 62, 26),
        (6, 29, 64, 17),
        (2, -33, 64, 16),
    ]:
        a = i * A
        if s.detail == 'film':
            from .cinema_site import hall_trim

            hall_trim(s, i, x, d, w)

        def place(dx, dy, z):
            return face(i, x + dx, d + dy, z)

        s.add(box(w, 10, 4.3), 'plaster', place(0, 0, 2.2), (0, 0, a), name='配殿', **kw)
        s.add(box(w + 4, 14, 0.54), 'stone', place(0, 0, 0.27), (0, 0, a), name='殿基', **kw)
        for j in range(11):
            u = w * (j / 10 - 0.5)
            s.add(cylinder(0.19, 4.13, 9), 'elmRed', place(u, -6, 2.54), (0, 0, a), name='檐柱', **kw)
            if j < 10:
                s.add(
                    box(w / 12, 0.28, 3.27),
                    'timberDark',
                    place(u + w / 20, -5, 2.06),
                    (0, 0, a),
                    name='门板',
                    **kw,
                )
        for side in (-1, 1):
            for j in range(42):
                t = (j + 0.5) / 42 - 0.5
                u = (w + 3) * t
                rise = 0.49 * (t * 2) ** 6
                for k in (0, 1):
                    s.beam(
                        place(u, side * 3.65 * k, 7.21 + rise - 1.85 * k),
                        place(u, side * 3.65 * (k + 1), 5.36 + rise - 0.85 * k),
                        (w + 3) / 42 + 0.07,
                        0.232,
                        'tile',
                        name='殿瓦',
                        **kw,
                    )
        s.add(box(w + 4, 0.49, 0.56), 'tileDark', place(0, 0, 7.38), (0, 0, a), name='殿脊', **kw)
    if s.detail == 'film':
        # Major and minor halls have their own eave-local UVs. Suppress the
        # entire legacy tree and shrub section, including juniper sprays.
        approach(s)
        return
    for k in range(490):
        theta = rng.uniform(0, tau)
        r = rng.uniform(100, 173)
        x, y = r * cos(theta), r * sin(theta)
        h = rng.uniform(3.6, 9.8)
        s.add(cylinder(0.23, h * 0.58, 6, 0.13), 'bark', (x, y, h * 0.29), group='tree', name='林带')
        for j in range(4):
            s.add(
                spray(j, False),
                rng.choice(['pine', 'green']),
                (x + rng.uniform(-0.08, 0.08) * h, y + rng.uniform(-0.08, 0.08) * h, h * (0.49 + 0.11 * j)),
                (0, rng.uniform(-0.24, 0.24), theta + j),
                (h * (0.32 - 0.043 * j), h * (0.287 - 0.046 * j), h * 0.328),
                group='tree',
                name='树冠',
            )
    # Low stands of trimmed junipers flank the path as wind breaks.
    for side in (-1, 1):
        for n in range(9):
            s.add(
                cylinder(0.73, 0.42, 10, 0.81),
                'stone',
                (side * 12.0, -35.0 - n * 4.4, 0.209),
                name='树池',
                **kw,
            )
            for j in range(3):
                s.add(
                    spray(j, False),
                    'green',
                    (side * 12.0, -35.0 - n * 4.4, 0.49 + j * 0.19),
                    (0, 0, j + 0.2 * n),
                    (0.68, 0.63, 0.41),
                    name='桧柏',
                    group='tree',
                )
    approach(s)


def approach(s):
    kw = dict(group='site')
    for x in (-5.0, 5.0):
        s.add(box(0.41, 47, 0.046), 'ashlar', (x, -52, 0.001), name='甬道边', **kw)
    for j in range(57):
        s.add(box(9.57, 0.803, 0.045), 'walk', (0, -29.9 - j * 0.814, -0.004), name='甬道', **kw)


def landscape(s, rng):
    # Smooth, multi-contour distant Hengshan foothills with organic apron into the Shanxi plain.
    for k, r in enumerate((460, 640, 860)):
        rings = []
        steps = 256
        for j in range(steps):
            a = tau * j / steps
            h = r * (
                0.024
                + 0.017 * k
                + 0.012 * sin(a * 3 + 0.7 * k)
                + 0.0085 * cos(a * 5 + 1.9 * k)
                + 0.0055 * sin(a * 9 + 0.4 * k)
                + 0.0030 * cos(a * 17 + 2.3 * k)
                + 0.0014 * sin(a * 29 + 1.1 * k)
            )
            h = max(3.5, h)
            dr = 48.0 * sin(a * 3 + 1.2 * k) + 28.0 * cos(a * 7 + 0.5 * k) + 16.0 * sin(a * 13 + 2.1 * k)
            rings.append(
                [
                    (d * cos(a), d * sin(a), z)
                    for d, z in (
                        (r - 185 + dr, -0.35),
                        (r - 115 + 0.72 * dr, 0.08 * h),
                        (r - 52 + 0.40 * dr, 0.46 * h),
                        (r + 0.18 * dr, h),
                        (r + 68, 0.56 * h),
                        (r + 145, -1.5),
                    )
                ]
            )
        s.add(loft(rings, True), 'mountain', group='landscape', name='恒山')
    swifts(s, rng)


def swifts(s, rng):
    for j in range(23):
        a = 2.39996 * j
        r = rng.uniform(16, 26)
        # Thin, recurved solid wings surround a tapered body with a fork tail.
        p = (r * cos(a), r * sin(a), rng.uniform(26, 54))
        kw = dict(level=0, group='swift', bird=j, name='麻燕')

        def f(x, y, z):
            return (p[0] + x * cos(a) - y * sin(a), p[1] + x * sin(a) + y * cos(a), p[2] + z)

        s.add(sphere(0.036, 0.095, 0.032, 7, 4), 'ink', p, (0, 0, a), **kw)
        for side in (-1, 1):
            s.add(
                loft(
                    [
                        [
                            (x * side * cos(a) - v * sin(a), x * side * sin(a) + v * cos(a), z + t)
                            for v, t in ((y - w, 0), (y, -0.006), (y + w, 0), (y, 0.007))
                        ]
                        for x, y, z, w in (
                            (0.012, 0, 0, 0.048),
                            (0.106, 0.042, 0.047, 0.033),
                            (0.235, -0.08, 0.01, 0.002),
                        )
                    ]
                ),
                'ink',
                p,
                **kw,
            )
            s.rod(f(0, -0.058, 0), f(side * 0.049, -0.163, 0.006), 0.017, 'ink', n=5, r2=0.002, **kw)


def build(s):
    if s.detail == 'film':
        from . import cinema_site

        cinema_site.build(s, terrace, gate, precinct, swifts)
        for it in s.instances:
            if it.name in {'围墙', '北墙', '配殿'}:
                it.meta.update(texture='red_wall_weathered', subdivide=5)
            elif it.name in {'山门深枋', '门头枋'}:
                it.meta['texture'] = 'polychrome_beam'
            elif it.name in {'殿瓦', '墙瓦', '北墙压顶', '门瓦'}:
                it.meta.update(texture='roof_tiles_snow', subdivide=2 if it.name == '殿瓦' else 4)
            elif it.name in {'甬道'}:
                it.meta.update(texture='courtyard_bluestone_snow', subdivide=2)
            elif it.name in {'殿基', '裙墙', '砌石'}:
                it.meta.update(texture='shanxi_grey_brick', subdivide=2)
            elif it.name in {
                '踏跺',
                '须弥座石',
                '台缘',
                '山门台阶',
                '上台面',
                '石香炉',
                '垂带',
                '台沿',
                '压顶石',
                '石柱',
            }:
                it.meta['subdivide'] = 3
        return
    rng = Random(1056)
    s.add(box(1160, 1160, 0.18), 'paving', (0, 0, -0.09), group='site', name='院地')
    terrace(s, rng)
    gate(s)
    for x, y, h in [
        (-18, -31, 10.7),
        (21, -33, 8.4),
        (-32, -13, 10.1),
        (31, 16, 8.3),
        (37, -17, 12.2),
        (-34, 17, 8.1),
        (-19, 32, 9.9),
        (17, 34, 11.3),
        (49, -44, 11.3),
        (-44, -51, 9.6),
        (-55, 8, 7.3),
        (51, 33, 11.2),
    ]:
        tree(s, rng, x, y, h)
    precinct(s, rng)
    landscape(s, rng)
