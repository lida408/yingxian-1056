"""V3 Heavy-Snowscape Film Environment: Organic Shanxi Ancient County Town, Snow-Laden
Cypress & Pine Groves, Terraced Loess Snowfields, Glowing Twilight Windows & Temple Props.

Geometry is expanded for structural contact audit and linked by collection at render time.
"""

from functools import lru_cache
from math import atan2, cos, hypot, pi, sin, tau
from random import Random

from .core import Mesh, Scene, box, cylinder, face, lathe, loft, sphere, torus

PANORAMAS = {'hengshan_skyline_near': (780.0, -18.0, 78.0), 'hengshan_skyline_far': (1280.0, -15.0, 145.0)}
TREE_CARDS = ('cypress_branch_a', 'cypress_branch_b')
HOUSES = ('正房院', '厢房院', '曲尺铺', '二层门楼', '深宅围院', '双进商坊')
# Exact stem roots measured from V3 snow-laden cypress RGBA cutouts (cypress_branch_a/b_rgba.png).
CARD_ROOT = ((0.036, 0.421), (0.442, 0.106))

# 28 lush mature courtyard & perimeter ancient cypresses matching real Fogong Temple aerial foliage density,
# carefully keeping the southern axial Shot 1 sightline (-12 < x < 12, y < -30) wide open (zero lens blocking!).
HERO_TREES = (
    # Inner courtyard noble cypresses flanking the podium
    (-19.5, -31.5, 13.6),
    (20.5, -32.0, 9.4),
    (-32.5, -13.5, 14.1),
    (31.5, -15.5, 11.2),
    (-34.5, 16.5, 8.6),
    (32.5, 17.0, 12.8),
    (-20.0, 32.5, 10.3),
    (19.0, 34.0, 13.9),
    # Mid-forecourt flanking wind-break trees (elegantly framing gate, never obstructing camera)
    (-19.5, -51.0, 9.8),
    (19.0, -52.5, 8.4),
    (-28.0, -61.5, 12.6),
    (27.5, -60.0, 10.5),
    # Dense east/west/north temple perimeter cypress belt (kills empty courtyard corners!)
    (-46.0, -45.0, 13.2),
    (46.0, -46.0, 14.4),
    (-54.0, -24.0, 8.9),
    (54.0, -22.0, 12.1),
    (-56.0, 6.0, 13.8),
    (56.0, 8.0, 9.6),
    (-52.0, 34.0, 8.2),
    (52.0, 35.0, 12.9),
    (-39.0, 48.0, 10.7),
    (39.0, 49.0, 13.4),
    (-76.0, -58.0, 8.5),
    (76.0, -56.0, 11.6),
    (-78.0, -18.0, 14.2),
    (78.0, -16.0, 9.1),
    (-76.0, 26.0, 10.1),
    (76.0, 28.0, 12.5),
)


class FilmSheet(Mesh):
    """Explicitly two-sided photographic surface. Other meshes are always solids."""

    __slots__ = ('uv', 'kind')

    def __init__(self, vertices, faces, uv, kind):
        super().__init__(vertices, faces)
        self.faces = tuple(faces)
        self.uv = tuple(uv)
        self.kind = kind


def panorama(radius, lo, hi, n=256):
    v = []
    faces = []
    uv = []
    for j in range(n):
        a = tau * j / n
        v.extend([(radius * sin(a), -radius * cos(a), z) for z in (lo, hi)])
        u = j / n
        t = (j + 1) / n
        i = 2 * j
        k = (i + 2) % (2 * n)
        faces.extend(((i, i + 1, k + 1), (i, k + 1, k)))
        uv.extend(((u, 0), (u, 1), (t, 1), (u, 0), (t, 1), (t, 0)))
    return FilmSheet(v, faces, uv, 'skyline')


@lru_cache(None)
def card(which):
    x0, y0 = CARD_ROOT[which]
    uv = [(0, 0), (1, 0), (1, 1), (0, 1)]
    vertices = [((v - y0), 0, -(u - x0)) if which else (u - x0, 0, v - y0) for u, v in uv]
    faces = [(0, 1, 2), (0, 2, 3)]
    return FilmSheet(vertices, faces, [uv[j] for f in faces for j in f], 'leaf')


def scatter(s, library, label, position, angle=0.0, scale=1.0):
    """Exactly reproduce the Blender instance transform for the Python verifier."""
    props = s.anchors.setdefault('collections_v2', [])
    if label not in s.film_library:
        s.film_library[label] = library
    idx = len(props)
    props.append(dict(label=label, position=position, yaw=angle, scale=scale))
    c, t = cos(angle), sin(angle)
    for item in library.instances:
        x, y, z = item.pos
        p = (
            position[0] + scale * (x * c - y * t),
            position[1] + scale * (x * t + y * c),
            position[2] + scale * z,
        )
        s.add(
            item.mesh,
            item.mat,
            p,
            (*item.rot[:2], item.rot[2] + angle),
            tuple(scale * v for v in item.scale),
            name=item.name,
            group=item.group,
            placement=idx,
            **item.meta,
        )


