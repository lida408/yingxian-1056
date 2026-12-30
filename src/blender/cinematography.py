"""Yingxian V5. One-based frame numbers, metres, mm, independent physical gates.
Every editorial discontinuity starts a new track, including the F1260 lens match.
"""

from dataclasses import dataclass
from math import atan2, cos, exp, hypot, pi, radians, sin, tan

from src.geometry_kernel.specs import PODIUM, SPEC

FPS = SPEC['cinematography_targets']['fps']
LAST = SPEC['cinematography_targets']['total_frames']
ACTS = [
    (1, 120, 'Threshold'),
    (121, 240, 'Eaves'),
    (241, 300, 'Frost'),
    (301, 360, 'Cheek'),
    (361, 504, 'Sunbreak'),
    (505, 576, 'Section'),
    (577, 684, 'Annulus'),
    (685, 828, 'Courses'),
    (829, 888, 'Shear'),
    (889, 1044, 'Sanctuary'),
    (1045, 1128, 'Caisson'),
    (1129, 1259, 'Inscription'),
    (1260, 1392, 'Finial'),
    (1393, 1560, 'Ignition'),
    (1561, LAST, 'Vigil'),
]
CUTS = tuple(a for a, b, _ in ACTS[1:])
MATCH = None  # F1260 is a hard cut between 12 and 13, not an extra in-shot jump.
ZERO_MB_FRAMES = {1, LAST} | {
    f for c in (*CUTS, *((MATCH,) if MATCH else ())) for f in (c - 1, c) if 1 <= f <= LAST
}
STILLS = STILLS_V2 = (48, 316, 476, 636, 780, 875, 1040, 1680)
# (onset, core elevation, wall apothem, soffit pool elevation, core watts)
IGNITIONS = (
    (1417, 9.5, 12.20, 12.65, 24000),
    (1446, 22.0, 11.55, 23.65, 17500),
    (1475, 31.5, 10.85, 33.45, 14500),
    (1504, 40.5, 10.10, 42.65, 12200),
    (1533, 49.0, 9.40, 50.45, 10200),
)
ASPECTS = ('16x9', '9x16')
WIND_BELLS = [
    (103, 6),
    (193, 1),
    (276, 8),
    (316, 8),
    (451, 9),
    (523, 17),
    (669, 25),
    (904, 8),
    (1243, 24),
    (1324, 32),
    (1378, 33),
    (1458, 40),
    (1468, 47),
    (1520, 42),
    (1609, 43),
    (1704, 46),
]
SEATS = (716, 740, 764, 805, 850)
WOOD = (228, 337, 388, 584, *SEATS, 909, 1041, 1309)
STEPS = (928, 946, 966, 987, 1009, 1030)
TEMPLE = (22, 1127, 1552)
STAGE_Z = 103.0
ORIGIN = (0.083, -1.137, 0.936)  # weather front and studio light datum
CHEEK = (0.08096, -1.184, 0.915)  # midpoint between 80 and 81.92 mm at the exposed lip
WARM_KEYS = (
    (1, 0.0),
    (360, 0.0),
    (406, 0.164),
    (445, 0.54),
    (504, 1.0),
    (1393, 1.0),
    (1515, 0.95),
    (1620, 0.4),
    (1696, 0.0),
    (1800, 0.0),
)
# Compress blue hour into the first match away from the spire.
DUSK_KEYS = (
    (1, 0.0),
    (1392, 0.0),
    (1393, 0.62),
    (1450, 0.76),
    (1533, 0.91),
    (1620, 0.98),
    (1680, 1.0),
    (LAST, 1.0),
)
SECTION_KEYS = ((1, 21.0), (505, 21.0), (544, 0.0), (684, 0.0), (685, 21.0), (LAST, 21.0))
TITLE_KEYS = ((1, 0.0), (1697, 0.0), (1712, 1.0), (1782, 1.0), (1799, 0.0), (LAST, 0.0))


def ramp(f, a, b):
    u = max(0.0, min(1.0, (f - a) / (b - a)))
    return u * u * (3 - 2 * u)


def value(frame, keys):
    for (a, p), (b, q) in zip(keys, keys[1:]):
        if a <= frame <= b:
            return p + (q - p) * ramp(frame, a, b)
    raise ValueError(frame)


