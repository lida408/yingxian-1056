"""True cross sections of solid components for the 120 degree inspection cut.

The rule for a point in the removed wedge is
    .8660254*y + .5*abs(x) + offset < 0.
Only one half of each intersecting plane belongs to the section. Clip after
closing the loops so that members spanning the wedge apex are also covered.
"""

from collections import defaultdict
from math import sqrt

from .mortise_tenon import _triangulate

GROUPS = {'frame', 'wall', 'bracket', 'rail', 'roof', 'bells', 'plaque', 'deck', 'truss', 'lining'}
S = sqrt(3) / 2
DECK = 3.24


def contours(mesh, v, d):
    """At generic plane positions each crossed edge has exactly two neighbours."""
    adj = defaultdict(list)
    coords = {}
    for tri in mesh.faces:
        edges = []
        for i, j in zip(tri, tri[1:] + tri[:1]):
            if (d[i] < 0) == (d[j] < 0):
                continue
            if i > j:
                i, j = j, i
            key = (i, j)
            if key not in coords:
                t = d[i] / (d[i] - d[j])
                coords[key] = tuple(a + (b - a) * t for a, b in zip(v[i], v[j]))
            edges.append(key)
        if edges:
            a, b = edges
            adj[a].append(b)
            adj[b].append(a)
    while adj:
        start = key = next(iter(adj))
        loop = []
        while True:
            loop.append(coords[key])
            a, b = adj.pop(key)
            if len(loop) > 2 and start in (a, b):
                break
            key = a if a in adj else b
        yield loop


def half_contour(loop, sign):
    out = []
    for a, b in zip(loop[-1:] + loop[:-1], loop):
        if (a[0] < 0) != (b[0] < 0):
            t = a[0] / (a[0] - b[0])
            out.append(tuple(x + (y - x) * t for x, y in zip(a, b)))
        if b[0] * sign >= 0:
            out.append(b)
    return out


def triangulate(loop):
    # Project onto the XZ plane, collapse collinear subdivisions and orient CCW.
    loop = list(loop)
    while len(loop) > 2:
        for j, (x, _, z) in enumerate(loop):
            u, _, v = loop[j - 1]
            p, _, q = loop[(j + 1) % len(loop)]
            if abs((x - u) * (q - v) - (p - u) * (z - v)) < 1.0e-12:
                loop.pop(j)
                break
        else:
            break
    if len(loop) < 3:
        return [], []
    if sum(a[0] * b[2] - a[2] * b[0] for a, b in zip(loop, loop[1:] + loop[:1])) < 0:
        loop.reverse()
    # Scale coordinates before applying the joinery triangulator's tolerance.
    return loop, list(_triangulate([(x * 1000, z * 1000) for x, y, z in loop]))


def caps(scene, include_truss_bucket=False):
    """Return section surfaces in world metres, grouped by substrate.

    When include_truss_bucket is True, concealed mezzanine truss members
    ('truss' / '内槽斜戗') are emitted in their own 'truss' bucket so the
    Cycles cutaway shader can spotlight the 4 hidden truss rings cleanly
    with zero duplicate triangles or Z-fighting.
    """
    buckets = defaultdict(lambda: ([], []))
    for it in scene.instances:
        if it.group not in GROUPS and it.name != '内槽斜戗':
            continue
        k = (DECK if it.group == 'deck' else 0.0) + 0.000019
        lo, hi = it.bounds()
        if lo[1] > 0:
            continue
        points = None
        for sign in (-1, 1):
            a = sign * 0.5
            if (hi[0] if sign > 0 else -lo[0]) < 0:
                continue
            if (
                min(a * lo[0], a * hi[0]) + S * lo[1] + k > 0
                or max(a * lo[0], a * hi[0]) + S * hi[1] + k < 0
            ):
                continue
            if points is None:
                points = list(it.vertices())
            d = [a * x + S * y + k for x, y, z in points]
            if min(d) * max(d) >= 0:
                continue
            if it.mat.startswith('tile'):
                bucket_key = 'clay'
            elif include_truss_bucket and (it.group == 'truss' or it.name == '内槽斜戗'):
                bucket_key = 'truss'
            else:
                bucket_key = 'wood'
            v, f = buckets[bucket_key]
            for loop in contours(it.mesh, points, d):
                loop = half_contour(loop, sign)
                pts, tri = triangulate(loop)
                n = len(v)
                v.extend(pts)
                f.extend(tuple(n + i for i in face) for face in tri)
    return buckets