def _mini_courtyard_tree(s, x, y, h, seed):
    """Snow-laden compact courtyard cypress nested inside an ancient Shanxi house compound."""
    r = Random(seed)
    p = (x, y, 0.15)
    for seg in range(4):
        q = (
            p[0] + r.uniform(-0.18, 0.18),
            p[1] + r.uniform(-0.18, 0.18),
            0.15 + h * (seg + 1) / 4.0,
        )
        s.rod(p, q, 0.19 * (1.0 - 0.19 * seg), 'bark', 7, r2=0.14 * (1.0 - 0.19 * seg), group='town', name='院柏干')
        p = q
    for k in range(10):
        a = k * 2.399 + seed
        z = h * (0.42 + 0.56 * (k / 10.0))
        reach = (1.35 + 1.15 * (1.0 - k / 11.0)) * (h / 6.2)
        which = int(k % 3 == 0 or k >= 7)
        src = (x + 0.12 * cos(a), y + 0.12 * sin(a), z)
        tilt = r.uniform(-0.22, 0.14) - (0.62 if which else 0.0)
        s.add(
            card(which),
            'pine',
            src,
            (r.uniform(-0.22, 0.22), tilt, a),
            (reach, 1.0, reach * r.uniform(0.84, 1.04)),
            texture=TREE_CARDS[which],
            group='town',
            name='院柏雪枝',
        )


