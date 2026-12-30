"""Small renderer-independent solid and placement kernel. SI, z-up, south = -y."""

from dataclasses import dataclass
from functools import lru_cache
from math import atan2, cos, hypot, pi, sin, tau


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def unit(v):
    d = hypot(*v)
    if not d:
        raise ValueError('zero vector')
    return tuple(x / d for x in v)


def face(i, x, d, z):
    a = i * pi / 4
    return (cos(a) * x + sin(a) * d, sin(a) * x - cos(a) * d, z)


def rotation(rot):
    x, y, z = rot
    a, b, c = cos(x), cos(y), cos(z)
    u, v, w = sin(x), sin(y), sin(z)
    return (
        (b * c, u * v * c - a * w, a * v * c + u * w),
        (b * w, u * v * w + a * c, a * v * w - u * c),
        (-v, u * b, a * b),
    )


class Mesh:
    __slots__ = 'vertices', 'faces', 'volume', 'bounds'

    def __init__(self, vertices, faces):
        v = self.vertices = tuple(map(tuple, vertices))
        tris = tuple((f[0], f[i], f[i + 1]) for f in faces for i in range(1, len(f) - 1))
        vol = sum(dot(v[a], cross(v[b], v[c])) for a, b, c in tris) / 6
        self.volume = abs(vol)
        self.faces = tris if vol > 0 else tuple((a, c, b) for a, b, c in tris)
        self.bounds = tuple((min(axis), max(axis)) for axis in zip(*v))


def loft(rings, closed=False):
    """Join equal vertex rings and cap each convex end (or close the last loop)."""
    n = len(rings[0])
    m = len(rings)
    assert all(len(r) == n for r in rings)
    faces = []
    for k in range(m if closed else m - 1):
        p, q = k * n, ((k + 1) % m) * n
        for i in range(n):
            j = (i + 1) % n
            faces.append((p + i, p + j, q + j, q + i))
    if not closed:
        faces.extend((tuple(reversed(range(n))), tuple(range(n * (m - 1), n * m))))
    return Mesh([v for ring in rings for v in ring], faces)


@lru_cache(None)
def box(x, y, z, bevel=0):
    a, b, c = x / 2, y / 2, z / 2
    if min(a, b, c) <= 0:
        raise ValueError((x, y, z))
    if not bevel:
        return loft([[(X, Y, h) for X, Y in [(-a, -b), (a, -b), (a, b), (-a, b)]] for h in (-c, c)])
    e = min(bevel, 0.92 * min(a, b, c))
    # Truncated cuboid: precisely 6 flats, 12 bevels and 8 triangular corners.
    verts, faces, indices = [], [], {}
    signs = (-1, 1)
    for sx in signs:
        for sy in signs:
            for sz in signs:
                k = (sx, sy, sz)
                for i in range(3):
                    indices[k, i] = len(verts)
                    verts.append(tuple(k[j] * (h if j == i else h - e) for j, h in enumerate((a, b, c))))

    def outward(f):
        v0, v1, v2 = [verts[i] for i in f[:3]]
        faces.append(f if dot(v0, cross(sub(v1, v0), sub(v2, v0))) > 0 else f[::-1])

    for k, i in indices:
        if i == 0:
            outward([indices[k, j] for j in range(3)])
    for i in range(3):
        j, l = (i + 1) % 3, (i + 2) % 3

        def key(s, u, v):
            k = [0] * 3
            k[i], k[j], k[l] = s, u, v
            return tuple(k)

        for s in signs:
            outward([indices[key(s, u, v), i] for u, v in [(-1, -1), (1, -1), (1, 1), (-1, 1)]])
            for t in signs:
                outward([indices[key(s, t, h), axis] for axis, h in [(i, -1), (j, -1), (j, 1), (i, 1)]])
    return Mesh(verts, faces)


