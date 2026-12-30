"""Six tiled, curved roof bands and the open iron finial of Fogong Temple.

Coordinates in metres. In a face's local frame X follows the eaves and +Y
runs uphill. The eight hips are shared by adjacent faces. Cover tiles follow
parallel lines in plan, cut short by the hips as in photographs 08 and 12.
Both render targets use exactly the same grid, bearings and eave contours.
"""

from functools import lru_cache
from math import asinh, atan, atan2, cos, cosh, hypot, pi, sin, sinh, sqrt, tan, tau

from .core import Mesh, box, cylinder, face, lathe, sphere, torus
from .specs import EAVES, SPIRE

HALF = pi / 8
TAN = tan(HALF)
COS = cos(HALF)
STEP = pi / 4


def height(e, x, d):
    """举折 in section and the last quarter of each half-bay rising to 翼角."""
    t = (e['outer'] - d) / (e['outer'] - e['inner'])
    return (
        e['z']
        + (e['top'] - e['z']) * t * (0.46 + 0.54 * t)
        + e['rise'] * (x / (d * TAN)) ** 4 * (1 - t) ** 2
    )


def _loft(rows, *, closed=False, split_cap=False):
    """Connect matching closed sections. A split cap joins two curved skins."""
    k = len(rows[0])
    v = [p for ring in rows for p in ring]
    f = []
    for j in range(len(rows) if closed else len(rows) - 1):
        lo, hi = j * k, ((j + 1) * k) % len(v)
        for i in range(k):
            t = (i + 1) % k
            f.append((lo + i, lo + t, hi + t, hi + i))
    if not closed:
        end = len(v) - k
        if split_cap:
            for i in range(k // 2 - 1):
                f.append((k - 1 - i, k - 2 - i, i + 1, i))
                f.append((end + i, end + i + 1, end + k - 2 - i, end + k - 1 - i))
        else:
            f.append(tuple(reversed(range(k))))
            f.append(tuple(range(end, end + k)))
    return Mesh(v, f)


def _weather(seed):
    """Repeatable piece variation without visible diagonal period bands."""
    x = (seed * 0x45D9F3B) & 0xFFFFFFFF
    x = ((x ^ (x >> 16)) * 0x45D9F3B) & 0xFFFFFFFF
    return (x ^ (x >> 16)) & 127


@lru_cache(None)
def _tile(cover, film, near=False, uphill=False):
    # Width in pitches and depth in units of one course. Z remains metric.
    # The extra rolled lip on film pieces casts a fine transverse shadow.
    n = (12 if film else 5 if near else 3) if cover else (8 if film else 2)
    rows = []
    steps = (
        [(-0.50, 0), (-0.484, 0.004), (-0.436, 0.003), (-0.423, 0), (0.50, 0)]
        if film
        else [(-0.5, 0), (0.5, 0)]
    )
    if uphill:
        # The high end is tucked into the flashed junction rather than cut
        # off as a hard cylindrical stump. Keep the full thickness of clay.
        steps[-1:] = [(0.14, 0), (0.331, 0), (0.50, 0)]
    for y, lip in steps:
        if cover:
            u = [pi * j / n for j in range(n + 1)]
            k = (max(0, y - 0.14) / 0.36) ** 2 if uphill else 0
            outer = [
                ((0.285 + lip - 0.066 * k) * cos(t), y, 0.008 + (0.101 + lip - 0.046 * k) * sin(t))
                for t in u
            ]
            inner = [((0.214 - 0.066 * k) * cos(t), y, 0.008 + (0.078 - 0.046 * k) * sin(t)) for t in u]
            if near and not film and y == 0.5:
                # Match the coarser second web course at the hidden lap.
                # Subdivide two edges without changing their silhouette.
                for skin, width, high in ((outer, 0.285, 0.101), (inner, 0.214, 0.078)):
                    z = 0.008 + high * sqrt(3) / 2
                    for sign in (-1, 1):
                        a, b = (1, 2) if sign == 1 else (4, 3)
                        skin[a] = (sign * 0.75 * width, y, (z + 0.008) * 0.5)
                        skin[b] = (sign * 0.50 * width, y, z)
        else:
            u = [2 * j / n - 1 for j in range(n + 1)]
            outer = [(0.497 * t, y, 0.047 * t * t + lip) for t in u]
            inner = [(0.497 * t, y, 0.047 * t * t - 0.024) for t in u]
        rows.append(outer + inner[::-1])
    return _loft(rows, split_cap=True)


@lru_cache(None)
def _lotus(film):
    """Eight individually convex lobes and a raised central seed boss.

    The mould is one closed solid with deep valleys between lobes. The
    camera sees the oblique catchlight from the keel of each petal.
    """
    step = 10 if film else 4
    n, v, f = 8 * step, [], []
    for i in range(n):
        a = (i / step - 0.5) * STEP
        t = abs(2 * (i % step) / step - 1)
        r = 0.029 + 0.040 * sqrt(max(0, 1 - t * t))
        v.append((r * cos(a), r * sin(a), -0.002))
    for i in range(8):
        a = (i - 0.5) * STEP
        v.append((0.017 * cos(a), 0.017 * sin(a), 0.006))
    for i in range(8):
        a = i * STEP
        rim = [(i * step + j) % n for j in range(step + 1)] + [n + (i + 1) % 8, n + i]
        x, y = 0.044 * cos(a), 0.044 * sin(a)
        if film:
            for fac, dz in ((0.86, 0.004), (0.58, 0.009)):
                smaller = []
                for p in rim:
                    vx, vy, _ = v[p]
                    smaller.append(len(v))
                    v.append((x + (vx - x) * fac, y + (vy - y) * fac, dz))
                for j in range(len(rim)):
                    f.append((rim[j - 1], rim[j], smaller[j], smaller[j - 1]))
                rim = smaller
        peak = len(v)
        v.append((x, y, 0.014))
        for j in range(len(rim)):
            f.append((rim[j - 1], rim[j], peak))
    lo, hi = len(v), len(v) + 1
    v.extend([(0, 0, -0.002), (0, 0, 0.021)])
    for i in range(n):
        f.append((lo, (i + 1) % n, i))
    for i in range(8):
        f.append((hi, n + i, n + (i + 1) % 8))
    return Mesh(v, f)


@lru_cache(None)
def _drip(film):
    # A drip hangs in the valley between two cover-tile end caps. The front
    # tapers in plan and in elevation. Local outward is -Y.
    outline = [
        (-0.41, 0.012),
        (-0.339, -0.041),
        (-0.233, -0.068),
        (-0.105, -0.086),
        (0, -0.119),
        (0.105, -0.086),
        (0.233, -0.068),
        (0.339, -0.041),
        (0.41, 0.012),
        (0, -0.018),
    ]
    rows = []
    for y, s in ((0.05, 1), (0, 1), (-0.008, 0.92)) if film else ((0.05, 1), (0, 1)):
        rows.append([(x * s, y, (z + 0.04) * s - 0.04) for x, z in outline])
    # The upper edge is concave, so explicitly triangulate the end faces.
    n = len(outline)
    v = rows[0]
    f = []
    for row in rows[1:]:
        b = len(v)
        v.extend(row)
        for i in range(n):
            j = (i + 1) % n
            f.append((b - n + i, b - n + j, b + j, b + i))
    b = len(v) - n
    for i in range(n - 2):
        f.extend([(n - 1, i + 1, i), (b + n - 1, b + i, b + i + 1)])
    return Mesh(v, f)


def _course_grid(e):
    span = e['outer'] - e['inner']
    # Photo 12 resolves about thirty cover-tile lines on the crown's south
    # face. Use the same nominal pitch on all six faces with symmetric ends.
    n = 2 * round(e['outer'] * TAN / 0.32)
    rows = round(hypot(span, e['top'] - e['z']) / 0.34)
    return n, 2 * e['outer'] * TAN / n, span / rows


def _apron_width(e, band):
    """The curved crown closes at the drum. Other roofs turn into a wall with a narrow flashing collar."""
    if band == 5:
        return 0
    return (e['outer'] - e['inner']) * (0.082 if not band else 0.095)


@lru_cache(None)
def _apron(band, film):
    """Grooved grey flashing at the roof/wall junction, photos 10 and 13.

    Shallow overlapping courses follow the hip. The lower arris kicks out
    over the last cover tiles, then dies into the pan valleys. This is a
    narrow weathering detail, independent of the curved sarking below.
    """
    e = EAVES[band]
    width = _apron_width(e, band)
    courses = round(width / (0.057 if film else 0.089))
    divisions = 16 if film else 8
    stations = [(0, 0)]
    for j in range(1, courses):
        t = j / courses
        stations.extend(((t - 0.012, 0.006), (t, -0.006)))
    stations.extend(((0.972, 0.002), (1, 0)))
    rings = []
    for t, rib in stations:
        d = e['inner'] + t * width
        crown = 0.16 - 0.026 * t - 0.145 * max(0, (t - 0.755) / 0.245) ** 2
        top, bottom = [], []
        for q in range(divisions + 1):
            x = d * TAN * (2 * q / divisions - 1)
            z = height(e, x, d)
            top.append((x, -d, z + crown + rib))
            bottom.append((x, -d, z - 0.024))
        rings.append(top + bottom[::-1])
    return _loft(rings, split_cap=True)


@lru_cache(None)
def _roundel(film):
    return (
        lathe(
            [
                (0.089, -0.023),
                (0.095, -0.016),
                (0.095, 0.014),
                (0.089, 0.021),
                (0.078, 0.021),
                (0.076, 0.016),
            ],
            28,
        )
        if film
        else lathe([(0.091, -0.021), (0.095, 0.021), (0.080, 0.021), (0.074, 0.016)], 16)
    )


def _tiles(s, e, i, band, kw):
    film = s.detail == 'film'
    outer, inner = e['outer'], e['inner']
    n, pitch, run = _course_grid(e)
    a = i * STEP
    tile = _tile(False, film), _tile(True, film)
    near_cover = _tile(True, film, not film)
    high_cover = _tile(True, film, uphill=True)
    cap = _roundel(film)
    apron = _apron_width(e, band)
    if apron:
        s.add(_apron(band, film), 'tileDark', rot=(0, 0, a), name='泛水', **kw)
    for cover in (False, True):
        for c in range(n if cover else n - 1):
            x = (c + (0.5 if cover else 1) - n * 0.5) * pitch
            wall_stop = inner + apron * (0.763 if cover else 0.957)
            stop = max(wall_stop, (abs(x) + (0.054 if cover else 0.035)) / TAN)
            # Truncate or extend the final piece to avoid slivers under a hip.
            d = outer
            z = height(e, x, d)
            row = 0
            while d > stop + 1e-5:
                end = stop if d - stop < 1.21 * run else d - run
                other = height(e, x, end)
                m = (d + end) * 0.5
                across = atan((height(e, x + 0.01, m) - height(e, x - 0.01, m)) / 0.02)
                tilt = atan2(other - z, (d - end) * cos(across))
                # Weathering varies by piece, with a few darker kiln batches.
                seed = _weather(row + 64 * c + 4096 * i + 32768 * band + 262144 * cover)
                if cover:
                    mat = 'tile' if seed < 12 else 'tileDark'
                else:
                    mat = 'tileLight' if seed < 20 else 'tile'
                length = (d - end) / cos(tilt) + 0.012
                mesh = near_cover if cover and row == 0 else tile[cover]
                if cover and apron and end == wall_stop:
                    mesh = high_cover
                s.add(
                    mesh,
                    mat,
                    face(i, x, m, (z + other) * 0.5),
                    (tilt, -across, a),
                    (pitch / cos(across), length, 1),
                    name='筒瓦' if cover else '板瓦',
                    **kw,
                )
                row += 1
                d, z = end, other

            lip_z = height(e, x, outer)
            if cover:
                rot = (pi / 2 + 0.15, 0, a)
                s.add(cap, 'tileLight', face(i, x, outer + 0.013, lip_z + 0.007), rot, name='瓦当', **kw)
                s.add(
                    _lotus(film),
                    'tileLight',
                    face(i, x, outer + 0.029, lip_z + 0.004),
                    rot,
                    name='莲瓣',
                    **kw,
                )
                if film:
                    s.add(
                        torus(0.081, 0.0045, 24, 5),
                        'tileLight',
                        face(i, x, outer + 0.034, lip_z + 0.004),
                        rot,
                        name='弦纹',
                        **kw,
                    )
                    s.add(
                        cylinder(0.014, 0.012, 10),
                        'tileLight',
                        face(i, x, outer + 0.050, lip_z + 0.0016),
                        rot,
                        name='莲心',
                        **kw,
                    )
            else:
                s.add(
                    _drip(film),
                    'tile',
                    face(i, x, outer + 0.014, lip_z - 0.005),
                    (0, 0, a),
                    (pitch, 1, 1),
                    name='滴水',
                    **kw,
                )
                if film:
                    # Seat the stamp on the projecting 8 mm front bevel.
                    s.add(
                        _lotus(True),
                        'tileLight',
                        face(i, x, outer + 0.022, lip_z - 0.063),
                        (pi / 2, 0, a),
                        (0.64, 0.52, 0.55),
                        name='滴水纹',
                        **kw,
                    )


@lru_cache(None)
def _sheathing(band, film):
    """Closed timber sarking bent through the same surface as the tilework."""
    e = EAVES[band]
    n, m = (40, 24) if film else (16, 9)
    rows = []
    for j in range(m + 1):
        d = e['outer'] - (e['outer'] - e['inner']) * j / m
        top = []
        for q in range(n + 1):
            x = d * TAN * (2 * q / n - 1)
            top.append((x, -d, height(e, x, d) - 0.019))
        rows.append(top + [(x, y, z - 0.070) for x, y, z in reversed(top)])
    return _loft(rows, split_cap=True)


@lru_cache(None)
def _cross_beam(band, film, d, w, zrel, h):
    """A continuous curved face purlin mitred at its octagonal ends."""
    e = EAVES[band]
    rows = []
    n = 24 if film else 12
    stations = {2 * j / n - 1 for j in range(n + 1)}
    if d == e['bearing']:
        stations.update(sign * u for sign in (-1, 1) for u in (0.15, 0.20, 0.49, 0.51, 0.75, 0.84))
    for u in sorted(stations):
        z = height(e, d * TAN * u, d) + zrel
        bottom = z
        if d == e['bearing']:
            # The underside is dressed flat on each bracket head. The roof
            # curves much faster at the hip than the column's 生起. Keep
            # the upper arris on the rafter curve and deepen the end stock.
            lift = 0.048 if band == 0 else 0.071
            t = abs(u)
            a = min(1, max(0, (t - 0.15) / 0.05))
            b = min(1, max(0, (t - 0.49) / 0.02)) if band == 0 else 0
            c = min(1, max(0, (t - 0.75) / 0.09))
            shoulder = (a * 0.39**4 * (1 - b) + b * 0.695**4) * (1 - c) + c
            bottom = e['seat'] + lift * shoulder
        rows.append(
            [
                (depth * u * TAN, -depth, z1)
                for depth, z1 in (
                    (d - w / 2, bottom),
                    (d + w / 2, bottom),
                    (d + w / 2, z + h),
                    (d - w / 2, z + h),
                )
            ]
        )
    return _loft(rows)


@lru_cache(None)
def _flying_stock(sag_mm, film):
    """One continuous flying rafter with a gently cambered centre line.

    X is normalised to the bearing-to-tip chord. The local normal offset is
    measured in millimetres so different chord lengths can share one mould.
    """
    sections = []
    for t in (0, 0.2, 0.4, 0.6, 0.8, 1) if film else (0, 0.5, 1):
        z = -sag_mm * 0.004 * t * (1 - t)
        a, b = 0.064, 0.0715
        if film:
            k = 0.005
            outline = [
                (-a + k, -b),
                (a - k, -b),
                (a, -b + k),
                (a, b - k),
                (a - k, b),
                (-a + k, b),
                (-a, b - k),
                (-a, -b + k),
            ]
        else:
            outline = [(-a, -b), (a, -b), (a, b), (-a, b)]
        sections.append([(t, u, z + v) for u, v in outline])
    return _loft(sections)


def _rafters(s, e, i, band, kw):
    film = s.detail == 'film'
    outer, inner = e['outer'], e['inner']
    rot = 0, 0, i * STEP
    s.add(_sheathing(band, film), 'timberDark', rot=rot, name='望板', **kw)
    for d, w, z, h, mat, name in (
        (e['bearing'], 0.365, -0.76, 0.385, 'timberDark', '撩檐枋'),
        (outer - 0.072, 0.080, -0.124, 0.087, 'timber', '连檐'),
        (outer - 0.327, 0.102, -0.237, 0.179, 'elmRed', '小连檐'),
    ):
        s.add(_cross_beam(band, film, d, w, z, h), mat, rot=rot, name=name, **kw)
    n, pitch, _ = _course_grid(e)
    for j in range(n - 1):
        x = (j + 1 - n * 0.5) * pitch
        end = max(inner, (abs(x) + 0.126) / TAN)
        start = outer - 0.235
        if end >= start:
            continue

        def point(d, drop):
            return face(i, x, d, height(e, x, d) - drop)

        # Round larch principal rafters sit below a second layer of square
        # flying rafters. The round tail picks up under the sarking inboard.
        nose = min(outer - end, outer - e['bearing'] + 0.355)
        toe = outer - nose
        seed = _weather(j + 64 * i + 512 * band)
        mat = 'elm' if seed < 19 else 'timberDark' if seed < 43 else 'elmRed' if seed < 58 else 'timber'
        tip = outer - 0.007
        z0, z1 = height(e, x, tip), height(e, x, toe)
        tilt = atan2(z1 - z0, tip - toe)
        bow = ((z0 + z1) * 0.5 - height(e, x, (tip + toe) * 0.5)) * cos(tilt)
        step = 1 if film else 4
        stock = _flying_stock(step * round(bow * 1000 / step), film)
        s.add(
            stock,
            mat,
            point(tip, 0.155),
            (0, -tilt, i * STEP + pi / 2),
            (hypot(tip - toe, z1 - z0), 1, 1),
            name='飞椽',
            **kw,
        )
        # Include the bearing as an exact node, independent of tessellation.
        # Merely sampling at equal intervals can bridge above a wing seat.
        stations = [start]
        if end < e['bearing'] - 0.015:
            stations.append(e['bearing'])
        if end < toe - 1.28:
            stations.append(toe - 1.2)
        stations.append(end)
        prev = point(start, 0.308)
        for a, b in zip(stations, stations[1:]):
            segments = max(1, round((a - b) / (0.81 if film else 1.96)))
            for q in range(1, segments + 1):
                d = a + (b - a) * q / segments
                lift = min(1, max(0, (toe - d) / 1.2))
                p = point(d, 0.308 - 0.130 * lift)
                s.rod(prev, p, 0.092, mat, n=18 if film else 14, name='圆椽', **kw)
                prev = p


@lru_cache(None)
def _bell_mouth(film):
    """Pierced, hollow six-sided skirt. Bridge every boundary to the lining."""
    side = 8 if film else 4
    n = 6 * side
    skins = []
    for inside in (False, True):
        vertices = []
        for j, (radius, z) in enumerate(
            [
                (0.047, -0.013),
                (0.066, -0.050),
                (0.075, -0.09),
                (0.084, -0.135),
                (0.099, -0.185),
                (0.121, -0.307),
            ]
        ):
            for i in range(n):
                u = (i % side) / side
                a = (i // side) * tau / 6
                fraction = 0.45 + 0.55 * (2 * u - 1) ** 2
                rr = radius - 0.008 * inside
                x = rr * ((1 - u) * cos(a) + u * cos(a + tau / 6))
                y = rr * ((1 - u) * sin(a) + u * sin(a + tau / 6))
                # Gently round the hexagonal shell. Six deep arched cutouts
                # separate points, in addition to the smaller crown piercings.
                r = (1 - 0.032 * (1 - fraction)) * rr / hypot(x, y)
                zz = z + (0.092 * sqrt(max(0, 4 * u * (1 - u))) if j == 5 else 0)
                if j in (1, 2):
                    zz += (0.017 if j == 1 else -0.012) * (1 - abs(2 * u - 1))
                vertices.append((x * r, y * r, zz))
        skins.append(vertices)
    nverts = len(skins[0])
    border, faces = set(), []
    for j in range(5):
        for i in range(n):
            if j == 1 and side // 4 <= i % side < 3 * side // 4:
                continue
            a, b = j * n + i, j * n + (i + 1) % n
            f = (a, b, b + n, a + n)
            faces.extend([f, tuple(k + nverts for k in (a, a + n, b + n, b))])
            for pair in zip(f, f[1:] + f[:1]):
                if pair[::-1] in border:
                    border.remove(pair[::-1])
                else:
                    border.add(pair)
    for a, b in sorted(border):
        faces.append((b, a, a + nverts, b + nverts))
    return Mesh(skins[0] + skins[1], faces)


@lru_cache(None)
def _sail():
    return _loft(
        [
            [(-w, -0.006, z), (w, -0.006, z), (w, 0.006, z), (-w, 0.006, z)]
            for w, z in ((0.044, -0.462), (0.042, -0.443), (0.027, -0.357), (0.013, -0.343))
        ]
    )


@lru_cache(None)
def _crown(film):
    return lathe([(0.051, -0.022), (0.049, -0.014), (0.032, -0.002), (0.013, 0.017)], 24 if film else 8)


def _bells(s, i, band, e):
    film = s.detail == 'film'
    # A common hinge for both bells lets the animation swing the complete
    # assembly without detaching its upper pin from the projecting hip rafter.
    radius = e['outer'] / COS - 0.205
    heading = i + 0.5
    angle = heading * STEP
    z = height(e, (radius * COS) * TAN, radius * COS) - 0.629
    pivot = face(heading, 0, radius, z)
    kw = dict(group='bells', level=e['level'], bell_id=8 * band + i, pivot=pivot)
    s.rod(pivot, face(heading, 0, radius, z + 0.17), 0.013, 'iron', name='铎轴', n=8, **kw)
    for j, (drop, scale) in enumerate(((0.018, 0.81), (0.427, 1.04))):

        def pos(h):
            return face(heading, 0, radius, z - drop + h * scale)

        rot = (0, 0, angle + j * 0.34)
        s.add(_bell_mouth(film), 'bronze', pos(0), rot, scale, name='风铎', **kw)
        s.add(_crown(film), 'bronze', pos(0), rot, scale, name='铎冠', **kw)
        s.rod(pos(0.03), pos(-0.38), 0.009 * scale, 'iron', n=6, name='铎舌杆', **kw)
        s.add(
            sphere(0.029, 0.029, 0.037, 12 if film else 6, 6 if film else 3),
            'copper',
            pos(-0.239),
            rot,
            scale,
            name='铎舌',
            **kw,
        )
        s.add(_sail(), 'copper', pos(0), rot, scale, name='风招', **kw)
        if film:
            s.add(torus(0.045 * scale, 0.003, 18, 5), 'copper', pos(-0.019), rot, name='铎弦纹', **kw)
    s.rod(
        face(heading, 0, radius, z - 0.373),
        face(heading, 0, radius, z - 0.45),
        0.008,
        'iron',
        n=6,
        name='连铎杆',
        **kw,
    )


@lru_cache(None)
def _hip(band, kind, film):
    e = EAVES[band]
    # Outer to inner. Hip beams share one axis, with a narrower upper beam.
    profiles = {
        '老角梁': [(-0.19, -0.62), (0.19, -0.62), (0.19, -0.272), (-0.19, -0.272)],
        '子角梁': [(-0.15, -0.292), (0.15, -0.292), (0.15, -0.064), (-0.15, -0.064)],
        '垂脊': [
            (-0.212, -0.024),
            (0.212, -0.024),
            (0.20, 0.089),
            (0.177, 0.128),
            (0.123, 0.193),
            (-0.123, 0.193),
            (-0.177, 0.128),
            (-0.20, 0.089),
        ],
        '脊筒': [
            (-0.139, 0.171),
            (0.139, 0.171),
            (0.139, 0.212),
            (0.087, 0.252),
            (0, 0.266),
            (-0.087, 0.252),
            (-0.139, 0.212),
        ],
    }
    rows = []
    n = 32 if film else 10
    for j in range(n + 1):
        t = j / n
        d = e['outer'] + (e['inner'] - e['outer']) * t
        if kind == '老角梁':
            d -= 0.112 * (1 - t)
        z = height(e, d * TAN, d)
        extra = 0.060 * (1 - t) ** 16 if kind in ('脊筒', '垂脊') else 0
        if not j and kind == '子角梁':
            d += 0.09
        # The core of the finial covers the uppermost roofing. Sink the
        # last courses into its footprint rather than lifting the 56.2 datum.
        zz = min(z, e['top'] - 0.26) if band == 5 and kind in ('垂脊', '脊筒') else z
        rows.append([(x, -d / COS, zz + dz + (extra if dz > 0.15 else 0)) for x, dz in profiles[kind]])
    return _loft(rows)


@lru_cache(None)
def _beast(film):
    # A compact, upswept ridge ornament. Elliptic sections rise from the
    # plinth, turn toward the corner and narrow into a projecting snout.
    rings = []
    n = 14 if film else 7
    for y, z, rx, ry, tilt in [
        (0.004, 0.00, 0.082, 0.142, 0),
        (0.007, 0.081, 0.091, 0.12, 0),
        (0.002, 0.123, 0.080, 0.094, 0.30),
        (-0.047, 0.184, 0.059, 0.070, 0.57),
        (-0.082, 0.205, 0.074, 0.081, 0.94),
        (-0.131, 0.217, 0.060, 0.064, 1.21),
        (-0.173, 0.212, 0.054, 0.037, 1.64),
        (-0.199, 0.231, 0.038, 0.027, 1.94),
    ]:
        ring = []
        for j in range(n):
            t = j * tau / n
            ring.append((rx * cos(t), y + ry * sin(t) * cos(tilt), z + ry * sin(t) * sin(tilt)))
        rings.append(ring)
    return _loft(rings)


@lru_cache(None)
def _hip_cap():
    """Folded protective ferrule over the exposed end of the 子角梁."""
    rows = []
    for y, w, h, z in (
        (0.014, 0.153, 0.118, 0),
        (-0.012, 0.161, 0.122, 0),
        (-0.045, 0.135, 0.098, 0),
        (-0.085, 0.075, 0.057, 0.019),
        (-0.124, 0.013, 0.012, 0.036),
    ):
        rows.append(
            [
                (w * x, y, z + h * q)
                for x, q in (
                    (-0.77, -1),
                    (0.77, -1),
                    (1, -0.67),
                    (1, 0.67),
                    (0.77, 1),
                    (-0.77, 1),
                    (-1, 0.67),
                    (-1, -0.67),
                )
            ]
        )
    return _loft(rows)


def _ridge(s, e, i, band, kw):
    film = s.detail == 'film'
    theta = (i + 0.5) * STEP
    rot = 0, 0, theta
    for kind, mat in (
        ('老角梁', 'timberDark'),
        ('子角梁', 'elmRed'),
        ('垂脊', 'tileLight'),
        ('脊筒', 'tile'),
    ):
        s.add(_hip(band, kind, film), mat, rot=rot, name=kind, **kw)
    nose = (e['outer'] + 0.09) / COS
    s.add(
        _hip_cap(), 'bronze', face(i + 0.5, 0, nose, e['z'] + e['rise'] - 0.178), rot, name='角梁套', **kw
    )
    d = e['outer'] / COS - 0.245
    z = height(e, d * COS * TAN, d * COS) + 0.238

    def p(x, back, up):
        return face(i + 0.5, x, d - back, z + up)

    s.add(_beast(film), 'tileDark', p(0, 0, 0), rot, name='脊兽', **kw)
    s.rod(
        p(0, 0.067, 0.057),
        p(0, 0.194, 0.21),
        0.050,
        'tileDark',
        n=12 if film else 6,
        r2=0.032,
        name='兽尾',
        **kw,
    )
    s.rod(
        p(0, 0.192, 0.203),
        p(0, 0.135, 0.257),
        0.036,
        'tileDark',
        n=12 if film else 6,
        r2=0.011,
        name='兽尾卷尖',
        **kw,
    )
    for sign in (-1, 1):
        s.rod(
            p(0.035 * sign, -0.070, 0.254),
            p(0.059 * sign, -0.01, 0.329),
            0.030,
            'tileDark',
            n=10 if film else 5,
            r2=0.004,
            name='兽耳',
            **kw,
        )
        if film:
            s.add(
                sphere(0.018, 0.016, 0.016, 10, 6),
                'tileLight',
                p(0.059 * sign, -0.121, 0.236),
                rot,
                name='兽眼',
                **kw,
            )
    if film:
        # Segmented ridge bedding and raised transverse fillets.
        span = e['outer'] - e['inner']
        n = round(span / 0.375)
        for j in range(1, n):
            t = j / n
            d0 = e['outer'] - t * span
            z0 = height(e, d0 * TAN, d0)
            if z0 + 0.275 >= e['top'] and band == 5:
                continue
            s.add(
                box(0.289, 0.018, 0.074, 0.006),
                'tileLight',
                face(i + 0.5, 0, d0 / COS, z0 + 0.225),
                rot,
                name='脊瓦接缝',
                **kw,
            )


def _hoop(radius, thickness, h, n):
    """Hollow ferrule with a rectangular cross-section."""
    rows = []
    for r, z in (
        (radius, -h / 2),
        (radius, h / 2),
        (radius - thickness, h / 2),
        (radius - thickness, -h / 2),
    ):
        rows.append([(r * cos(i * tau / n), r * sin(i * tau / n), z) for i in range(n)])
    return _loft(rows, closed=True)


@lru_cache(None)
def _oval(a, b, r, n, m):
    """Elliptic chain link in XY. The wire radius stays constant on bends."""
    rows = []
    for j in range(n):
        t = tau * j / n
        x, y = a * cos(t), b * sin(t)
        nx, ny = b * cos(t), a * sin(t)
        scale = r / hypot(nx, ny)
        rows.append(
            [
                (x + nx * scale * cos(v), y + ny * scale * cos(v), r * sin(v))
                for v in (tau * i / m for i in range(m))
            ]
        )
    return _loft(rows, closed=True)


def _pierced_cell(r0, r1, h, count, film):
    """A punched iron panel with an actual through-hole, not a dark decal.

    Both faces conform to the radius of the parent ring. Eight boundary
    points suffice for the browser's lozenge. The film resolves the lobes.
    """
    n = 32 if film else 8
    rows = []
    for hole, inset in ((False, 0), (True, 0), (True, 0.014), (False, 0.014)):
        row = []
        for j in range(n):
            angle = tau * j / n
            u, v = cos(angle), sin(angle)
            r = (0.624 + 0.162 * cos(angle * 4)) if hole else 1.0 / max(abs(u), abs(v))
            a = u * r * pi / count
            t = (1 + r * v) * 0.5
            radius = r0 + (r1 - r0) * t - inset
            row.append((radius * sin(a), -radius * cos(a), h * t))
        rows.append(row)
    return _loft(rows, closed=True)


def _drum(s, kw):
    film = s.detail == 'film'
    drum = SPIRE['elements'][0]
    z0, z1, r = drum['z_start'], drum['z_end'], drum['radius_m']
    # Deep-set openings sit in the first eight courses. The darker core
    # descends just into the sarking to cover the centre of the hipped roof.
    profile = [
        (r - 0.055, -0.15),
        (r - 0.055, 0.743),
        (r + 0.024, 0.762),
        (r + 0.037, 0.832),
        (r + 0.091, 0.845),
        (r + 0.137, 0.898),
        (r + 0.137, 0.926),
        (r + 0.195, 0.944),
        (r + 0.206, 0.992),
        (r + 0.268, 1.008),
        (r + 0.287, 1.054),
        (r + 0.287, 1.103),
        (r + 0.217, 1.121),
        (r + 0.198, 1.146),
        (r + 0.076, 1.166),
        (r - 0.096, 1.194),
        (r - 0.106, 1.313),
        (r + 0.008, 1.337),
        (r + 0.015, 1.37),
        (r + 0.123, 1.396),
        (r + 0.123, 1.425),
        (r + 0.235, 1.446),
        (r + 0.235, 1.518),
        (r + 0.253, 1.528),
        (r + 0.253, 1.566),
        (r + 0.023, 1.608),
        (r - 0.030, 1.783),
        (r - 0.05, z1 - z0),
    ]
    s.add(lathe(profile, 8, HALF), 'brick', (0, 0, z0), name='刹座', **kw)
    # Two courses of dripped ashlar corbels articulate the stepped cornice.
    # Tapered end blocks follow the octagon rather than crossing at its hips.
    for a, b, lift, h in ((r + 0.225, r + 0.317, 1.007, 0.082), (r + 0.203, r + 0.277, 1.455, 0.067)):
        for j in range(5):
            u, v = 2 * j / 5 - 1 + 0.006, 2 * (j + 1) / 5 - 1 - 0.006
            course = _loft(
                [
                    [(q * x * sin(HALF), -x * COS, dz) for q, x in ((u, a), (u, outer), (v, outer), (v, a))]
                    for outer, dz in ((b - 0.035, 0), (b, 0.022), (b, h - 0.007), (b - 0.010, h))
                ]
            )
            for i in range(8):
                mat = 'stone' if _weather(i * 17 + j) < 32 else 'brick'
                s.add(course, mat, (0, 0, z0 + lift), (0, 0, i * STEP), name='刹座叠涩', **kw)
    for i in range(8):
        for k in range(10):
            start, stop = -0.5, 0.5
            width = 2 * r * sin(HALF)
            cuts = [start, -0.25, 0, 0.25, stop] if k % 2 else [start, -0.375, -0.125, 0.125, 0.375, stop]
            for j, (a, b) in enumerate(zip(cuts, cuts[1:])):
                left, right = a * width, b * width
                if i % 2 == 0 and 2 <= k <= 6:
                    if right <= 0:
                        right = min(right, -0.149)
                    elif left >= 0:
                        left = max(left, 0.149)
                    else:
                        continue
                x = (left + right) * 0.5
                mat = 'stone' if _weather(i * 128 + k * 8 + j) < 30 else 'brick'
                s.add(
                    box(right - left - 0.006, 0.092, 0.076, 0.003 if film else 0),
                    mat,
                    face(i, x, r * COS - 0.032, z0 + 0.04 + k * 0.08),
                    (0, 0, i * STEP),
                    name='刹座砖',
                    **kw,
                )
        if i % 2 == 0:
            s.add(
                box(0.31, 0.018, 0.41),
                'ink',
                face(i, 0, (r - 0.055) * COS + 0.009, z0 + 0.36),
                (0, 0, i * STEP),
                name='刹座龛',
                **kw,
            )
    # Cast lotus petals receive the inverted bowl. Each petal is sharply
    # pinched toward the rim with a raised central keel.
    n = 16 if film else 8
    rows = []
    for y, z, width, depth in [
        (-0.98, 1.57, 0.082, 0.05),
        (-1.12, 1.67, 0.143, 0.076),
        (-1.237, 1.78, 0.133, 0.065),
        (-1.305, 1.89, 0.013, 0.012),
    ]:
        rows.append([(width * cos(a), y + depth * sin(a), z) for a in (j * tau / n for j in range(n))])
    petal = _loft(rows)
    for j in range(24):
        s.add(petal, 'stone', (0, 0, z0), (0, 0, tau * j / 24), name='仰莲', **kw)
    s.add(
        lathe(
            [
                (0.87, -0.08),
                (1.10, -0.038),
                (1.10, 0.027),
                (1.046, 0.052),
                (1.036, 0.084),
                (0.972, 0.101),
                (1.011, 0.145),
                (1.011, 0.174),
                (0.889, 0.198),
                (0.791, 0.215),
            ],
            24,
        ),
        'iron',
        (0, 0, z1),
        name='覆钵座',
        **kw,
    )


def _ironwork(s, kw):
    film = s.detail == 'film'
    bowl, cage = SPIRE['elements'][1:3]
    z0, z1 = bowl['z_start'], bowl['z_end']
    r = bowl['radius_m']
    n = 64 if film else 32
    # One through-mast supports the cage, two pierced halo disks and pearls.
    s.add(cylinder(0.146, 5.60, n, 0.087), 'iron', (0, 0, z0 + 2.756), name='刹柱', **kw)

    # The schedule assigns 3.90 m to the whole ring assembly. Interpret
    # the lower part as the supporting collar, using photo 12 to recover the
    # compact silhouette of the five prominent rings. The split within
    # this zone is inferred. Keep both 59.50 m and 63.40 m interfaces.
    shoulder = cage['z_end'] - 2.02
    throat = cage['z_start'] + 1.169

    def weave(low, high, count, radius, plate, cells=48, ties=True):
        h = (high - low) / count
        for k in range(count):
            z = low + h * k
            ra, rb = radius(k / count), radius((k + 1) / count)
            part = _pierced_cell(ra, rb, h, cells, film)
            for j in range(cells):
                s.add(part, 'iron', (0, 0, z), (0, 0, tau * j / cells), name=plate, **kw)
            for j in range(16):
                f = j * 0.5
                s.rod(
                    face(f, 0, ra + 0.002, z),
                    face(f, 0, rb + 0.002, z + h),
                    0.019,
                    'iron',
                    n=10 if film else 5,
                    name='覆钵肋',
                    **kw,
                )
            if ties and k % 4 == 0:
                s.add(_hoop(ra + 0.019, 0.048, 0.037, n), 'iron', (0, 0, z), name='覆钵箍', **kw)

    # A convex bowl turns continuously into the first pierced return of
    # the support. A narrow neck and flared lip end that curve before the
    # step of the upper openwork. Do not stretch the bowl up to the hoops.
    def bowl_radius(z):
        u = (z - z0) / (throat - z0)
        return r * sqrt(1 - (0.545 - 1.355 * u) ** 2)

    weave(z0, z1, 12, lambda t: bowl_radius(z0 + t * (z1 - z0)), '覆钵镂花')
    weave(z1, throat, 7, lambda t: bowl_radius(z1 + t * (throat - z1)), '相轮座镂花')
    s.add(_hoop(bowl_radius(z1) + 0.025, 0.072, 0.057, n), 'iron', (0, 0, z1), name='覆钵口沿', **kw)
    rim = [
        (0.562, -0.038),
        (0.574, 0.007),
        (0.556, 0.045),
        (0.460, 0.072),
        (0.458, 0.178),
        (0.504, 0.205),
        (0.568, 0.232),
        (0.606, 0.264),
        (0.606, 0.294),
        (0.552, 0.312),
        (0.305, 0.312),
        (0.304, -0.038),
    ]
    neck = _loft(
        [[(rr * cos(j * tau / n), rr * sin(j * tau / n), dz) for j in range(n)] for rr, dz in rim],
        closed=True,
    )
    s.add(neck, 'iron', (0, 0, throat), name='束颈', **kw)
    step = throat + 0.303
    ledge = shoulder - 0.241
    weave(step, ledge, 3, lambda t: 0.542 + 0.154 * t * t, '相轮座镂花', 32, False)
    s.add(_hoop(0.772, 0.15, 0.062, n), 'iron', (0, 0, ledge), name='承盘叠涩', **kw)
    weave(ledge + 0.022, shoulder, 2, lambda t: 0.715 + 0.061 * t, '相轮座镂花', 32, False)
    s.add(_hoop(0.839, 0.19, 0.068, n), 'iron', (0, 0, shoulder - 0.023), name='相轮承盘', **kw)
    for i in range(8):
        s.rod(
            face(i, 0, 0.719, shoulder - 0.025),
            face(i, 0, 0.081, shoulder - 0.025),
            0.029,
            'iron',
            n=8,
            name='承盘辐',
            **kw,
        )

    z0, z1 = shoulder, cage['z_end']
    r0, r1 = cage['radius_bottom_m'], cage['radius_top_m']
    layer = (z1 - z0) / cage['count']

    def radial(z):
        t = (z - z0) / (z1 - z0)
        return r0 + (r1 - r0) * (0.36 * t + 0.64 * t**7)

    for k in range(cage['count']):
        z = z0 + (k + 0.5) * layer
        for j in range(16):
            f = j * 0.5
            low, high = z - layer * 0.5, z + layer * 0.5
            s.rod(
                face(f, 0, radial(low) - 0.024, low),
                face(f, 0, radial(high) - 0.024, high),
                0.020,
                'iron',
                n=10 if film else 5,
                name='相轮柱',
                **kw,
            )
        for j in range(8):
            s.rod(
                face(j, 0, 0.074, z),
                face(j, 0, radial(z), z),
                0.025,
                'iron',
                n=10 if film else 5,
                name='相轮辐',
                **kw,
            )
        for edge in (-0.344, 0.344):
            zz = z + edge * layer
            s.add(_hoop(radial(zz) + 0.115, 0.185, 0.056, n), 'iron', (0, 0, zz), name='相轮箍', **kw)
        for row in range(3):
            zz = z + (row - 1.5) * layer * 0.22
            h = layer * 0.22
            count = 40
            part = _pierced_cell(radial(zz), radial(zz + h), h, count, film)
            for j in range(count):
                s.add(part, 'iron', (0, 0, zz), (0, 0, tau * j / count), name='相轮镂花', **kw)
        if film:
            for j in range(16):
                s.add(
                    sphere(0.016, 0.016, 0.016, 8, 5),
                    'iron',
                    face(j * 0.5, 0, radial(z), z),
                    name='相轮饰钉',
                    **kw,
                )
    for i in range(8):
        s.rod(
            face(i, 0, r1, z1 - 0.067),
            (0, 0, z1 + 0.088),
            0.021,
            'iron',
            n=10 if film else 5,
            name='相轮收顶',
            **kw,
        )


@lru_cache(None)
def _scroll(film):
    """A wire volute in local XY. Starts along +X and curls back inward."""
    n, m = (34, 6) if film else (16, 4)
    rings = []
    for i in range(n + 1):
        t = i / n
        a = 1.21 * tau * t
        r = 0.049 - 0.035 * t
        x, y = r * sin(a), 0.049 - r * cos(a)
        nx, ny = sin(a), -cos(a)
        width = 0.007 - 0.002 * t
        rings.append(
            [
                (x + width * cos(v) * nx, y + width * cos(v) * ny, width * sin(v))
                for v in (j * tau / m for j in range(m))
            ]
        )
    return _loft(rings)


def _halo(s, kw):
    film = s.detail == 'film'
    halo = SPIRE['elements'][3]
    z0, z1 = halo['z_start'], halo['z_end']
    r = halo['radius_m']
    cz = z0 + 0.745
    # Orthogonal pierced disks keep the circular profile legible on diagonal
    # approaches. The mast remains visible through the two open lattices.
    s.add(cylinder(0.061, z1 - z0 + 0.23, 16), 'iron', (0, 0, (z0 + z1) * 0.5), name='圆光柱', **kw)
    for axis in (0, pi / 2):

        def place(x, z):
            return x * cos(axis), x * sin(axis), cz + z

        for rad in (r, r * 0.91, r * 0.73, r * 0.54, r * 0.29, r * 0.15):
            s.add(
                torus(rad, 0.010, 64 if film else 32, 8 if film else 4),
                'iron',
                place(0, 0),
                (pi / 2, 0, axis),
                name='圆光',
                **kw,
            )
        rays = 24
        for j in range(rays):
            a = j * tau / rays
            x, y = cos(a), sin(a)
            s.rod(
                place(0.079 * x, 0.079 * y),
                place(r * x, r * y),
                0.006,
                'iron',
                n=8 if film else 4,
                name='圆光辐',
                **kw,
            )
            b = a + pi / rays
            for rad, length, width in ((r * 0.72, 0.107, 0.046), (r * 0.42, 0.075, 0.027)):
                s.add(
                    _oval(length, width, 0.007, 24 if film else 10, 7 if film else 4),
                    'iron',
                    place(rad * cos(b), rad * sin(b)),
                    (pi / 2, -b, axis),
                    name='圆光莲瓣',
                    **kw,
                )
            # A row of inward-facing wire scrolls fills the outer margin.
            # Local Y points toward the hub, and the disk remains pierced.
            s.add(
                _scroll(film),
                'iron',
                place(r * x, r * y),
                (pi / 2, -a - pi / 2, axis),
                name='圆光卷草',
                **kw,
            )
            s.add(
                _oval(0.038, 0.020, 0.006, 16 if film else 8, 6 if film else 4),
                'iron',
                place(r * cos(b), r * sin(b)),
                (pi / 2, -b - pi / 2, axis),
                name='圆光连珠',
                **kw,
            )
            s.add(
                sphere(0.018, 0.018, 0.018, 10 if film else 5, 5 if film else 3),
                'iron',
                place(r * x, r * y),
                name='圆光珠',
                **kw,
            )

    # Open crescent. Each horn is a pair of tapering curved rails, tied by
    # alternating diagonals. The narrow tips finish just under the first pearl.
    for sign in (-1, 1):
        prev = None
        for i in range(13):
            t = i / 12
            a = 1.69 * t
            foot = z1 - 0.604
            x = 0.526 * sin(a)
            arc = foot + 0.483 * (1 - cos(a))
            outer = (sign * x, 0, arc)
            inner = (sign * (x - 0.13 * sin(pi * t)), 0, arc + 0.165 * (1 - t * t))
            if prev:
                thickness = 0.015 - 0.008 * t
                for p, q in zip(prev, (outer, inner)):
                    s.rod(p, q, thickness, 'iron', n=8 if film else 5, name='仰月', **kw)
                if i > 1 and i < 12:
                    s.rod(
                        prev[i % 2],
                        (inner, outer)[i % 2],
                        0.007,
                        'iron',
                        n=6 if film else 4,
                        name='月纹',
                        **kw,
                    )
                if i in (2, 4, 6, 8):
                    s.add(
                        torus(0.038 - 0.002 * i, 0.005, 14 if film else 8, 6 if film else 4),
                        'iron',
                        ((outer[0] + inner[0]) * 0.5, 0, (outer[2] + inner[2]) * 0.5),
                        (pi / 2, 0, 0),
                        name='月轮纹',
                        **kw,
                    )
            prev = outer, inner


def _pearls(s, kw):
    film = s.detail == 'film'
    jewels = SPIRE['elements'][4]
    z0, z1 = jewels['z_start'], jewels['z_end']
    n = 32 if film else 14
    s.add(
        lathe(
            [
                (0.075, -0.21),
                (0.069, 0.058),
                (0.043, 0.20),
                (0.032, 1.32),
                (0.021, 1.74),
                (0.019, 1.803),
                (0.004, z1 - z0),
            ],
            n,
        ),
        'iron',
        (0, 0, z0),
        name='宝珠杆',
        **kw,
    )
    for j, (dz, rad) in enumerate(((0.020, 0.177), (0.526, 0.141), (1.093, 0.117), (1.706, 0.081))):
        z = z0 + dz
        s.add(sphere(rad, rad, rad * 1.067, n, n // 2), 'iron', (0, 0, z), name='宝珠', **kw)
        s.add(torus(rad * 0.991, 0.009, n, 6 if film else 4), 'iron', (0, 0, z), name='珠箍', **kw)
        s.add(cylinder(rad * 0.374, 0.05, n, rad * 0.52), 'iron', (0, 0, z - rad), name='珠托', **kw)
        if j < 3:
            s.add(cylinder(rad * 0.52, 0.038, n, rad * 0.402), 'iron', (0, 0, z + rad), name='珠帽', **kw)
    s.add(cylinder(0.078, 0.033, 16), 'iron', (0, 0, z0 + 0.802), name='华盖心', **kw)
    for j in range(8):
        s.add(
            _oval(0.077, 0.026, 0.009, 16 if film else 8, 6 if film else 4),
            'iron',
            face(j, 0, 0.144, z0 + 0.80),
            (pi / 2, 0, j * STEP - pi / 2),
            name='华盖',
            **kw,
        )
        s.add(
            _scroll(film),
            'iron',
            face(j, 0, 0.213, z0 + 0.80),
            (-pi / 2, 0, j * STEP - pi / 2),
            1.44,
            name='华盖卷草',
            **kw,
        )


def catenary(span, drop, sag):
    """Return length and point-at-arc-length for inclined equal-weight chain.

    For z = a cosh(u)+c, horizontal distance is a*u and signed arc length
    is a*sinh(u). Match both anchor heights *and* midpoint sag in metres.
    """
    if min(span, sag) <= 0:
        raise ValueError('Chain span and sag must be positive')
    low, high = span / 40, 1000 * span
    for _ in range(64):
        a = 0.5 * (low + high)
        h = span / (2 * a)
        b = asinh(-drop / (2 * a * sinh(h)))
        if a * cosh(b) * (cosh(h) - 1) > sag:
            low = a
        else:
            high = a
    u0 = b - h
    length = a * (sinh(b + h) - sinh(u0))

    def point(distance):
        u = asinh(distance / a + sinh(u0))
        return a * (u - u0), a * (cosh(u) - cosh(u0)), atan(sinh(u))

    return length, point


def _chains(s, kw):
    film = s.detail == 'film'
    e, spec = EAVES[-1], SPIRE['wind_chains']
    # Put the eye outside the last 相轮's projected shadow. A chain starting
    # at the axis would clip the rim as it descends past the uppermost ring.
    start = 0.40
    end = e['outer'] / COS - 0.525
    upper = spec['anchor_z_m']
    lower = height(e, end * COS * TAN, end * COS) + 0.378
    s.add(cylinder(start - 0.028, 0.083, 32), 'iron', (0, 0, upper), name='系链盘', **kw)
    length, point = catenary(end - start, upper - lower, spec['catenary_sag_m'])
    count = round(length / 0.134)
    step = length / count
    radius = 0.0055
    link = _oval(step / 2 + radius, 0.023, radius, 20 if film else 8, 8 if film else 4)
    s.anchors['windChains'] = []
    for i in range(spec['count']):
        f = i + 0.5
        theta = f * STEP - pi / 2
        data = dict(kw, chain_id=i)
        first, last = face(f, 0, start, upper), face(f, 0, end, lower)
        s.anchors['windChains'].append(dict(first=first, last=last, length=length, links=count))
        s.add(torus(0.039, 0.012, 16, 6), 'iron', first, (pi / 2, 0, theta), name='上链环', **data)
        s.add(
            torus(0.049, 0.015, 16, 6),
            'iron',
            last,
            (pi / 2 if count % 2 else 0, 0, theta),
            name='下链环',
            **data,
        )
        s.rod(last, face(f, 0, end, lower - 0.214), 0.024, 'iron', n=10, name='刹链钩', **data)
        for j in range(count):
            x, z, pitch = point((j + 0.5) * step)
            s.add(
                link,
                'iron',
                face(f, 0, start + x, upper + z),
                (pi / 2 * (j % 2), -pitch, theta),
                name='铁链',
                link=j,
                **data,
            )


def build(s):
    """Place the six octagonal eaves and their shared spire into a Scene."""
    for band, e in enumerate(EAVES):
        kw = dict(group='roof', level=e['level'], band=band)
        for i in range(8):
            _rafters(s, e, i, band, kw)
            _tiles(s, e, i, band, kw)
            _ridge(s, e, i, band, kw)
            _bells(s, i, band, e)
    kw = dict(group='spire', level=10)
    _drum(s, kw)
    _ironwork(s, kw)
    _halo(s, kw)
    _pearls(s, kw)
    _chains(s, kw)

    if s.detail == 'film':
        for it in s.instances:
            if it.group == 'roof' and it.name in {'板瓦', '筒瓦', '瓦当', '滴水', '泛水'}:
                it.meta.update(texture='roof_tiles_snow', micro=True)