def house(style):
    """Rich multi-material northern Shanxi ancient county compound (18 x 19 m footprint):
    - Deep dark-charcoal snow-packed roofs + sculpted 3D snow ridge cornices
    - Mixed weathered grey brick, warm ochre rammed-earth, dark timber upper stories & crimson doors
    - Glowing warm amber paper lattice windows in dawn/twilight ('windowGlow')
    - Mixed 1-story halls & 2-story corner pavilions/shopfronts (breaks flat roof monotony!)
    - Snow-laden courtyard trees inside compounds (eliminates whitebox blocks!)
    """
    s = Scene('film')
    wall_mat = 'earthWall' if style in (1, 4) else 'brick'
    wall_tex = 'shanxi_grey_brick'

    def rect(name, mat, p, dims, texture=None, angle=0):
        return s.add(box(*dims), mat, p, (0, 0, angle), name=name, group='town', texture=texture)

    def brick(p, dims, name='青砖墙', mat=None):
        rect(name, mat or wall_mat, p, dims, wall_tex)

    def hall(x, y, w, d, h, angle=0, stories=1, crimson_front=False):
        def at(u, v, z):
            return (x + cos(angle) * u - sin(angle) * v, y + sin(angle) * u + cos(angle) * v, z)

        rect('民居台明', 'ashlar', at(0, 0, 0.31), (w + 0.44, d + 0.46, 0.34), wall_tex, angle)
        total_h = h if stories == 1 else h + 2.65
        # Ground-floor masonry walls
        rect(
            '坊屋',
            'plaster' if crimson_front else wall_mat,
            at(0, 0, (h + 0.45) / 2),
            (w, d, h - 0.45),
            'red_wall_weathered' if crimson_front else wall_tex,
            angle,
        )
        if stories == 2:
            # Lower eave skirt + recessed dark-timber upper floor pavilion (authentic Shanxi 2F timber loft)
            for side in (-1, 1):
                s.add(
                    box(w + 0.95, 1.05, 0.16),
                    'tile',
                    at(0, side * (d / 2 + 0.35), h - 0.12),
                    (-side * 0.38, 0, angle),
                    name='腰檐瓦',
                    texture='roof_tiles_snow',
                    group='town',
                )
            rect('二层木壁', 'timberDark', at(0, 0, h + 1.32), (w * 0.92, d * 0.88, 2.65), None, angle)
            # Upper warm glowing gallery windows
            for side in (-1, 1):
                a = side * w * 0.24
                rect('楼窗心', 'windowGlow', at(a, -d * 0.44 - 0.04, h + 1.38), (w * 0.22, 0.10, 1.05), None, angle)
                for j in range(-2, 3):
                    rect('楼窗棂', 'timber', at(a + j * w * 0.048, -d * 0.44 - 0.09, h + 1.38), (0.048, 0.06, 1.12), None, angle)

        top_w = w * (0.92 if stories == 2 else 1.0)
        top_d = d * (0.88 if stories == 2 else 1.0)
        rise = top_d * 0.345
        for side in (-1, 1):
            gable = loft([[(u, -top_d / 2, total_h), (u, top_d / 2, total_h), (u, 0, total_h + rise)] for u in (-0.10, 0.10)])
            s.add(
                gable,
                wall_mat,
                at(side * (top_w / 2 - 0.10), 0, 0),
                (0, 0, angle),
                name='山墙',
                group='town',
                texture=wall_tex,
            )
            span = top_d / 2 + 0.68
            slope = atan2(rise + 0.26, span)
            s.add(
                box(top_w + 0.96, hypot(span, rise + 0.26), 0.19),
                'tile',
                at(0, side * span / 2, total_h + (rise - 0.26) / 2),
                (-side * slope, 0, angle),
                name='民居瓦面',
                texture='roof_tiles_snow',
                group='town',
            )
            # Sculpted 3D snow cornice resting cleanly along the lower eave edge
            s.add(
                box(top_w + 0.86, 0.42, 0.11, 0.03),
                'snow',
                at(0, side * (span - 0.22), total_h - 0.13),
                (-side * slope, 0, angle),
                name='檐口积雪',
                group='town',
            )
            rect(
                '檐枋',
                'timberDark',
                at(0, side * (top_d / 2 + 0.06), total_h - 0.22),
                (top_w + 0.46, 0.16, 0.23),
                None,
                angle,
            )
        # Dark charcoal main ridge + sculpted white snow cap along ridge top
        rect('民居正脊', 'tileDark', at(0, 0, total_h + rise + 0.14), (top_w + 1.12, 0.25, 0.27), None, angle)
        s.add(
            box(top_w + 0.92, 0.22, 0.10, 0.035),
            'snow',
            at(0, 0, total_h + rise + 0.30),
            (0, 0, angle),
            name='脊雪',
            group='town',
        )
        if w > 5.0:
            rect(
                '烟囱',
                'brick',
                at(top_w * 0.31, top_d * 0.28, total_h + rise * 0.68),
                (0.50, 0.48, rise + 0.96),
                wall_tex,
                angle,
            )
            rect(
                '烟帽',
                'tileDark',
                at(top_w * 0.31, top_d * 0.28, total_h + rise * 1.18 + 0.48),
                (0.62, 0.60, 0.12),
                None,
                angle,
            )
        # Crimson-framed entrance door & warm twilight-glowing paper lattice windows (front + rear + upper!)
        rect('户门', 'lacquer', at(0, -d / 2 - 0.045, 1.57), (1.18, 0.12, 2.28), None, angle)
        for side in (-1, 1):
            rect('门柱', 'elmRed', at(side * 0.66, -d / 2 - 0.11, 1.604), (0.145, 0.15, 2.42), None, angle)
            a = side * w * 0.275
            # Front south-facing warm oiled-paper window
            rect('窗心', 'windowGlow', at(a, -d / 2 - 0.05, 1.97), (w * 0.25, 0.11, 1.24), None, angle)
            for j in range(-2, 3):
                rect(
                    '民居直棂',
                    'timberDark',
                    at(a + j * w * 0.054, -d / 2 - 0.105, 1.97),
                    (0.042, 0.052, 1.26),
                    None,
                    angle,
                )
            for z in (1.365, 1.95, 2.576):
                rect('民居横棂', 'timberDark', at(a, -d / 2 - 0.108, z), (w * 0.26, 0.056, 0.054), None, angle)
            # Rear high clerestory lantern window so houses oriented N/E/W still reveal warm dusk life!
            if w > 5.5:
                rect('后窗心', 'windowGlow', at(a, d / 2 + 0.04, 2.15), (w * 0.20, 0.10, 0.88), None, angle)
                rect('后窗框', 'timberDark', at(a, d / 2 + 0.08, 2.15), (w * 0.21, 0.045, 0.05), None, angle)
        rect('户枋', 'elmRed', at(0, -d / 2 - 0.12, 2.74), (w - 0.33, 0.16, 0.17), None, angle)

    # Sunken dark-stone compound foundation & snow-dusted bluestone courtyard
    brick((0, 0, -0.18), (18.6, 19.4, 0.68), '院基', mat='brick')
    rect('庭心', 'paving', (0, 0, 0.175), (18.1, 18.9, 0.04), 'courtyard_bluestone_snow')
    # Perimeter brick walls + dark snow-capped coping tiles
    for q in (-1, 1):
        brick((q * 9.18, 0, 1.12), (0.26, 19.4, 1.96))
        brick((q * 5.26, -9.56, 1.16), (8.05, 0.25, 2.02))
        rect('院墙瓦', 'tile', (q * 9.18, 0, 2.16), (0.44, 19.5, 0.20), 'roof_tiles_snow')
        rect('街墙瓦', 'tile', (q * 5.26, -9.56, 2.24), (8.10, 0.44, 0.19), 'roof_tiles_snow')
        s.add(box(0.28, 19.2, 0.09, 0.025), 'snow', (q * 9.18, 0, 2.28), name='墙头雪', group='town')
    brick((0, 9.57, 1.12), (18.5, 0.27, 1.94))
    rect('北墙瓦', 'tile', (0, 9.57, 2.15), (18.6, 0.44, 0.20), 'roof_tiles_snow')

    # Distinct architectural massing per style (including 2-story timber pavilions & crimson shops!)
    hall(0, 5.95, 15.2, 5.15, 3.85 + 0.22 * (style % 3), stories=2 if style in (3, 5) else 1, crimson_front=(style == 2))
    if style in (0, 1, 2, 4, 5):
        hall(-6.40, -1.95, 9.6, 3.80, 3.24, pi / 2)
    if style in (0, 1, 3, 5):
        hall(6.40, -1.55, 9.1, 3.65, 3.12, -pi / 2)
    if style in (2, 3, 4):
        hall(3.75 if style == 2 else -3.05, -7.30, 8.4 if style == 2 else 6.1, 3.25, 3.38, crimson_front=(style == 3))
    if style == 5:
        hall(0, 0.15, 6.8, 3.30, 3.18)

    # Traditional gatehouse lintel with snow-capped roof
    if style in (0, 1, 3, 5):
        for q in (-1, 1):
            brick((q * 1.42, -9.26, 1.68), (0.44, 0.86, 3.06), '里门柱')
        rect('里门额', 'lacquer', (0, -9.26, 3.13), (3.65, 0.64, 0.44))
        for q in (-1, 1):
            s.add(
                box(4.2, 1.16, 0.16),
                'tile',
                (0, -9.26 + q * 0.50, 3.53),
                (-q * 0.446, 0, 0),
                name='里门瓦',
                texture='roof_tiles_snow',
                group='town',
            )
    # Courtyard snowdrift & snow-laden evergreen tree INSIDE compound (kills bare grey grid!)
    if style in (0, 1, 2, 3, 4):
        tx, ty = ((1.9, -2.6), (-1.4, -3.1), (2.4, -1.6), (-2.1, -2.2), (2.8, -1.2))[style]
        _mini_courtyard_tree(s, tx, ty, 5.4 + 0.55 * style, seed=820 + style * 37)
    s.add(drift(style % 8), 'snow', (-2.4, 2.2, 0.22), (0, 0, 0.2 * style), (4.6, 1.35, 0.24), group='town', name='院雪')

    for item in s.instances:
        if item.meta.get('texture') in {'shanxi_grey_brick', 'roof_tiles_snow', 'courtyard_bluestone_snow'}:
            item.meta['subdivide'] = 2
    return s