def lathe(profile, n=16, phase=0):
    directions = [(cos(phase + i * tau / n), sin(phase + i * tau / n)) for i in range(n)]
    return loft([[(x * r, y * r, z) for x, y in directions] for r, z in profile])


@lru_cache(None)
def cylinder(r, h, n=16, r2=None):
    return lathe([(r, -h / 2), (r if r2 is None else r2, h / 2)], n)


@lru_cache(None)
def sphere(rx, ry, rz, n=16, rings=8):
    verts = [(0, 0, -rz)]
    for k in range(1, rings):
        t = -pi / 2 + k * pi / rings
        verts.extend(
            (rx * cos(t) * cos(i * tau / n), ry * cos(t) * sin(i * tau / n), rz * sin(t)) for i in range(n)
        )
    top = len(verts)
    verts.append((0, 0, rz))
    fs = []
    for i in range(n):
        a, b = 1 + i, 1 + (i + 1) % n
        fs.append((0, b, a))
        for _ in range(rings - 2):
            fs.append((a, b, b + n, a + n))
            a, b = a + n, b + n
        fs.append((a, b, top))
    return Mesh(verts, fs)


@lru_cache(None)
def torus(R, r, n=24, m=6):
    rings = []
    for i in range(n):
        a = i * tau / n
        rings.append(
            [
                ((R + r * cos(b)) * cos(a), (R + r * cos(b)) * sin(a), r * sin(b))
                for b in (j * tau / m for j in range(m))
            ]
        )
    return loft(rings, True)


@dataclass(slots=True)
class Instance:
    mesh: Mesh
    mat: str
    pos: tuple
    rot: tuple
    scale: tuple
    name: str
    level: int
    group: str
    meta: dict

    def vertices(self):
        r = rotation(self.rot)
        for a, b, c in self.mesh.vertices:
            u = (a * self.scale[0], b * self.scale[1], c * self.scale[2])
            yield tuple(x + dot(row, u) for x, row in zip(self.pos, r))

    def bounds(self):
        lo, hi = [], []
        for x, row in zip(self.pos, rotation(self.rot)):
            v, w = x, x
            for a, (p, q), k in zip(row, self.mesh.bounds, self.scale):
                v += k * a * (p if a >= 0 else q)
                w += k * a * (q if a >= 0 else p)
            lo.append(v)
            hi.append(w)
        return tuple(lo), tuple(hi)


class Scene:
    def __init__(self, detail='web'):
        assert detail in ('web', 'film')
        self.instances = []
        self.detail = detail
        self.anchors = {}

    def add(
        self,
        mesh,
        mat,
        pos=(0, 0, 0),
        rot=(0, 0, 0),
        scale=(1, 1, 1),
        *,
        name='',
        level=0,
        group='building',
        **metadata,
    ):
        if isinstance(scale, (int, float)):
            scale = (scale,) * 3
        inst = Instance(mesh, mat, tuple(pos), tuple(rot), tuple(scale), name, level, group, metadata)
        self.instances.append(inst)
        return inst

    def beam(self, a, b, w, h, mat, bevel=0, **kw):
        x, y, z = sub(b, a)
        length = hypot(x, y, z)
        rot = (0, -atan2(z, hypot(x, y)), atan2(y, x))
        mesh = box(length, w, h, bevel) if bevel else box(1, 1, 1)
        scale = (1, 1, 1) if bevel else (length, w, h)
        return self.add(mesh, mat, tuple((i + j) / 2 for i, j in zip(a, b)), rot, scale, **kw)

    def rod(self, a, b, r, mat, n=10, r2=None, **kw):
        x, y, z = sub(b, a)
        rot = (0, atan2(hypot(x, y), z), atan2(y, x))
        mesh = cylinder(1, 1, n, round(r2 / r, 7) if r2 is not None else None)
        return self.add(
            mesh, mat, tuple((i + j) / 2 for i, j in zip(a, b)), rot, (r, r, hypot(x, y, z)), **kw
        )
