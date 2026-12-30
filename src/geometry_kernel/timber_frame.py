"""Tube-in-tube timber frame, seated bracket assemblies and concealed floors."""

from functools import lru_cache
from math import cos, hypot, pi, sin, tan

from .core import box, cylinder, face, lathe, loft
from .specs import CATALOG, COS, EAVES, SPEC, STORIES

T = tan(pi / 8)
A = pi / 4
MODULE = SPEC['cai_fen_module_mm']
TYPES = {(p['level'], p['zone'], p['role']): p for p in CATALOG}


def apothem(st, kind='outer'):
    return st[kind + '_diameter_m'] * COS / 2


@lru_cache(None)
def slab(d, h):
    return lathe([(d / COS, -h), (d / COS, 0)], 8, pi / 8)


@lru_cache(None)
def sector(d0, d1, h):
    return loft(
        [[(-d0 * T, -d0, z), (-d1 * T, -d1, z), (d1 * T, -d1, z), (d0 * T, -d0, z)] for z in (-h, 0)]
    )


def belt(s, i, d, z, w, h, mat, level, name, group='frame'):
    s.add(
        sector(d - w / 2, d + w / 2, h),
        mat,
        (0, 0, z + h / 2),
        (0, 0, i * A),
        level=level,
        group=group,
        name=name,
    )


def column_size(level, zone):
    r = (level - 1) / 8
    d = (1 - r) * MODULE['column_dia_1f_outer'] + r * MODULE['column_dia_5f_outer']
    if zone == 'inner':
        d += MODULE['column_dia_1f_inner'] - MODULE['column_dia_1f_outer']
    return d / 2000


@lru_cache(None)
def pillar_mesh(r, detail):
    return lathe(
        [
            (r * 0.91, 0),
            (r, 0.012),
            (r * 1.012, 0.24),
            (r * 0.991, 0.78),
            (r * 0.973, 0.966),
            (r * 0.92, 1),
        ],
        24 if detail == 'web' else 52,
    )


@lru_cache(None)
def scroll(side, film):
    """A curled tendril with a tapered tail in low relief, mirrored in each bay."""
    n = 44 if film else 24
    rings = []
    for k in range(n + 1):
        t = k / n
        a = -pi * 0.31 + t * pi * 2.12
        r = 1.04 - 0.912 * t
        u, v = 0.178 + 0.136 * r * cos(a), 0.11 * r * sin(a)
        w = 0.016 * (0.8 + 0.63 * sin(t * pi))
        rings.append(
            [
                (side * (u + w * cos(a)), 0, v + w * sin(a)),
                (side * u, -0.01, v),
                (side * (u - w * cos(a)), 0, v - w * sin(a)),
                (side * u, 0.009, v),
            ]
        )
    return loft(rings)


@lru_cache(None)
def leaf():
    return loft(
        [
            [(x, 0, z + h), (x, -0.009, z), (x, 0, z - h), (x, 0.009, z)]
            for x, z, h in [
                (-1, -0.48, 0.018),
                (-0.53, 0.16, 0.49),
                (0.04, 0.35, 0.61),
                (0.69, 0.19, 0.4),
                (1, 0.47, 0.018),
            ]
        ]
    )