def cypress(seed, hero=False, bare=False):
    """Gnarled deeply-fluted trunk, buttress roots and dense snow-laden winter cypress boughs."""
    r = Random(seed)
    s = Scene('film')
    n = 24 if hero else 12
    trunk = []
    centers = []
    for j in range(33):
        t = j / 32
        center = (0.44 * sin(t * 5.2 + seed) + t * 0.48, 0.30 * sin(t * 7.6 + 0.4 * seed) - 0.24 * t, 9.2 * t - 0.24)
        centers.append(center)
        radius = (0.48 if hero else 0.32) * (1 - t) ** 0.78 + 0.042 + 0.20 * max(0, 1 - 9 * t) ** 2
        trunk.append(
            [
                (
                    center[0] + radius * cos(a) * (1 + 0.16 * sin(a * 6 + 5 * t) + 0.07 * cos(a * 11 - 3 * t)),
                    center[1] + radius * sin(a) * (1 + 0.16 * sin(a * 6 + 5 * t) + 0.07 * cos(a * 11 - 3 * t)),
                    center[2],
                )
                for a in (tau * i / n for i in range(n))
            ]
        )
    s.add(
        loft(trunk), 'bark', name='古柏主干' if hero else '树干', group='tree', subdivide=2 if hero else 1
    )

    def limb(p, q, w, v, name):
        s.rod(p, q, w, 'bark', 10 if hero else 6, r2=v, group='tree', name=name)

    for k in range(8 if hero else 4):
        a = k * 2.399
        p = centers[2]
        for j in range(1, 4):
            q = (
                centers[0][0] + j * 0.53 * cos(a),
                centers[0][1] + j * 0.59 * sin(a),
                (0.238, 0.082, -0.095)[j - 1],
            )
            limb(p, q, 0.24 / j, 0.21 / (j + 1), '盘根')
            a += r.uniform(-0.35, 0.41)
            p = q

    count = 18 if hero else 12 if not bare else 13
    for k in range(count):
        j = 6 + int(25 * k / count)
        p = centers[j]
        a = 2.399 * k + seed
        reach = (1.35 + 2.55 * (1 - j / 32)) * (1.0 if hero else 0.74)
        rise = r.uniform(0.18, 0.96) if not bare else 2.4
        q = (p[0] + 0.5 * reach * cos(a), p[1] + 0.5 * reach * sin(a), p[2] + rise * 0.20)
        tip = (p[0] + reach * cos(a + 0.14), p[1] + reach * sin(a + 0.14), p[2] + rise)
        limb(p, q, 0.165 * (1 - j / 38), 0.068, '横枝')
        limb(q, tip, 0.072, 0.024, '挑枝')
        if bare:
            for off in (-0.78, 0.52):
                b = a + off
                top = (tip[0] + 0.63 * cos(b), tip[1] + 0.63 * sin(b), tip[2] + 1.15)
                limb(tip, top, 0.033, 0.011, '冬枝')
                for sign in (-1, 1):
                    limb(
                        top,
                        (top[0] + 0.32 * cos(b + sign), top[1] + 0.32 * sin(b + sign), top[2] + 0.6),
                        0.013,
                        0.003,
                        '细梢',
                    )
            continue
        for branch in range(2 if hero or k % 3 == 0 else 1):
            b = a + r.uniform(-0.36, 0.23) + branch * 0.66
            source = tip if branch == 0 else q
            reach2 = r.uniform(1.65, 2.95) if hero else r.uniform(1.75, 2.50)
            which = int((k + branch) % 3 == 1 or j >= 25)
            # Keep snow pillows facing gently skyward so snow rests naturally atop every bough!
            tilt = r.uniform(-0.24, 0.18) - (0.66 if which else 0.0)
            for roll in (r.uniform(-0.22, 0.22), r.uniform(-1.32, -0.88)):
                s.add(
                    card(which),
                    'pine',
                    source,
                    (roll, tilt, b),
                    (reach2, 1.0, reach2 * r.uniform(0.84, 1.06)),
                    texture=TREE_CARDS[which],
                    group='tree',
                    name='柏枝卡',
                )
    return s