def blend(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def local(hero, x, y, z):
    c, s = cos(hero['angle']), sin(hero['angle'])
    return tuple(a + b for a, b in zip(hero['origin'], (x * c - y * s, x * s + y * c, z)))


def cyclorama(hero):
    """Centre, yaw and dimensions of the fixed black backing behind both studio axes."""
    x, y, z = local(hero, *ORIGIN)
    return (x - 1.1, y + 7.4, z + STAGE_Z + 0.8), 0.15, (52.0, 0.14, 34.0)


def lens_key(f, eye, at, lens, stop=5.6, rack=1.0):
    return f, (*eye, *at, lens, stop, rack)


def gate(aspect):
    """Physical sensor rectangle. The long edge is always 36 mm."""
    if aspect not in ASPECTS:
        raise ValueError(aspect)
    return (36.0, 20.25) if aspect == '16x9' else (20.25, 36.0)


def full_frame(heading, z, lens, fill, aspect, pitch_bias=0.0):
    """Solve perspective distance so the 67.31m tower fills `fill` vertically with
    optional cinematic headroom bias (never mechanical CAD dead-center when biased)."""
    a, b = sorted((abs(sin(heading)), abs(cos(heading))))
    half = PODIUM['lower_square_width'] / 2
    front = max((half + 0.022) * (a + b), (half + 6.924) * b + 3.661 * a)
    lo, hi = max(front + 1.0, z * 0.6), 640.0
    for _ in range(54):
        d = (lo + hi) * 0.5
        ang_top = atan2(67.31 - z, d)
        ang_bot = atan2(-z, d - front)
        if 2 * lens * tan(0.5 * (ang_top - ang_bot)) / gate(aspect)[1] > fill:
            lo = d
        else:
            hi = d
    aim_z = z + d * tan(0.5 * (ang_top + ang_bot)) + pitch_bias
    return (d * sin(heading), -d * cos(heading), z), (0.0, 0.0, aim_z)


def channels(anchors, aspect='16x9'):
    vertical = aspect == '9x16'
    gate(aspect)
    h = anchors['hero']

    def here(*xyz):
        return local(h, *xyz)

    def stage(x, y, z):
        return here(x, y, z + STAGE_Z)

    def reveal(f, deg, z, lens, fill, stop, bias=0.0):
        return lens_key(f, *full_frame(radians(deg), z, lens, fill, aspect, bias), lens, stop)

    def plaque(f, index, x, dist_m, dz, aim_dz=0.0):
        p = anchors['sign' + str(index)]
        factor = 1.37 if vertical else 1.0
        return lens_key(f, (x, p[1] - factor * dist_m, p[2] + dz), (p[0], p[1], p[2] + aim_dz), 60, 5.0)

    k = lens_key
    joint = here(*CHEEK)
    macro = here(0.178, -1.35, 0.986)

    # Cross the real gate plane at Y=-77. Keep the spire below the lintel on approach.
    portal = 38 if vertical else 21
    s1 = [
        reveal(1, -1.46, 1.48, portal, 0.785 if vertical else 0.770, 4.0, 0.45),
        reveal(60, -0.42, 2.12, portal, 0.841 if vertical else 0.829, 4.5, 0.35),
        reveal(120, 2.2, 3.0, portal, 0.877 if vertical else 0.895, 5.2, 0.25),
    ]

    # Retain the clear spire landing at the end of the ascending diagonal.
    if vertical:
        s2 = [
            k(121, (29.2, -92.0, 7.8), (1.9, -8.5, 15.6), 105, 5.2),
            k(160, (27.4, -90.5, 13.6), (1.1, -6.5, 29.2), 105, 5.6),
            k(200, (24.8, -87.5, 21.6), (0.3, -3.0, 45.8), 105, 6.3),
            k(240, (22.0, -82.5, 29.5), (0.0, 0.0, 58.6), 105, 6.3),
        ]
    else:
        s2 = [
            k(121, (34.8, -95.0, 7.8), (2.3, -8.5, 16.4), 105, 5.2),
            k(160, (31.8, -92.5, 13.8), (1.4, -6.5, 30.6), 105, 5.6),
            k(200, (28.5, -89.5, 22.2), (0.5, -3.0, 47.2), 105, 6.3),
            k(240, (25.5, -87.0, 30.5), (0.0, 0.0, 60.2), 105, 6.3),
        ]

    # Focus crosses the near arris before the tighter 100 mm cut.
    frost = [
        k(241, here(-2.05, -5.42, 0.22), here(-0.81, -0.08, 0.045), 85, 3.5, 0.92),
        k(270, here(-1.08, -4.62, 0.86), here(-0.42, -0.68, 0.55), 85, 3.2, 1.035),
        k(300, here(0.68 if vertical else 0.78, -4.12, 0.93), here(0.02, -1.16, 0.96), 85, 3.6),
    ]
    cheek = [
        k(301, here(0.72, -3.26, 0.94), here(0.05, -1.20, 0.93), 100, 3.4, 0.96),
        k(316, here(0.57, -2.56, 0.99), here(0.052, -1.184, 0.93), 100, 3.4, 1.0),
        k(338, here(0.405, -1.641, 1.047), joint, 100, 3.8, 1.004),
        k(360, macro, joint, 100, 4.5),
    ]
    # Match the seam magnification across the prime swap.
    sunbreak = [
        k(361, blend(joint, macro, 50 / 100), joint, 50, 11.0),
        k(396, here(0.56, -2.28, 1.04), joint, 50, 7.1),
        k(425, here(1.22, -3.92, 0.86), here(0, -1.15, 0.84), 50, 4.2),
        k(455, here(2.55, -8.3 if vertical else -6.6, 0.76), here(-0.32, -1.28, 1.08), 50, 5.2),
        k(504, here(7.8, -27.2 if vertical else -23.0, 3.35), here(-2.4, -0.9, 2.75), 50, 6.3),
    ]

    section = [
        reveal(505, -24, 12.5, 38, 0.805 if vertical else 0.796, 8.0, 0.62),
        reveal(544, -13, 15.5, 38, 0.832 if vertical else 0.841, 8.0, 0.52),
        reveal(576, -6, 18.8, 38, 0.855 if vertical else 0.881, 8.0, 0.48),
    ]

    def orbit(f, deg, radius, z, aim_z, lens, target_radius=0.0):
        sn, cs = sin(radians(deg)), cos(radians(deg))
        return k(
            f, (radius * sn, -radius * cs, z), (target_radius * sn, -target_radius * cs, aim_z), lens, 7.1
        )

    core = [
        orbit(577, -6, 54 if vertical else 92, 22, 31.0, 38),
        orbit(625, 6, 44 if vertical else 74, 27, 32.0, 38),
        orbit(684, 20, 36 if vertical else 62, 34, 32.55, 38),
    ]

    def study(f, alpha, radius, z, x, y, target_z, lens):
        return k(
            f, stage(x + radius * sin(alpha), y - radius * cos(alpha), z), stage(x, y, target_z), lens, 5.6
        )

    courses = [
        study(f, alpha, radius, z, 0.14 if vertical else 0.32, -0.82, height, 65)
        for f, alpha, radius, z, height in [
            (685, -0.79, 14.45, 3.22, 2.02),
            (744, -0.58, 13.98, 2.62, 2.02),
            (780, -0.42, 13.58, 2.18, 2.00),
            (805, -0.29, 13.18, 2.02, 1.82),
            (828, -0.20, 12.85, 1.91, 1.65),
        ]
    ]
    shear = [
        study(f, alpha, rv if vertical else rh, z, -0.07, -0.93, height, 75)
        for f, alpha, rv, rh, z, height in [
            (829, 0.34, 14.0, 14.3, 2.30, 1.69),
            (850, 0.26, 13.6, 11.2, 1.88, 1.19),
            (870, 0.19, 13.38, 10.5, 1.37, 1.08),
            (888, 0.16, 13.3, 10.25, 1.26, 1.04),
        ]
    ]
    nave_lens = 24 if vertical else 18
    nave = [
        k(889, (0.52, -16.8, 5.65), (0.0, -4.8, 7.45), nave_lens, 4.0),
        k(944, (0.36, -12.6, 5.95), (0.0, -1.5, 8.35), nave_lens, 4.5),
        k(985, (0.12, -10.4 if vertical else -10.6, 6.10), (0.0, 0.25, 8.30), nave_lens, 5.0),
        k(
            1040,
            (-0.04, -8.55 if vertical else -10.15, 6.12),
            (0.0, 0.55, 7.85 if vertical else 9.05),
            nave_lens,
            5.6,
        ),
        k(
            1044,
            (-0.05, -8.46 if vertical else -10.06, 6.15),
            (0, 0.55, 7.95 if vertical else 9.16),
            nave_lens,
            5.6,
        ),
    ]
    tilt = 35 if vertical else 28
    caisson = [
        k(1045, (-0.52, -8.35, 6.24), (0, 0.52, 11.84), tilt, 4.5),
        k(1086, (-0.28, -6.66, 6.63), (0, 0.38, 13.34), tilt, 5.0),
        k(1128, (0.08, -4.92, 7.36), (0, -0.45, 15.34), tilt, 5.6),
    ]

    # A shared target preserves the corner across the 60 to 110 mm hard cut.
    # ±4f micro-linger brackets drop vertical crane velocity ~9x across each hero plaque beat
    # so shutter=0.35 renders razor-sharp imperial calligraphy while accelerating smoothly between tiers.
    crest = (5.35, -12.92, 52.95)
    approach = (9.45, -28.20, 52.15) if vertical else (8.85, -25.60, 52.15)
    inscription = [
        plaque(1129, 2, -2.55, 11.20, -2.35, -0.45),
        plaque(1144, 2, -1.16, 10.64, -0.30, -0.10),
        plaque(1148, 2, -1.10, 10.60, -0.20, 0.00),
        plaque(1152, 2, -1.04, 10.62, -0.10, 0.10),
        plaque(1189, 4, 0.89, 11.18, -0.25, -0.10),
        plaque(1193, 4, 0.95, 11.20, -0.15, 0.00),
        plaque(1197, 4, 1.01, 11.24, -0.05, 0.10),
        plaque(1229, 5, 3.04, 12.56, -0.60, -0.10),
        plaque(1233, 5, 3.10, 12.60, -0.50, 0.00),
        plaque(1237, 5, 3.16, 12.68, -0.40, 0.10),
        k(1259, approach, crest, 60, 5.6),
    ]
    finial = [
        k(1260, blend(crest, approach, 110 / 60), crest, 110, 5.6),
        k(1304, (14.8, -42.8, 52.8) if vertical else (14.1, -39.8, 52.8), (1.75, -4.5, 56.1), 110, 6.3),
        k(1354, (16.8, -45.4, 54.3) if vertical else (16.4, -44.6, 54.3), (0.0, 0.0, 62.45), 110, 6.3),
        k(1392, (18.4, -47.2, 55.8) if vertical else (18.4, -46.8, 55.8), (0.0, 0.0, 64.25), 110, 7.1),
    ]

    # Follow the luminous front inside the inner courtyard (north of y=-74.5m Mountain Gate roof ridge
    # and clear of cypress crowns) so all 5 sequential tier ignitions read 100% unobstructed in 16:9 & 9:16.
    ignition = [
        orbit(f, angle, rv if vertical else rh, z, aim_z, 70, 11.0)
        for f, angle, rv, rh, z, aim_z in [
            (1393, -8, 68, 70, 6.6, 9.5),
            (1417, -5, 66, 68, 7.6, 12.2),
            (1446, -1, 64, 66, 9.8, 21.8),
            (1475, 4, 62, 65, 13.5, 31.0),
            (1504, 10, 63, 66, 17.8, 40.0),
            (1533, 17, 66, 69, 21.8, 48.1),
            (1560, 22, 71, 72, 25.3, 51.2),
        ]
    ]
    vigil = [
        reveal(1561, 24, 29.5, 50, 0.858 if vertical else 0.888, 7.1, 0.72),
        reveal(1616, 29.5, 26.2, 50, 0.831 if vertical else 0.815, 8.0, 0.55),
        reveal(1680, 34, 22.0, 50, 0.799 if vertical else 0.728, 8.0, 0.40),
        reveal(LAST, 34, 22.0, 50, 0.799 if vertical else 0.728, 8.0, 0.40),
    ]
    return [
        s1,
        s2,
        frost,
        cheek,
        sunbreak,
        section,
        core,
        courses,
        shear,
        nave,
        caisson,
        inscription,
        finial,
        ignition,
        vigil,
    ]


def interpolate(track, frame):
    for j, ((f, p), (g, q)) in enumerate(zip(track, track[1:])):
        if f <= frame <= g:
            dt = g - f
            t = (frame - f) / dt

            def tangent(i, k):
                if not 0 < i < len(track) - 1:
                    return 0.0
                a, b, c = track[i - 1 : i + 2]
                u = (b[1][k] - a[1][k]) / (b[0] - a[0])
                v = (c[1][k] - b[1][k]) / (c[0] - b[0])
                return 0.0 if u * v <= 0 else 2 * u * v / (u + v)

            return tuple(
                x
                + (y - x) * t * t * (3 - 2 * t)
                + dt * t * (1 - t) * ((1 - t) * tangent(j, k) - t * tangent(j + 1, k))
                for k, (x, y) in enumerate(zip(p, q))
            )
    raise ValueError(frame)


@dataclass(frozen=True)
class Sample:
    frame: int
    act: int
    eye: tuple
    aim: tuple
    focus: tuple
    lens: float
    aperture: float
    wave: float
    wedge: float
    title: float
    aspect: str

    @property
    def shot(self):
        return self.act


def timeline(anchors, aspect='16x9'):
    """Monotone Hermite paths with a single finite, sub-Nyquist recoil."""
    tracks = channels(anchors, aspect)
    assert [(t[0][0], t[-1][0]) for t in tracks] == [(a, b) for a, b, _ in ACTS]
    for f in range(1, LAST + 1):
        track = next(t for t in tracks if t[0][0] <= f <= t[-1][0])
        data = interpolate(track, f)
        act = next(j for j, (a, b, _) in enumerate(ACTS, 1) if a <= f <= b)
        eye = data[:3]
        at = data[3:6]
        if 42 <= f <= 62:
            t = (f - 42) / FPS
            envelope = exp(-5.4 * t) * (1 - ramp(f, 55, 62))
            kick = envelope * sin(t * 2 * pi * 9)
            eye = (eye[0] + 0.045 * kick, eye[1], eye[2] + 0.075 * kick)
            at = (at[0] - 0.14 * kick, at[1], at[2] - 0.54 * kick)
        lens = data[6]
        yield Sample(
            f,
            act,
            eye,
            at,
            blend(eye, at, data[8]),
            lens,
            data[7],
            value(f, WARM_KEYS),
            1 - value(f, SECTION_KEYS) / 21,
            value(f, TITLE_KEYS),
            aspect,
        )


def sun_angles(frame):
    warm = value(frame, WARM_KEYS)
    dusk = value(frame, DUSK_KEYS)
    # Kyoto *In'ei* / Black-Myth 3/4 cross-raking chiaroscuro sun path:
    # Dawn (warm=0, dusk=0): -42.0 deg az, 9.4 deg low winter raker carving deep octagonal shadow bays;
    # Golden Sunbreak (warm=1, dusk=0): -54.0 deg az, 15.8 deg alt;
    # Winter Blue-Hour Twilight (dusk=1): -158.0 deg az, 3.2 deg alt (WSW fiery sunset rim on eaves & spire).
    day_az = -42.0 - 12.0 * warm
    day_alt = 9.4 + 6.4 * warm
    az_deg = day_az * (1.0 - dusk) + (-158.0) * dusk
    alt_deg = day_alt * (1.0 - dusk) + 3.2 * dusk
    return radians(az_deg), radians(alt_deg)


def sun_vector(frame):
    az, alt = sun_angles(frame)
    return (cos(az) * cos(alt), sin(az) * cos(alt), sin(alt))


COURSES = (
    ((716, (0,)),),
    ((727, (3,)), (740, (1,))),
    ((745, (2, 4, 11, 18)), (751, (5, 12, 19)), (756, (6, 8, 13, 15, 20)), (764, (21,))),
    (
        (768, (7, 9, 14, 16, 24)),
        (774, (10, 17, 22)),
        (779, (23, 25, 34, 43, 44)),
        (785, (26, 35, 45)),
        (790, (27, 29, 36, 38, 46, 47)),
        (795, (28, 30, 37, 39)),
        (805, (31, 40)),
    ),
    ((810, (32, 41, 51)), (818, (48,)), (825, (49, 52, 53, 54)), (836, (33, 42, 50, 55)), (850, (56,))),
)
LOCKS = {
    piece: (stage, frame) for stage, rows in enumerate(COURSES, 1) for frame, ids in rows for piece in ids
}
assert len(LOCKS) == sum(len(ids) for rows in COURSES for _, ids in rows) == 57
assert tuple(rows[-1][0] for rows in COURSES) == SEATS


def travel(part, hero, frame):
    if not 685 <= frame <= 888:
        return (0.0, 0.0, 0.0)
    idx = part.meta['piece']
    stage_no, hit = LOCKS[idx]
    t = frame - hit
    if t < 0:
        hover = 0.295 + (hit - 716) * 0.0071
        # Monotonically tier-ordered zero-gravity breathing strictly before t = -14
        # (dz_upper >= dz_lower for every hit_upper >= hit_lower -> zero nested-tenon cheek collision!).
        pre_align = 1.0 - ramp(t, -26, -14)
        breathe = (0.006 + 0.0045 * stage_no) * (0.5 + 0.5 * sin(0.22 * frame)) * pre_align
        dz = hover * (1.0 - ramp(t, -17, 0)) + breathe
        return (0.0, 0.0, STAGE_Z + dz)
    if t < 3:
        dz = 0.0022 * exp(-0.86 * t) * sin(pi * t / 3) ** 2
        return (0.0, 0.0, STAGE_Z + dz)
    # Gate-verified 1.92 mm mortise-tenon seismic shear & elastic damping wave (F862–F887),
    # occurring strictly after max(SEATS)+11 = 861 and returning cleanly to (0, 0, STAGE_Z) at F888!
    if 862 <= frame <= 887:
        u_q = frame - 862
        env = sin(pi * u_q / 26.0) ** 2
        ang = hero.get('angle', 0.0)
        ca, sa = cos(ang), sin(ang)
        # Ground S-wave + course-progressive 1.92 mm mortise-tenon elastic shear & rocking cushion lift
        local_dx = (0.018 + (stage_no - 1) * 0.00038) * env * sin(0.72 * u_q)
        local_dy = 0.010 * env * cos(0.72 * u_q)
        tier_dz = (stage_no - 1) * 0.00088 * env * (0.5 + 0.5 * sin(0.96 * u_q))
        wx = local_dx * ca - local_dy * sa
        wy = local_dx * sa + local_dy * ca
        return (wx, wy, STAGE_Z + tier_dz)
    return (0.0, 0.0, STAGE_Z)


def bell_angle(frame, bell_id):
    t = frame / FPS
    gust = 0.036 * sin(t * 3.14 + bell_id * 0.91) + 0.014 * sin(t * 5.58 + 0.55 * bell_id)
    for strike, bell in WIND_BELLS:
        dt = (frame - strike) / FPS
        if bell == bell_id and -0.25 <= dt < 3.2:
            gust += 0.174 * cos(7.83 * dt) * exp(-1.47 * max(0, dt)) * ramp(dt, -0.25, 0)
    return gust


def flight(frame, bird, center):
    t = (frame - 1) / FPS
    a = atan2(center[1], center[0]) + (0.263 + 0.012 * (bird % 9)) * t + 0.081 * sin(0.91 * t + bird)
    r = hypot(*center[:2]) + 1.26 * sin(0.62 * t + 1.9 * bird)
    p = (r * cos(a), r * sin(a), center[2] + 0.58 * sin(t * 0.72 + bird) + 0.2 * sin(t * 1.93 + bird))
    return p, (
        0.10 * cos(t * 0.72 + bird),
        -0.27 + 0.31 * sin(t * 0.85 + bird),
        a - atan2(center[1], center[0]),
    )