def assemble_ring(s, level, zone, seat):
    from .dougong_54 import build_cluster, height, reach

    st = STORIES[level - 1]
    inner, hidden = zone == 'inner', level % 2 == 0
    d = apothem(st, 'outer' if zone == 'balcony' else zone)
    base = st['z_base_m']
    radius = column_size(level, zone)
    types = {k: p for (l, z, k), p in TYPES.items() if l == level and z == zone}
    rise = 0.032 if inner or hidden else (0.048 if zone == 'veranda' else 0.071)
    # A level header, local raised corner pads and fitted packing under infill seats.
    header = seat - max(height(p) for p in types.values()) - 0.02
    cap_z = header - 0.175
    assert cap_z > base + 0.38, (level, zone, base, cap_z)
    lean = 0.009 * (cap_z - base)
    hd = d - lean
    material = 'timberGrey' if zone == 'veranda' else 'timberDark' if inner or hidden else 'lacquer'
    kw = dict(level=level, group='frame')
    for i in range(8):
        belt(s, i, hd, cap_z + 0.0875, 0.47, 0.175, 'timber', level, '普拍枋')
        belt(s, i, hd, cap_z - 0.172, 0.32, 0.345, 'timberDark' if inner else 'elmRed', level, '阑额')
        if not inner and not hidden:
            # Raised four-facet bosses stud the outer face of the lintel.
            for j in range(-3, 4):
                s.add(
                    cylinder(0.058, 0.042, 4, 0.002),
                    'iron',
                    face(i, j * hd * T / 3.7, hd + 0.178, cap_z - 0.144),
                    (pi / 2, 0, i * A),
                    name='菱钉',
                    **kw,
                )
        if inner:
            sites = [(1, 'corner')] + ([(0, 'infill')] if not hidden else [])
        else:
            sites = [
                (1, 'corner'),
                (-0.39, 'column'),
                (0.39, 'column'),
                (0, 'infill' if i % 2 == 0 else 'diagonal'),
            ]
            if zone == 'veranda':
                sites.extend([(-0.695, 'infill'), (0.695, 'infill')])
            elif zone == 'balcony' and level == 2:
                bay = 'infill' if i % 2 == 0 else 'diagonal'
                sites = [
                    (1, 'corner'),
                    (-1 / 3, 'column'),
                    (1 / 3, 'column'),
                    (-2 / 3, bay),
                    (0, bay),
                    (2 / 3, bay),
                ]
            elif zone == 'balcony' and level != 6:
                bay = 'infill' if i % 2 == 0 else 'diagonal'
                sites = [(1, 'corner'), (-0.20, 'column'), (0.20, 'column'), (-0.60, bay), (0.60, bay)]
        if not inner:
            # Shadowed spandrels back the openwork. The far side is closed,
            # except for the entrance below the 1F lintel.
            back = hd - 0.79
            lower = cap_z - 0.11
            upper = seat + 0.235
            belt(
                s, i, back, (upper + lower) / 2, 0.106, upper - lower, 'timberDark', level, '栱眼壁', 'wall'
            )
            belt(s, i, hd - 0.408, cap_z - 0.042, 0.824, 0.092, 'timber', level, '额垫', 'wall')
            belt(s, i, hd - 0.396, upper - 0.06, 0.851, 0.12, 'elmRed', level, '透心枋', 'wall')
            if not hidden:
                # Painted spandrel frieze between seats, a pair of opposed
                # scrolling leaves on each ochre ground (plates 04,13).
                stations = sorted([(-1, 'corner')] + sites)
                for (x, left), (y, right) in zip(stations, stations[1:]):
                    left_edge = x * hd * T + 0.40
                    right_edge = y * hd * T - 0.40
                    mid = (left_edge + right_edge) / 2
                    length = right_edge - left_edge
                    if length < 0.20:
                        continue
                    z = header + 0.28
                    s.add(
                        box(1, 1, 1),
                        'ochre',
                        face(i, mid, hd - 0.125, z),
                        (0, 0, i * A),
                        (length, 0.085, 0.54),
                        name='彩画',
                        **kw,
                    )
                    for side in (-1, 1):
                        s.beam(
                            face(i, mid + side * length / 2, hd - 0.125, header),
                            face(i, mid + side * length / 2, hd - 0.125, header + 0.556),
                            0.043,
                            0.061,
                            'timber',
                            name='画枋边',
                            **kw,
                        )
                        # The original carved glyph surrogate stays in WebGL.
                        # The film panel exposes the full scanned frieze.
                        if s.detail == 'film':
                            continue
                        s.add(
                            scroll(side, False),
                            'ochreLight',
                            face(i, mid, hd - 0.080, z),
                            (0, 0, i * A),
                            (length, 1, 1.14),
                            name='卷草',
                            **kw,
                        )
                        for j in range(5):
                            t = side * (0.06 + 0.08 * j)
                            s.add(
                                leaf(),
                                'pigment' if j % 2 else 'ochreLight',
                                face(i, mid + t * length, hd - 0.077, z + 0.164 * (-1) ** j),
                                (0, side * (0.57 - 0.21 * j), i * A),
                                (0.056 * length, 1, 0.054),
                                name='叶纹',
                                **kw,
                            )
        # Fit the longitudinal tie to the clear interval between each pair
        # of transverse heels, allowing extra clearance at a turned corner.
        stations = sorted([(-1, 'corner')] + sites)
        for (x, left), (y, right) in zip(stations, stations[1:]):
            stock = types[left]['fen_mm'] / 1000
            x0 = x * hd * T + (42 if left == 'corner' and not hidden else 31) * stock
            x1 = y * hd * T - (42 if right == 'corner' and not hidden else 31) * stock
            if x1 > x0 and not inner:
                z = seat - ((types[left]['tiers'] - 3) * 21 + 15) * stock
                s.beam(
                    face(i, x0, hd, z + rise * x**4),
                    face(i, x1, hd, z + rise * y**4),
                    stock * 10,
                    stock * 6,
                    'elmRed',
                    name='罗汉枋',
                    **kw,
                )
        for j, (t, role) in enumerate(sites):
            p = types[role]
            corner = role == 'corner'
            u = i + 0.5 if corner else i
            a = u * A
            xyz = lambda r, z: face(i, t * r * T, r, z)
            if role in ('column', 'corner'):
                foot = xyz(d, base)
                head = xyz(hd, cap_z)
                x, y, _ = foot
                # Tapered post leaning along its actual radius.
                dz = head[2] - base
                dx, dy = head[0] - x, head[1] - y
                from math import atan2

                r = (0, atan2(hypot(dx, dy), dz), atan2(dy, dx))
                s.add(
                    pillar_mesh(radius, s.detail),
                    material,
                    foot,
                    r,
                    (1, 1, hypot(dx, dy, dz)),
                    name='柱',
                    zone=zone,
                    axis_end=head,
                    radius=radius,
                    **kw,
                )
                s.add(
                    cylinder(radius * 1.12, 0.092, 12, radius * 1.035),
                    'stone' if level == 1 else 'timber',
                    xyz(d, base + 0.046),
                    name='柱础',
                    **kw,
                )
                if corner:
                    if not inner and not hidden:
                        # Project both lintel ends past the corner post. Half
                        # depths alternate at the joint on the 135 degree turn.
                        for hand in (-1, 1):
                            b = a - hand * pi / 8
                            vx, vy = hand * cos(b), hand * sin(b)
                            xh, yh, _ = head
                            s.add(
                                box(0.85, 0.369, 0.176, 0.014),
                                'elmRed',
                                (xh + 0.452 * vx, yh + 0.452 * vy, cap_z + 0.087),
                                (0, 0, b),
                                name='出头普拍枋',
                                **kw,
                            )
                            s.add(
                                box(0.238, 0.362, 0.149, 0.017),
                                'timber',
                                (xh + 0.739 * vx, yh + 0.739 * vy, cap_z + 0.086),
                                (0, 0, b),
                                name='枋头',
                                **kw,
                            )
                    s.add(
                        box(0.57, 0.51, rise, 0.009),
                        'elm',
                        xyz(hd, header + rise / 2),
                        (0, 0, a),
                        name='生起垫木',
                        **kw,
                    )
            lift = rise * t**4
            origin = xyz(hd, seat - height(p) + lift)
            h = origin[2] - header - (rise if corner else 0)
            if h > 0.0001:
                if corner and zone in ('veranda', 'outer'):
                    # A broad spreader under the cap, rising into its blind
                    # socket. Four easing cuts return onto the crossing lintels.
                    from .mortise_tenon import _block

                    stock = p['fen_mm'] / 1000
                    H = h / stock
                    shoulders = [
                        (16, 11, 0),
                        (21, 11, H * 0.08),
                        (26, 11, H * 0.21),
                        (30, 11, H * 0.45),
                        (32, 11, H * 0.72),
                        (32, 11, H * 0.96),
                        (31.76, 10.76, H),
                    ]
                    pad = _block(shoulders, 0, 0, False, s.detail == 'film', tongue=4)
                    s.add(pad, 'elm', xyz(hd, origin[2] - h), (0, 0, a), stock, name='角垫木', **kw)
                else:
                    s.add(
                        box(0.43, 0.39, h, 0.003),
                        'timber',
                        xyz(hd, origin[2] - h / 2),
                        (0, 0, a),
                        name='垫木',
                        **kw,
                    )
            assembly = f'{p["id"]}-{i}-{j}'
            build_cluster(s, p, origin, a + (pi if inner else 0), assembly)
            if level == 1 and zone == 'outer' and corner and i == 0:
                s.anchors['hero'] = dict(
                    origin=origin, angle=a, assembly=assembly, reach=reach(p), seat=seat
                )
        # Above the work the long ties catch and transfer the loads between sets.
        if inner:
            belt(
                s,
                i,
                hd - reach(types['corner']) * COS,
                seat + 0.105,
                0.42,
                0.21,
                'timberDark',
                level,
                '内槽枋',
            )
        elif not hidden:
            belt(s, i, hd + 0.06, seat + 0.094, 0.35, 0.188, 'timber', level, '柱头枋')

        else:
            belt(s, i, hd + reach(types['column']), seat + 0.10, 0.32, 0.2, 'timber', level, '平座枋')
    return cap_z