def grade(x, y):
    """Multi-scale northern Shanxi winter loess topography:
    - Temple courtyard & inner county town (r < 305 m) remain gently graded for clean compound seating;
    - Outer plain (r = 305..760 m) rises organically into terraced loess hills, dry snow gullies,
      and a subtle winding frozen stream valley bridging seamlessly into Hengshan foothills!"""
    r = hypot(x, y)

    def soft(a, b):
        t = max(0.0, min(1.0, (r - a) / (b - a)))
        return t * t * (3 - 2 * t)

    low = 0.14 * sin(0.029 * x) * cos(0.033 * y) + 0.06 * sin(0.085 * x + 0.061 * y)
    # Multi-octave northern Shanxi loess ridges + terraced steps + diagonal winter gully
    ridge1 = 11.5 * sin(x * 0.0095 + y * 0.0062 + 0.4) + 7.2 * cos(x * 0.017 - y * 0.013)
    ridge2 = 3.8 * sin(x * 0.031 + y * 0.027) + 2.1 * cos(x * 0.053 - y * 0.044)
    # Subtle terraced step quantization on rolling slopes
    raw_hill = 12.0 + ridge1 + ridge2
    terraced = raw_hill + 0.95 * sin(raw_hill * 1.15)
    # Winding dry loess gully carving north-east across outer valley
    gully_dist = abs(y - (210.0 + 0.42 * x + 48.0 * sin(x * 0.011)))
    gully_cut = -5.4 * max(0.0, 1.0 - gully_dist / 58.0) ** 2
    folds = terraced + gully_cut
    return -0.072 * (1 - soft(95, 113)) + soft(115, 170) * low + soft(308, 690) * folds


def terrain(s):
    radii = [90.0, 94.0, 95.0, 96.0] + [98 + 2 * j for j in range(117)] + [335 + 5 * j for j in range(124)]
    for k in range(32):
        sections = []
        for j in range(17):
            a = tau * (k * 16 + j) / 512
            xyz = [(r * cos(a), r * sin(a), grade(r * cos(a), r * sin(a))) for r in radii]
            sections.append([*xyz, (xyz[-1][0], xyz[-1][1], -8.0), (xyz[0][0], xyz[0][1], -8.0)])
        m = len(radii)
        sections = [v[:m] + [(x, y, -8.0) for x, y, z in reversed(v[:m])] for v in sections]
        faces = []
        for a in range(16):
            start = a * 2 * m
            for j in range(2 * m):
                i = start + j
                end = start + (j + 1) % (2 * m)
                faces.append((i, end, end + 2 * m, i + 2 * m))
        for j in range(m - 1):
            faces.append((j, 2 * m - 1 - j, 2 * m - 2 - j, j + 1))
            off = 16 * 2 * m
            faces.append(tuple(off + i for i in (j, j + 1, 2 * m - 2 - j, 2 * m - 1 - j)))
        s.add(
            Mesh([p for v in sections for p in v], faces),
            'paving',
            name='塞北雪原',
            group='terrain',
            texture='shanxi_snow_fields_aerial',
            subdivide=1,
        )


