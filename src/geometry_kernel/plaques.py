"""Hanging boards. Horizontal inscriptions read right to left facing the facade."""

from functools import lru_cache
from math import cos, pi, sin

from .core import box, cylinder, face, loft
from .specs import EAVES, STORIES

# face, band, spec key, width, height
BOARDS = [
    (0, 0, 'plaque_south', 4.12, 1.14),
    (0, 2, 'plaque_south', 3.62, 1.19),
    (0, 3, 'plaque_south', 1.48, 2.62),
    (1, 3, 'plaque_se', 3.33, 1.08),
    (0, 4, 'plaque_south', 3.44, 1.21),
    (0, 5, 'plaque_south', 3.39, 0.99),
    (4, 0, 'plaque_north', 4.12, 1.14),
    (4, 2, 'plaque_north', 3.6, 1.19),
]


EXTRA = ['浮图宝刹', '法海慈运', '雁塔', '金城']


@lru_cache(None)
def _cloud_apron(w, h):
    """Watertight lofted Liao/Jin 7-lobe scalloped cloud-scroll apron & rim trim."""
    n = 56
    span = w + 0.08
    body_rings = []
    trim_rings = []
    z_top = -h / 2 + 0.016
    for k in range(n + 1):
        u = 2 * k / n - 1
        x = u * span / 2
        env = 0.085 + 0.125 * max(0.0, 1.0 - u * u) ** 0.85
        lobe = 0.046 * (abs(cos(3.5 * pi * u)) ** 0.72)
        z_bot = -h / 2 - (env + lobe)
        body_rings.append(
            [
                (x, -0.056, z_top),
                (x, 0.056, z_top),
                (x, 0.056, z_bot),
                (x, -0.056, z_bot),
            ]
        )
        trim_rings.append(
            [
                (x, -0.066, z_bot + 0.016),
                (x, 0.062, z_bot + 0.016),
                (x, 0.062, z_bot - 0.026),
                (x, -0.066, z_bot - 0.026),
            ]
        )
    return loft(body_rings), loft(trim_rings)


def text(idx):
    if idx >= 8:
        return EXTRA[idx - 8]
    _, band, key, _, _ = BOARDS[idx]
    return STORIES[EAVES[band]['level'] - 1][key].split()[0]


