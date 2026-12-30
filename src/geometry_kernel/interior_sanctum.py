"""Five sanctuaries, in the same metre/Z-up coordinates as the timber frame.

The heights and ensembles follow the 2021 survey, tables 1, 3, 5, 7 and 9
of https://doi.org/10.3390/rel15070802. The first floor is rescaled from
10.32 m to the commission's 11.0 m, *including* the three-register lotus.
Photo 06 informs the polychromy. Sculpting profiles, details of the garments,
poses, painted reliefs and the two caissons are interpretative.

Each figure has a local frame facing -Y. The carver's coordinates run from
0 at the seat to 1000 at the crown. This lets the twenty-six figures share
mesh data even though they differ in scale, aspect ratio, pose and colour.
"""

from functools import lru_cache
from math import asin, atan2, cos, exp, floor, pi, sin, sqrt, tau

from .core import (
    Mesh,
    Scene,
    box,
    cross,
    cylinder,
    dot,
    face,
    lathe,
    loft,
    rotation,
    sphere,
    sub,
    torus,
    unit,
)
from .specs import STORIES

C8 = cos(pi / 8)
PHASE = pi / 8
SIDES = (-1, 1)


def _mix(a, b, t):
    return a + t * (b - a)


def _cat(p, a, b, n, t):
    return a + 0.5 * t * (b - p + t * (2 * p - 5 * a + 4 * b - n + t * (3 * a - 3 * b + n - p)))


def _spline(rows, steps):
    """Catmull–Rom through guide sections, taper clamped at both ends."""
    if steps == 1:
        return rows
    out = []
    for i, (a, b) in enumerate(zip(rows, rows[1:])):
        p, n = rows[max(i - 1, 0)], rows[min(i + 2, len(rows) - 1)]
        for k in range(steps):
            out.append(tuple(_cat(*v, k / steps) for v in zip(p, a, b, n)))
    return out + [rows[-1]]


@lru_cache(maxsize=512)
def _stroke(path, n=6, samples=1, aspect=1, folds=0.0, normal_axis=None):
    """Variable-width stroke, circular or elliptical, with a transported frame."""
    route = _spline(path, samples)
    rows, u = [], None
    closed = all(abs(a - b) < 1.0e-8 for a, b in zip(route[0], route[-1]))
    if closed:
        route = route[:-1]
    for i, (x, y, z, r) in enumerate(route):
        if closed:
            a, b = route[i - 1], route[(i + 1) % len(route)]
            u = (0.0, -1.0, 0.0)
        else:
            a, b = route[max(i - 1, 0)], route[min(i + 1, len(route) - 1)]
        t = unit((b[0] - a[0], b[1] - a[1], b[2] - a[2]))
        if normal_axis is not None:
            nt = cross(normal_axis, t)
            if nt[0] * nt[0] + nt[1] * nt[1] + nt[2] * nt[2] > 1.0e-6:
                u = unit(nt)
                v = unit(cross(t, u))
            else:
                if u is None:
                    u = (1.0, 0.0, 0.0) if abs(t[0]) < 0.92 else (0.0, 1.0, 0.0)
                v = unit(cross(t, u))
                u = cross(v, t)
        else:
            if u is None:
                u = (1.0, 0.0, 0.0) if abs(t[0]) < 0.92 else (0.0, 1.0, 0.0)
            v = unit(cross(t, u))
            u = cross(v, t)
        row = []
        for j in range(n):
            phase = tau * j / n
            amplitude = max(0.00001, r)
            if folds:
                t_f = i / (len(route) - 1)
                w = 4.2 * tau * t_f + 1.7 * cos(phase) + 1.8 * sin(phase + 2.3 * t_f)
                amplitude *= 1 + folds * (
                    0.63 * cos(w) + 0.23 * cos(2 * w + 0.51) + 0.25 * sin(6 * phase + 1.5 * t_f)
                ) * sin(pi * t_f)
            A, B = amplitude * cos(phase), amplitude * sin(phase) * aspect
            row.append((x + A * u[0] + B * v[0], y + A * u[1] + B * v[1], z + A * u[2] + B * v[2]))
        rows.append(row)
    return loft(rows, closed=closed)


@lru_cache(maxsize=128)
def _volume(profile, n=16, samples=1, waves=0, relief=0, shift=0, anatomy=False):
    """Sculpt in horizontal sections (z, rx, ry, cx, cy), optional cloth folds."""
    rings = []
    z_shear = 0.025 if waves >= 14 else 0.004
    for z, rx, ry, cx, cy in _spline(profile, samples):
        row = []
        for j in range(n):
            a = tau * j / n
            drape = a * waves + shift + z_shear * z + 1.45 * sin(a * 2 + z * 0.009)
            m = 1.0 + relief * (sin(drape) + 0.35 * sin(2 * drape + 0.6))
            x, y = cx + rx * sin(a) * m, cy - ry * cos(a) * m
            if anatomy and cos(a) > 0:
                # Monumental Tang-Liao chest anatomy: broad pectorals, sternal groove,
                # graceful S-curved clavicles, suprasternal notch, and rounded ribcage.
                ax = abs(x)
                breast = exp(-(((ax - 68) / 59) ** 2) - ((z - 530) / 53) ** 2)
                upper_pec = exp(-(((ax - 76) / 52) ** 2) - ((z - 578) / 34) ** 2)
                sternum = exp(-((ax / 20) ** 2) - ((z - 548) / 68) ** 2)
                costal = exp(-(((ax - 66) / 58) ** 2) - ((z - 466) / 28) ** 2)
                rib = exp(-(((z - 446 - 0.0026 * (ax - 62) ** 2) / 14) ** 2) - ((ax - 60) / 58) ** 2)
                s_clav = 617 + 0.145 * ax + 4.8 * sin(pi * min(ax, 108.0) / 54.0)
                collar = exp(-(((z - s_clav) / 9.5) ** 2) - ((ax - 56) / 48) ** 2)
                fossa = exp(-(((z - (s_clav - 16)) / 10.5) ** 2) - ((ax - 68) / 34) ** 2)
                hollow = exp(-((x / 19) ** 2) - ((z - 631) / 15) ** 2)
                scm = exp(-(((ax - 23) / 9.5) ** 2) - ((z - 644) / 20) ** 2)
                y -= cos(a) * (
                    21.5 * breast
                    + 5.5 * upper_pec
                    - 9.2 * sternum
                    + 6.8 * costal
                    - 4.8 * rib
                    + 7.6 * collar
                    - 3.0 * fossa
                    - 9.4 * hollow
                    + 2.8 * scm
                )
            row.append((x, y, z))
        rings.append(row)
    return loft(rings)