def town(s, rng):
    prototypes = [house(i) for i in range(6)]
    # Organic running-bond staggered ward layout (breaks rigid 26m checkerboard whitebox grid!)
    lots = []
    for j in range(-13, 14):
        for i in range(-13, 14):
            # Brick-bond stagger on alternate rows + organic alley setbacks (breaks grid corridors!)
            stagger_x = 11.2 if (j % 2) else 0.0
            x = 24.6 * i + stagger_x + rng.uniform(-1.0, 1.0)
            y = 24.4 * j + rng.uniform(-0.9, 0.9)
            r = hypot(x, y)
            if not 114 <= r <= 316:
                continue
            if abs(x) < 107 and -90 < y < 104:
                continue
            if (abs(x) < 28.5 and y < 0) or abs(x) < 11.5 or abs(y) < 11.5:
                continue
            if all(max(abs(x - a), abs(y - b)) > 22.15 for a, b in lots):
                lots.append((x, y))
    rng.shuffle(lots)
    if len(lots) < 300:
        raise ValueError(f'Not enough organic town lots: {len(lots)}')
    for k, (x, y) in enumerate(lots[:300]):
        style = (k + int(abs(x / 21)) + int(abs(y / 29))) % 6
        # Slight organic alley yaw variation on outer compounds while keeping cardinal urban grain
        base_yaw = rng.choice((0.0, 0.0, pi, pi / 2, -pi / 2))
        jitter_yaw = rng.uniform(-0.055, 0.055) if hypot(x, y) > 195 else rng.uniform(-0.02, 0.02)
        scatter(
            s,
            prototypes[style],
            'town/' + HOUSES[style],
            (x, y, grade(x, y)),
            base_yaw + jitter_yaw,
            rng.uniform(0.82, 1.06),
        )

    # Open snow-bordered axial avenues
    for axis in (0, 1):
        for j in range(-12, 12):
            a = (j + 0.5) * 26
            if abs(a) < 111:
                continue
            x, y = (a, 0.0) if not axis else (0.0, a)
            sections = []
            for n in range(14):
                d = a - 13 + 2 * n
                row = []
                for v, z in [
                    (-4.315, -0.33),
                    (4.315, -0.33),
                    (4.315, 0.023),
                    (0.0, 0.057),
                    (-4.315, 0.023),
                ]:
                    u, t = (d, v) if not axis else (-v, d)
                    row.append((u, t, grade(u, t) + z))
                sections.append(row)
            s.add(
                loft(sections),
                'walk',
                name='南御道' if axis and y < 0 else '北街' if axis else '东街' if x > 0 else '西街',
                group='lane',
                texture='shanxi_winter_ground',
                subdivide=1,
            )

    # Snow-drifted winter cart tracks along alleys
    for i in range(-11, 12):
        for axis in (0, 1):
            d = (i + 0.5) * 26
            for j in range(-12, 12):
                x, y = (d, j * 26 + 13) if axis else (j * 26 + 13, d)
                if not 124 < hypot(x, y) < 316 or (abs(x) < 41 and y < 0):
                    continue
                if abs(x) < 108 and abs(y) < 108:
                    continue
                for q in (-1, 1):
                    a, b = (x + q * 1.83, y) if axis else (x, y + q * 1.83)
                    width = rng.uniform(0.32, 0.64)
                    track = drift((i * 17 + j + q * 3) % 8)
                    s.add(
                        track,
                        'snow',
                        (a, b, grade(a, b) - 0.015),
                        (0, 0, axis * pi / 2),
                        (25.95, width, 0.125),
                        name='车辙积雪',
                        group='lane',
                    )

    # Dense outer snow-laden pine groves + northern Hengshan foothill evergreen forest belts (r = 118..685 m)!
    # ALL 7 prototypes are lush dark-emerald snow-laden conifers (ZERO leafless brown stick trees!).
    woods = [cypress(75 + i, bare=False) for i in range(7)]
    trees = []
    # 1) Town interstitial & avenue windbreak trees (r = 118..318 m)
    for i in range(-12, 13):
        for j in range(-12, 13):
            x, y = 24.5 * i + 12.2 + rng.uniform(-2.0, 2.0), 24.5 * j + 12.2 + rng.uniform(-2.0, 2.0)
            if 118 < hypot(x, y) < 318 and (abs(x) > 16 or y > 110):
                if abs(x) < 104 and -88 < y < 102:
                    continue
                if y < -82 and abs(x) < 46:
                    continue
                trees.append((x, y, rng.uniform(0.72, 1.14)))
    # 2) Full 360-degree outer farmland windbreaks & clustered snow-pine copses (r = 325..665 m)
    for ring_r in (335, 378, 425, 478, 535, 595, 655):
        n_belt = 52
        for k in range(n_belt):
            ang = tau * (k + rng.uniform(-0.24, 0.24)) / n_belt + 0.17 * (ring_r % 11)
            rr = ring_r + rng.uniform(-18.0, 18.0)
            x, y = rr * cos(ang), rr * sin(ang)
            if y < -82 and abs(x) < 48:
                continue
            trees.append((x, y, rng.uniform(0.95, 1.55)))
            # Organic clustered pine copses (2-3 companion trees) so hills read wooded, NEVER bald!
            for _ in range(2 if y > 80 else 1):
                tx2, ty2 = x + rng.uniform(-14, 14), y + rng.uniform(-14, 14)
                if ty2 < -82 and abs(tx2) < 48:
                    continue
                trees.append((tx2, ty2, rng.uniform(0.85, 1.48)))
    # 3) Dedicated lush Northern / NW / NE Hengshan Foothill Forest Belt directly behind the town!
    # Directly populates the exact background horizon seen in Shot 1 (0048), Shot 5 (0610), and Shot 9 (1680)!
    for k in range(420):
        x = rng.uniform(-460.0, 460.0)
        y = rng.uniform(285.0, 675.0)
        if hypot(x, y) < 322.0 or hypot(x, y) > 700.0:
            continue
        trees.append((x, y, rng.uniform(1.05, 1.72)))
    # 4) Avenue-flanking winter windbreak alleys along North/East/West roads (keep Shot 1 South axis wide clear!)
    for dist_m in range(135, 575, 22):
        for side in (-1, 1):
            trees.append((side * 15.0, dist_m, rng.uniform(0.92, 1.25)))
            trees.append((dist_m, side * 15.5, rng.uniform(0.88, 1.20)))
            trees.append((-dist_m, side * 15.5, rng.uniform(0.88, 1.20)))

    rng.shuffle(trees)
    for k, (x, y, sc) in enumerate(trees[:1250]):
        p = k % 7
        scatter(s, woods[p], f'grove/{p}', (x, y, grade(x, y)), rng.random() * tau, sc)


@lru_cache(None)
def drift(seed):
    """Taper both ends of a wind-packed snow bank and feather its exposed edge."""
    rng = Random(seed)
    phase = rng.uniform(0.0, tau)
    rings = []
    for k in range(33):
        u = k / 32
        x = u - 0.5
        fall = 0.078 + 0.922 * sin(pi * u) ** 0.64
        spread = fall * (0.84 + 0.11 * sin(12 * u + phase) + 0.089 * sin(31 * u))
        high = fall * (0.78 + 0.18 * cos(14 * u + phase) + 0.09 * cos(23 * u + 1))
        rings.append(
            [
                (x, v * spread, z * high)
                for v, z in [
                    (-0.58, -0.23),
                    (0.45, -0.23),
                    (0.45, 0.33),
                    (0.265, 0.84),
                    (0.152, 0.96),
                    (-0.031, 0.87),
                    (-0.385, 0.338),
                    (-0.58, 0.044),
                ]
            ]
        )
    return loft(rings)


