"""Solid carpentry primitives for the bracket schedule, in units of 分°.

The joinery is modelled, including the return faces *inside* slots.  No boolean
operators, stacked boxes or dependencies on a particular renderer are needed.
All stock runs along local X.  A beam's origin is on its lower bearing face,
at its main crossing.  A 0.12-fen side clearance gives 1.68–1.92 mm as the
schedule steps from the top floor down to the veranda.

The dimensions of the rolls, dou, tips and crossing laps are reconstructions
informed by Li Jie, Yingzao Fashi IV (1103), 栱, 飞昂, 爵头, 枓.  The later
manual is a dimensional precedent, not a measured inventory of the pagoda.
"""

from functools import lru_cache
from math import cos, hypot, pi, sin

from .core import Mesh

CLEARANCE = 0.12
HALF_SLOT = 5 + CLEARANCE
BEVEL = 0.18


def _cross(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _triangulate(poly):
    """Ear clip one simple CCW profile. Preserve every concave slot corner."""
    loop = list(range(len(poly)))
    while len(loop) > 3:
        ears = []
        for k, i in enumerate(loop):
            a, b, c = loop[k - 1], i, loop[(k + 1) % len(loop)]
            pa, pb, pc = poly[a], poly[b], poly[c]
            if _cross(pa, pb, pc) <= 1e-9:
                continue
            if any(
                _cross(pa, pb, poly[j]) >= -1e-9
                and _cross(pb, pc, poly[j]) >= -1e-9
                and _cross(pc, pa, poly[j]) >= -1e-9
                for j in loop
                if j != a and j != b and j != c
            ):
                continue
            # Short diagonals keep facets local to each carved end.
            ears.append((hypot(pa[0] - pc[0], pa[1] - pc[1]), k, (a, b, c)))
        if not ears:
            raise ValueError(f'Invalid carving outline: {poly}')
        _, k, tri = min(ears)
        yield tri
        del loop[k]
    yield tuple(loop)


def _inset(poly, amount):
    """Intersect parallel offset lines at each corner of a carved profile."""
    normals = []
    for i, (x, z) in enumerate(poly):
        X, Z = poly[i - 1]
        d = hypot(x - X, z - Z)
        normals.append(((Z - z) / d, (x - X) / d))
    for i, (x, z) in enumerate(poly):
        u, v = normals[i]
        a, b = normals[(i + 1) % len(poly)]
        t = amount / (1 + u * a + v * b)
        yield x + t * (u + a), z + t * (v + b)


def _profile(poly, film, width=10, bevel=BEVEL, taper=None):
    """Mill a continuous arris around the beam, including cheek and lap."""
    n = len(poly)
    vertices, faces = [], []
    edge_steps = 3 if film else 1
    # Sweep a quarter-round at each side of the stock. Exactly the same
    # seating surfaces and clearances are retained for both LODs.
    for side in (-1, 1):
        for k in range(edge_steps + 1):
            u = (k if side < 0 else edge_steps - k) * pi / (2 * edge_steps)
            y = side * (width / 2 - bevel * (1 - cos(u)))
            section = list(_inset(poly, bevel * (1 - sin(u))))
            if not vertices:
                end = list(_triangulate(section))
            else:
                p = len(vertices) - n
                for i in range(n):
                    a, b = p + i, p + (i + 1) % n
                    faces.append((b, a, a + n, b + n))
            for x, z in section:
                # The sides of a qin-face / split-bamboo nose converge too.
                w = 1
                if taper and x > taper[0]:
                    w -= taper[2] * (x - taper[0]) / (taper[1] - taper[0])
                vertices.append((x, w * y, z))
    faces.extend(end)
    p = len(vertices) - n
    faces.extend((p + c, p + b, p + a) for a, b, c in end)
    return Mesh(vertices, faces)


def _rectangle(a, b):
    return [(-a, -b), (a, -b), (a, b), (-a, b)]


def _block(rings, ears, rise, mortise, film, tongue=0):
    """Loft a flared shoulder, then cut its top into two or four raised ears.

    Each ring is (half length, half width, z). Slot edges share their vertex
    indices with the shoulder and floor, also where a cut reaches a side.
    """
    vertices, faces, ids = [], [], {}

    def layer(points, z):
        out = []
        for x, y in points:
            key = (x, y, z)
            if key not in ids:
                ids[key] = len(vertices)
                vertices.append(key)
            out.append(ids[key])
        return out

    def join(lower, upper):
        for i in range(len(lower)):
            faces.append((lower[i - 1], lower[i], upper[i], upper[i - 1]))

    a, b, z = rings[0]
    lo = layer(_rectangle(a, b), z)
    if mortise:
        # Recessed bottom of the ludou accepting a square locating tenon.
        r = 3 + CLEARANCE
        mouth = layer(_rectangle(r + BEVEL, r + BEVEL), 0)
        wall = layer(_rectangle(r, r), BEVEL)
        end = layer(_rectangle(r, r), 4 + CLEARANCE)
        join(mouth, lo)
        join(wall, mouth)
        join(end, wall)
        faces.append(end[::-1])
    else:
        faces.append(lo[::-1])
    for a, b, z in rings[1:-1]:
        hi = layer(_rectangle(a, b), z)
        join(lo, hi)
        lo = hi

    a, b, z = rings[-1]
    corners = _rectangle(a, b)
    if not ears:
        hi = layer(corners, z)
        join(lo, hi)
        if tongue:
            pin = layer(_rectangle(3, 3), z)
            join(hi, pin)
            neck = layer(_rectangle(3, 3), z + tongue - 0.28)
            join(pin, neck)
            hi = layer(_rectangle(2.72, 2.72), z + tongue)
            join(neck, hi)
        faces.append(hi)
        return Mesh(vertices, faces)

    s = HALF_SLOT
    cuts = [[(-s, -b), (s, -b)], [(a, -s), (a, s)], [(s, b), (-s, b)], [(-a, s), (-a, -s)]]
    if ears == 2:
        cuts[0] = cuts[2] = []
    for i in range(4):
        j = (i + 1) % 4
        line = layer([corners[i], *cuts[i], corners[j]], z)
        # The first edge spans two vertices on the previous ring. A fan
        # from lo[i] then stitches every segment at the mouth of the slot.
        faces.append([lo[i], lo[j], *reversed(line)])
    if ears == 4:
        floor = [
            (-s, -b),
            (s, -b),
            (s, -s),
            (a, -s),
            (a, s),
            (s, s),
            (s, b),
            (-s, b),
            (-s, s),
            (-a, s),
            (-a, -s),
            (-s, -s),
        ]
        x_ranges = [(-a, -s), (s, a)]
    else:
        floor = _rectangle(a, s)
        x_ranges = [(-a, a)]
    idx = layer(floor, z)
    faces.extend(tuple(idx[k] for k in tri) for tri in _triangulate(floor))
    for left, right in x_ranges:
        for back, front in [(-b, -s), (s, b)]:
            ear = [(left, back), (right, back), (right, front), (left, front)]
            foot = layer(ear, z)
            rim = layer(ear, z + rise - BEVEL)
            join(foot, rim)
            levels = 3 if film else 1
            for j in range(1, levels + 1):
                u = j * pi / (2 * levels)
                edge = layer(_inset(ear, BEVEL * (1 - cos(u))), z + rise - BEVEL * (1 - sin(u)))
                join(rim, edge)
                rim = edge
            faces.append(rim)
    return Mesh(vertices, faces)


@lru_cache(None)
def dou(kind, film=False):
    """栌斗, 交互斗, 齐心斗 and 散斗. Single grooves run parallel to X."""
    if kind in ('cap', 'corner', 'infill'):
        r = {'cap': 16, 'corner': 18, 'infill': 15}[kind]
        profile = [
            (4.2, 0),
            (4, 0.2),
            (2.65, 4),
            (0, 8),
            (0, 8.8),
            (0.6, 9.25),
            (0.6, 10.1),
            (0, 10.55),
            (0, 12),
        ]
        if film:
            profile[2:3] = [(4 - 4 * (i / 8) ** 1.52, i) for i in range(1, 8)]
        return _block([(r - d, r - d, z) for d, z in profile], 4, 8, True, film)
    a, b, ears = {'cross': (9, 8, 4), 'center': (8, 8, 2), 'tip': (8, 7, 2), 'pad': (8, 8, 0)}[kind]
    profile = [(2.16, 0), (2, 0.16), (0, 4), (0, 6)]
    if film:
        profile[2:2] = [(2 - 2 * (i / 4) ** 1.5, i) for i in range(1, 4)]
    return _block([(a - d, b - d, z) for d, z in profile], ears, 4, False, film)


@lru_cache(None)
def plinth(kind, film=False):
    """驼峰 / 蜀柱. The part above the shoulder fits the 4-fen blind socket."""
    if kind == 'post':
        rings = [
            (11, 10, 0),
            (11.2, 10.2, 0.3),
            (10, 9, 1.8),
            (10, 9, 7.4),
            (12, 11, 9.65),
            (11.7, 10.7, 10),
        ]
    elif kind == 'hump':
        rings = [
            (28, 10, 0),
            (28.2, 10.2, 0.3),
            (26, 10.4, 1.5),
            (21, 10.6, 2.3),
            (17, 10.9, 3.8),
            (14, 11, 6.65),
            (13.7, 10.7, 7),
        ]
    else:
        raise ValueError(kind)
    return _block(rings, 0, 0, False, film, tongue=4)


def _roll(end, length, subdivisions):
    """Quarter-ellipse juansha. Nine fen removed, six left at the tip."""
    for i in range(subdivisions + 1):
        u = i * pi / (2 * subdivisions)
        yield (end - length * (1 - sin(u)), 9 * (1 - cos(u)))


def _lap(x, depth=5):
    """Through notch open at the underside of a longitudinal arm."""
    s = HALF_SLOT
    return [(x - s, 0), (x - s, depth), (x + s, depth), (x + s, 0)]


@lru_cache(None)
def transverse(length, kind, film=False, seat=None):
    """泥道拱, 瓜子拱, 慢拱, 令拱. Interlocking upward lap, relieved eyes."""
    r = length / 2
    count, run = {'泥道拱': (4, 14), '瓜子拱': (4, 16), '慢拱': (4, 12), '令拱': (5, 20)}[kind]
    if seat is not None:
        # The long veranda courses have a more gradual return, retaining
        # the nine-fen rise and full thickness over the central bearing.
        run = round(r * 0.52)
    side = list(_roll(r, min(run, r - 9), count * (3 if film else 1)))
    outline = [(-x, z) for x, z in reversed(side)] + side
    edge = [(r, 15)]
    if r >= 28:
        # Preserve broad flat seats for the feet of all three dou.
        shoulder = r - 14.6 if seat is None else seat - 8
        edge += [(shoulder, 15), (shoulder - 0.7, 13.1), (9.5, 13.1), (8.8, 15)]
    s = HALF_SLOT
    outline += edge + [(s, 15), (s, 5), (-s, 5), (-s, 15)]
    outline += [(-x, z) for x, z in reversed(edge)]
    return _profile(outline, film)


@lru_cache(None)
def radial(step, kind, lap=True, rear_lap=False, film=False, bridge=0):
    """华拱, 下昂 or 耍头, with distinct underside seats for both crossings.

    The raised tail of the ang, shouldered bearing under the next dou and
    two-fen blade tip are drawn into the continuous longitudinal profile.
    """
    n = 12 if film else 4
    beak = kind in ('下昂', '昂形耍头')
    terminal = kind in ('耍头', '昂形耍头')
    tail = bridge + 19 if bridge else step + 19 if rear_lap else step + 7
    if beak and not terminal:
        heel = bridge + 8 if bridge else step + 7 if rear_lap else 9
        lower = [(-tail, 4.4), (-heel, 0)]
    else:
        lower = [(-x, z) for x, z in reversed(list(_roll(tail, 12, n)))]
    if rear_lap:
        lower += _lap(-step)
    if lap:
        lower += _lap(0)
    elif beak:
        lower += [(0, 0)]
    top_back = [(-bridge - 8, 15), (-tail, 20.2)] if beak and not terminal else [(-tail, 15)]
    if beak:
        # Angular nose with a very slight concavity to the upper cut.
        p = 0 if terminal else step
        tip = p + (25 if terminal else 19.2)
        if terminal:
            lower += [(8, 0), (tip, -1)]
            upper = [(tip, 1), (15, 8.6), (8, 15)]
        else:
            lower += [(8, 0), (p - 8, -1.6), (p + 2, -2.2), (p + 9, -2.2), (p + 14, -1.9), (tip, -2.35)]
            upper = [
                (tip, -1.0),
                (p + 15, 4.2),
                (p + 11.8, 8.65),
                (p + 8, 15),
                (p - 8, 15),
                (p - 10, 12.2),
                (9, 15),
            ]
        return _profile(lower + upper + top_back, film, taper=(p + 8, tip, 0.22))
    if kind == '耍头':
        nose = [(19, 0), (25, 2), (25, 7), (20, 9), (20, 10), (12, 15)]
        return _profile(lower + nose + top_back, film, taper=(12, 25, 0.63))
    if kind == '华拱':
        lower += list(_roll(step + 9, 16, n))
        return _profile(lower + [(step + 9, 15)] + top_back, film)
    raise ValueError(kind)


@lru_cache(None)
def wing(kind, film=False):
    """Abbreviated turned wings, supported at the ends of the cross arms."""
    tail = [(-17, 7), (-14, 2), (-10, 0)]
    if kind in ('下昂', '昂形耍头'):
        outline = tail + [(8, 0), (28, -2), (28, 0.2), (17, 10), (13, 15), (-17, 15)]
        return _profile(outline, film, taper=(13, 28, 0.4))
    return _profile(tail + list(_roll(25, 14, 12 if film else 4)) + [(25, 15), (-17, 15)], film)


@lru_cache(None)
def turned_arm(back, pitch, film=False):
    """Oblique 慢拱. The forward cut leaves a full shoulder for its return."""
    n = 12 if film else 4
    heel = [(-x, z) for x, z in reversed(list(_roll(back, 12, n)))]
    end = pitch + 8
    outline = heel + list(_roll(end, 16, n))
    outline += [(end, 15), (pitch - 7, 15), (pitch - 8, 13.6), (9, 13.6), (8, 15), (-back, 15)]
    return _profile(outline, film)


@lru_cache(None)
def return_arm(crossing, film=False):
    """Carved return tucked underneath the wing, rising at the free end."""
    n = 12 if film else 4
    s = HALF_SLOT
    end = crossing + 16
    lower = [(-9, 2.6), (-7, 0)] + list(_roll(end, 10, n))
    upper = [
        (end, 15),
        (crossing + s, 15),
        (crossing + s, 5),
        (crossing - s, 5),
        (crossing - s, 15),
        (-9, 15),
    ]
    return _profile(lower + upper, film)


@lru_cache(None)
def turned_head(back, crossing, end, pointed, film=False, inner_crossing=None):
    """Open underside lap around the return. The tongue stays five fen deep."""
    n = 12 if film else 4
    run = min(11, back + inner_crossing - 6) if inner_crossing is not None else 11
    heel = [(-x, z) for x, z in reversed(list(_roll(back, run, n)))]
    if inner_crossing is not None:
        heel += _lap(inner_crossing)
    lower = heel + _lap(crossing)
    if pointed:
        lower += [(end - 19, -0.9), (end - 9, -1.1), (end, -1.8)]
        upper = [(end, -0.5), (end - 8, 5.5), (end - 14, 11.4), (end - 17, 15), (-back, 15)]
        return _profile(lower + upper, film, taper=(end - 17, end, 0.24))
    lower += list(_roll(end, 16, n))
    return _profile(lower + [(end, 15), (-back, 15)], film)


@lru_cache(None)
def packing(length, film=False):
    """Undercut purlin packing across a wing or the inner end of the lever."""
    r = length / 2
    return _profile([(-r, 3), (-r + 3, 0), (r - 3, 0), (r, 3), (r, 6), (-r, 6)], film)


@lru_cache(None)
def crown(length, film=False):
    """Interlocking pair of thin upper cross-tie and terminal block."""
    r = length / 2
    s = HALF_SLOT
    rail = [(-r, 2), (-r + 3, 0), (r - 3, 0), (r, 2), (r, 6), (s, 6), (s, 3), (-s, 3), (-s, 6), (-r, 6)]
    terminal = [(-16, 2), (-13, 0), *_lap(0, 3), (14, 0), (17, 2), (17, 6), (-16, 6)]
    return _profile(rail, film), _profile(terminal, film)