def lattice(s, level, i, d, base, cap):
    """Timber stiles around open cardinal doors and paired lattice leaves."""
    kw = dict(level=level, group='wall')
    half = d * T

    def panel(x, y, z, w, b, h, m, n):
        s.add(box(1, 1, 1), m, face(i, x, d + y, z), (0, 0, i * A), (w, b, h), name=n, **kw)

    foot, top = base + 0.13, cap - 0.34
    if level == 1:
        wall_height = top - base
        for j in [-1, 1] if i in (0, 4) else [0]:
            w = half - 1.21 if j else half * 2
            x = j * (half + 1.21) / 2
            panel(x, 0, base + wall_height / 2, w, 0.58, wall_height, 'plaster', '夹泥墙')
            panel(x, 0, base + 0.29, w, 0.65, 0.58, 'brick', '裙墙')
            if j:
                panel(j * 1.14, 0, base + 2.07, 0.20, 0.69, 4.14, 'timber', '门框')
        if i in (0, 4):
            panel(
                0,
                0,
                base + 4.14 + (wall_height - 4.14) / 2,
                2.45,
                0.58,
                wall_height - 4.14,
                'plaster',
                '门楣',
            )
            panel(0, 0, base + 4.04, 2.58, 0.70, 0.23, 'elmRed', '门额')
            for j in (-1, 1):
                panel(j * 1.00, -0.86, base + 1.95, 0.11, 1.65, 3.90, 'lacquer', '门扇')
                for k in range(6):
                    panel(j * 1.00, -0.18 - 0.25 * k, base + 2.46, 0.14, 0.036, 2.32, 'elmLight', '直棂')
        return
    crown = min(0.78, (top - foot) * 0.20)
    belt(s, i, d, top - crown / 2, 0.186, crown, 'elmRed', level, '门罩', 'wall')
    belt(s, i, d, top - crown + 0.045, 0.246, 0.083, 'timber', level, '门枋', 'wall')
    top -= crown
    for j in (-1, 0, 1):
        mid = j * half * 0.695
        span = half * (0.78 if j == 0 else 0.61) - 0.32
        gap = 1.04 if j == 0 and i % 2 == 0 else 0
        clear = span * (0.867 if gap else 0.712)
        solid = (span - clear) / 2
        for hand in (-1, 1):
            panel(
                mid + hand * (span + clear) / 4,
                0,
                (foot + top) / 2,
                solid + 0.024,
                0.157,
                top - foot,
                'lacquer',
                '板壁',
            )
            panel(
                mid + hand * (clear / 2 + 0.021),
                0.081,
                (foot + top) / 2,
                0.087,
                0.059,
                top - foot,
                'elmRed',
                '窗抱框',
            )
        span = clear
        # The other leaves close over a second darker reveal on diagonal bays.
        if i % 2:
            panel(mid, -0.123, (foot + top) / 2, span, 0.10, top - foot, 'timberDark', '衬板')
        for side in (-1, 1):
            x = mid + side * (gap + span) / 4
            w = (span - gap) / 2
            if w < 0.10:
                continue
            h = top - foot
            sill = foot + 0.46 * h
            panel(x, 0, (sill + foot) * 0.5, w, 0.109, sill - foot, 'elmRed', '裙板')
            panel(
                x, 0.068, (sill + foot) * 0.5, w * 0.75, 0.032, (sill - foot) * 0.78, 'lacquer', '裙板浮面'
            )
            for edge in (-1, 1):
                panel(
                    x + edge * w * 0.405,
                    0.073,
                    (top + sill - 0.22) / 2,
                    0.038,
                    0.064,
                    top - 0.22 - sill,
                    'elmRed',
                    '窗梃',
                )
            panel(x, 0.073, top - 0.286, w - 0.068, 0.072, 0.041, 'elmLight', '窗楣')
            panel(x, 0.073, sill + 0.071, w - 0.068, 0.072, 0.041, 'elmLight', '下槛')
            for z in [sill, foot, top - 0.05, top - 0.22]:
                panel(x, 0, z, w, 0.155, 0.094, 'timber', '槅扇横抹')
            for q in [-1, 1]:
                panel(x + q * (w / 2 - 0.044), 0, (top + foot) / 2, 0.088, 0.15, h, 'timber', '槅扇边梃')
            for q in range(1, 7):
                panel(
                    x + (q / 7 - 0.5) * (w - 0.12),
                    0,
                    (top - 0.22 + sill) / 2,
                    0.026,
                    0.06,
                    top - 0.22 - sill,
                    'timberDark',
                    '格心',
                )
            rows = max(4, round((top - sill - 0.22) / 0.17))
            for q in range(1, rows):
                panel(
                    x, 0, sill + (top - 0.22 - sill) * q / rows, w - 0.12, 0.054, 0.025, 'timberDark', '格心'
                )

    belt(s, i, d, base + 0.076, 0.32, 0.152, 'timber', level, '地栿', group='wall')