def snow_banks(s):
    """Sculpted winter snow drifts on podium stairs, foundation walls, avenue kerbs & courtyard walls."""
    from .specs import COS, PODIUM

    rng = Random(520)
    w = PODIUM['lower_square_width'] / 2
    h = PODIUM['lower_square_height']
    d = PODIUM['upper_oct_diameter'] * COS / 2
    for i in (0, 2, 4, 6):
        for sign in (-1, 1):
            for start, end, bottom, top, width, n in [
                (w + 6.67, w + 3.78, 0, h, 7, 9),
                (d + 5.85, d - 0.02, h, PODIUM['total_podium_height'], 5.56, 17),
            ]:
                step = (start - end) / n
                for j in range(n):
                    a = width / 2 - rng.uniform(0.26, 0.34)
                    loc = face(
                        i,
                        sign * a,
                        start - (j + 0.58) * step,
                        bottom + (j + 1) * (top - bottom) / n - 0.004,
                    )
                    s.add(
                        drift(rng.randrange(8)),
                        'snow',
                        loc,
                        (0, 0, i * pi / 4),
                        (rng.uniform(0.42, 0.82), step * 0.84, rng.uniform(0.072, 0.135)),
                        group='site',
                        name='踏跺雪',
                    )
            a = 7.1
            while a < w - 0.24:
                length = min(rng.uniform(2.9, 6.8), w - a)
                s.add(
                    drift(rng.randrange(8)),
                    'snow',
                    face(i, sign * (a + length / 2), w + 0.187, -0.005),
                    (0, 0, i * pi / 4),
                    (length + 0.52, rng.uniform(0.88, 1.55), rng.uniform(0.18, 0.34)),
                    group='site',
                    name='台基雪',
                )
                a += length
    # Soft low snowdrifts tucked outside the bluestone avenue kerbs (zero white cutout strips on walkway!)
    for side in (-1, 1):
        for k in range(8):
            yy = -32.0 - k * 5.6
            s.add(
                drift((k + int(side > 0)) % 8),
                'snow',
                (side * 6.85, yy, -0.045),
                (0, 0, pi / 2),
                (6.8, rng.uniform(1.65, 2.35), rng.uniform(0.045, 0.085)),
                group='site',
                name='甬道雪',
            )
    # Carved stone tree pits (树池) + winter snow root collars around courtyard hero cypresses (no bare roots on flat stone!)
    # (Podium snow dusting is driven smoothly by the procedural stone shader — zero hard-edged white cutout blobs!)
    for tx, ty, _ in HERO_TREES:
        if hypot(tx, ty) < 74.0:
            s.add(cylinder(1.55, 0.34, 8, 1.48), 'stone', (tx, ty, 0.14), group='site', name='古柏树池')
            s.add(sphere(1.38, 1.38, 0.24, 12, 6), 'snow', (tx, ty, 0.20), group='site', name='树池积雪')
    # East/West enclosure wall roof tiles + continuous snow cap
    for side in (-1, 1):
        s.add(
            box(1.07, 168, 0.29),
            'tile',
            (95 * side, 7, 3.205),
            name='墙瓦',
            group='site',
            texture='roof_tiles_snow',
            subdivide=4,
        )
        s.add(
            box(0.86, 167.0, 0.14, 0.03),
            'snow',
            (95 * side, 7, 3.38),
            name='墙顶雪',
            group='site',
        )
    # South & North enclosure wall snow caps
    for j in (-1, 1):
        s.add(box(84.2, 0.90, 0.14, 0.03), 'snow', (53 * j, -77, 3.32), name='南墙雪', group='site')
    s.add(box(189.0, 0.86, 0.14, 0.03), 'snow', (0, 91, 3.36), name='北墙雪', group='site')