@lru_cache(maxsize=128)
def _surface(mesh):
    # Index projected triangles, so piping actually follows the changing
    # silhouette of a sleeve even when viewed from the wide side of the bay.
    grid = {}
    for a, b, c in mesh.faces:
        x0, y0, z0 = mesh.vertices[a]
        x1, y1, z1 = mesh.vertices[b]
        x2, y2, z2 = mesh.vertices[c]
        det = (x1 - x0) * (z2 - z0) - (x2 - x0) * (z1 - z0)
        if det <= 1.0e-8:
            continue
        triangle = (
            x0,
            y0,
            z0,
            (z2 - z0) / det,
            (x0 - x2) / det,
            (z0 - z1) / det,
            (x1 - x0) / det,
            y1 - y0,
            y2 - y0,
        )
        for i in range(int(min(x0, x1, x2) // 32), int(max(x0, x1, x2) // 32) + 1):
            for j in range(int(min(z0, z1, z2) // 32), int(max(z0, z1, z2) // 32) + 1):
                grid.setdefault((i, j), []).append(triangle)
    return grid


@lru_cache(maxsize=192)
def _border(meshes, guide, samples, projection):
    strokes = []
    for x, z, r in _spline(guide, samples):
        front = None
        for mesh in meshes:
            for x0, y0, z0, a, b, c, d, yi, yj in _surface(mesh).get((x // 32, z // 32), ()):
                u, v = a * (x - x0) + b * (z - z0), c * (x - x0) + d * (z - z0)
                if u >= -1.0e-7 and v >= -1.0e-7 and u + v <= 1.0000001:
                    y = y0 + u * yi + v * yj
                    front = min(front, y) if front is not None else y
        if front is not None:
            strokes.append((x, front - r * projection, z, r))
    if len(strokes) < 2:
        raise ValueError('no support under the relief')
    return _stroke(tuple(strokes), n=8 if samples > 3 else 5)


def _sample(mesh, x, z):
    """Frontmost y of a triangle at x,z. Keep all embroidery bound to the carving."""
    value = None
    for x0, y0, z0, a, b, c, d, yi, yj in _surface(mesh).get((x // 32, z // 32), ()):
        u, v = a * (x - x0) + b * (z - z0), c * (x - x0) + d * (z - z0)
        if u >= -1.0e-7 and v >= -1.0e-7 and u + v <= 1.0000001:
            y = y0 + u * yi + v * yj
            value = min(value, y) if value is not None else y
    return value


@lru_cache(maxsize=100)
def _inlay(mesh, center, radii, twist, seed, film):
    """Irregular losses in the leaf, modeled as a fitted thin layer of exposed clay."""
    cx, cz = center
    rx, rz = radii
    n, m = ((84, 7) if film else (36, 5)) if rx + rz > 33 else ((34, 3) if film else (18, 2))
    cr = _sample(mesh, cx, cz)
    if cr is None:
        raise ValueError(('surface not under inlay', center))
    vertices = [(cx, cr - 1.03, cz)]
    faces = []
    for k in range(1, m + 1):
        t = k / m
        for j in range(n):
            a = tau * j / n
            irregular = (
                0.127 * sin(a * 3 + seed)
                + 0.116 * sin(a * 5 - seed * 0.75)
                + 0.071 * cos(a * 11 + seed * 1.3)
                + 0.06 * sin(a * 16 + seed)
                + 0.031 * sin(a * 24 + seed * 0.8)
            )
            r = t * (1 + irregular)
            u, v = rx * r * cos(a), rz * r * sin(a)
            x, z = cx + u * cos(twist) + v * sin(twist), cz + v * cos(twist) - u * sin(twist)
            y = _sample(mesh, x, z)
            if y is None:
                raise ValueError(('inlay overhang', center, x, z))
            vertices.append((x, y - 0.78 - 0.19 * t * cos(a * 9 + seed), z))
            a1, b1 = 1 + (k - 1) * n + j, 1 + (k - 1) * n + (j + 1) % n
            if k == 1:
                faces.append((0, a1, b1))
            else:
                faces.append((a1 - n, a1, b1, b1 - n))
    cap = len(vertices)
    vertices.extend([(x, y + 4, z) for x, y, z in vertices])
    faces.extend([tuple(i + cap for i in reversed(f)) for f in faces])
    for j in range(n):
        a, b = cap - n + j, cap - n + (j + 1) % n
        faces.append((b, a, a + cap, b + cap))
    return Mesh(vertices, faces)


def _losses(g, mesh, locations):
    for i, (x, z, rx, rz, angle, paint) in enumerate(locations):
        g.add(_inlay(mesh, (x, z), (rx, rz), angle, 13.7 * i + 2.0, g.film), paint, name='残彩')


class _Carver:
    """Place a multi-part carving in one local coordinate frame."""

    def __init__(self, scene, level, position, angle=0, scale=1.0, subject='', group='interior'):
        self.scene, self.level = scene, level
        self.pos, self.angle, self.k = position, angle, scale
        self.subject = subject
        self.group = group
        self.bow = 0.0
        self.fit = (1.0, 1.0, 1.0)
        self.film = scene.detail == 'film'
        self.hero = level == 1
        self.quality = (2 if self.hero else 0) + int(self.film)

    def add(self, mesh, mat, p=(0.0, 0.0, 0.0), name='', rot=(0.0, 0.0, 0.0), scale=(1.0, 1.0, 1.0)):
        x, y, z = p
        if self.bow:
            # Rest the skull on the atlas. Narrower faces on the subsidiary
            # figures have their own aspect ratio and independently set gaze.
            X, Y, Z = self.fit
            x, y, z = x * X, y * Y, 704 + (z - 704) * Z
            shape = (X, Y, Z)
            if rot[0] == pi / 2:
                shape = (X, Z, Y)
            scale = tuple(a * b for a, b in zip(scale, shape))
            v, w = cos(self.bow), sin(self.bow)
            y, z = y * v - (z - 716) * w, 716 + y * w + (z - 716) * v
            if any(rot):
                a, b, e = rotation(rot)
                row2 = tuple(v * j - w * k for j, k in zip(b, e))
                row3 = tuple(w * j + v * k for j, k in zip(b, e))
                rot = (atan2(row3[1], row3[2]), asin(-row3[0]), atan2(row2[0], a[0]))
            else:
                rot = (self.bow, 0.0, 0.0)
        c, d = cos(self.angle), sin(self.angle)
        t = (
            self.pos[0] + (c * x - d * y) * self.k,
            self.pos[1] + (d * x + c * y) * self.k,
            self.pos[2] + self.k * z,
        )
        self.scene.add(
            mesh,
            mat,
            t,
            (rot[0], rot[1], rot[2] + self.angle),
            tuple(s * self.k for s in scale),
            level=self.level,
            group=self.group,
            name=name,
            subject=self.subject,
        )

    def oval(self, center, size, mat, name, rot=(0.0, 0.0, 0.0), n=None):
        n = n or (8, 14, 16, 28)[self.quality]
        self.add(sphere(1.0, 1.0, 1.0, n, max(n // 2, 4)), mat, center, name, rot, size)

    def line(self, path, mat, name, aspect=1.0, fine=False, normal_axis=None):
        q = self.quality
        n, steps = ((6, 9, 8, 12)[q], (1, 2, 2, 4)[q])
        if name in ('宽袖', '垂袖', '垂裳', '狮鬃', '回环披帛'):
            n, steps = (11, 18, 22, 36)[q], (2, 3, 4, 5)[q]
        if name in ('手印', '象鼻', '指', '象牙', '衣纹'):
            n, steps = (8, 12, 12, 16)[q], (2, 3, 3, 5)[q]
        if name == '手印' and self.hero:
            n = 16 if self.film else 11
        self.add(
            _stroke(tuple(path), n, steps if fine else max(1, steps - 1), aspect, 0.0, normal_axis),
            mat,
            name=name,
        )

    def shape(self, rows, mat, name, folds=0, amount=0, phase=0, hi=False):
        q = self.quality
        n = (17, 28, 36, 64)[q] if not hi else (26, 40, 56, 96)[q]
        steps = (1, 2, 2, 4)[q]
        if name == '佛身':
            steps = (2, 3, 5, 7)[q]
        mesh = _volume(tuple(rows), n, steps, folds, amount, phase, name == '佛身')
        self.add(mesh, mat, name=name)
        return mesh

    def border(self, meshes, guide, mat, name, projection=0.0):
        samples = (2, 4, 5, 9)[self.quality]
        self.add(_border(meshes, tuple(guide), samples, projection), mat, name=name)


# Corresponding sections of the jaw, temples and cranium. The face is
# displaced on the *front* of this continuous closed surface. The low eye
# line, the arcs of the lashes and the broad chin are read from the survey
# photographs in figs. 8, 16, 19 and 21, in addition to reference plate 06.
_HEAD = (
    (694, 16, 19, -69),
    (698, 33, 39, -58),
    (706, 51, 61, -49),
    (719, 67, 79, -35),
    (734, 78, 91, -26),
    (753, 89, 103, -17),
    (778, 99, 111, -10),
    (800, 102, 114, -7),
    (822, 103, 115, -5),
    (850, 102, 115, -4),
    (870, 100, 112, -3),
    (898, 94, 103, 0),
    (918, 83, 88, 3),
    (935, 65, 68, 5),
    (950, 40, 43, 6),
    (956, 13, 19, 5),
)


@lru_cache(maxsize=2048)
def _section(z, style):
    for i, (a, b) in enumerate(zip(_HEAD, _HEAD[1:])):
        if z <= b[0]:
            p, f = _HEAD[max(0, i - 1)], _HEAD[min(i + 2, len(_HEAD) - 1)]
            t = max(0.0, (z - a[0]) / (b[0] - a[0]))
            rx, ry, cy = (_cat(p[j], a[j], b[j], f[j], t) for j in (1, 2, 3))
            jaw = exp(-(((z - 731) / 36.0) ** 2))
            return rx * (1 + (-0.035, -0.055, -0.112, 0.058)[style] * jaw), ry, cy
    return _HEAD[-1][1:]


def _front(x, z, style):
    rx, ry, cy = _section(z, style)
    h = abs(x)
    arc = sqrt(max(0.0, 1.0 - (h / rx) ** 2))

    def bell(X, Z, dx, dz):
        return exp(-(((h - X) / dx) ** 2) - ((z - Z) / dz) ** 2)

    # Bridge, ala and tip are continuous with the glabella, giving the
    # profile a long plane and the frontal view a softly scalloped base.
    nose = (
        14 * bell(0, 800, 12.9, 36)
        + 12 * bell(0, 785, 13.4, 23.0)
        + 14 * bell(0, 772, 12.0, 10.0)
        + 10 * bell(15, 770, 6.0, 7.0)
        - 3.2 * bell(14, 766, 5.0, 3.1)
    )
    cheek = (
        9 * bell(54, 777, 36, 24)
        + 2.7 * bell(69, 784, 24, 13)
        - 2.2 * bell(27, 758, 6, 13)
        - 1.7 * bell(44, 746, 29, 9)
    )
    lips = (
        9 * bell(0, 749, 30, 17)
        + 4.8 * bell(8, 750, 12, 4)
        + 5.1 * bell(0, 742, 19, 4.1)
        + 6.5 * bell(0, 719, 28, 12.0)
        - 2.1 * bell(0, 734, 20, 4.0)
        + 1.8 * bell(6, 758, 4, 8)
    )
    eyes = (
        -8.1 * bell(43, 805, 26, 13)
        + 7 * bell(43, 801, 20, 8.5)
        + 9 * bell(45, 823, 29, 11)
        + 1.8 * bell(48, 791, 22, 5)
    )
    y = cy - ry * arc - arc * (nose * (1.0, 0.9, 0.83, 1.09)[style] + cheek + lips + eyes)
    return y


@lru_cache(maxsize=16)
def _portrait(q, style):
    nf, nb, nz = ((36, 10, 39), (70, 20, 74), (92, 22, 100), (168, 42, 151))[q]
    rings = []
    for i in range(nz + 1):
        z = 694 + 262 * i / nz
        rx, ry, cy = _section(z, style)
        row = []
        for j in range(nf):
            a = pi * (j / nf - 0.5)
            x = rx * sin(a)
            row.append((x, _front(x, z, style), z))
        for j in range(nb):
            a = pi * (0.5 + j / nb)
            row.append((rx * sin(a), cy - ry * cos(a), z))
        rings.append(row)
    return loft(rings)


@lru_cache(maxsize=8)
def _coils(q, crown):
    """One continuous cap with alternating rows of spirally carved snail curls."""
    n = (88, 148, 176, 260)[q] if not crown else (32, 64, 64, 96)[q]
    steps = (3, 5, 6, 9)[q] if not crown else (1, 3, 4, 6)[q]
    guide = (
        (849, 102, 115),
        (861, 108, 119),
        (882, 109, 116),
        (903, 103, 109),
        (922, 95, 101),
        (939, 79, 88),
        (953, 62, 67),
        (968, 50, 53),
        (985, 40, 42),
        (997, 23, 24),
        (1000, 7, 7),
    )
    rings = []
    for z, rx, ry in _spline(guide, steps):
        row = []
        for i in range(n):
            a = tau * i / n
            side = (1 - cos(a)) * 0.5
            hairline = 28 * side + 15 * exp(-(((abs(sin(a)) - 0.97) / 0.125) ** 2)) + 4 * cos(a * 5.0)
            if crown:
                # Pull the coiffure back and up into a tilted loop.
                amount = 0.061 + 0.012 * sin(a * 21 + 0.046 * z)
                strand = 7 * side
                lift = (z - 849) / 151
                y_shift = 7.0 * lift
                z0 = z - 18 * lift
            else:
                y_shift = 0.0
                band = (z - 847) / 17.8
                # The stagger is discrete at the low points between curls.
                u = (i * (22, 27, 32, 33)[q] / n + 0.5 * floor(band)) % 1.0 - 0.5
                v = band % 1.0 - 0.5
                d = sqrt(u * u + v * v)
                lobe = max(0.0, 1.0 - 3.85 * d * d)
                spiral = sin(4.7 * tau * d - atan2(v, u) + 0.2)
                amount = max(0.0, min(1.0, (995 - z) / 20)) * (0.079 + 0.021 * spiral) * lobe
                strand = 0.0
                # The 1F curls taper to a shallow cap in the 2024 frontal plate.
                z0 = z - 0.58 * max(0, z - 930) if q >= 2 else z
            scale = 1 + amount
            y = -ry * cos(a) * scale + y_shift + strand
            row.append((rx * sin(a) * scale, y, z0 - hairline * max(0.0, (914 - z) / 65)))
        rings.append(row)
    return loft(rings)


def _hair(g, crown, crown_mat):
    g.add(_coils(g.quality, crown), 'ink', name='肉髻')
    if not crown:
        # Tuft jewel held in a narrow bezel.
        g.oval((0, -106, 925), (14, 9, 14), 'goldDark', '髻珠座', n=12)
        g.oval((0, -113, 925), (10, 8.5, 11), 'red' if g.hero else 'ochre', '髻珠', n=12)
        return
    # The taller figures wear a low diadem and dark coiled top-knot. Keep the
    # exposed brow between the brow line and the narrow front of the band.
    g.shape(
        [
            (914, 24, 28, 0, 28),
            (935, 38, 42, 0, 43),
            (960, 47, 45, 0, 54),
            (986, 39, 39, 0, 64),
            (1007, 22, 20, 0, 71),
            (1010, 9, 8, 0, 74),
        ],
        'ink',
        '肉髻',
        7,
        0.032,
    )
    g.add(torus(107, 8, 32, 7), 'red', (0, -2, 869), '冠箍', (0.0, 0.0, 0.0), (1.0, 1.09, 1.05))
    g.add(torus(108, 3.7, 32, 6), 'goldDark', (0, -2, 880), '冠箍', scale=(1.0, 1.09, 1.0))
    g.add(torus(39, 4, 16, 6), 'goldDark', (0, 47, 944), '束发簪')
    for j in range(-2, 3):
        a = j * 0.46
        h = (62, 36, 47)[abs(j)]
        x, y = 106 * sin(a), -114 * cos(a)
        # Pointed repoussé plaques flare away from the band like the leaves
        # in plates 18–22. The two horns rise above their neighbours.
        g.add(_petal(10), 'goldDark', (x, y, 867), '宝冠', (0.0, 0.0, a), (30, 16, h))
        g.add(
            _petal(8),
            crown_mat,
            (x + 6 * sin(a), y - 6 * cos(a), 872),
            '冠心',
            (0, 0, a),
            (18, 11, h * 0.63),
        )
        g.oval((x + 15 * sin(a), y - 15 * cos(a), 881), (5.0, 4.0, 5.0), 'gold', '冠珠', n=7)


def _head(g, flesh, crown=False, crown_mat='red', style=0):
    g.bow = 0.162 if g.hero else (0.15, 0.136, 0.112, 0.176)[style]
    g.fit = (
        (0.867, 0.903, 0.984)
        if g.hero
        else ((0.925, 0.93, 0.944), (0.776, 0.798, 0.93), (0.72, 0.74, 0.91), (0.89, 0.913, 0.955))[style]
    )
    g.add(_portrait(g.quality, style), flesh, name='佛面')

    def front(x, z):
        return _front(x, z, style)

    # Fold both ears forward at the tragus. Their lower lobes turn inward
    # independently of the adjacent garment.
    for d in SIDES:
        g.shape(
            [
                (685, 3, 4, d * 113, -36),
                (690, 9, 10, d * 112, -35),
                (702, 12, 13, d * 109, -30),
                (726, 10, 15, d * 106, -25),
                (749, 12, 19, d * 108, -21),
                (771, 16, 24, d * 110, -13),
                (792, 18, 25, d * 112, -9),
                (806, 15, 20, d * 110, -7),
                (813, 8, 10, d * 108, -7),
            ],
            flesh,
            '垂耳',
        )
        g.line(
            [
                (d * 108, -42, 701, 2),
                (d * 103, -38, 734, 3.7),
                (d * 113, -37, 766, 4.9),
                (d * 122, -29, 790, 4.1),
                (d * 117, -25, 803, 3.2),
                (d * 105, -31, 796, 1.2),
            ],
            flesh,
            '耳廓',
            fine=True,
        )
        g.line(
            [
                (d * 111, -39, 738, 1.8),
                (d * 109, -39, 756, 3.4),
                (d * 115, -35, 782, 3.8),
                (d * 109, -32, 788, 1.2),
            ],
            'bole' if not g.hero else 'goldDark',
            '耳轮',
        )
        if crown or g.hero:
            g.add(
                torus(9.0, 2.65, 20 if g.hero else 12, 6),
                'gold' if g.hero else 'goldDark',
                (d * 111, -34, 682 if g.hero else 685),
                '耳环',
                (pi / 2, 0, -0.46 * d),
                (1.11, 2.36 if g.hero else 1.71, 1.0),
            )

        brow, upper, lower, fold = [], [], [], []
        steps = (8, 14, 16, 24)[g.quality]
        for k in range(steps + 1):
            t = k / steps
            a = sin(pi * t)
            x, z = d * (12 + 62 * t), 819 + (0.9 + style * 0.08) * 11 * a**0.85 + (3.0 - style) * t
            brow.append((x, front(x, z) - 1.1, z, 0.42 + 2.4 * a**0.64))
            x = d * (18 + 46 * t)
            z = 797 + 4 * t - 1.15 * sin(pi * t)
            yu = z + (3.8 if style in (1, 2) else 2.4) * a
            yl = z - (5.1 if style in (1, 2) else 3.4) * a
            upper.append((x, front(x, yu) - 1.8, yu, 0.6 + 1.35 * a))
            lower.append((x, front(x, yl) - 1.0, yl, 0.47 + 0.63 * a))
            zf = yu + 1.8 + 4.1 * a
            fold.append((x, front(x, zf) - 0.15, zf, 0.5 + 1.66 * a))
        g.line(brow, 'ink' if style != 3 else 'bole', '眉弓')
        g.line(upper, 'ink', '垂目')
        g.line(lower, 'goldDark' if g.hero else 'bole', '下睑')
        g.line(fold, flesh, '眼睑')
        g.oval(
            (d * 39, front(d * 39, 798) - 1.35, 798),
            (6.4, 2.9, 3.9 if style in (1, 2) else 2.8),
            'ink',
            '瞳仁',
            (0.0, 0.0, d * 0.39),
            n=10,
        )
        g.line(
            [
                (x, front(x, z) - 0.57, z, r)
                for x, z, r in [(d * 6, 767, 0.37), (d * 11, 768, 1.4), (d * 16, 770, 0.6)]
            ],
            'goldDark' if g.hero else 'bole',
            '鼻翼',
            fine=True,
        )

    for upper in (False, True):
        points = []
        for i in range(17):
            t = i / 8 - 1
            x = t * (25, 27, 27, 23)[style]
            z = 746.4 + (3.4 + style * 0.35) * t * t
            z += ((2.2 + 1.15 * sin(2 * pi * abs(t))) if upper else -2.35) * (1 - t * t)
            r = 0.30 + (1.05 if upper else 1.15) * (1 - t * t)
            points.append((x, front(x, z) - 0.22, z, r))
        g.line(
            points,
            'bole' if upper else 'ochre',
            '唇',
            aspect=0.45,
            fine=True,
            normal_axis=(0.0, -1.0, 0.0),
        )
    g.oval((0, front(0, 838) - 0.7, 838), (3.45, 2.5, 3.6), 'cream' if g.hero else 'goldDark', '白毫', n=9)
    if g.hero:
        for d in SIDES:
            whisker = [
                (d * x, front(d * x, z) - 0.18, z, r)
                for x, z, r in (
                    (3.6, 755.1, 0.38),
                    (9.8, 756.5, 0.92),
                    (17.6, 756.1, 1.12),
                    (24.8, 754.4, 0.80),
                    (30.2, 753.5, 0.32),
                )
            ]
            g.line(whisker, 'pigment', '唇沿残彩', aspect=0.28, fine=True, normal_axis=(0.0, -1.0, 0.0))
            tuft_side = [
                (d * x, front(d * x, z) - 0.15, z, r)
                for x, z, r in (
                    (2.2, 735.8, 0.32),
                    (5.0, 734.5, 0.72),
                    (7.6, 733.4, 0.26),
                )
            ]
            g.line(tuft_side, 'pigment', '颏饰', aspect=0.28, fine=True, normal_axis=(0.0, -1.0, 0.0))
        g.line(
            [
                (x, front(x, z) - 0.16, z, r)
                for x, z, r in ((0.0, 736.0, 0.36), (0.0, 734.6, 0.95), (0.0, 733.1, 0.32))
            ],
            'pigment',
            '颏饰',
            aspect=0.28,
            fine=True,
            normal_axis=(0.0, -1.0, 0.0),
        )
    _hair(g, crown, crown_mat)
    g.bow = 0.0
    g.fit = (1.0, 1.0, 1.0)


@lru_cache(maxsize=48)
def _wrist(cuff, wrist, across, fingers, normal, q):
    """Anatomical forearm-to-palm sculpt with ulnar styloid, thenar/hypothenar pads,
    palmar hollow, recessed M-creases, and curved MCP knuckle arch."""
    u = unit(tuple(b - a for a, b in zip(cuff, wrist)))
    hand = 1 if dot(cross(across, fingers), normal) > 0 else -1
    n = (16, 24, 32, 48)[q]
    steps = (2, 3, 4, 6)[q]
    knots = []
    for s, rx, ry, bend, hp in (
        (0.0, 32.0, 27.6, 0.0, -72.0),
        (0.35, 28.6, 23.0, 0.06, -46.0),
        (0.68, 24.2, 18.6, 0.20, -23.0),
        (0.89, 21.6, 15.8, 0.42, -8.0),
    ):
        center = tuple(_mix(a, b, s) for a, b in zip(cuff, wrist))
        knots.append((*center, rx, ry, bend, hp))
    for h, rx, ry, bend in (
        (0.0, 21.5, 15.2, 0.66),
        (11.0, 26.8, 15.8, 0.88),
        (25.0, 32.2, 16.2, 1.0),
        (39.0, 33.6, 15.0, 1.0),
        (51.0, 32.4, 12.8, 1.0),
        (58.0, 29.2, 10.0, 1.0),
        (60.6, 22.4, 6.6, 1.0),
        (61.8, 11.2, 2.8, 1.0),
    ):
        center = tuple(a + h * b for a, b in zip(wrist, fingers))
        knots.append((*center, rx, ry, bend, h))
    rows = []
    for x, y, z, rx, ry, bend, hp in _spline(knots, steps):
        direction = unit(tuple(_mix(a, b, bend) for a, b in zip(u, fingers)))
        v = tuple(hand * t for t in unit(cross(across, direction)))
        w = tuple(hand * t for t in cross(direction, v))
        u_arch = max(0.0, min(1.0, (hp - 8.0) / 52.0))
        arch_w = u_arch * u_arch * (3.0 - 2.0 * u_arch)
        crease_env = max(0.0, min(1.0, (hp - 9.0) / 6.0)) * max(0.0, min(1.0, (54.0 - hp) / 6.0))
        ring = []
        for j in range(n):
            a = tau * j / n
            ca, sa = cos(a), sin(a)
            X0 = rx * ca
            # Ulnar styloid prominence at dorsal-ulnar wrist
            da_st = ((a - 3.65 + pi) % tau) - pi
            styloid = 2.4 * exp(-(((hp + 1.5) / 5.5) ** 2)) * exp(-((da_st / 0.42) ** 2))
            # Broad integrated thenar eminence sweeping into thumb base (+X, +Y)
            thenar_x = 4.2 * exp(-(((hp - 20.0) / 15.5) ** 2)) * max(0.0, ca) * max(0.0, 0.65 + 0.35 * sa)
            thenar_y = 6.2 * exp(-(((X0 - 16.5) / 13.5) ** 2)) * exp(-(((hp - 23.0) / 16.0) ** 2)) * max(
                0.0, sa + 0.32
            )
            # Hypothenar pad along ulnar-palmar border (-X, +Y)
            hypothenar_y = (
                3.4 * exp(-(((X0 + 18.5) / 11.0) ** 2)) * exp(-(((hp - 27.0) / 18.0) ** 2)) * max(0.0, sa)
            )
            # Palmar hollow (劳宫窝) + soft distal metacarpal cushions
            hollow_y = (
                -3.1 * exp(-(((X0 + 1.5) / 10.5) ** 2)) * exp(-(((hp - 31.0) / 13.0) ** 2)) * max(0.0, sa)
            )
            pads_y = (
                1.0
                * exp(-(((hp - 48.0) / 6.5) ** 2))
                * (0.5 + 0.5 * cos(pi * X0 / 7.8))
                * exp(-((X0 / 27.0) ** 2))
                * max(0.0, sa)
            )
            # Subtle dorsal metacarpal knuckle relief
            dorsal_y = (
                -1.05
                * exp(-(((hp - 54.0) / 5.5) ** 2))
                * (0.5 + 0.5 * cos(pi * (X0 - 7.5) / 7.4))
                * exp(-((X0 / 26.0) ** 2))
                * max(0.0, -sa)
            )
            # Recessed M-shaped palmar flexion creases (-1.4 relief directly in palm vertices)
            crease_y = 0.0
            if crease_env > 0.0 and sa > 0.12:
                dx_l = max(0.0, X0 - 1.5)
                h_life = 13.0 + 1.12 * dx_l + 0.008 * dx_l * dx_l
                c_life = exp(-(((hp - h_life) / 1.65) ** 2)) * exp(-(((X0 - 13.5) / 10.5) ** 2))
                h_head = 36.8 + 0.23 * X0 - 0.003 * X0 * X0
                c_head = exp(-(((hp - h_head) / 1.65) ** 2)) * exp(-((X0 / 19.0) ** 2))
                h_heart = 47.6 + 0.17 * X0 - 0.0035 * ((X0 + 5.0) ** 2)
                c_heart = exp(-(((hp - h_heart) / 1.65) ** 2)) * exp(-(((X0 + 5.5) / 16.5) ** 2))
                crease_y = -1.4 * crease_env * max(c_life, c_head, c_heart) * ((sa - 0.12) / 0.88) ** 1.4
            X = X0 + thenar_x - 0.65 * styloid
            Y = ry * sa + thenar_y + hypothenar_y + hollow_y + pads_y + dorsal_y + crease_y - 0.75 * styloid
            # Curved MCP knuckle arch: h_knuckle(X) = 60 - 0.011 * X**2 at distal margin
            dh = -0.011 * (X0 * X0) * arch_w
            ring.append(
                tuple(
                    c + X * wi + Y * vi + dh * di
                    for c, wi, vi, di in zip((x, y, z), w, v, direction)
                )
            )
        rows.append(ring)
    return loft(rows)


@lru_cache(maxsize=512)
def _phalangeal_finger(joints_xyzr, n=24, dorsal=(0.0, 0.0, -1.0), aspect=0.88, nail=True):
    """Watertight anatomical digit with PIP (+6%) & DIP (+4%) joint swells, oval cross-section,
    subtle dorsal nail plate relief, and 4-ring hemispherical dome tip (r -> 0.72r -> 0.42r -> 0.12r)."""
    steps = 4 if n >= 20 else (3 if n >= 14 else 2)
    shaft = _spline(joints_xyzr, steps)
    m = len(shaft) - 1
    tangents = []
    for i in range(len(shaft)):
        a = shaft[max(0, i - 1)]
        b = shaft[min(m, i + 1)]
        tangents.append(unit((b[0] - a[0], b[1] - a[1], b[2] - a[2])))
    t0 = tangents[0]
    dt = cross(dorsal, t0)
    if dt[0] * dt[0] + dt[1] * dt[1] + dt[2] * dt[2] > 1.0e-6:
        u_lat = unit(dt)
    else:
        ref = (0.0, 0.0, 1.0) if abs(t0[2]) < 0.9 else (1.0, 0.0, 0.0)
        u_lat = unit(cross(ref, t0))
    v_dor = unit(cross(t0, u_lat))

    rows = []
    for i, (x, y, z, r) in enumerate(shaft):
        ti = tangents[i]
        v_dor = unit(cross(ti, u_lat))
        u_lat = unit(cross(v_dor, ti))
        s = i / m
        web = exp(-((s / 0.14) ** 2))
        pip = 0.06 * exp(-(((s - 0.44) / 0.085) ** 2))
        dip = 0.04 * exp(-(((s - 0.74) / 0.075) ** 2))
        waist = -0.022 * (exp(-(((s - 0.27) / 0.09) ** 2)) + exp(-(((s - 0.60) / 0.08) ** 2)))
        pulp_env = (
            exp(-(((s - 0.28) / 0.11) ** 2))
            + 0.85 * exp(-(((s - 0.60) / 0.09) ** 2))
            + 1.15 * exp(-(((s - 0.90) / 0.10) ** 2))
        )
        row = []
        for j in range(n):
            phase = tau * j / n
            cp, sp = cos(phase), sin(phase)
            lat_k = 1.0 + 0.13 * web + pip + dip + waist
            dor_k = (
                (1.0 + (0.06 + 0.05 * max(0.0, -sp)) * web + 0.65 * (pip + dip) + 0.5 * waist) * aspect
                + 0.052 * max(0.0, -sp) * pulp_env
            )
            nail_k = 0.0
            if nail and s > 0.75 and sp > 0.25:
                un = (s - 0.885) / 0.095
                wn = cp / 0.58
                d2 = un * un + wn * wn
                if d2 < 1.0:
                    nail_k = 0.042 * (1.0 - d2) * (1.0 - 0.3 * wn * wn) * sp
                elif d2 < 1.32:
                    nail_k = -0.018 * sin(pi * (d2 - 1.0) / 0.32) * sp
            A = r * lat_k * cp
            B = r * (dor_k + nail_k) * sp
            row.append(
                (
                    x + A * u_lat[0] + B * v_dor[0],
                    y + A * u_lat[1] + B * v_dor[1],
                    z + A * u_lat[2] + B * v_dor[2],
                )
            )
        rows.append(row)

    # 4-ring hemispherical rounded fingertip dome: 1.00r (last shaft ring) -> 0.72r -> 0.42r -> 0.12r
    xe, ye, ze, re = shaft[-1]
    te = tangents[-1]
    for f_rad in (0.72, 0.42, 0.12):
        dz = re * sqrt(max(0.0, 1.0 - f_rad * f_rad))
        cx, cy, cz = xe + dz * te[0], ye + dz * te[1], ze + dz * te[2]
        row = []
        for j in range(n):
            phase = tau * j / n
            cp, sp = cos(phase), sin(phase)
            pad_k = 1.0 + 0.04 * f_rad * max(0.0, -sp)
            A = re * f_rad * cp
            B = re * f_rad * aspect * pad_k * sp
            row.append(
                (
                    cx + A * u_lat[0] + B * v_dor[0],
                    cy + A * u_lat[1] + B * v_dor[1],
                    cz + A * u_lat[2] + B * v_dor[2],
                )
            )
        rows.append(row)
    return loft(rows)


def _palm(g, cuff, wrist, across, fingers, normal, mat, gesture):
    """Build sculpted wrist/palm and articulated phalangeal fingers in a hand frame."""
    nf = (12, 16, 20, 24)[g.quality]
    dorsal_finger = tuple(round(-v, 4) for v in normal)
    dorsal_thumb = tuple(round(v, 4) for v in unit(tuple(0.65 * a - 0.76 * d for a, d in zip(across, normal))))

    def point(x, y, z):
        return tuple(a + x * b + y * c + z * d for a, b, c, d in zip(wrist, across, fingers, normal))

    def digit(controls, is_thumb=False):
        pts = tuple(
            (*(round(c, 3) for c in point(x, y, z)), round(r, 3))
            for x, y, z, r in controls
        )
        g.add(
            _phalangeal_finger(pts, nf, dorsal_thumb if is_thumb else dorsal_finger),
            mat,
            name='手印',
        )

    g.add(_wrist(cuff, wrist, across, fingers, normal, g.quality), mat, name='手掌')

    # Four fingers: i=0 pinky, i=1 ring, i=2 middle, i=3 index
    x_bases = (-22.0, -7.6, 7.6, 22.0)
    r_bases = (7.6, 8.6, 9.2, 8.8)
    for i, (xb, r0) in enumerate(zip(x_bases, r_bases)):
        hk = 60.0 - 0.011 * xb * xb
        if gesture == 'teach':
            if i == 3:
                # Index arcs into serene circular Dharma-wheel loop meeting thumb pad at ~(30.5, 81, 30.5)
                digit(
                    [
                        (21.5, hk - 7.0, -0.4, 8.8),
                        (24.6, 63.0, 3.2, 8.1),
                        (28.6, 78.5, 12.6, 7.2),
                        (31.2, 85.0, 23.4, 6.1),
                        (30.8, 83.2, 26.8, 4.8),
                    ]
                )
            else:
                # Authentic Liao Vitarka-mudra: ALL THREE remaining fingers (middle, ring, pinky)
                # extend gracefully UPWARD together in a harmonious lotus-petal S-curve fan!
                L = (50.0, 62.0, 68.0)[i]
                z_tip = (21.0, 18.2, 15.0)[i]
                splay = (1.06, 1.04, 1.02)[i]
                digit(
                    [
                        (xb * 0.97, hk - 7.2, -0.5, r0),
                        (xb * 1.00, hk + 0.24 * L, 0.14 * z_tip, r0 * 0.91),
                        (xb * 1.03, hk + 0.52 * L, 0.44 * z_tip, r0 * 0.81),
                        (xb * 1.05, hk + 0.77 * L, 0.80 * z_tip, r0 * 0.70),
                        (xb * splay, hk + 0.92 * L, z_tip, r0 * 0.56),
                    ]
                )
        elif gesture == 'give':
            # Relaxed Varada-mudra (抚膝与愿印): gently adducted (x_tip = 0.94 * x_base),
            # supple graduated curve (pinky 48, ring 61, middle 66, index 58).
            L = (48.0, 61.0, 66.0, 58.0)[i]
            g_curl = (1.15, 1.04, 0.95, 0.92)[i]
            digit(
                [
                    (xb, hk - 7.4, -0.5, r0),
                    (xb * 0.985, hk + 0.24 * L, 1.9 * g_curl, r0 * 0.91),
                    (xb * 0.968, hk + 0.52 * L, 6.0 * g_curl, r0 * 0.81),
                    (xb * 0.952, hk + 0.77 * L, 10.8 * g_curl, r0 * 0.70),
                    (xb * 0.940, hk + 0.92 * L, 13.4 * g_curl, r0 * 0.56),
                ]
            )
        elif gesture == 'wisdom_index' and i == 3:
            # Left index vertical, enveloped by the right fist.
            digit(
                [
                    (17.0, 42.5, 2.0, 8.8),
                    (27.0, 48.2, 13.8, 8.2),
                    (44.0, 48.6, 22.4, 7.5),
                    (63.0, 48.0, 24.6, 6.5),
                    (74.2, 47.2, 23.9, 4.9),
                ]
            )
        elif gesture in ('wisdom', 'wisdom_index'):
            digit(
                [
                    (xb, hk - 6.8, 0.0, r0),
                    (xb, 71.0, 7.0, r0 * 0.92),
                    (xb, 77.5, 22.5, r0 * 0.82),
                    (xb, 72.0, 35.0, r0 * 0.71),
                    (xb, 63.0, 38.2, r0 * 0.55),
                ]
            )
        else:
            L = (45.0, 57.0, 65.0, 56.0)[i]
            f = (1.32, 1.08, 0.84, 0.82)[i] * {'cup': 1.45, 'rest': 0.96, 'earth': 0.43}.get(gesture, 1.0)
            adduct = 0.95 if gesture == 'cup' else 0.97
            digit(
                [
                    (xb, hk - 7.2, -0.4, r0),
                    (xb * 0.99, hk + 0.24 * L, 1.4 * f, r0 * 0.91),
                    (xb * 0.98, hk + 0.52 * L, 5.2 * f, r0 * 0.81),
                    (xb * (0.5 + 0.5 * adduct), hk + 0.77 * L, 10.6 * f, r0 * 0.70),
                    (xb * adduct, hk + 0.92 * L, 14.8 * f, r0 * 0.55),
                ]
            )

    # Thumb emerging seamlessly from radial carpal border out of the thenar eminence
    if gesture == 'teach':
        # Thumb pad reaches ~(31, 78, 31.5) to meet index tip ~(30.5, 81, 30.5)
        digit(
            [
                (23.0, 12.0, 4.0, 13.5),
                (30.6, 29.0, 12.6, 11.4),
                (34.8, 48.5, 21.6, 9.2),
                (34.0, 65.0, 28.4, 7.5),
                (32.1, 73.0, 30.4, 5.9),
            ],
            is_thumb=True,
        )
    elif gesture == 'give':
        # Seamlessly blended along radial edge (z <= 10.5, dome tip at ~(35, 66, 10.0))
        digit(
            [
                (24.0, 11.0, 2.0, 14.2),
                (33.0, 27.0, 6.5, 11.8),
                (38.0, 44.0, 9.5, 9.4),
                (37.0, 57.5, 10.4, 7.2),
                (35.8, 60.6, 10.1, 5.5),
            ],
            is_thumb=True,
        )
    else:
        digit(
            [
                (23.0, 12.0, 2.0, 13.6),
                (32.0, 27.0, 9.5, 11.4),
                (39.5, 44.0, 16.5, 9.0),
                (41.0, 57.5, 18.8, 7.0),
                (39.6, 64.0, 19.5, 5.4),
            ],
            is_thumb=True,
        )


def _turned_sleeve(g, side, robe):
    """Asymmetric broad lining folded over the arm, with a woven edge.

    The raised hand tensions the left-hand fold. Across the image the
    opposite sleeve rolls over the elbow and drains back into the lap.
    """
    if side < 0:
        profile = [
            (131, 36, 23, -217, -104),
            (152, 53, 42, -211, -116),
            (181, 61, 48, -198, -116),
            (222, 58, 44, -176, -129),
            (281, 51, 44, -157, -140),
            (332, 42, 39, -155, -155),
            (389, 52, 41, -166, -175),
            (421, 35, 28, -181, -178),
            (439, 15, 12, -180, -170),
        ]
        path = (
            (-235, 159, -189, 153),
            (-203, 196, -163, 184),
            (-172, 254, -141, 237),
            (-162, 327, -136, 319),
            (-175, 383, -138, 371),
            (-189, 424, -159, 404),
        )
    else:
        profile = [
            (128, 24, 30, 239, -88),
            (147, 51, 47, 226, -113),
            (186, 53, 52, 204, -127),
            (238, 47, 49, 179, -137),
            (281, 39, 46, 175, -142),
            (325, 43, 43, 164, -154),
            (368, 51, 44, 156, -169),
            (393, 49, 39, 149, -174),
            (415, 35, 26, 135, -168),
            (424, 14, 18, 117, -168),
        ]
        path = (
            (193, 150, 244, 151),
            (175, 182, 224, 201),
            (155, 232, 194, 250),
            (157, 282, 187, 303),
            (146, 334, 182, 348),
            (127, 382, 170, 388),
            (111, 411, 145, 405),
        )
    hem = g.shape(profile, robe, '宽袖', 5, 0.068, side * 0.77, hi=True)
    g.add(_trim_strip(hem, path, g.film, 3.1), 'mineral', name='翻袖里')
    for k, col in ((0, 'goldDark'), (2, 'gesso')):
        g.border((hem,), [(r[k], r[k + 1], 3.9 if k else 3.1) for r in path], col, '袖缘', 0.6)
    if side < 0:
        # A loose, compressed fold returns to the rear of the elbow.
        g.border(
            (hem,), [(-228, 171, 1.9), (-204, 216, 7.0), (-191, 259, 5.0), (-185, 312, 1.3)], 'bole', '衣纹'
        )
        g.border((hem,), [(-136, 190, 1.7), (-127, 233, 6.0), (-126, 267, 1.2)], 'ochreLight', '衣纹')
    else:
        g.border(
            (hem,), [(201, 208, 2.0), (207, 253, 4.7), (204, 287, 6.7), (186, 326, 2.0)], 'bole', '衣纹'
        )


def _arms(g, mat, robe, trim, gesture):
    for d in SIDES:
        lift = gesture == 'teach' and d == -1
        gift = gesture == 'teach' and d == 1
        touch = gesture == 'earth' and d == -1
        heart = gesture == 'wisdom'
        if lift:
            if g.hero:
                cuff = (-158, -172, 396)
                wrist = (-150, -206, 468)
                across = unit((0.91, 0.41, 0.02))
                fingers = unit((0.10, -0.14, 0.985))
            else:
                cuff = (-159, -180, 400)
                wrist = (-139, -206, 462)
                across = unit((0.665, 0.741, 0.004))
                fingers = unit((0.147, -0.136, 0.99))
            normal = unit(cross(across, fingers))
            pose = 'teach'
        elif gift:
            if g.hero:
                cuff = (158, -146, 378)
                wrist = (138, -206, 282)
                fingers = unit((-0.16, -0.58, -0.799))
                across = unit((-0.95, -0.14, 0.278))
            else:
                cuff = (147, -166, 392)
                wrist = (115, -203, 366)
                fingers = unit((-0.258, -0.453, -0.854))
                across = unit((-0.832, -0.325, 0.418))
            normal = unit(cross(across, fingers))
            pose = 'give'
        elif touch:
            if g.level == 3:
                # Clear the upper shin, then rest the bent fingers on it.
                wrist, cuff = (-172, -240, 191), (-177, -196, 239)
                across, fingers, normal = (1, 0, 0), (0, -0.324, -0.946), (0, 0.946, -0.324)
            else:
                wrist, cuff = (-169, -216, 191), (-175, -181, 238)
                across, fingers, normal = (1, 0, 0), (0, -0.15, -0.989), (0, 0.989, -0.15)
            pose = 'earth'
        elif heart:
            wrist = (d * 48, -184, 416 - d * 28)
            across, fingers, normal = (0, 0, 1), (-d, 0, 0), (0, 1, 0)
            pose = 'wisdom_index' if d > 0 else 'wisdom'
            cuff = (d * 105, -160, 378 - d * 18)
        else:
            wrist = (d * 78, -169, 195 + d * 11)
            across, fingers, normal = (0, -d, 0), (-d, 0, 0), (0, 0, 1)
            pose = 'rest'
            cuff = (d * 119, -144, 221 + d * 13)

        # Longitudinal folds fan from the shoulder to a voluminous
        # outside elbow. The sleeve hems are picked out in faded mineral dyes.
        a, b, c = cuff
        arm = [
            (d * 97, 14, 627, 43),
            (d * 139, 8, 595, 68),
            (d * 154, 7, 541, 73),
            (d * 178, -2, 455, 67),
            (d * 199, -28, 383, 75),
            (d * 214, -79, (314 + c) * 0.5, 66),
            ((d * 204 + a) * 0.5, (b - 79) * 0.5, (310 + c) * 0.5, 57),
            (a, b, c, 42),
        ]
        sleeve = _stroke(tuple(arm), (16, 26, 38, 52)[g.quality], (2, 4, 6, 9)[g.quality], 1.09, 0.105)
        g.add(sleeve, robe, name='通肩袈裟')
        for k in range(2 if g.hero else 5 if g.film else 3):
            g.border(
                (sleeve,),
                [
                    (d * (162 + 9 * k), 621 - k * 47, 1.5),
                    (d * (189 + 7 * k), 536 - k * 42, 5.5),
                    (d * (177 + 7 * k), 462 - k * 36, 5.3),
                    (d * (142 + 4 * k), 420 - k * 30, 2.5),
                ],
                trim if k == 2 else robe,
                '衣襞',
                0.18,
            )
        # The broad turned hem is lofted rather than drawn as three pipes.
        # Its outer fabric falls from the elbow onto the knee and fans wide
        # as it meets the lap. The bias-cut edging follows the *actual* relief.
        if g.hero:
            _turned_sleeve(g, d, robe)
        elif gift or lift or heart:
            hem = g.shape(
                [
                    (131, 31, 27, d * 221, -93),
                    (153, 59, 47, d * 211, -100),
                    (194, 49, 52, d * 191, -111),
                    (238, 45, 55, d * 171, -128),
                    (295, 51, 54, d * 162, -142),
                    (344, 54, 52, a * 0.5 + d * 88, -155),
                    (c - 11, 53, 42, a, b + 3),
                    (c + 19, 41, 39, a, b + 4),
                    (c + 32, 23, 21, a, b + 9),
                ],
                trim,
                '宽袖',
                5,
                0.092,
                d,
                hi=True,
            )
            for k in range(5):
                u = k - 2
                g.border(
                    (hem,),
                    [
                        (a + 12 * d * u, c + 15, 3.0),
                        (a + 14 * d * u, c - 29, 4.8),
                        (d * (164 + 15 * u), 280, 6.1),
                        (d * (182 + 13 * u), 206, 6.6),
                        (d * (218 + 12 * u), 156, 2.7),
                    ],
                    ('goldDark', 'mineral', trim, 'gesso', 'bole')[k],
                    '袖缘',
                )
        else:
            for k in range(3):
                g.border(
                    (sleeve,),
                    [
                        (d * (159 + k * 9), c + 93 - k * 21, 1.6),
                        (d * (184 + k * 7), c + 83 - k * 20, 5.9),
                        (d * (206 + k * 6), c + 60 - k * 18, 5.0),
                        (d * 228, c + 55 - k * 16, 2.0),
                    ],
                    trim,
                    '袖缘',
                )
        _palm(g, cuff, wrist, across, fingers, normal, mat, pose)


@lru_cache(maxsize=4)
def _knees(q):
    # The lower robe is a single folded mass. The two kneecaps stand proud
    # of the lap. Across them a recessed diagonal marks the crossing ankle.
    n, samples = ((46, 2), (68, 3), (84, 4), (132, 7))[q]
    contours = (
        (0, 203, 150),
        (6, 253, 174),
        (22, 299, 193),
        (44, 318, 202),
        (77, 324, 205),
        (103, 323, 198),
        (129, 311, 181),
        (151, 272, 163),
        (163, 218, 141),
        (173, 126, 120),
        (179, 82, 76),
    )
    rings = []
    for z, rx, ry in _spline(contours, samples):
        row = []
        for j in range(n):
            a = j * tau / n
            # Rounded-square section, shallower across the forward shins.
            x = rx * sin(a) * (1 + 0.182 * cos(a) ** 2)
            y = -ry * cos(a) * (1 + 0.139 * sin(a) ** 2) - 12.0
            t = max(0.0, cos(a))
            bend = exp(-(((abs(x) - 224.0) / 92) ** 2))
            fold = z + (0.268 * x) - 93.0
            wrinkle = exp(-(((z - 85) / 68) ** 2))
            y -= t * (
                bend * 18
                + 15 * exp(-(((x - 84) / 134.0) ** 2))
                + wrinkle * (4 * sin(0.049 * x + 0.043 * z) + 2 * sin(0.087 * x - 0.044 * z))
            )
            y += t * (6 * exp(-((fold / 12) ** 2)) - 5 * exp(-(((fold - 17) / 15) ** 2)))
            h = z + min(1.0, z / 78.0) * (17 * bend - 7 + 4 * sin(2 * a))
            row.append((x, y, h))
        rings.append(row)
    return loft(rings)


@lru_cache(maxsize=16)
def _leg_sections(profile, q, wrinkle=0.0):
    """Loft sections normal to the shin, with harmonic catenary cloth fold relief."""
    n, samples = ((22, 2), (34, 3), (44, 4), (72, 7))[q]
    lined = _spline(profile, samples)
    m = max(1, len(lined) - 1)
    rows = []
    for idx, (x, y, z, ry, rz) in enumerate(lined):
        u = sin(pi * idx / m)
        row = []
        for i in range(n):
            a = tau * i / n
            front_bias = 0.45 + 0.55 * max(0.0, cos(a))
            phase = a * 5.0 + 0.021 * x + 0.65 * sin(a)
            drape = 0.68 * sin(phase) + 0.34 * sin(2.0 * phase + 0.45) + 0.18 * cos(a * 3.0 - 0.014 * x)
            load = 1.0 + wrinkle * u * front_bias * drape
            y1 = y - ry * cos(a) * load * (1.0 + 0.13 * sin(a) ** 2)
            z1 = (
                z
                + rz
                * (sin(a) - 0.06 * wrinkle * u * max(0.0, cos(a)))
                * (1.0 + 0.14 * cos(a) ** 2)
                * load
            )
            row.append((x, y1, z1))
        rows.append(row)
    return loft(rows)


@lru_cache(maxsize=8)
def _lap_apron(q):
    """Smooth central kasaya lap apron (袈裟覆座下摆) draping softly over the upper lotus lip."""
    n, steps = ((28, 2), (40, 3), (52, 4), (76, 6))[q]
    guide = (
        (56.0, 96.0, 14.0, -148.0),
        (41.0, 134.0, 15.0, -172.0),
        (24.0, 150.0, 13.5, -195.0),
        (8.0, 148.0, 11.0, -212.0),
        (-4.0, 132.0, 7.6, -221.0),
        (-11.0, 98.0, 4.4, -225.0),
        (-13.5, 48.0, 2.0, -226.0),
    )
    lined = _spline(guide, steps)
    m = max(1, len(lined) - 1)
    rows = []
    for idx, (z0, rx, ry, cy) in enumerate(lined):
        u = sin(pi * idx / m)
        t_down = idx / m
        row = []
        for j in range(n):
            a = tau * j / n
            sa, ca = sin(a), cos(a)
            x = rx * sa
            fold = u * max(0.0, ca) * (3.6 * sin(5.0 * sa * pi * 0.5) + 1.4 * cos(9.0 * sa * pi * 0.5))
            y = cy - (ry * ca + fold)
            z = z0 + 0.00058 * (x * x) * t_down
            row.append((x, y, z))
        rows.append(row)
    return loft(rows)


@lru_cache(maxsize=32)
def _trim_strip(target, guide, detail, depth=2.1):
    """Follow the actual curvature under a flat strip of embroidered silk.

    Each guide cross-section spans two x,z points on the projected surface.
    The back of the sewn strip enters the original cloth along both edges.
    """
    n, k = (9, 6) if detail else (5, 4)
    rows = []
    for x0, z0, x1, z1 in _spline(guide, k):
        front, back = [], []
        for i in range(n + 1):
            t = i / n
            x, z = _mix(x0, x1, t), _mix(z0, z1, t)
            y = _sample(target, x, z)
            if y is None:
                raise ValueError(('unsewn hem', x, z))
            front.append((x, y - depth - 0.52 * sin(pi * t), z))
            back.append((x, y + 2.9, z))
        rows.append(front + back[::-1])
    # Nonplanar end caps need matching triangles across the web, never a
    # fan from one corner. Every strip is a closed, outward facing solid.
    m = 2 * (n + 1)
    polygons = []
    for j in range(len(rows) - 1):
        for i in range(m):
            u, v = j * m + i, j * m + (i + 1) % m
            polygons.append((u, v, v + m, u + m))
    for i in range(n):
        end = (i, i + 1, m - 2 - i, m - 1 - i)
        polygons.append(end[::-1])
        polygons.append(tuple(v + (len(rows) - 1) * m for v in end))
    return Mesh([p for row in rows for p in row], polygons)


def _crossed_legs(g, robe, trim, skin):
    # Front portrait of the first-floor statue:
    # https://commons.wikimedia.org/wiki/File:应县木塔释迦造像正面.jpg
    # The right shin (image left) is ABOVE the left shin. The cuff opens
    # just to image right of centre, with a long, almost level bare ankle
    # running across the other knee. A different robe echoes this on 2F.
    g.shape(
        [
            (-0.26, 183, 141, 0, 14),
            (11, 247, 163, 0, 22),
            (43, 292, 169, 0, 27),
            (86, 302, 163, 0, 27),
            (134, 257, 155, 0, 19),
            (165, 166, 118, 0, 19),
            (187, 108, 80, 0, 17),
        ],
        robe,
        '结跏趺坐',
        9,
        0.036,
    )
    low = _leg_sections(
        (
            (-190, -93, 50, 52, 27),
            (-120, -136, 50, 78, 44),
            (-58, -152, 49, 83, 45),
            (14, -159, 50, 85, 46),
            (67, -164, 58, 81, 53),
            (125, -149, 70, 87, 65),
            (176, -127, 79, 99, 74),
            (221, -109, 86, 111, 80),
            (260, -84, 87, 113, 81),
            (293, -62, 85, 101, 73),
            (312, -53, 84, 75, 53),
            (322, -50, 87, 42, 31),
            (325, -50, 88, 17, 12),
        ),
        g.quality,
        0.052,
    )
    high = _leg_sections(
        (
            (-325, -54, 90, 16, 12),
            (-319, -59, 89, 63, 38),
            (-298, -79, 91, 100, 65),
            (-269, -98, 94, 109, 78),
            (-213, -127, 96, 108, 84),
            (-151, -153, 99, 96, 78),
            (-92, -164, 107, 89, 68),
            (-31, -174, 121, 80, 58),
            (4, -177, 132, 71, 48),
            (26, -180, 139, 58, 43),
            (43, -181, 141, 45, 37),
        ),
        g.quality,
        0.052,
    )
    cuff_collar = _leg_sections(
        (
            (10, -178, 135, 64, 46),
            (22, -179, 138, 63, 47),
            (33, -180, 141, 61, 46),
            (41, -180, 143, 55, 42),
            (46, -180, 144, 46, 36),
        ),
        g.quality,
        0.024,
    )
    ankle = _leg_sections(
        (
            (12, -176, 138, 44, 31),
            (31, -177, 145, 51, 38),
            (54, -181, 150, 49, 44),
            (74, -179, 155, 43, 39),
            (95, -180, 160, 36, 30),
            (119, -187, 163, 36, 24),
            (144, -191, 169, 42, 25),
            (164, -189, 170, 42, 25),
            (177, -186, 166, 33, 19),
            (184, -185, 165, 16, 11),
        ),
        g.quality,
    )
    g.add(low, robe, name='左胫')
    g.add(high, robe, name='右胫')
    g.add(cuff_collar, robe, name='袈裟足口')
    g.border(
        (cuff_collar,),
        [(39, 176, 2.2), (41, 158, 3.2), (41, 138, 3.4), (38, 118, 2.2)],
        'goldDark' if g.hero else trim,
        '足口缘',
        0.4,
    )
    apron = _lap_apron(g.quality)
    g.add(apron, robe, name='袈裟覆座下摆')
    g.border(
        (apron,),
        [
            (-118, 2, 2.2),
            (-76, -6, 3.4),
            (-34, -11, 3.8),
            (0, -12, 3.9),
            (34, -11, 3.8),
            (76, -6, 3.4),
            (118, 2, 2.2),
        ],
        'goldDark' if g.hero else trim,
        '覆座衣缘',
        0.4,
    )
    g.add(ankle, skin, name='踝足')
    # Dorsal tendons sweep over the instep and into the sculpted 3-jointed toes.
    for k in range(2):
        g.border(
            (ankle,),
            [
                (74, 159 + k * 11, 0.7),
                (113, 161 + k * 9, 1.8),
                (146, 169 + k * 8, 2.0),
                (172, 164 + k * 7, 0.7),
            ],
            skin,
            '足背',
        )
    nt = (10, 14, 18, 22)[g.quality]
    toe_dorsal = (0.12, -0.56, 0.82)
    for toe_pts in (
        ((169.0, -166.0, 174.0, 10.2), (183.0, -170.0, 175.5, 9.3), (196.0, -173.0, 176.2, 8.4), (203.0, -175.0, 175.8, 7.2)),
        ((170.0, -178.0, 171.0, 7.6), (185.0, -182.0, 171.8, 6.8), (198.0, -185.0, 171.2, 5.9), (205.0, -187.0, 169.8, 5.0)),
        ((169.0, -189.0, 167.0, 7.1), (183.0, -193.0, 167.4, 6.3), (195.0, -196.0, 166.6, 5.5), (201.0, -198.0, 165.0, 4.6)),
        ((167.0, -199.0, 163.0, 6.5), (180.0, -203.0, 163.0, 5.8), (190.0, -205.5, 162.0, 5.0), (196.0, -207.0, 160.5, 4.2)),
        ((164.0, -207.0, 159.0, 5.9), (175.0, -210.5, 158.8, 5.2), (184.0, -212.5, 157.8, 4.5), (189.0, -213.0, 156.5, 3.8)),
    ):
        g.add(_phalangeal_finger(toe_pts, nt, toe_dorsal, 0.90, True), skin, name='趾')
    # Harmonic catenary fold sweeps wrapping each limb naturally without stickers or stiff rods.
    for side, mesh in ((-1, high), (1, low)):
        for k in range(4 if g.hero else 3):
            g.border(
                (mesh,),
                [
                    (side * (286 + k * 5), 69 + k * 13, 1.6),
                    (side * (252 + k * 6), 44 + k * 10, 4.2),
                    (side * (196 + k * 6), 31 + k * 9, 4.8),
                    (side * (138 + k * 4), 37 + k * 8, 3.6),
                    (side * (104 + k * 7), 49 + k * 7, 1.3),
                ],
                robe,
                '盘膝衣褶',
            )
    g.border(
        (low,),
        [(158, 145, 3.0), (120, 121, 5.3), (71, 102, 5.9), (41, 77, 6.1), (23, 54, 5.1), (8, 22, 2.7)],
        trim if not g.hero else 'bole',
        '下裾',
    )
    if g.hero and not g.film:
        _losses(
            g,
            high,
            (
                (-69, 147, 17, 11, 0.48, 'gesso'),
                (-244, 115, 18, 16, 0.22, 'gesso'),
                (-191, 119, 12, 4, -0.2, 'bole'),
                (-102, 116, 8, 4, 0.33, 'gesso'),
            ),
        )
        _losses(
            g,
            low,
            (
                (192, 128, 25, 12, -0.35, 'gesso'),
                (277, 118, 9, 6, 0.4, 'bole'),
                (72, 51, 16, 11, -0.45, 'ochre'),
            ),
        )
        _losses(g, ankle, ((86, 153, 14, 6, -0.35, 'ochreLight'), (52, 157, 6, 11, 0.11, 'ochre')))


def _legs(g, robe, trim, flesh):
    if g.hero or (g.level == 3 and g.subject == '释迦牟尼'):
        _crossed_legs(g, robe, trim, flesh)
        return
    if g.level in (5, 9):
        # Figs 26, 34 and 36 show the two shins on different planes.
        # In the earth-touching poses the forward knee recedes underneath
        # the existing hand. The throne and the torso retain their datums.
        recess = {'阿閦佛': 23, '金刚手': 39, '观音': 39}.get(g.subject, 0)
        x, y, z = g.pos
        p = (x - g.k * recess * sin(g.angle), y + g.k * recess * cos(g.angle), z)
        lap = _Carver(g.scene, g.level, p, g.angle, g.k, g.subject)
        _crossed_legs(lap, robe, trim, flesh)
        return
    knees = _knees(g.quality)
    g.add(knees, robe, name='结跏趺坐')
    # One ankle crosses the lap. Let the instep turn horizontally away
    # from the shin before articulating the toes along the foreshortened foot.
    g.line(
        [(144, -109, 118, 43), (82, -129, 151, 40), (14, -138, 167, 32), (-42, -129, 168, 23)],
        robe,
        '盘膝',
        0.84,
        fine=True,
    )
    g.line(
        [(-42, -132, 164, 23), (-71, -148, 168, 26), (-99, -157, 169, 24), (-121, -157, 164, 19)],
        flesh,
        '足',
        0.72,
        fine=True,
    )
    for i in range(5):
        g.oval(
            (-128 + 2.4 * i, -174 + 8 * i, 165 - 0.84 * i),
            (14 - i, 5.4, 6.8 - i * 0.47),
            flesh,
            '趾',
            (0.06, 0.02, -0.14),
            n=8,
        )
    # Fan pleats around each patella, opening into longer folds as the silk
    # is pulled underneath the crossing foot. These follow the mesh surface.
    for d in SIDES:
        for k in range(4 if g.hero or g.film else 3):
            dz = k * 18
            g.border(
                (knees,),
                [
                    (d * (277 + k * 5), 133 - dz * 0.31, 1.3),
                    (d * (264 + k * 6), 104 - dz * 0.48, 4.2),
                    (d * (218 + k * 6), 77 - dz * 0.61, 4.8),
                    (d * (145 + k * 11), 64 - dz * 0.74, 4.5),
                    (d * (99 + k * 10), 53 - dz * 0.72, 1.3),
                ],
                robe if k != 2 else trim,
                '裙褶',
                0.02,
            )
    for i, (w, colour) in enumerate(((8, trim), (3, 'goldDark'), (4, robe), (3, robe))):
        tx = (0, -15, 24, 42)[i]
        g.border(
            (knees,),
            [
                (67 + tx, 133, 2.6),
                (46 + tx, 102, w * 0.91),
                (16 + tx, 72, w),
                (-32 + tx, 46, w),
                (-87 + tx, 24, w * 0.76),
                (-135 + tx, 14, 1.6),
            ],
            colour,
            '压边',
            0.07,
        )


def _bracelet(g, p, axis, radius, thickness):
    a = atan2(axis[1], axis[0])
    tilt = atan2(sqrt(axis[0] ** 2 + axis[1] ** 2), axis[2])
    g.add(torus(radius, thickness, 17, 5), 'goldDark', p, '腕钏', (0, tilt, a))


def _bare_arm(g, elbow, wrist, fingers, normal, flesh, mudra, right):
    """The sleeveless attendants have a long exposed forearm and a palm
    turned independently of the arm. Preserve the handed opposition of the
    two thumbs and fit both bracelets normal to the growing arm axis.
    """
    fingers = unit(fingers)
    across = unit(cross(fingers, normal))
    if not right:
        across = tuple(-v for v in across)
    normal = unit(cross(across, fingers) if right else cross(fingers, across))
    axis = sub(wrist, elbow)
    _palm(g, elbow, wrist, across, fingers, normal, flesh, mudra)
    for t in (0.794, 0.862):
        p = tuple(x + t * y for x, y in zip(elbow, axis))
        _bracelet(g, p, axis, 20.2, 3.34)


def _bodhisattva(g, robe, trim, pose, style):
    """Attendants and riders, each with a different robe, bare arms and bun.

    The 2F Manjusri has two pairs of hands. Samantabhadra holds one hand
    above the other. Both garments are cut back at the elbow. The fifth
    storey has a much paler population with individually set gestures.
    """
    is_left = g.subject == '文殊'
    brown = 'ochre' if g.level != 9 else 'stone'
    peach = 'porcelain' if g.level != 9 else 'lime'
    silk = 'mineral' if g.level != 9 else 'stone'
    knee = trim if g.level != 9 else 'lime'
    _legs(g, knee, silk, peach)
    if g.level == 3:
        _losses(
            g,
            _knees(g.quality),
            (
                (-195, 117, 21, 17, -0.5, 'gesso'),
                (233, 93, 31, 23, 0.46, 'gesso'),
                (166, 49, 7, 9, 0.09, 'ochreLight'),
                (-122, 44, 33, 8, -0.47, brown),
            ),
        )
    skirt = g.shape(
        [
            (96, 145, 120, 0, 4),
            (202, 149, 113, 0, 6),
            (253, 137, 106, 0, 5),
            (309, 107, 85, 0, 1),
            (365, 112, 89, 0, 0),
            (397, 104, 88, 0, 0),
        ],
        'red' if g.level != 9 else trim,
        '裙腰',
        9,
        0.063,
        hi=True,
    )
    ribs = g.shape(
        [
            (323, 97, 76, 0, 3),
            (369, 109, 92, 0, 0),
            (412, 115, 97, 0, 1),
            (466, 124, 98, 0, 0),
            (521, 137, 103, 0, -1),
            (564, 134, 99, 0, 0),
            (597, 132, 82, 0, 5),
            (628, 101, 76, 0, 3),
            (648, 62, 62, 0, -1),
            (667, 49, 56, 0, -2),
            (689, 46, 52, 0, -2),
            (722, 49, 51, 0, 0),
        ],
        peach,
        '佛身',
        hi=True,
    )
    g.shape(
        [
            (129, 157, 66, 0, 70),
            (271, 144, 71, 0, 57),
            (389, 143, 61, 0, 52),
            (517, 149, 72, 0, 48),
            (589, 143, 61, 0, 48),
            (626, 94, 53, 0, 49),
            (656, 43, 33, 0, 43),
        ],
        robe,
        '披帛后裾',
        7,
        0.044,
    )
    for z, w, colour in ((342, 14, silk), (357, 9, brown), (373, 11, silk), (389, 5, brown)):
        g.border(
            (skirt, ribs),
            [(108 * t, z + 17 * t * t + 17 * t, w) for t in (k / 6.0 - 1 for k in range(13))],
            colour,
            '腰封',
            0.04,
        )
    # Beads descend from a low pectoral collar in graduated drops.
    g.border(
        (ribs,),
        [(77 * t, 543 + 76 * t * t, 6.1) for t in (k / 5 - 1 for k in range(11))],
        'goldDark',
        '项圈',
    )
    for i in range(-2, 3):
        x = i * 14
        top = 547 + 6 * abs(i)
        g.border(
            (ribs,),
            [
                (x, top, 3.0),
                (x * 1.4, top - 39, 4.0),
                (x * 1.86, top - 68, 6.0),
                (x * 2.08, top - 91 + 6 * abs(i), 1.0),
            ],
            'goldDark',
            '璎珞',
            0.08,
        )
    for d in SIDES:
        # A wide over-robe hangs in long scallops behind each arm. Its
        # undulating hem is tied to both shoulder and hip to carry the load.
        shoulder = g.shape(
            [
                (329, 29, 43, 174 * d, -1),
                (353, 40, 55, 176 * d, -3),
                (407, 47, 60, 162 * d, -6),
                (488, 53, 67, 146 * d, -6),
                (545, 54, 69, 133 * d, -2),
                (588, 51, 63, 121 * d, 7),
                (613, 44, 57, 105 * d, 5),
                (633, 26, 37, 87 * d, 9),
                (644, 16, 22, 65 * d, 10),
            ],
            robe,
            '短袖',
            6,
            0.046,
            d,
            hi=True,
        )
        for k in range(3):
            g.border(
                (shoulder,),
                [
                    (d * (127 + k * 9), 563 - k * 29, 1.5),
                    (d * (139 + k * 9), 499 - k * 29, 3.3),
                    (d * (162 + k * 8), 456 - k * 35, 3.4),
                    (d * (185 + k * 5), 435 - k * 31, 2.1),
                ],
                brown if k == 2 else robe,
                '衣纹',
            )
        g.line(
            [
                (d * 66, 8, 641, 13),
                (d * 87, -48, 605, 16),
                (d * 100, -64, 501, 17),
                (d * 105, -65, 412, 18),
                (d * 121, -72, 287, 20),
                (d * 157, -98, 210, 19),
                (d * 201, -91, 154, 16),
            ],
            robe,
            '披帛',
            fine=True,
        )
        g.line(
            [
                (d * 71, -35, 620, 4),
                (d * 83, -64, 567, 5),
                (d * 92, -77, 466, 4),
                (d * 93, -74, 376, 4),
                (d * 125, -99, 249, 5),
                (d * 180, -114, 177, 3),
            ],
            brown,
            '帔帛金线',
            fine=True,
        )
        g.line(
            [
                (d * 176, -29, 375, 14),
                (d * 205, 8, 284, 17),
                (d * 193, -8, 213, 14),
                (d * 153, -52, 223, 9),
                (d * 128, -76, 278, 9),
            ],
            trim,
            '回环披帛',
            fine=True,
        )
        _bracelet(g, (d * 177, -7, 362), (d * 0.26, 0.0, -1.0), 44.0, 4.5)
    if is_left and g.level == 3:
        for d in SIDES:
            # Outer pair of bare arms with offering palms. The inner right
            # hand forms a teaching gesture and the inner left rests low.
            a = (d * 184, -19, 362)
            g.line([(*a, 39), (d * 213, -53, 330, 33), (d * 231, -97, 363, 31)], peach, '上臂', fine=True)
            _bare_arm(
                g,
                (d * 222, -70, 341),
                (d * 248, -158, 427),
                (d * 0.37, -0.84, 0.35),
                (0.0, 0.33, 0.99),
                peach,
                'cup',
                d < 0,
            )
        _bare_arm(
            g,
            (-154, -47, 363),
            (-108, -158, 467),
            (-0.06, -0.22, 0.97),
            (0.45, -0.86, -0.18),
            peach,
            'teach',
            True,
        )
        _bare_arm(
            g,
            (145, -41, 352),
            (112, -153, 229),
            (-0.77, -0.65, 0.05),
            (0.0, 0.13, 1.0),
            peach,
            'cup',
            False,
        )
    else:
        right, left = (-170, -14, 359), (170, -14, 359)
        if pose in ('teach', 'wisdom'):
            _bare_arm(
                g, right, (-127, -156, 441), (0.07, -0.14, 1.0), (0.55, -0.85, -0.17), peach, 'teach', True
            )
        elif pose == 'earth':
            _bare_arm(
                g, right, (-160, -179, 186), (0.0, -0.37, -0.98), (0.0, 0.98, -0.37), peach, 'earth', True
            )
        else:
            _bare_arm(g, right, (-59, -195, 227), (0.87, -0.45, 0.09), (0.0, 0.21, 1.0), peach, 'cup', True)
        _bare_arm(
            g,
            left,
            (64, -171, 296 if pose == 'meditate' else 238),
            (-0.96, -0.24, 0.03),
            (0.12, -0.6, 0.85),
            peach,
            'rest',
            False,
        )

    _head(g, peach, True, 'red' if g.level != 9 else 'ochreLight', style)


def _seated(g, flesh, robe, trim, gesture='earth', style=0):
    _legs(g, robe, trim, flesh)
    skirt = g.shape(
        [
            (47, 190, 157, 0, 15),
            (138, 181, 143, 0, 4),
            (208, 161, 137, 0, 0),
            (295, 153, 126, 0, -2),
            (361, 146, 123, 0, -1),
            (393, 138, 109, 0, 0),
            (411, 125, 100, 0, 0),
        ],
        trim,
        '僧祇支',
        16,
        0.045,
        hi=True,
    )
    chest = g.shape(
        [
            (352, 128, 117, 0, 0),
            (388, 145, 136, 0, 1),
            (419, 149, 133, 0, 1),
            (453, 156, 126, 0, 6),
            (491, 171, 135, 0, 6),
            (530, 187, 138, 0, 6),
            (573, 195, 127, 0, 8),
            (606, 186, 111, 0, 10),
            (624, 164, 101, 0, 9),
            (644, 115, 85, 0, 2),
            (664, 75, 72, 0, 0),
            (683, 61, 65, 0, 0),
            (714, 60, 63, 0, 0),
            (741, 53, 57, 0, 0),
        ],
        'bole' if g.level == 3 and g.subject else flesh,
        '佛身',
        hi=True,
    )
    if g.hero and not g.film:
        _losses(
            g,
            chest,
            (
                (44, 496, 46, 65, 0.31, 'gesso'),
                (6, 551, 19, 15, 0.5, 'gesso'),
                (-59, 475, 19, 9, 0.35, 'gesso'),
                (-70, 488, 11, 6, 0.24, 'gesso'),
                (-32, 607, 44, 21, -0.14, 'gesso'),
                (-78, 593, 8, 3.2, 0.18, 'bole'),
                (16, 612, 9, 5, -0.1, 'gesso'),
                (70, 603, 18, 7, 0.02, 'gesso'),
                (76, 433, 8, 4, 0.15, 'bole'),
                (14, 403, 10, 6, -0.2, 'gesso'),
                (-28, 419, 27, 6, 0.5, 'bole'),
            ),
        )
    elif g.level == 3 and g.subject == '释迦牟尼':
        _losses(
            g,
            chest,
            (
                (-12, 505, 55, 82, -0.15, 'gesso'),
                (-43, 575, 24, 16, 0.039, 'gesso'),
                (65, 486, 17, 33, 0.14, 'gesso'),
                (73, 458, 7, 6, -0.26, 'ochreLight'),
                (-75, 482, 7, 5, -0.4, 'gesso'),
                (24, 601, 8, 17, 0.46, 'ochreLight'),
            ),
        )
    for i in range(2):
        g.border(
            (chest,),
            [(t * 53, 675 + i * 14 + 7 * t * t, 2.1) for t in (k / 5 - 1 for k in range(11))],
            flesh,
            '三道颈纹',
        )
    # A continuous panel spans both shoulders across the back, as seen
    # between the four cardinal images on the third floor.
    g.shape(
        [
            (99, 147, 65, 0, 98),
            (171, 179, 67, 0, 102),
            (253, 173, 75, 0, 87),
            (371, 178, 83, 0, 77),
            (487, 188, 89, 0, 79),
            (563, 189, 81, 0, 78),
            (629, 149, 65, 0, 68),
            (657, 94, 47, 0, 54),
            (673, 47, 19, 0, 47),
        ],
        robe,
        '袈裟背幅',
        5,
        0.032,
    )
    for d in SIDES:
        # Wide folded stole, edged with a fine gilt border.
        g.shape(
            [
                (147, 73, 62, d * 156, -15),
                (259, 58, 54, d * 160, -7),
                (359, 53, 78, d * 147, -10),
                (460, 49, 91, d * 148, -4),
                (571, 55, 88, d * 133, -5),
                (633, 57, 78, d * 119, -1),
                (664, 44, 66, d * 103, 0),
                (675, 27, 39, d * 90, 0),
            ],
            robe,
            '袈裟',
            6,
            0.035,
            d,
        )
        g.line(
            [
                (d * 75, 47, 658, 11),
                (d * 82, -15, 665, 17),
                (d * 96, -80, 623, 20),
                (d * 117, -103, 542, 20),
                (d * 124, -90, 434, 21),
                (d * 111, -99, 350, 21),
                (d * 122, -138, 256, 21),
                (d * 148, -137, 159, 15),
            ],
            trim,
            '领缘',
            fine=True,
        )
        g.line(
            [
                (d * 83, -48, 660, 4),
                (d * 87, -92, 622, 6.4),
                (d * 104, -114, 540, 6.4),
                (d * 111, -104, 434, 6.1),
                (d * 98, -113, 349, 6.5),
                (d * 109, -154, 255, 6.5),
                (d * 134, -147, 158, 4),
            ],
            'goldDark',
            '领边金线',
            fine=True,
        )
        if g.hero or g.film:
            g.line(
                [
                    (d * 77, -54, 658, 2),
                    (d * 82, -94, 620, 2.8),
                    (d * 99, -118, 541, 2.9),
                    (d * 106, -108, 434, 2.7),
                    (d * 94, -117, 349, 2.8),
                    (d * 104, -157, 255, 2.5),
                    (d * 129, -151, 157, 1.4),
                ],
                'gold',
                '缂丝',
                fine=True,
            )
    for i in range(2):
        g.border(
            (skirt, chest),
            [(118 * t, 376 + 34 * t * t - i * 14, 9.5 - i * 3.5) for t in (k / 5.0 - 1 for k in range(11))],
            'bole' if i == 0 else 'goldDark',
            '束带',
        )
    if g.hero or (g.subject and g.level != 3):
        # Diagonal upper sanghati hem folds + knotted silk sash (结带垂绅) resting conformally on lap
        for k in range(3):
            g.border(
                (skirt, chest),
                [
                    (-78 + k * 14, 392 - k * 8, 2.0),
                    (-22 + k * 12, 379 - k * 7, 3.8),
                    (36 + k * 10, 371 - k * 6, 3.2),
                    (84 + k * 6, 378 - k * 5, 1.6),
                ],
                trim,
                '僧祇支斜褶',
                0.25,
            )
        ky = _sample(skirt, 0.0, 366.0)
        if ky is not None:
            for d in SIDES:
                g.oval(
                    (d * 13.5, ky - 2.2, 367.0),
                    (14.5, 4.0, 7.6),
                    'bole',
                    '结带',
                    (0.0, d * 0.28, 0.0),
                    n=12,
                )
            g.oval((0.0, ky - 2.8, 366.0), (13.0, 4.5, 9.2), 'goldDark', '结带', n=12)
        for d in SIDES:
            sash_guide = tuple(
                (d * x0, z, d * x1, z - 2.0)
                for z, x0, x1 in (
                    (363.0, 4.0, 18.0),
                    (332.0, 7.5, 23.5),
                    (296.0, 12.0, 29.5),
                    (256.0, 16.5, 35.5),
                    (216.0, 19.5, 39.5),
                    (184.0, 20.5, 41.0),
                )
            )
            g.add(_trim_strip(skirt, sash_guide, g.film, 2.5), 'bole', name='垂绅')
            for edge in (0, 2):
                g.border(
                    (skirt,),
                    [(row[edge], row[edge + 1], 1.75) for row in sash_guide],
                    'goldDark',
                    '垂绅缘',
                    0.55,
                )
    _arms(g, flesh, robe, trim, gesture)
    _head(g, flesh, False, style=style)


@lru_cache(maxsize=32)
def _profile(points, sectors=8):
    return lathe(points, sectors, PHASE if sectors == 8 else 0.0)


@lru_cache(maxsize=16)
def _petal(n):
    """Plump Liao double-curved lotus petal (仰莲瓣) with crisp central keel ridge and rolled rim."""
    rows = []
    guide = [
        (0.0, 0.26, 0.035, 0.40),
        (0.14, 0.72, 0.29, 0.80),
        (0.34, 0.985, 0.52, 0.98),
        (0.55, 0.995, 0.71, 0.92),
        (0.72, 0.845, 0.845, 0.74),
        (0.86, 0.585, 0.955, 0.52),
        (0.95, 0.275, 1.015, 0.31),
        (1.0, 0.068, 1.00, 0.155),
    ]
    steps = 3 if n >= 24 else (2 if n >= 12 else 1)
    for t, width, projection, bulge in _spline(guide, steps):
        ring = []
        tip_roll = max(0.0, (t - 0.72) / 0.28)
        for k in range(n):
            a = tau * k / n
            sa = sin(a)
            ca = cos(a)
            asa = abs(sa)
            x = width * sa
            outer = max(0.0, ca)
            # Double-curved plump lobes + crisp central keel ridge + beaded rolled rim
            lobes = 0.085 * bulge * (sin(pi * min(1.0, asa / 0.88)) ** 1.35) * outer
            keel = 0.092 * bulge * ((1.0 - min(1.0, asa / 0.25)) ** 1.85) * outer * (0.45 + 0.55 * t)
            rim = 0.048 * bulge * exp(-(((asa - 0.88) / 0.14) ** 2)) * max(0.0, ca + 0.25) * (0.3 + 0.7 * t)
            radial = (
                -projection
                - 0.285 * bulge * ca
                - lobes
                - keel
                - rim
                - 0.035 * tip_roll * tip_roll * outer
                + 0.135 * x * x
            )
            ring.append((x, radial, t * (1.0 + 0.022 * x * x) - 0.012 * tip_roll * outer))
        rows.append(ring)
    return loft(rows)


@lru_cache(maxsize=4)
def _rounded_petal(film):
    """Recurved rim with a broad, rounded end on the two mandala levels."""
    # Width, outward sweep and shell thickness in normalized sections. The
    # lip rolls over a rounded shoulder, with a slight return on the inside.
    guide = (
        (0.0, 0.32, 0.005, 0.41),
        (0.15, 0.733, 0.284, 0.791),
        (0.37, 0.965, 0.492, 0.928),
        (0.56, 1.0, 0.696, 0.843),
        (0.745, 0.91, 0.864, 0.708),
        (0.87, 0.735, 0.947, 0.592),
        (0.956, 0.442, 0.978, 0.426),
        (0.994, 0.192, 0.963, 0.291),
        (1.0, 0.074, 0.951, 0.152),
    )
    n = 18 if film else 8
    if not film:
        # Keep four sections in the rolled rim, simplify the buried root.
        guide = tuple(guide[k] for k in (0, 2, 3, 4, 5, 6, 8))
    rings = []
    for t, w, reach, relief in _spline(guide, 2 if film else 1):
        ring = []
        for k in range(n):
            a = tau * k / n
            x = w * sin(a)
            y = -reach - 0.206 * relief * cos(a) + 0.105 * x * x
            ring.append((x, y, t - 0.023 * x * x))
        rings.append(ring)
    return loft(rings)


def _mandala_lotus(g, radius, h, faded):
    # Keep the original supporting drum, then layer thinner overlapping
    # fan-shaped leaves as recorded in the published frontal elevations.
    layers = ((0.505, 0.748, 0.788, 0.151), (0.617, 0.87, 0.805, 0.163), (0.741, 1.038, 0.821, 0.171))
    tones = ('gesso', 'stone', 'lime') if faded else ('blue', 'mineral', 'gesso')
    total = 16
    mesh = _rounded_petal(g.film)
    for row, ((z0, z1, r, depth), mat) in enumerate(zip(layers, tones)):
        for j in range(total):
            a = tau * (j + 0.5 * (row % 2)) / total
            width = radius * pi / total * 1.051
            pos = (radius * r * sin(a), -radius * r * cos(a), h * z0)
            g.add(mesh, mat, pos, '仰莲', (0, 0, a), (width, radius * depth, h * (z1 - z0)))
            if row == 2 and (g.film or not faded):
                d = radius * (r + 0.248 * depth)
                g.add(
                    mesh,
                    'gesso' if faded else 'mineral',
                    (d * sin(a), -d * cos(a), h * (z0 + 0.012)),
                    '莲瓣彩心',
                    (0, 0, a),
                    (0.771 * width, 0.734 * depth * radius, h * (z1 - z0) * 0.78),
                )


def _lotus(g, radius, h, faded=False, mount=None):
    """Octagonal waisted plinth, ornamented drum and overlapping lotus crown."""

    def band(points, mat, sides, name='须弥座'):
        g.add(_profile(points, sides), mat, name=name, scale=(radius, radius, h))

    stone, shadow, border = (
        ('lime', 'timberGrey', 'stone')
        if faded
        else (('goldDark', 'lacquer', 'gold') if g.hero else ('cream', 'blue', 'copper'))
    )
    band(((0.94, 0), (0.97, 0.04), (0.97, 0.085), (0.91, 0.112), (0.88, 0.17)), stone, 8)
    if mount is None:
        band(
            (
                (0.88, 0.17),
                (0.82, 0.20),
                (0.79, 0.31),
                (0.89, 0.38),
                (0.96, 0.43),
                (0.96, 0.51),
                (0.91, 0.57),
            ),
            stone,
            8,
        )
        band(((0.835, 0.18), (0.81, 0.31), (0.911, 0.386)), shadow, 8, '束腰')
    else:
        band(((0.55, 0.393), (0.691, 0.451), (0.749, 0.52), (0.769, 0.567)), stone, 16)
    band(((0.971, 0.045), (0.974, 0.088), (0.91, 0.116), (0.91, 0.139)), shadow, 8, '束腰下枋')
    band(((0.925, 0.13), (0.925, 0.152), (0.905, 0.17)), border, 8, '叠涩')
    if mount is None:
        band(((0.964, 0.407), (0.97, 0.475), (0.939, 0.542)), shadow, 8, '上枋')
        band(((0.962, 0.482), (0.971, 0.501), (0.965, 0.526)), border, 8, '叠涩')
    band(
        ((0.68, 0.514), (0.79, 0.563), (0.85, 0.752), (0.894, 0.895), (0.877, 0.98), (0.844, 1.0)),
        stone,
        32 if g.hero or g.level == 3 else 16,
        '莲台',
    )
    for i in range(8):
        a = i * pi / 4
        if mount is None:
            g.add(
                box(1, 1, 1, 0.075),
                border,
                face(i, 0, 0.81 * radius, 0.274 * h),
                '束腰间柱',
                (0, 0, a),
                (0.075 * radius, 0.18 * radius, 0.259 * h),
            )
        if mount is None and (g.hero or g.film or g.level == 3):
            for d in SIDES:
                x = d * 0.163 * radius
                g.oval(
                    face(i, x, 0.88 * radius + 0.010, 0.45 * h),
                    (0.107 * radius, 0.026 * radius, 0.043 * h),
                    'teal' if not faded else stone,
                    '壶门',
                    (0, 0, a),
                    n=10,
                )
                g.oval(
                    face(i, x, 0.902 * radius + 0.012, 0.45 * h),
                    (0.032 * h, 0.023 * h, 0.029 * h),
                    border,
                    '连珠',
                    (0.0, 0.0, a),
                    n=8,
                )
        if g.hero:
            for d in SIDES:
                curls = [
                    (d * x, r, z, w)
                    for x, r, z, w in (
                        (0.031, 0.82, 0.264, 0.012),
                        (0.07, 0.81, 0.32, 0.021),
                        (0.122, 0.772, 0.29, 0.024),
                        (0.182, 0.771, 0.217, 0.022),
                        (0.233, 0.777, 0.245, 0.018),
                        (0.257, 0.785, 0.308, 0.014),
                        (0.231, 0.789, 0.316, 0.01),
                    )
                ]
                path = [(*face(i, x * radius, r * radius, z * h), w * h) for x, r, z, w in curls]
                g.line(path, border, '卷草', fine=True)

    if g.level in (5, 9):
        _mandala_lotus(g, radius, h, faded)
        return
    total = 24 if g.hero else (16 if g.level == 3 else 12)
    colours = (
        ('lime', 'gesso', 'lime')
        if faded
        else (('goldDark', 'red', 'gold') if g.hero else ('blue', 'mineral', 'mineral'))
    )
    courses = ((0.512, 0.773, 0.785, 0.162), (0.602, 0.941, 0.816, 0.165), (0.695, 1.098, 0.838, 0.158))
    if mount:
        courses = ((0.393, 0.685, 0.649, 0.266), (0.498, 0.913, 0.753, 0.239), (0.611, 1.054, 0.811, 0.197))
    petal_n = 28 if g.hero else (12 if g.level == 3 else 9, 16, 20, 28)[g.quality]
    mesh = _petal(petal_n)
    for row, (start, top, r, depth) in enumerate(courses):
        for k in range(total):
            a = (k + 0.5 * (row % 2)) * tau / total
            w = radius * pi / total * 1.061
            height = top - start
            g.add(
                mesh,
                colours[row],
                (radius * r * sin(a), -radius * r * cos(a), h * start),
                '仰莲',
                (0.0, 0.0, a),
                (w, depth * radius, h * height),
            )
            # Eliminate coplanar duplicate 莲瓣彩心 mesh on 1F hero (g.hero) where Catmull-Clark
            # subdivision + displacement caused jagged grey-white Z-fighting bursts across the red petals;
            # keep 1F 仰莲 double-curved keel & rolled rim cleanly articulated, and offset upper-story hearts outward.
            if not g.hero and (g.film or (row == 2 and not faded) or g.level == 3):
                layers = ((0.045, 0.78, 0.72, 0.325, 0.76, ('orange', 'teal', 'blue')[row]),)
                if g.level == 3:
                    layers += ((0.104, 0.54, 0.52, 0.535, 0.595, ('blue', 'red', 'orange')[row]),)
                for offset, span, lean, shift, rise, paint in layers:
                    rp = radius * (r + depth * shift)
                    g.add(
                        mesh,
                        'stone' if faded else paint,
                        (rp * sin(a), -rp * cos(a), h * (start + height * offset)),
                        '莲瓣彩心',
                        (0.0, 0.0, a),
                        (span * w, lean * depth * radius, rise * h * height),
                    )
    if mount is not None:
        _guardian(g, radius, h, mount)


def _beast_head(m, lion, low, X, Y, Z):
    """Painted guardians with carved brow ledges, orbital hollows and muzzle.

    The coordinate frame is shared, but the crouching mounts have a shallower
    cranium and a folded, much shorter trunk under the lotus.
    """
    coat = 'teal' if lion else 'porcelain'
    shade = 'blue' if lion else 'gesso'
    name = '青狮' if lion else '白象'
    k = 0.806 if low else 1.0

    def p(x, y, z):
        return (X + x, Y + y, Z + z * k)

    head = m.shape(
        [
            (Z + k * z, rx, ry, X, Y + offset)
            for z, rx, ry, offset in (
                (-0.227, 0.068, 0.085, -0.023),
                (-0.192, 0.125, 0.131, -0.022),
                (-0.132, 0.181, 0.172, -0.027),
                (-0.062, 0.221, 0.209, -0.008),
                (0.014, 0.239, 0.213, 0.0),
                (0.078, 0.231, 0.191, 0.011),
                (0.132, 0.225, 0.209, 0.003),
                (0.189, 0.191, 0.178, 0.011),
                (0.228, 0.148, 0.145, 0.013),
                (0.256, 0.078, 0.096, 0.011),
                (0.261, 0.027, 0.035, 0.011),
            )
        ],
        coat,
        name,
        hi=True,
    )
    for d in SIDES:
        # Scalloped auricle curls inwards below the eye.
        ear = [
            (Z + k * z, rx, ry, X + dx * d, Y + dy)
            for z, rx, ry, dx, dy in (
                (-0.159, 0.019, 0.018, 0.231, -0.092),
                (-0.136, 0.039, 0.031, 0.248, -0.075),
                (-0.062, 0.071, 0.041, 0.257, -0.033),
                (0.012, 0.101, 0.051, 0.259, 0.002),
                (0.069, 0.093, 0.058, 0.254, 0.019),
                (0.119, 0.069, 0.052, 0.246, 0.01),
                (0.133, 0.023, 0.026, 0.231, -0.014),
            )
        ]
        if not lion:
            m.shape(ear, shade, '象耳', 4, 0.069, d)
            m.line(
                [
                    (*p(d * x, r, z), w)
                    for x, r, z, w in (
                        (0.208, -0.113, 0.101, 0.012),
                        (0.274, -0.064, 0.09, 0.018),
                        (0.336, -0.032, 0.037, 0.014),
                        (0.313, -0.06, -0.043, 0.014),
                        (0.257, -0.092, -0.112, 0.007),
                    )
                ],
                coat,
                '象耳缘',
                fine=True,
            )
        # Elliptic dark sockets recede beneath the arched lids.
        eye_x = d * (0.116 if lion else 0.148)
        eye_z = Z + k * (0.049 if lion else 0.027)
        eye_y = _sample(head, eye_x, eye_z) or Y - 0.138
        a = d * (0.51 if lion else 0.63)
        m.oval((eye_x, eye_y, eye_z), (0.049, 0.021, 0.028), 'bole', '眼窝', (0, -0.19 * d, a), 12)
        m.oval(
            (eye_x + 0.006 * d, eye_y - 0.011, eye_z),
            (0.035, 0.017, 0.018),
            'porcelain',
            '兽目',
            (0, -0.19 * d, a),
            12,
        )
        m.oval(
            (eye_x + 0.008 * d, eye_y - 0.026, eye_z),
            (0.013, 0.008, 0.012),
            'ink',
            '兽瞳',
            (0, -0.19 * d, a),
            10,
        )
        m.line(
            [
                (eye_x + d * dx, eye_y + dy, eye_z + z * k, r)
                for dx, dy, z, r in (
                    (-0.043, -0.017, 0.003, 0.006),
                    (-0.025, -0.033, 0.031, 0.011),
                    (0.015, -0.019, 0.043, 0.017),
                    (0.037, -0.002, 0.052, 0.011),
                    (0.056, 0.026, 0.043, 0.003),
                )
            ],
            shade,
            '兽眉',
            fine=True,
        )
        if lion:
            m.oval(
                p(0.071 * d, -0.212, -0.059),
                (0.088, 0.076, 0.064),
                'ochreLight',
                '狮吻',
                (0.0, d * 0.27, d * 0.16),
                14,
            )
            m.line(
                [
                    (*p(0.093 * d, -0.25, -0.093), 0.017),
                    (*p(0.094 * d, -0.263, -0.124), 0.011),
                    (*p(0.083 * d, -0.263, -0.141), 0.004),
                ],
                'porcelain',
                '犬齿',
                fine=True,
            )
        else:
            m.oval(p(0.112 * d, -0.17, -0.058), (0.084, 0.082, 0.081), coat, '牙床', n=12)
            for i in range(3):
                m.line(
                    [
                        (*p(d * (0.092 + i * 0.02), -0.195, -0.044 - i * 0.027), 0.022),
                        (*p(d * (0.103 + i * 0.024), -0.255, -0.09 - i * 0.031), 0.019),
                        (*p(d * (0.136 + i * 0.026), -0.335, -0.106 - i * 0.036), 0.013),
                        (*p(d * (0.18 + i * 0.021), -0.395, -0.091 - i * 0.034), 0.008),
                        (*p(d * (0.189 + i * 0.021), -0.415, -0.057 - i * 0.035), 0.0017),
                    ],
                    'porcelain',
                    '象牙',
                    fine=True,
                )
    if lion:
        m.oval(p(0.0, -0.179, -0.157), (0.123, 0.089, 0.057), 'ochreLight', '下颌', n=16)
        m.oval(p(0.0, -0.201, -0.113), (0.124, 0.073, 0.044), 'lacquer', '狮口', n=14)
        m.shape(
            [
                (Z + k * z, rx, ry, X, Y + r)
                for z, rx, ry, r in (
                    (-0.043, 0.012, 0.025, -0.259),
                    (-0.027, 0.032, 0.045, -0.263),
                    (0.008, 0.081, 0.038, -0.266),
                    (0.025, 0.075, 0.029, -0.254),
                    (0.044, 0.031, 0.021, -0.239),
                )
            ],
            'ink',
            '狮鼻',
        )
        m.line(
            [(*p(0, -0.214, 0.114), 0.037), (*p(0, -0.236, 0.044), 0.053), (*p(0.0, -0.263, 0.019), 0.047)],
            coat,
            '鼻梁',
            fine=True,
        )
        # Tapered curling locks sweep around the skull, not a ring of balls.
        for j in range(19):
            a = tau * j / 19
            path = [
                (*p(r * sin(a + turn), y, 0.94 * r * cos(a) - 0.015), w)
                for r, y, w, turn in (
                    (0.161, 0.07, 0.047, -0.03),
                    (0.243, 0.018, 0.073, 0.0),
                    (0.296, -0.069, 0.059, 0.04),
                    (0.267, -0.108, 0.038, 0.143),
                    (0.221, -0.114, 0.024, 0.11),
                    (0.24, -0.121, 0.007, 0.062),
                )
            ]
            m.line(path, 'blue' if j % 3 else 'teal', '狮鬃', 0.97, fine=True)
    else:
        guide = [
            (0.0, -0.141, 0.11, 0.095),
            (0.0, -0.195, 0.019, 0.086),
            (0.001, -0.234, -0.094, 0.079),
            (-0.015, -0.28, -0.21, 0.063),
        ]
        if low:
            guide += [
                (-0.018, -0.34, -0.316, 0.055),
                (0.009, -0.388, -0.355, 0.044),
                (0.041, -0.413, -0.347, 0.039),
                (0.072, -0.432, -0.31, 0.043),
            ]
        else:
            guide += [
                (-0.06, -0.287, -0.36, 0.057),
                (-0.089, -0.3, -0.51, 0.052),
                (-0.042, -0.338, -0.625, 0.044),
                (0.062, -0.39, -0.64, 0.043),
                (0.117, -0.426, -0.594, 0.04),
                (0.113, -0.459, -0.541, 0.041),
                (0.086, -0.47, -0.523, 0.047),
            ]
        trunk = _stroke(
            tuple((*p(x, y, z), r) for x, y, z, r in guide), 24 if m.film else 16, 5, 0.96, 0.07
        )
        m.add(trunk, coat, name='象鼻')
        for j in range(5 if low else 10):
            z = Z - k * (0.064 + 0.043 * j)
            x = X + (0.003 if j < 3 else -0.011 * (j - 2))
            if _sample(trunk, x, z) is not None:
                m.border(
                    (trunk,),
                    [(x + d * 0.036, z + 0.008 * d * d, 0.0019) for d in (-1.0, -0.5, 0.0, 0.5, 1.0)],
                    'gesso',
                    '象鼻褶',
                )


def _guardian(g, radius, height, animal):
    """Crouching mounts under the lotus, matching the supplied interior view."""
    # A second metric frame lets the animal fill the plinth's waist.
    a = g.angle
    pos = (g.pos[0] + 0.665 * radius * sin(a), g.pos[1] - 0.665 * radius * cos(a), g.pos[2] + 0.12 * height)
    c = _Carver(g.scene, g.level, pos, a, min(radius * 0.827, height * 0.834), g.subject)
    lion = animal == 'lion'
    pelt = 'blue' if lion else 'porcelain'
    name = '青狮' if lion else '白象'
    # The broad back rises into the upper slab. The two rear haunches and
    # paired forepaws, rather than an artificial central shaft, carry its load.
    g.oval(
        (0.0, 0.082 * radius, 0.304 * height),
        (0.649 * radius, 0.724 * radius, 0.196 * height),
        pelt,
        name,
        n=18,
    )
    g.oval(
        (0.0, -0.467 * radius, 0.298 * height),
        (0.484 * radius, 0.365 * radius, 0.192 * height),
        pelt,
        name,
        n=14,
    )
    for side in SIDES:
        g.oval(
            (0.442 * side * radius, 0.263 * radius, 0.284 * height),
            (0.243 * radius, 0.45 * radius, 0.177 * height),
            pelt,
            name,
            n=12,
        )
        g.oval(
            (0.572 * side * radius, -0.087 * radius, 0.193 * height),
            (0.142 * radius, 0.34 * radius, 0.073 * height),
            pelt,
            name,
            (0.0, 0.0, side * 0.32),
            n=12,
        )
        g.oval(
            (0.307 * side * radius, -0.51 * radius, 0.236 * height),
            (0.228 * radius, 0.281 * radius, 0.117 * height),
            pelt,
            name,
            n=12,
        )
        g.oval(
            (0.343 * side * radius, -0.692 * radius, 0.215 * height),
            (0.171 * radius, 0.139 * radius, 0.103 * height),
            pelt,
            name,
            n=10,
        )
        g.line(
            [
                (0.432 * side * radius, -0.511 * radius, 0.428 * height, 0.027),
                (0.58 * side * radius, -0.298 * radius, 0.34 * height, 0.04),
                (0.689 * side * radius, -0.031 * radius, 0.213 * height, 0.025),
                (0.681 * side * radius, 0.154 * radius, 0.22 * height, 0.022),
                (0.638 * side * radius, 0.241 * radius, 0.31 * height, 0.018),
            ],
            'lacquer' if lion else 'goldDark',
            '鞍鞯',
            fine=True,
        )
    c.oval((0, 0, 0.211), (0.437, 0.265, 0.163), pelt, name, n=14)
    _beast_head(c, lion, True, 0.0, -0.251, 0.235)
    for d in SIDES:
        c.oval((d * 0.31, -0.168, 0.113), (0.155, 0.194, 0.106), pelt, name)
        # Striped saddle cloth curls up around each shoulder.
        c.line(
            [
                (d * 0.503, 0.231, 0.39, 0.053),
                (d * 0.55, 0.149, 0.334, 0.057),
                (d * 0.589, 0.083, 0.183, 0.061),
                (d * 0.548, -0.014, 0.066, 0.047),
                (d * 0.454, -0.082, 0.089, 0.035),
                (d * 0.406, -0.061, 0.142, 0.019),
            ],
            'red',
            '鞍带',
            fine=True,
        )
        c.line(
            [
                (d * 0.546, 0.221, 0.39, 0.014),
                (d * 0.598, 0.179, 0.333, 0.019),
                (d * 0.631, 0.082, 0.177, 0.024),
                (d * 0.579, -0.016, 0.054, 0.019),
                (d * 0.48, -0.119, 0.099, 0.013),
                (d * 0.429, -0.065, 0.145, 0.008),
            ],
            'goldDark',
            '鞍边',
            fine=True,
        )


def _walking_mount(g, animal, h):
    """Fourth-storey standing lions and elephants in a one-metre local frame."""
    m = _Carver(g.scene, g.level, g.pos, g.angle, h, g.subject)
    lion = animal == 'lion'
    coat, shade = ('teal', 'blue') if lion else ('lime', 'stone')
    name = '青狮' if lion else '六牙白象'
    m.oval((0, 0, 0.605), (0.339, 0.696, 0.379), coat, name, n=16)
    m.oval((0, -0.47, 0.624), (0.331, 0.318, 0.332), coat, name, n=14)
    # Pairs of legs are offset in opposite directions for a walking stance.
    for d in SIDES:
        for q in SIDES:
            stride = 0.137 * d * q
            x, y = 0.21 * d, 0.441 * q
            m.shape(
                [
                    (0, 0.12, 0.132, x * 1.17, y + stride),
                    (0.038, 0.131, 0.143, x * 1.17, y + stride),
                    (0.074, 0.121, 0.126, x * 1.16, y + stride + 0.02),
                    (0.116, 0.099, 0.108, x * 1.14, y + 0.95 * stride),
                    (0.185, 0.088, 0.087, x * 1.09, y + 0.77 * stride),
                    (0.278, 0.105, 0.119, x * 1.06, y + stride * 0.67 + 0.034 * q),
                    (0.341, 0.118, 0.128, x * 1.044, y + stride * 0.59 + 0.025 * q),
                    (0.419, 0.118, 0.123, x, y + stride * 0.44),
                    (0.546, 0.129, 0.15, x * 0.89, y),
                    (0.66, 0.126, 0.136, x * 0.77, y),
                ],
                coat,
                name,
            )
            m.add(torus(0.105, 0.015, 12, 5), 'goldDark', (x * 1.14, y + 0.94 * stride, 0.134), '足钏')
            for i in (-1, 0, 1):
                m.oval(
                    (x * 1.17 + i * 0.052, y + stride - 0.107, 0.047),
                    (0.037, 0.045, 0.036),
                    'cream',
                    '趾',
                    n=7,
                )
    m.line(
        [
            (0, 0.53, 0.742, 0.059),
            (0.047, 0.712, 0.64, 0.037),
            (0.092, 0.777, 0.35, 0.031),
            (0.102, 0.806, 0.21, 0.027),
            (0.165, 0.835, 0.142, 0.049),
        ],
        shade,
        name,
        fine=True,
    )
    _beast_head(m, lion, False, 0.0, -0.707, 0.73)
    for d in SIDES:
        m.line(
            [
                (0.0, -0.84, 0.901, 0.018),
                (0.131 * d, -0.802, 0.937, 0.02),
                (0.23 * d, -0.704, 0.855, 0.023),
                (0.285 * d, -0.644, 0.748, 0.021),
                (0.298 * d, -0.651, 0.581, 0.022),
                (0.242 * d, -0.707, 0.423, 0.026),
                (0, -0.724, 0.32, 0.024),
            ],
            'goldDark',
            '缨络',
            fine=True,
        )
        m.line(
            [
                (0.166 * d, -0.124, 0.92, 0.031),
                (0.305 * d, -0.172, 0.761, 0.033),
                (0.328 * d, -0.16, 0.562, 0.035),
                (0.302 * d, -0.145, 0.407, 0.036),
                (0.164 * d, -0.135, 0.302, 0.029),
            ],
            'lacquer',
            '鞍鞯',
        )
    m.oval((0.0, -0.711, 0.306), (0.062, 0.054, 0.074), 'gold', '佩铃', n=10)
    m.oval((0, 0, 0.901), (0.373, 0.447, 0.102), 'lacquer', '鞍座')
    m.add(cylinder(0.367, 0.082, 12, 0.49), 'goldDark', (0, 0, 0.959), '鞍座')
    return g.pos[2] + h


def _pendent_leg(g, side, cloth):
    # One foot hangs below the cushion of each riding bodhisattva.
    d = side
    m = g.shape(
        [
            (-241, 50, 54, d * 239, -336),
            (-229, 58, 58, d * 242, -334),
            (-207, 61, 67, d * 243, -331),
            (-191, 55, 61, d * 247, -325),
            (-162, 71, 74, d * 254, -318),
            (-107, 73, 79, d * 269, -304),
            (-58, 88, 81, d * 277, -297),
            (-20, 85, 84, d * 295, -286),
            (53, 96, 103, d * 295, -245),
            (108, 85, 121, d * 267, -182),
            (137, 65, 101, d * 241, -151),
            (147, 32, 71, d * 228, -129),
        ],
        cloth,
        '垂裳',
        5,
        0.074,
        d,
        hi=True,
    )
    for j in range(4):
        g.border(
            (m,),
            [
                (d * (281 + j * 8), 88 - 59 * j, 3.0),
                (d * (262 + j * 6), 56 - 63 * j, 8.0),
                (d * 234, 44 - 69 * j, 6.0),
                (d * 209, 55 - 72 * j, 3.0),
            ],
            'ochreLight' if j == 0 else cloth,
            '衣纹',
        )
    g.oval((d * 241, -365, -252), (44, 82, 34), 'cream', '垂足', (0.159, 0.0, -0.143 * d))
    g.add(torus(57, 6, 16, 5), 'goldDark', (d * 240, -335, -220), '足钏')


def _standing(g, robe, trim, headgear):
    """Attendants use seven heads from chin to sole. Long stole over pleats."""
    skirt = g.shape(
        [
            (0, 84, 86, 0, 0),
            (17, 102, 87, 0, 0),
            (64, 96, 83, 0, 1),
            (181, 76, 72, -9, 1),
            (315, 82, 75, 2, 1),
            (434, 89, 73, 11, 3),
            (529, 71, 69, 1, 7),
            (563, 68, 65, 0, 5),
        ],
        robe,
        '长裙',
        7,
        0.076,
    )
    robe_mesh = g.shape(
        [
            (478, 87, 83, 7, 0),
            (551, 77, 72, 5, 2),
            (613, 91, 78, 3, 1),
            (721, 107, 81, 0, 0),
            (774, 117, 74, 0, 2),
            (802, 72, 52, 0, 0),
            (810, 35, 36, 0, 0),
        ],
        trim,
        '偏衫',
    )
    skin = 'porcelain'
    g.shape(
        [
            (786, 41, 39, 0, 0),
            (807, 35, 37, 0, 0),
            (826, 29, 34, 0, 0),
            (845, 26, 32, 0, 0),
            (876, 31, 39, 0, 0),
        ],
        skin,
        '颈',
    )
    g.border(
        (robe_mesh,),
        [(d * 72, 688 + 96 * d * d, 7.6) for d in (j / 5 - 1 for j in range(11))],
        'gesso',
        '重领',
    )
    for k in range(3):
        g.border(
            (robe_mesh,),
            [(-71, 592 + 17 * k, 3.0), (0, 586 + 19 * k, 5.0), (65, 611 + 24 * k, 7.0)],
            ('blue', 'red', 'ochreLight')[k],
            '束带',
        )
    g.border(
        (skirt,),
        [(-71, 474, 6.0), (-39, 373, 14.0), (0, 322, 23.0), (52, 389, 14.0), (78, 472, 6.0)],
        'ochreLight',
        '垂带',
    )
    for d in SIDES:
        g.border(
            (robe_mesh,),
            [(d * 49, 799, 3.0), (d * 60, 731, 6.0), (d * 41, 683, 6.0), (0, 639, 3.0)],
            'goldDark',
            '璎珞',
        )
        g.border(
            (skirt,),
            [
                (d * 82, 482, 4.0),
                (d * 51, 347, 7.0),
                (d * 60, 216, 5.0),
                (d * 55, 99, 9.0),
                (d * 74, 32, 5.0),
            ],
            'goldDark',
            '裙边',
        )
        for i in (0, 1):
            g.border(
                (skirt,),
                [
                    (d * 54, 442 - 73 * i, 3.0),
                    (d * 54, 398 - 75 * i, 6.0),
                    (d * 33, 346 - 71 * i, 8.0),
                    (0, 323 - 74 * i, 7.0),
                ],
                'orange' if i == 0 else trim,
                '裙褶',
            )
        g.line(
            [
                (d * 54, 0, 785, 31),
                (d * 97, 1, 761, 45),
                (d * 115, -5, 687, 40),
                (d * 122, -8, 594, 38),
                (d * 119, -47, 568, 36),
                (d * 72, -102, 566 - d * 21, 28),
            ],
            robe,
            '垂袖',
            fine=True,
        )
        g.line(
            [
                (d * 70, -98, 566 - d * 21, 22),
                (d * 33, -119, 566 - d * 21, 19),
                (d * 4, -129, 569 - d * 21, 13),
                (-d * 12, -127, 575 - d * 21, 4),
            ],
            skin,
            '合手',
        )
        for j in range(4):
            g.line(
                [
                    (d * 21, -133 + j * 5, 563 - d * 21, 4),
                    (-d * 9, -135 + j * 5, 571 - d * 21, 3.8),
                    (-d * (18 - abs(j - 1) * 2), -135 + j * 5, 582 - d * 21, 2.9),
                ],
                skin,
                '指',
            )
        g.line(
            [
                (d * 31, -132, 568 - d * 21, 6),
                (d * 25, -138, 579 - d * 21, 5),
                (d * 13, -141, 584 - d * 21, 3),
            ],
            skin,
            '指',
        )
        g.line(
            [
                (d * 111, -46, 655, 14),
                (d * 153, -24, 514, 13),
                (d * 155, -16, 457, 13),
                (d * 127, -31, 439, 12),
                (d * 93, -67, 499, 8),
            ],
            robe,
            '披帛',
            fine=True,
        )
        g.line(
            [
                (d * 51, -22, 806, 15),
                (d * 78, -57, 763, 22),
                (d * 65, -61, 665, 20),
                (d * 91, -36, 552, 19),
                (d * 111, -11, 402, 16),
                (d * 116, -23, 247, 14),
                (d * 102, -37, 103, 13),
                (d * 84, -18, 44, 12),
            ],
            'teal' if d == -1 else 'goldDark',
            '帔帛',
            fine=True,
        )
    g.add(torus(82, 7, 16, 5), 'goldDark', (3, 0, 514), '腰带')
    h = _Carver(
        g.scene, g.level, (g.pos[0], g.pos[1], g.pos[2] + 466 * g.k), g.angle, g.k * 0.534, g.subject
    )
    _head(h, skin, headgear, 'red', 2)


def _altar(scene, level, width, h, octagon=False):
    base = STORIES[level - 1]['z_base_m']
    g = _Carver(scene, level, (0.0, 0.0, base), subject='佛坛')
    for a, b, factor, mat in (
        (0, 0.13, 1.0, 'elm'),
        (0.13, 0.87, 0.987, 'lacquer'),
        (0.87, 0.925, 0.996, 'timberDark'),
        (0.925, 1.0, 1.0, 'timber'),
    ):
        if octagon:
            g.add(
                _profile(((0.5, 0.0), (0.5, 1.0))),
                mat,
                (0.0, 0.0, h * a),
                '八角佛坛',
                scale=(factor * width / C8, factor * width / C8, h * (b - a)),
            )
        else:
            g.add(
                box(width * factor, width * factor, h * (b - a), 0.007),
                mat,
                (0.0, 0.0, h * (a + b) / 2),
                '方坛',
            )
    if not octagon:
        count = round(width / 0.305)
        for j in range(1, count):
            g.add(
                box(0.012, width * 0.999, 0.004),
                'timberDark',
                (width * (j / count - 0.5), 0, h - 0.001),
                '佛坛板缝',
            )
    return base + h


@lru_cache(maxsize=24)
def _crown_height(quality, crown, style=0):
    """Allow for the bowed head and projecting curls at the crown."""
    test = Scene('film' if quality % 2 else 'web')
    body = _Carver(test, 1 if quality >= 2 else 3, (0, 0, 0))
    _head(body, 'cream', crown, style=style)
    return max(
        point[2] for item in test.instances if item.name in ('肉髻', '螺发') for point in item.vertices()
    )


def _statues(scene):
    def seat(
        level, name, point, angle, total, clear, width, pose, colours, crown=False, mount=None, faded=False
    ):
        g = _Carver(scene, level, point, angle, subject=name)
        x, y, z = point
        if mount is not None and level == 7:
            h = 1.063 if mount == 'lion' else 1.086
            top = _walking_mount(g, mount, h)
            cushion = _Carver(scene, level, (x, y, top), angle, subject=name)
            _lotus(cushion, width * 0.357, total - clear - h, faded=False)
        else:
            _lotus(g, width / 2, total - clear, faded=faded, mount=mount)
        style = (
            (1 if name in ('文殊', '地藏', '观音', '金刚手') else 2)
            if crown
            else (3 if name in ('释迦牟尼', '阿閦佛', '不空成就佛') and level != 1 else 0)
        )
        clear_scale = clear / _crown_height(g.quality, crown, style)
        body = _Carver(scene, level, (x, y, z + total - clear), angle, clear_scale, name)
        if crown:
            _bodhisattva(body, *colours[1:], pose, style)
        else:
            _seated(body, *colours, gesture=pose, style=style)
        if level == 3:
            _lotus_offerings(body)
        if mount and level == 7:
            _pendent_leg(body, 1 if x > 0 else -1, colours[2])

    def stand(level, name, point, angle, total, clear, robe, sash, crown):
        x, y, z = point
        g = _Carver(scene, level, point, angle, subject=name)
        g.add(
            _profile(((0.137, 0.0), (0.151, 0.35), (0.14, 0.53), (0.132, 0.65), (0.116, 1.0)), 12),
            'teal',
            name='小莲台',
            scale=(total, total, total - clear),
        )
        body = _Carver(
            scene,
            level,
            (x, y, z + total - clear),
            angle,
            clear / (466 + 0.534 * _crown_height(g.quality, crown, 2)),
            name,
        )
        _standing(body, robe, sash, crown)

    base = STORIES[0]['z_base_m']
    factor = 11.0 / 10.32
    seat(
        1,
        '释迦牟尼',
        (0.0, 1.49, base),
        0,
        11.0,
        8.478 * factor,
        6.955 * factor,
        'teach',
        ('gold', 'red', 'teal'),
    )
    # 2F and 4F both group a central Buddha with two bodhisattvas and two
    # standing attendants. The fourth adds a pair of smaller guides.
    for lev in (3, 7):
        upper = lev == 7
        z = _altar(scene, lev, 5.646 if upper else 5.90, 0.436 if upper else 0.368)
        totals = (4.274, 3.235, 2.798) if upper else (4.052, 3.126, 2.667)
        seat(
            lev,
            '释迦牟尼',
            (0, 0.793 if upper else 1.451, z),
            0,
            *totals,
            'teach' if upper else 'earth',
            ('cream', 'lime', 'elmLight') if upper else ('cream', 'gesso', 'ochre'),
        )
        for d in SIDES:
            name = '文殊' if d < 0 else '普贤'
            pose = 'teach' if d < 0 else 'meditate'
            colour = ('cream', 'blue', 'orange') if d < 0 else ('cream', 'teal', 'red')
            if upper:
                totals = (2.812, 1.55, 1.612) if d < 0 else (2.842, 1.57, 1.622)
            else:
                totals = (2.639, 1.838, 1.595) if d < 0 else (2.617, 1.802, 1.607)
            seat(
                lev,
                name,
                ((1.755 if upper else 1.886) * d, -1.145 if upper else -1.26, z),
                -d * 0.32 if upper else (0.65 if d < 0 else -0.496),
                *totals,
                pose,
                colour,
                True,
                'lion' if d < 0 else 'elephant',
            )
            if upper:
                name = '迦叶' if d < 0 else '阿难'
                totals = (2.318, 2.136) if d < 0 else (2.302, 2.12)
            else:
                name = '胁侍西' if d < 0 else '胁侍东'
                totals = (2.892, 2.726) if d < 0 else (2.980, 2.809)
            stand(
                lev,
                name,
                (d * (2.09 if upper else 1.912), 1.14 if upper else 0.76, z),
                -d * 0.465,
                *totals,
                'red' if d < 0 else 'blue',
                'teal',
                True,
            )
            if upper:
                stand(
                    lev,
                    '引狮人' if d < 0 else '引象人',
                    (d * 0.72, -1.92, z),
                    d * 0.85,
                    1.075,
                    1.019,
                    'teal' if d < 0 else 'orange',
                    'red',
                    False,
                )

    z = _altar(scene, 5, 6.43, 0.567, True)
    for i, (name, total, clear, width, pose, garment) in enumerate(
        (
            ('宝生佛', 2.746, 1.969, 1.699, 'teach', 'red'),
            ('阿閦佛', 2.781, 1.98, 1.789, 'earth', 'blue'),
            ('不空成就佛', 2.678, 1.954, 1.84, 'teach', 'teal'),
            ('阿弥陀佛', 2.712, 1.945, 1.842, 'meditate', 'goldDark'),
        )
    ):
        seat(
            5,
            name,
            face(i * 2, 0.0, 2.083, z),
            i * pi / 2,
            total,
            clear,
            width,
            pose,
            ('goldDark', garment, 'cream'),
        )

    z = _altar(scene, 9, 5.69, 0.556)
    seat(9, '毗卢遮那', (0, 0, z), 0, 3.414, 2.398, 2.242, 'wisdom', ('gold', 'lime', 'stone'), faded=True)
    # Eight bodhisattvas sit on the sides and corners of the square mandala.
    for i, (name, total, clear, diameter) in enumerate(
        (
            ('除盖障', 1.952, 1.305, 1.162),
            ('文殊', 2.051, 1.371, 1.162),
            ('金刚手', 2.001, 1.348, 1.194),
            ('普贤', 2.007, 1.372, 1.193),
            ('虚空藏', 2.046, 1.412, 1.18),
            ('弥勒', 2.018, 1.372, 1.2),
            ('观音', 2.032, 1.379, 1.173),
            ('地藏', 1.958, 1.294, 1.188),
        )
    ):
        point = face(i, 0.0, 2.109 if not i % 2 else 2.794, z)
        seat(
            9,
            name,
            point,
            i * pi / 4,
            total,
            clear,
            diameter,
            ('teach', 'meditate', 'earth', 'wisdom')[i % 4],
            ('cream', 'lime', 'stone' if i % 2 else 'timberGrey'),
            True,
            faded=True,
        )


def _lotus_offerings(g):
    """Offerings resting directly across the knees of the three 2F statues."""
    x = {'文殊': 156, '普贤': -155, '释迦牟尼': 14}[g.subject]
    size = 0.697 if g.subject == '释迦牟尼' else 1.0
    for i in range(7):
        a = i * 2.39996
        dx = cos(a) * 24 * sqrt(i) * size
        dz = sin(a) * 21 * sqrt(i) * size
        centre = (x + dx, -240 + 13 * sin(1.7 * a), 164 + dz)
        mat = 'red' if i % 3 else 'orange'
        g.line(
            [(x, -162, 92, 4), (x + dx * 0.48, -214, 126 + dz * 0.5, 3.4), (*centre, 2.7)],
            'green',
            '供花茎',
            fine=True,
        )
        g.oval(
            (x + dx * 0.48, -214, 126 + dz * 0.5),
            (11, 6, 23),
            'green',
            '供花叶',
            (0.18, 0.3 + a, 0.19),
            n=8,
        )
        for j in range(7):
            t = tau * j / 7 + a
            p = (centre[0] + size * 11 * cos(t), centre[1] - 4.0, centre[2] + size * 11 * sin(t))
            g.oval(p, (size * 9.0, size * 9.0, size * 14.0), mat, '供花瓣', (-0.29, pi / 2 - t, 0.06), n=9)
        g.oval(centre, (13 * size, 13 * size, 13 * size), 'goldDark', '供花蕊', n=8)


def _offerings(scene):
    """Tripod incense vessel and flower clusters outside the axial walk line."""
    base = STORIES[0]['z_base_m']
    x, y = -1.25, -4.10
    g = _Carver(scene, 1, (x, y, base), subject='香炉')
    g.add(cylinder(0.291, 0.081, 8, 0.281), 'stone', (0, 0, 0.0405), '香炉座')
    for k in range(3):
        a = k * tau / 3
        g.line(
            [
                (0.208 * sin(a), -0.208 * cos(a), 0.075, 0.037),
                (0.191 * sin(a), -0.191 * cos(a), 0.113, 0.039),
                (0.137 * sin(a), -0.137 * cos(a), 0.20, 0.031),
            ],
            'bronze',
            '炉足',
        )
    g.add(
        _profile(
            (
                (0.131, 0.16),
                (0.184, 0.173),
                (0.224, 0.218),
                (0.237, 0.262),
                (0.217, 0.311),
                (0.191, 0.332),
                (0.198, 0.346),
                (0.226, 0.351),
                (0.235, 0.365),
                (0.214, 0.377),
            ),
            28,
        ),
        'bronze',
        name='香炉',
    )
    g.add(torus(0.222, 0.014, 28, 6), 'goldDark', (0, 0, 0.282), '炉缘')
    for d in SIDES:
        g.line(
            [
                (d * 0.197, 0.0, 0.23, 0.021),
                (d * 0.298, 0.0, 0.30, 0.025),
                (d * 0.287, 0.0, 0.399, 0.022),
                (d * 0.223, 0.0, 0.36, 0.016),
            ],
            'bronze',
            '炉耳',
            fine=True,
        )
    g.add(cylinder(0.19, 0.015, 24), 'ashlar', (0, 0, 0.38), '炉灰')
    for i in (-1, 0, 1):
        g.add(cylinder(0.004, 0.238, 8), 'elmRed', (i * 0.023, 0, 0.499), '香')
        g.add(cylinder(0.0041, 0.003, 8), 'orange', (i * 0.023, 0, 0.6185), '香头')
    scene.anchors['incense'] = (x, y, base + 0.62)

    for level, z in ((3, 0.368), (7, 0.436)):
        z += STORIES[level - 1]['z_base_m']
        for d in SIDES:
            p = ((1.67 if level == 3 and d < 0 else 0.94) * d, -2.37, z)
            g = _Carver(scene, level, p, subject='供花')
            g.add(
                _profile(
                    (
                        (0.073, 0.0),
                        (0.081, 0.008),
                        (0.046, 0.054),
                        (0.069, 0.122),
                        (0.041, 0.155),
                        (0.052, 0.17),
                    ),
                    10,
                ),
                'bronze',
                name='花器',
            )
            for i in range(4):
                a = i * 2.4
                px, py, h = 0.077 * sin(a), 0.077 * cos(a), 0.314 + 0.052 * (i % 3)
                g.line(
                    [(0, 0, 0.147, 0.006), (px * 0.43, py * 0.5, h - 0.069, 0.004), (px, py, h, 0.003)],
                    'green',
                    '花茎',
                )
                g.oval(
                    (px * 0.43, py * 0.5, h - 0.069), (0.048, 0.022, 0.01), 'pine', '叶', (0.0, -0.5, a), 7
                )
                for k in range(5):
                    t = tau * k / 5
                    g.oval(
                        (px + 0.022 * sin(t), py - 0.022 * cos(t), h),
                        (0.019, 0.027, 0.024),
                        'red' if i % 3 else 'orange',
                        '供花',
                        (0.47, 0.0, t),
                        6,
                    )
                g.oval((px, py, h + 0.011), (0.014, 0.014, 0.014), 'gold', '花蕊', n=6)


def _portals(scene):
    """Deep painted reveals and a high transom around the two axial bays."""
    base = STORIES[0]['z_base_m']
    r = STORIES[0]['inner_diameter_m'] * C8 / 2
    for i in (0, 4):
        g = _Carver(scene, 1, face(i, 0, r, base), i * pi / 4, subject='内槽门', group='lining')
        for d in SIDES:
            g.add(box(0.197, 0.362, 8.32, 0.016), 'timber', (d * 2.039, 0, 4.16), '抱框')
            g.add(box(0.043, 0.058, 8.287), 'elmRed', (d * 1.939, -0.146, 4.157), '门边')
            for z, w, h, m in (
                (0.234, 0.32, 0.468, 'stone'),
                (7.994, 0.33, 0.202, 'elmRed'),
                (8.182, 0.479, 0.189, 'timberDark'),
            ):
                g.add(box(w, 0.417, h, 0.012), m, (d * 2.03, 0.0, z), '门墩')
            # The inner doors stand open. Their pockets carry a narrow glazed
            # lattice over solid skirts, leaving a clear width of 3.76 m.
            for x in (1.961, 2.067):
                g.add(box(0.06, 0.177, 5.51, 0.006), 'elmRed', (d * x, -0.963, 2.755), '边梃')
            g.add(box(0.133, 0.81, 2.114, 0.008), 'lacquer', (d * 2.018, -0.544, 1.057), '裙板')
            for k in range(6):
                g.add(
                    box(0.062, 0.036, 3.428), 'timber', (d * 2.017, -0.191 - k * 0.149, 3.782), '槅扇直棂'
                )
            for k in range(23):
                g.add(
                    box(0.068, 0.882, 0.037), 'timber', (d * 2.018, -0.562, 2.108 + k * 0.154), '槅扇横棂'
                )
            for z in (2.058, 5.514):
                g.add(box(0.16, 0.944, 0.129, 0.009), 'elmRed', (d * 2.015, -0.57, z), '横抹')
        g.add(box(4.36, 0.386, 0.289, 0.009), 'timberDark', (0, 0, 8.387), '门额')
        g.add(box(4.323, 0.074, 0.83), 'elmRed', (0, 0, 8.922), '迎风板')
        for j in range(-3, 4):
            g.add(box(0.074, 0.246, 0.885), 'elm', (j * 0.694, 0.0, 8.936), '迎风板木框')


def _murals(scene):
    """Shallow polychrome reliefs on six plaster panels. The portals stay open."""
    if scene.detail == 'film':
        # One unbroken painting per bay, inside face at local -Y.
        base = STORIES[0]['z_base_m']
        r = STORIES[0]['inner_diameter_m'] * C8 / 2 - 0.24
        for i in (1, 2, 3, 5, 6, 7):
            a = pi + i * pi / 4

            def place(w, t, h, offset, z, mat, name, **kw):
                scene.add(
                    box(w, t, h),
                    mat,
                    face(i, 0, r + offset, base + z),
                    (0, 0, a),
                    name=name,
                    level=1,
                    group='lining',
                    subject='六佛壁画',
                    bay=i,
                    **kw,
                )

            place(4.685, 0.214, 9.34, 0.107, 4.67, 'ashlar', '内槽灰壁')
            place(4.65, 0.043, 7.18, -0.0215, 4.85, 'lime', '辽代壁画', texture='mural_liao', subdivide=6)
            for z, h, mat in (
                (0.53, 1.06, 'timberDark'),
                (1.16, 0.20, 'lacquer'),
                (8.545, 0.21, 'lacquer'),
                (9.05, 0.8, 'elmRed'),
            ):
                place(
                    4.654,
                    0.079,
                    h,
                    -0.023,
                    z,
                    mat,
                    '壁画边框',
                    texture='polychrome_beam' if z > 8 else None,
                )
        return
    # Project an actual carving onto the plaster with relief compressed to
    # about 20 mm. Reuse these local meshes across all six differently
    # proportioned panels. The walls are tangent to the inner column circle.
    miniature = Scene('web')
    _seated(_Carver(miniature, 3, (0.0, 0.0, 0.0), 0.0, 0.001), 'cream', 'red', 'stone', 'meditate')
    # Small pigment details are simplified on the flat panels to avoid
    # subpixel flicker on the walk-through. The halo palette survives.
    relief = [
        (Mesh([(x, y * 0.067, z) for x, y, z in it.vertices()], it.mesh.faces), it.mat)
        for it in miniature.instances
        if it.name
        not in (
            '三道颈纹',
            '耳环',
            '耳廓',
            '指',
            '手印',
            '髻珠',
            '袈裟背幅',
            '衣襞',
            '领边金线',
            '眼睑',
            '裙褶',
            '足',
        )
    ]
    base = STORIES[0]['z_base_m']
    r = STORIES[0]['inner_diameter_m'] * C8 / 2 - 0.24
    heights = (
        (7.247, 4.894, 3.747),
        (7.169, 4.668, 3.323),
        (7.076, 4.714, 3.326),
        (7.4, 5.17, 3.682),
        (7.421, 5.126, 3.644),
        (7.366, 5.07, 3.597),
    )
    for i, (top, height, width) in zip((1, 2, 3, 5, 6, 7), heights):
        g = _Carver(scene, 1, face(i, 0, r, base), pi + i * pi / 4, subject='六佛壁画', group='lining')
        g.add(box(4.685, 0.214, 9.34), 'ashlar', (0, 0.107, 4.67), '内槽灰壁')
        for z, w, h, mat in (
            (0.53, 4.656, 1.06, 'timberDark'),
            (1.16, 4.654, 0.20, 'lacquer'),
            (8.55, 4.643, 0.21, 'lacquer'),
            (9.065, 4.65, 0.83, 'timber'),
        ):
            g.add(box(1, 1, 1), mat, (0, -0.008, z), '壁画边框', scale=(w, 0.029, h))
        # Body and head aureoles, shallow discs set into the plaster.
        for z, rx, rz, depth, mat in (
            (top - height * 0.49, 2.20, 3.31, 0.003, 'elmRed'),
            (top - height * 0.49, 2.12, 3.20, 0.006, 'timberGrey'),
            (top - height * 0.16, 1.49, 1.62, 0.009, 'lacquer'),
            (top - height * 0.16, 1.39, 1.51, 0.012, 'teal'),
            (top - height * 0.16, 1.26, 1.37, 0.015, 'lime'),
        ):
            g.add(cylinder(1, 1, 40), mat, (0, 0, z), '背光', (pi / 2, 0, 0), (rx, rz, 2 * depth))
        for j in range(11):
            g.add(
                _petal(6),
                ('copper', 'timberGrey', 'elmRed')[j % 3],
                ((j - 5) * 0.352, -0.004, top - height - 0.78),
                '莲座彩绘',
                scale=(0.23, 0.023, 0.91),
            )
        for mesh, mat in relief:
            # The backing plane clips the deeper rear surfaces of the relief.
            g.add(
                mesh,
                'lacquer' if mat == 'red' and i % 2 else mat,
                (0.0, -0.016, top - height),
                '壁画坐佛',
                scale=(width / 0.654, 1.35, height),
            )


@lru_cache(None)
def _ceiling_arm():
    # Crossed corbels under the caisson. The eased lower edge is broadest
    # at the end of the third curved shoulder.
    return loft(
        [
            [(-w, -0.5, z), (w, -0.5, z), (w, 0.5, z), (-w, 0.5, z)]
            for z, w in (
                (0.0, 0.095),
                (0.20, 0.227),
                (0.33, 0.365),
                (0.50, 0.445),
                (0.71, 0.496),
                (1.0, 0.5),
            )
        ]
    )


def _coffers(g, i, radius, spring, crown, small):
    """Three rebated steps, with a basket of interleaved corbels below."""
    half = sin(PHASE)
    angle = i * pi / 4
    for tier in range(3):
        rr = radius - (tier + 1) * 0.449
        z = spring + (radius - rr) / (radius - small) * (crown - spring)
        for w, thick, drop, material in (
            (0.18, 0.124, -0.029, 'timberDark'),
            (0.165, 0.053, -0.116, 'lacquer'),
            (0.133, 0.029, -0.153, 'ochreLight'),
        ):
            g.add(
                box(1, 1, 1),
                material,
                face(i, 0.0, rr * C8, z + drop),
                '藻井重枋',
                (0, 0, angle),
                (2 * rr * half + 0.024, w, thick),
            )
        count = 7 - tier
        for j in range(count):
            x = rr * half * (2 * (j + 0.5) / count - 1)
            g.add(
                _ceiling_arm(),
                'timber',
                face(i, x, rr * C8 + 0.109, z - 0.267),
                '藻井托木',
                (0, 0, angle + pi / 2),
                (0.617, 0.079, 0.147),
            )
            g.add(
                _ceiling_arm(),
                'elmRed',
                face(i, x, rr * C8 + 0.045, z - 0.203),
                '藻井横栱',
                (0, 0, angle),
                (0.42, 0.092, 0.097),
            )
            for d in SIDES:
                g.add(
                    box(0.077, 0.113, 0.094, 0.007),
                    'teal',
                    face(i, x + 0.158 * d, rr * C8 + 0.015, z - 0.112),
                    '藻井小斗',
                    (0, 0, angle),
                )
            g.add(
                _profile(((0.054, 0.0), (0.069, 0.046), (0.054, 0.089))),
                'goldDark',
                face(i, x, rr * C8 + 0.094, z - 0.352),
                '藻井垂花',
            )
    # Two diagonal sets of laths trace out small diamonds in each of the
    # eight ceiling bays, as seen at the apex in the published figure 50.
    outer = radius - 1.411
    for row in range(1, 16):
        rr = _mix(small, outer, row / 16)

        def point(r, x):
            z = spring + (radius - r) / (radius - small) * (crown - spring) - 0.017
            return face(i, x, r * C8, z)

        for d in SIDES:
            g.scene.beam(
                point(rr, d * rr * half),
                point(outer, d * (2 * rr - outer) * half),
                0.028,
                0.038,
                'pigment' if d < 0 else 'ochre',
                level=g.level,
                group='lining',
                name='藻井格栅',
            )


def _caisson(scene, level, radius, spring, crown):
    """Octagonal rising panelled ceiling. The centre has no hanging ornament."""
    g = _Carver(scene, level, (0.0, 0.0, 0.0), subject='斗八藻井', group='lining')
    half = sin(PHASE)
    if scene.detail == 'film' and level == 1:
        # Continuous XY projection across all eight slopes. A flat recess
        # preserves headroom above the north-set sculpture.
        inner = 2.32
        profile = [
            (radius, spring),
            (inner, crown - 0.028),
            (0.76, crown - 0.028),
            (0.695, crown),
            (0.018, crown),
        ]
        for i in range(8):
            for j, ((r0, z0), (r1, z1)) in enumerate(zip(profile, profile[1:])):

                def layer(dz):
                    return [
                        (-r0 * half, -r0 * C8, z0 + dz),
                        (r0 * half, -r0 * C8, z0 + dz),
                        (r1 * half, -r1 * C8, z1 + dz),
                        (-r1 * half, -r1 * C8, z1 + dz),
                    ]

                scene.add(
                    loft([layer(0), layer(0.044)]),
                    'lacquer',
                    rot=(0, 0, i * pi / 4),
                    name='藻井斜板' if not j else '藻井莲心',
                    level=1,
                    group='lining',
                    texture='liao_caisson_ceiling',
                    subdivide=5,
                    coffer_radius=radius * C8,
                )
            _coffers(g, i, radius, spring, crown - 0.028, inner)
            scene.beam(
                face(i + 0.5, 0, radius + 0.035, spring - 0.034),
                face(i + 0.5, 0, inner, crown - 0.072),
                0.078,
                0.086,
                'timberDark',
                group='lining',
                level=1,
                name='藻井肋',
            )
        scene.add(
            cylinder(0.028, 0.045, 16), 'gold', (0, 0, crown + 0.014), level=1, group='lining', name='莲心'
        )
        return
    # A broad rebated plate clears the summit of the image. Its radius
    # and the slight setback of the first throne are inferred from the
    # sightline to the hub in the frontal photograph, not survey datums.
    small = 2.32 if level == 1 else 0.29
    if level == 1:
        g.add(
            lathe([(small + 0.01, -0.005), (small + 0.01, 0.048)], 8, pi / 8),
            'lacquer',
            (0, 0, crown),
            '藻井天花',
        )
        for i in range(8):
            a = i * pi / 4
            for j in range(7):
                rr = 0.39 + j * 0.296
                nc = max(1, round(rr * 2 * sin(PHASE) / 0.245))
                for k in range(nc):
                    d = face(i, rr * sin(PHASE) * (2 * (k + 0.5) / nc - 1), rr * C8, crown - 0.024)
                    g.add(
                        cylinder(0.083, 0.055, 8), 'pigment' if (k + j) % 2 else 'goldDark', d, '斗八团花'
                    )
                    g.add(cylinder(0.037, 0.032, 8), 'ochreLight', (*d[:2], crown - 0.055), '团花蕊')
            scene.beam(
                face(i + 0.5, 0, 0.141, crown - 0.032),
                face(i + 0.5, 0, small, crown - 0.032),
                0.065,
                0.082,
                'timberDark',
                level=level,
                group='lining',
                name='藻井心肋',
            )

    def layer(z):
        return [
            (-radius * half, -radius * C8, spring + z),
            (radius * half, -radius * C8, spring + z),
            (small * half, -small * C8, crown + z),
            (-small * half, -small * C8, crown + z),
        ]

    panel = loft([layer(0), layer(0.049)])
    # Rebated octagonal perimeter is carried by the surrounding inner ring.
    for i in range(8):
        g.add(panel, 'lacquer' if level == 1 else 'timberDark', name='藻井斜板', rot=(0, 0, i * pi / 4))
        corner = lambda d, z: face(i + 0.5, 0, d, z)
        scene.beam(
            corner(radius + 0.055, spring - 0.032),
            corner(small - 0.035, crown - 0.022),
            0.13,
            0.115,
            'timberDark',
            bevel=0.008,
            level=level,
            group='lining',
            name='藻井肋',
        )
        scene.beam(
            corner(radius - 0.04, spring - 0.084),
            corner(small - 0.025, crown - 0.075),
            0.058,
            0.031,
            'teal' if level == 1 else 'goldDark',
            level=level,
            group='lining',
            name='藻井彩边',
        )
        for delta, h, mat in (
            (-0.035, 0.17, 'timber'),
            (-0.142, 0.056, 'lacquer'),
            (-0.185, 0.045, 'goldDark'),
        ):
            g.add(
                box(1, 1, 1),
                mat,
                face(i, 0.0, radius * C8, spring + delta),
                '藻井枋',
                (0, 0, i * pi / 4),
                (2 * radius * half + 0.027, 0.236, h),
            )
        if level == 1:
            _coffers(g, i, radius, spring, crown, small)
        # Painted rosettes in triangular registers leave the ribs exposed.
        rows = 18 if level == 1 else 10
        for j in range(1, rows):
            t = j / rows
            rr = _mix(small, radius, t)
            z = _mix(crown, spring, t)
            if level == 1 and rr > radius - 1.4:
                continue
            n = max(1, round(2 * rr * half / (0.234 if level == 1 else 0.31)))
            for k in range(n):
                x = rr * half * (2 * (k + 0.5) / n - 1)
                p = face(i, x, rr * C8, z)
                mat = ('pigment' if level == 1 else 'blue') if (k + j) % 2 else 'goldDark'
                g.add(
                    cylinder(1.0, 1.0, 8, 0.73),
                    mat,
                    p,
                    '团花',
                    (0.0, 0.0, i * pi / 4),
                    (0.094, 0.094, 0.062),
                )
                g.add(
                    cylinder(1, 1, 6),
                    'ochreLight',
                    (*p[:2], z - 0.034),
                    '团花蕊',
                    (0.0, 0.0, i * pi / 4),
                    (0.044, 0.044, 0.024),
                )
                if g.film:
                    for u in range(5):
                        a = u * tau / 5
                        g.oval(
                            face(i, x + 0.061 * cos(a), rr * C8 + 0.061 * sin(a), z - 0.031),
                            (0.025, 0.022, 0.011),
                            'orange',
                            '团花瓣',
                            n=8,
                        )
    ring_scale = 0.245 if level == 1 else 1.0
    if level == 1:
        # The reduced rings bed into a shallow backing on the central
        # plate. Its lower face is at crown−46 mm and receives all four
        # reliefs, including the one which falls inside the spoke ends.
        g.add(cylinder(0.798 * ring_scale, 0.048, 40), 'lacquer', (0.0, 0.0, crown - 0.022), '藻井心托')
    for radius, z, thick, mat in (
        (0.79, -0.061, 0.039, 'lacquer'),
        (0.706, -0.071, 0.043, 'goldDark'),
        (0.558, -0.059, 0.046, 'teal'),
        (0.442, -0.047, 0.037, 'ochreLight'),
    ):
        g.add(
            torus(radius * ring_scale, thick * (ring_scale if level == 1 else 0.8), 40, 6),
            mat,
            (0.0, 0.0, crown + z * 0.76),
            '藻井套轮',
        )
    g.add(cylinder(0.371 * ring_scale, 0.081, 32), 'teal', (0, 0, crown - 0.016), '藻井明镜')
    g.add(cylinder(0.279 * ring_scale, 0.04, 32), 'goldDark', (0, 0, crown - 0.065), '莲心')
    g.add(cylinder(0.198 * ring_scale, 0.035, 32), 'cream', (0, 0, crown - 0.088), '明镜心')
    g.add(
        torus(0.145 * ring_scale, 0.006 if level == 1 else 0.013, 32, 6),
        'ink',
        (0, 0, crown - 0.104),
        '同心轮',
    )


def _braces(scene):
    for level in (3, 7):
        st = STORIES[level - 1]
        d = st['inner_diameter_m'] * C8 / 2
        base = st['z_base_m']
        cap = st['z_top_m'] - 2.02
        for i in (1, 3, 5, 6, 7) if level == 3 else (1, 3, 5, 7):
            sign = 1 if i in (1, 5) else -1
            a = face(i, sign * d * 0.399, d - 0.02, base + 0.126)
            b = face(i, -sign * (d - 0.035) * 0.399, d - 0.056, cap)
            scene.beam(
                a, b, 0.276, 0.312, 'timber', bevel=0.012, name='内槽斜戗', group='interior', level=level
            )


def _sanctum_floor(scene):
    """1F sanctum dark clay-brick floor (一层金砖地面) resting cleanly on z=4.40m 上台面."""
    base = STORIES[0]['z_base_m']
    apothem = 10.85
    # Solid octagonal sanctuary paving deck: z = 4.400..4.416 m (0 mm structural contact with 上台面)
    deck = _profile(((1.0 / C8, 0.0), (1.0 / C8, 1.0)), 8)
    scene.add(
        deck,
        'stone',
        (0.0, 0.0, base),
        scale=(apothem, apothem, 0.016),
        name='一层金砖地面',
        level=1,
        group='deck',
    )
    # Running-bond staggered 0.68m x 0.68m antique clay flagstones: z = 4.414..4.422 m (2 mm overlap with deck)
    pitch = 0.68
    tile = box(0.677, 0.677, 0.008, 0.0015)
    hw = 0.3385
    inv_rt2 = sqrt(0.5)
    n_grid = int(apothem / pitch) + 2
    for iy in range(-n_grid, n_grid + 1):
        by = iy * pitch
        stagger = 0.34 if (iy % 2) else 0.0
        for ix in range(-n_grid, n_grid + 1):
            bx = ix * pitch + stagger
            ax, ay = abs(bx) + hw, abs(by) + hw
            if ax > 10.72 or ay > 10.72 or (ax + ay) * inv_rt2 > 10.72:
                continue
            in_nave = ax <= 5.78 and ay <= 5.78 and (ax + ay) * inv_rt2 <= 5.78
            in_south = abs(bx) <= 3.55 and by < -5.20
            in_north = abs(bx) <= 2.25 and by > 5.20
            if not (in_nave or in_south or in_north):
                continue
            # Skip bricks completely buried beneath the solid octagonal Sumeru throne core
            if bx * bx + (by - 1.49) ** 2 < 2.88 * 2.88:
                continue
            h1 = (((ix * 73856093) ^ (iy * 19349663)) & 0xFFFF) / 32767.5 - 1.0
            h2 = (((ix * 83492791) ^ (iy * 53471161)) & 0xFFFF) / 32767.5 - 1.0
            scene.add(
                tile,
                'stone',
                (bx, by, base + 0.018),
                (0.0004 * h1, 0.0004 * h2, 0.0),
                name='一层金砖地面',
                level=1,
                group='deck',
            )


def build(s):
    """Place the complete sculptural programme and its architectural setting."""
    _statues(s)
    _murals(s)
    _portals(s)
    _offerings(s)
    _caisson(s, 1, 5.99, 14.25, STORIES[0]['z_top_m'] - 0.209)
    _caisson(s, 9, 4.29, 53.65, STORIES[8]['z_roof_apex_m'] - 1.41)
    _braces(s)

    if s.detail == 'film':
        _sanctum_floor(s)
        for item in s.instances:
            if item.group not in ('interior', 'lining'):
                continue
            if item.mat in ('gold', 'goldDark'):
                item.meta['texture'] = 'buddha_gold_patina'
            elif item.name in ('门额', '迎风板', '藻井重枋', '藻井枋'):
                item.meta['texture'] = 'polychrome_beam'