def trusses(s, level):
    st = STORIES[level - 1]
    d0, d1 = apothem(st, 'inner'), apothem(st)
    base, top = st['z_base_m'], st['z_top_m']
    kw = dict(level=level, group='truss')
    pier = {2: 1 / 3, 6: 0.39}.get(level, 0.20)
    for i in range(8):
        # Overlapped horizontal weather boards close the formerly visible
        # strip between uphill flashing and balcony clusters (plate 13).
        foot = EAVES[level // 2]['top'] - 0.25
        belt(s, i, d1 + 0.025, foot + 0.21, 0.21, 0.42, 'timber', level, '滴檐板', 'wall')
        end = top - 0.34
        for j in range(6):
            step = (end - foot) / 6
            belt(
                s,
                i,
                d1 - 0.105,
                foot + (j + 0.5) * step,
                0.106,
                step + 0.007,
                'elmRed' if j % 3 == 1 else 'timber',
                level,
                '平座腰板',
                'wall',
            )
            belt(
                s,
                i,
                d1 - 0.042,
                foot + (j + 0.985) * step,
                0.041,
                0.042,
                'timberDark',
                level,
                '横抹',
                'wall',
            )
        for d in (d0, d1):
            for z in (base + 0.16, top - 0.39):
                belt(s, i, d, z, 0.39, 0.31, 'timberDark', level, '圈梁', 'truss')
        for d in (d1 - 0.36, d0 + 0.34):
            # X pairs on offset planes clear one another at the crossing.
            spans = [-1, -pier, pier, 1] if d > d0 + 1 else [-1, 0, 1]
            for a, b in zip(spans, spans[1:]):
                for sign in (-1, 1):
                    x, y = (a, b) if sign > 0 else (b, a)
                    r = d + sign * 0.115
                    s.beam(
                        face(i, x * T * r, r, base + 0.21),
                        face(i, y * T * r, r, top - 0.41),
                        0.212,
                        0.238,
                        'elm',
                        name='斜戗',
                        ring='outer' if len(spans) == 4 else 'inner',
                        **kw,
                    )
        for f in (-pier, pier, 1):
            for z in (base + 0.185, top - 0.33):
                s.beam(
                    face(i, d0 * T * f, d0, z),
                    face(i, d1 * T * f, d1, z),
                    0.281,
                    0.313,
                    'elmRed',
                    name='径向梁',
                    **kw,
                )
        # Two tiers of ties lock the joists into the visible inner and outer X frames.
        for x in (-pier, pier):
            r = d0 + 0.33
            t = d1 - 0.39
            s.beam(
                face(i, x * r * T, r, base + 0.26),
                face(i, x * t * T, t, top - 0.51),
                0.174,
                0.189,
                'elmLight',
                name='径向斜戗',
                **kw,
            )
        # Short radial bearings and collars at the feet of the diagonals.
        for x in (-pier, pier, 1):
            for r in (d0 + 0.29, d1 - 0.36):
                for z in (base + 0.235, top - 0.422):
                    s.add(
                        box(0.49, 0.428, 0.297, 0.017),
                        'elm',
                        face(i, r * T * x, r, z),
                        (0, 0, i * A),
                        name='撑座',
                        **kw,
                    )
        # Leave an axial inspection path in the south aisle.
        if i not in (0, 4):
            s.beam(
                face(i, d0 * T, d0, base + 0.21),
                face(i, d1 * T, d1, top - 0.46),
                0.263,
                0.277,
                'timber',
                name='纵斜撑',
                **kw,
            )
        edge = d1 + st['balcony_overhang_m']
        for delta, h, w, z in [
            (0, 0.22, 0.23, top - 0.11),
            (-0.07, 0.472, 0.117, top + 0.236),
            (-0.04, 0.118, 0.16, top + 0.515),
            (-0.04, 0.09, 0.118, top + 0.874),
        ]:
            belt(s, i, edge + delta, z, w, h, 'timber' if z < top else 'elmLight', level, '勾栏', 'rail')
        # Paired projecting timber heads carry the apron and receive the rail posts.
        # Match the projecting ties and rail posts to the bearings below.
        stations = {2: (1, 2 / 3, 1 / 3, 0, -1 / 3, -2 / 3), 6: (1, 0.39, 0, -0.39)}.get(
            level, (1, 0.6, 0.2, -0.2, -0.6)
        )
        for t in stations:
            x = (edge - 0.02) * T * t
            s.add(
                box(0.188, 0.657, 0.184, 0.017),
                'elmLight',
                face(i, x, edge - 0.12, top - 0.218),
                (0, 0, i * A),
                name='出头木',
                group='rail',
                level=level,
            )
            s.add(
                box(0.146, 0.195, 0.327, 0.012),
                'timber',
                face(i, x, edge + 0.046, top + 0.137),
                (0, 0, i * A),
                name='栏板立带',
                group='rail',
                level=level,
            )
        belt(s, i, edge - 0.035, top - 0.189, 0.176, 0.174, 'elm', level, '边枋', 'rail')
        for h in (0.08, 0.416):
            belt(s, i, edge - 0.018, top + h, 0.139, 0.046, 'elmLight', level, '栏板边', 'rail')
        for t in stations:
            x = edge * T * t
            s.add(
                box(0.116, 0.116, 0.95, 0.009),
                'timber',
                face(i, x, edge - 0.04, top + 0.44),
                (0, 0, i * A),
                name='望柱',
                group='rail',
                level=level,
            )
            for h in (0.46, 0.74):
                s.add(
                    cylinder(0.093, 0.057, 8, 0.082),
                    'timber',
                    face(i, x, edge - 0.04, top + h),
                    name='束腰',
                    group='rail',
                    level=level,
                )
            s.add(
                cylinder(0.099, 0.089, 8, 0.061),
                'elmLight',
                face(i, x, edge - 0.04, top + 0.947),
                name='柱头',
                group='rail',
                level=level,
            )
        s.add(
            sector(d1 - 0.12, edge, 0.186),
            'timber',
            (0, 0, top),
            (0, 0, i * A),
            name='平座板',
            group='deck',
            level=level,
        )


def _frame(s):
    for level, st in enumerate(STORIES, 1):
        visible = level % 2
        top = st.get('z_top_m', st.get('z_eave_m'))
        d = apothem(st)
        if level == 1:
            assemble_ring(s, level, 'veranda', EAVES[0]['seat'])
        if visible:
            eave = EAVES[(level + 1) // 2]
            cap = assemble_ring(s, level, 'outer', eave['seat'])
            for i in range(8):
                lattice(s, level, i, d - 0.045, st['z_base_m'], cap)
            # Preserve a high central void under the crown.
            inner_seat = top - 0.39 if level != 9 else 54.48
        else:
            assemble_ring(s, level, 'balcony', top - 0.21)
            trusses(s, level)
            inner_seat = top - 0.45
        assemble_ring(s, level, 'inner', inner_seat)
        if level > 1:
            edge = d if visible else apothem(st, 'outer') + 0.10
            s.add(
                slab(edge, 0.152), 'timber', (0, 0, st['z_base_m']), name='楼板', level=level, group='deck'
            )
        if visible:
            for i in range(8):
                r = apothem(st, 'inner')
                s.beam(
                    face(i, r * T, r, inner_seat + 0.09),
                    face(i, d * T, d, eave['seat'] + 0.082),
                    0.36,
                    0.30,
                    'timberDark',
                    level=level,
                    group='frame',
                    name='乳栿',
                )


def build(s):
    start = len(s.instances)
    _frame(s)
    if s.detail == 'film':
        for it in s.instances[start:]:
            if it.name in {
                '彩画',
                '门楣',
                '门额',
                '内槽枋',
                '透心枋',
            }:
                it.meta['texture'] = 'polychrome_beam'
            if it.name == '夹泥墙':
                it.meta.update(texture='red_wall_weathered', subdivide=4)
            if it.name == '裙墙':
                it.meta.update(texture='shanxi_grey_brick', subdivide=3)