def build(s):
    for j, (i, band, key, w, h) in enumerate(BOARDS):
        e = EAVES[band]
        a = i * pi / 4
        tilt = 0.286 if j == 2 else 0.176
        z = e['seat'] - h / 2 - (0.74 if band == 0 else 0.35)
        d = e['bearing'] + 0.27
        kw = dict(group='plaque', level=e['level'], board=j)
        pt = lambda x, v: face(i, x, d + v * sin(tilt), z + v * cos(tilt))
        s.add(box(1, 1, 1), 'sign' + str(j), pt(0, 0), (tilt, 0, a), (w, 0.094, h), name=text(j), **kw)
        s.anchors['sign' + str(j)] = pt(0, 0)
        if j == 2:
            # Continuous watertight lofted Liao/Jin scalloped cloud-scroll apron trimmed in blue & lime (13_detail_2013_b).
            apron_body, apron_trim = _cloud_apron(w, h)
            s.add(apron_body, 'blue', pt(0, 0), (tilt, 0, a), name='如意裙边', **kw)
            s.add(apron_trim, 'lime', pt(0, 0), (tilt, 0, a), name='垂珠', **kw)
        if j == 4:
            for hand in (-1, 1):
                idx = 10 if hand < 0 else 11
                s.add(
                    box(1, 1, 1),
                    'sign' + str(idx),
                    pt(hand * (w / 2 + 0.37), 0),
                    (tilt, 0, a),
                    (0.426, 0.095, h),
                    name=text(idx),
                    **kw,
                )
                # Recessed rear tie bar behind plaque backs (offset -0.095m so it NEVER pierces 鴈/金 front face!)
                pt_rear = lambda x, v: face(
                    i, x, d - 0.095 * cos(tilt) + v * sin(tilt), z + 0.095 * sin(tilt) + v * cos(tilt)
                )
                s.beam(
                    pt_rear(hand * w * 0.37, h * 0.34),
                    pt_rear(hand * (w / 2 + 0.37), h * 0.34),
                    0.075,
                    0.055,
                    'elm',
                    name='背枋',
                    **kw,
                )
            # Authentic carved azurite-blue wooden pillar couplets (楹聯) proud of 4F doorway 抱框 & 槅扇横抹 (+0.078m)
            if s.detail == 'film':
                st4 = STORIES[6]  # 4F_visible
                d_col = st4['outer_diameter_m'] * cos(pi / 8) / 2.0
                col_x = 0.78
                d_cp = d_col + 0.115
                cz = st4['z_base_m'] + 1.92
                cp_w, cp_h = 0.28, 1.66
                for hand, cname in ((-1, 'couplet_l'), (1, 'couplet_r')):
                    cp = face(i, hand * col_x, d_cp, cz)
                    s.add(
                        box(1, 1, 1),
                        cname,
                        cp,
                        (0.0, 0, a),
                        (cp_w, 0.064, cp_h),
                        name='楹联',
                        **kw,
                    )
                    # Rear mounting cleat into 4F doorway stile/wall (guarantees 0mm structural contact)
                    s.add(
                        box(0.18, 0.28, 0.16),
                        'timberDark',
                        face(i, hand * col_x, d_col + 0.01, cz),
                        (0.0, 0, a),
                        name='联托',
                        **kw,
                    )
                    for side in (-1, 1):
                        s.add(
                            box(0.032, 0.084, cp_h + 0.056, 0.006),
                            'timberDark',
                            face(i, hand * col_x + side * (cp_w / 2 + 0.012), d_cp, cz),
                            (0.0, 0, a),
                            name='联框',
                            **kw,
                        )
                        s.add(
                            box(cp_w + 0.056, 0.084, 0.032, 0.006),
                            'timberDark',
                            face(i, hand * col_x, d_cp, cz + side * (cp_h / 2 + 0.012)),
                            (0.0, 0, a),
                            name='联框',
                            **kw,
                        )
        for q in (-1, 1):
            x = q * w * 0.39
            for hand in (-1, 1):
                v = hand * (h / 2 - 0.049)
                pos = face(
                    i,
                    q * (w / 2 - 0.042),
                    d + v * sin(tilt) + 0.058 * cos(tilt),
                    z + v * cos(tilt) - 0.058 * sin(tilt),
                )
                s.add(
                    cylinder(0.028, 0.026, 8, 0.016),
                    'bronze',
                    pos,
                    (tilt + pi / 2, 0, a),
                    name='额钉',
                    **kw,
                )
            s.beam(
                pt(x, h * 0.47),
                face(i, x, e['bearing'], e['seat'] + 0.097),
                0.074,
                0.073,
                'timberDark',
                name='悬木',
                **kw,
            )
            # Stepped carved outer frame + recessed mineral-blue/lacquer inner bezel
            s.add(
                box(0.088, 0.172, h + 0.13, 0.014), 'timberDark', pt(q * (w / 2 + 0.02), 0), (tilt, 0, a), name='边框', **kw
            )
            if not (j == 2 and q == -1):
                s.add(
                    box(w + 0.22, 0.172, 0.084, 0.014), 'timberDark', pt(0, q * (h / 2 + 0.02)), (tilt, 0, a), name='横框', **kw
                )
            if s.detail == 'film':
                bezel_mat = 'blue' if j in (2, 4, 5, 8) else 'elm'
                s.add(
                    box(0.042, 0.132, h + 0.02, 0.006), bezel_mat, pt(q * (w / 2 - 0.03), 0), (tilt, 0, a), name='内框', **kw
                )
                if not (j == 2 and q == -1):
                    s.add(
                        box(w + 0.04, 0.132, 0.042, 0.006), bezel_mat, pt(0, q * (h / 2 - 0.03)), (tilt, 0, a), name='内横框', **kw
                    )
    d = STORIES[0]['outer_diameter_m'] / 2 * cos(pi / 8)
    s.add(
        box(1, 1, 1),
        'sign9',
        (0, d + 0.351, 8.51),
        (0.054, 0, pi),
        (2.27, 0.116, 0.556),
        name=text(9),
        level=1,
        group='plaque',
        board=9,
    )
    for side in (-1, 1):
        s.add(
            box(0.173, 0.837, 3.82, 0.014),
            'timberDark',
            (side * 1.055, d - 0.009, 6.315),
            name='北门抱框',
            level=1,
            group='wall',
        )
        s.add(
            box(0.11, 0.864, 0.462, 0.01),
            'elmRed',
            (side * 0.959, d - 0.009, 4.63),
            name='门枕',
            level=1,
            group='wall',
        )
    s.add(
        box(2.618, 0.515, 0.155, 0.02), 'elmRed', (0, d + 0.176, 8.823), name='匾座', level=1, group='wall'
    )