def forecourt(s):
    # Profiled bronze-lipped stone burner on the south processional centreline + snow rim
    p = (0, -39.2, 0.02)
    s.add(
        lathe(
            [
                (1.02, 0),
                (1.02, 0.215),
                (0.82, 0.29),
                (0.47, 0.37),
                (0.36, 0.94),
                (0.61, 1.025),
                (0.91, 1.34),
                (0.99, 1.62),
                (0.87, 1.65),
                (0.71, 1.38),
                (0.09, 1.29),
            ],
            32,
        ),
        'stone',
        p,
        group='site',
        name='石香炉',
    )
    s.add(torus(0.965, 0.051, 32, 8), 'bronze', (0, p[1], 1.644), name='炉口', group='site')
    for i in range(16):
        a = i * tau / 16
        s.add(
            sphere(0.20, 0.09, 0.17, 10, 5),
            'ashlar',
            (0.75 * sin(a), p[1] - 0.75 * cos(a), 1.315),
            (0, 0, a),
            name='刻莲',
            group='site',
        )
    # Historic carved Imperial Steles (古碑) flanking the ceremonial stone avenue (matching 01_full_exterior_2025.jpg!)
    for side in (-1, 1):
        sx, sy = side * 9.8, -48.5
        s.add(box(1.52, 0.96, 0.56, 0.03), 'stone', (sx, sy, 0.28), name='碑座', group='site')
        s.add(box(1.08, 0.32, 2.65, 0.02), 'ashlar', (sx, sy, 1.85), name='古碑身', group='site')
        s.add(box(1.24, 0.44, 0.72, 0.04), 'stone', (sx, sy, 3.45), name='螭首碑额', group='site')
        s.add(box(1.18, 0.38, 0.12, 0.03), 'snow', (sx, sy, 3.84), name='碑顶雪', group='site')

    # Authentic hexagonal dark-wood framed crimson palace lanterns anchored cleanly to outer central/side gate eaves
    for lx in (-9.35, -3.15, 3.15, 9.35):
        is_mid = abs(lx) < 4.5
        eave_z = 9.47 if is_mid else 6.63
        lz = 8.32 if is_mid else 5.62
        ly = -78.28
        s.rod((lx, ly, lz + 0.22), (lx, ly, eave_z), 0.016, 'iron', n=6, group='site', name='灯链')
        s.add(
            lathe([(0.195, 0.0), (0.215, 0.018), (0.125, 0.072), (0.036, 0.115)], 6),
            'timberDark',
            (lx, ly, lz + 0.115),
            group='site',
            name='灯盖',
        )
        s.add(cylinder(0.18, 0.24, 6), 'lanternGlow', (lx, ly, lz), group='site', name='宫灯')
        for dz in (-0.112, 0.112):
            s.add(torus(0.182, 0.016, 6, 4), 'timberDark', (lx, ly, lz + dz), group='site', name='灯框')
        for k in range(6):
            ang = k * tau / 6
            rx, ry = lx + 0.18 * cos(ang), ly + 0.18 * sin(ang)
            s.rod((rx, ry, lz - 0.122), (rx, ry, lz + 0.122), 0.013, 'timberDark', n=6, group='site', name='灯框')
        s.add(
            lathe([(0.032, -0.095), (0.120, -0.042), (0.190, 0.0), (0.182, 0.015)], 6),
            'timberDark',
            (lx, ly, lz - 0.12),
            group='site',
            name='灯底',
        )
        s.rod((lx, ly, lz - 0.29), (lx, ly, lz - 0.20), 0.020, 'red', n=6, group='site', name='灯穗')

    snow_banks(s)
    for x in (-10.0, -3.6, 3.6, 10.0):
        for j in range(3):
            s.add(
                torus(0.395, 0.036, 24, 7), 'bronze', (x, -77, 2.78 + 0.15 * j), group='site', name='门箍'
            )
        for side in (-1, 1):
            s.add(
                lathe([(0.105, 0), (0.145, 0.09), (0.123, 0.187), (0.055, 0.264)], 8),
                'elmLight',
                (x + side * 0.46, -77.11, 2.60),
                name='门墩莲饰',
                group='site',
            )


def hall_trim(s, i, x, d, w):
    def here(u, v, z):
        return face(i, x + u, d + v, z)

    rot = (0, 0, i * pi / 4)

    def add(name, mat, pos, size, **kw):
        s.add(box(*size), mat, pos, rot, group='site', name=name, **kw)

    add('配殿彩枋', 'elmRed', here(0, -5.97, 4.37), (w + 0.47, 0.29, 0.54), texture='polychrome_beam')
    # Sculpted snow cap along hall main ridge
    s.add(box(w + 3.6, 0.44, 0.15, 0.04), 'snow', here(0, 0, 7.72), rot, group='site', name='殿脊雪')
    for a in range(10):
        t = w * ((a + 0.5) / 10 - 0.5)
        for j in range(-5, 6):
            add('配殿直棂', 'timber', here(t + j * w * 0.0068, -5.167, 2.72), (0.036, 0.095, 1.746))
        for j in range(9):
            add('配殿横棂', 'elmLight', here(t, -5.155, 1.88 + j * 0.203), (w * 0.081, 0.092, 0.043))
        add('配殿裙板', 'lacquer', here(t, -5.147, 1.11), (w * 0.076, 0.071, 1.26))
    side = 1 if cos(i * pi / 4) < 0 else -1
    for j in range(round(w * 2)):
        t = (j / (round(w * 2) - 1) - 0.5) * w
        z = 4.50 + 0.49 * (2 * t / (w + 3)) ** 6
        s.add(
            cylinder(0.002, 0.14 + 0.102 * (1 + sin(j * 47 + i)), 6, 0.027),
            'ice',
            here(t, side * 7.218, z - 0.126),
            group='site',
            name='冰凌',
        )


def build(s, terrace, gate, precinct, swifts):
    s.film_library = {}
    rng = Random(1056)
    s.add(
        cylinder(95.03, 0.24, 256),
        'paving',
        (0, 0, -0.12),
        name='院地',
        group='site',
        texture='courtyard_bluestone_snow',
        subdivide=2,
    )
    terrain(s)
    terrace(s, rng)
    gate(s)
    # 12 distinct sculpted hero cypress prototypes instanced across all 28 lush temple courtyard positions
    hero_protos = [cypress(1024 + k, True) for k in range(12)]
    for j, (x, y, h) in enumerate(HERO_TREES):
        k = j % 12
        scatter(s, hero_protos[k], f'hero/{k:02}', (x, y, 0), rng.uniform(0, tau), h / 9.2)
    precinct(s, rng)
    forecourt(s)
    town(s, rng)
    for name, (radius, lo, hi) in PANORAMAS.items():
        s.add(
            panorama(radius, lo, hi),
            'mountain',
            texture=name,
            group='landscape',
            name='北岳远景',
            shadow=False,
        )
    swifts(s, rng)
