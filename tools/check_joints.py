"""Independent solid and contact checks on the reconstructed bracket assemblies.

Run from the repository root with python3 tools/check_joints.py. No render
dependencies. All tests use the emitted meshes, not a hand-authored graph.

The narrow phase checks finite edges against opposing triangles in *both*
directions and tracks touching pairs. Strict interior crossings fail. This
does not certify structural performance, nor constitute an arbitrary solid
Boolean (e.g. fully nested volumes or coplanar overlap).
"""

import argparse
import json
import sys
from collections import Counter, defaultdict
from functools import lru_cache
from math import cos, hypot, pi, sin
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.geometry_kernel.core import Scene, cross, dot, sub
from src.geometry_kernel.dougong_54 import build_cluster, height, reach
from src.geometry_kernel.mortise_tenon import CLEARANCE
from src.geometry_kernel.specs import CATALOG

EPS = 1e-7


def _bounds(points):
    x, y, z = zip(*points)
    return min(x), min(y), min(z), max(x), max(y), max(z)


def _solid(mesh):
    vertices = mesh.vertices
    edges = Counter()
    if mesh.volume <= 0 or len(vertices) != len(set(vertices)):
        return False
    for face in mesh.faces:
        a, b, c = (vertices[i] for i in face)
        if hypot(*cross(sub(b, a), sub(c, a))) <= EPS:
            return False
        edges.update(zip(face, face[1:] + face[:1]))
    sphere = len(vertices) - len(edges) // 2 + len(mesh.faces) == 2
    return sphere and all(n == edges[j, i] == 1 for (i, j), n in edges.items())


@lru_cache(None)
def _shape(mesh, angle):
    """Rotate in fen space so profiles at different scales share tests."""
    c, t = cos(angle), sin(angle)
    points = [(x * c - y * t, x * t + y * c, z) for x, y, z in mesh.vertices]
    edges, triangles = [], []
    for face in mesh.faces:
        tri = [points[i] for i in face]
        a, b, c = tri
        triangles.append((*_bounds(tri), a, sub(b, a), sub(c, a)))
        for i, j in zip(face, face[1:] + face[:1]):
            if i < j:
                a, b = points[i], points[j]
                edges.append((*_bounds((a, b)), a, sub(b, a)))
    return edges, triangles


def _intersect(edges, faces, shift):
    """Möller–Trumbore on finite segments. 0 separate, 1 touch, 2 pierce."""
    dx, dy, dz = shift
    result = 0
    for x, y, z, X, Y, Z, vertex, direction in edges:
        x, y, z = x + dx - EPS, y + dy - EPS, z + dz - EPS
        X, Y, Z = X + dx + EPS, Y + dy + EPS, Z + dz + EPS
        for a, b, c, A, B, C, origin, f, g in faces:
            if x > A or y > B or z > C or X < a or Y < b or Z < c:
                continue
            h = cross(direction, g)
            det = dot(f, h)
            if abs(det) < EPS:
                continue
            v = (vertex[0] + dx - origin[0], vertex[1] + dy - origin[1], vertex[2] + dz - origin[2])
            u = dot(v, h) / det
            if u < -EPS or u > 1 + EPS:
                continue
            q = cross(v, f)
            w = dot(direction, q) / det
            if w < -EPS or u + w > 1 + EPS:
                continue
            k = dot(g, q) / det
            if k < -EPS or k > 1 + EPS:
                continue
            if u > EPS and w > EPS and u + w < 1 - EPS and EPS < k < 1 - EPS:
                return 2
            result = 1
    return result


@lru_cache(None)
def _pair(mesh_a, angle_a, mesh_b, angle_b, offset):
    ae, af = _shape(mesh_a, angle_a)
    be, bf = _shape(mesh_b, angle_b)
    return max(_intersect(ae, bf, offset), _intersect(be, af, tuple(-k for k in offset)))


def _contacts(parts):
    boxes = [i.bounds() for i in parts]
    graph = defaultdict(set)
    crossings = []
    for k, a in enumerate(parts):
        for j, b in enumerate(parts[:k]):
            if any(
                boxes[k][0][i] > boxes[j][1][i] + EPS or boxes[j][0][i] > boxes[k][1][i] + EPS
                for i in range(3)
            ):
                continue
            if a.scale != b.scale or a.rot[:2] != (0, 0) or b.rot[:2] != (0, 0):
                raise ValueError('Unsupported joint transform')
            offset = tuple(round((p - q) / f, 8) for p, q, f in zip(a.pos, b.pos, a.scale))
            hit = _pair(a.mesh, a.rot[2], b.mesh, b.rot[2], offset)
            if hit == 1:
                graph[k].add(j)
                graph[j].add(k)
            if hit == 2:
                crossings.append((k, a.name, j, b.name))

    # A timber must be connected by surface contact all the way to the foot.
    connected, pending = {0}, [0]
    while pending:
        for i in graph[pending.pop()] - connected:
            pending.append(i)
            connected.add(i)
    detached = [(i, p.name) for i, p in enumerate(parts) if i not in connected]
    return sum(map(len, graph.values())) // 2, crossings, detached


def saddle_dimensions(parts):
    """Measure the two slot widths from the actual transformed D05 mesh."""
    saddle, radial, transverse = parts[21], parts[22], parts[24]
    assert [p.name for p in (saddle, radial, transverse)] == ['交互斗', '下昂', '瓜子拱']
    vertices = list(saddle.vertices())
    out = []
    for axis, arm in enumerate((radial, transverse)):
        # At the raised ears the two inner faces lie closest to each centreline.
        high = max(v[2] for v in vertices)
        near = [abs(v[axis] - saddle.pos[axis]) for v in vertices if v[2] >= high - 0.010]
        slot = min(near) * 2000
        coords = [v[axis] for v in arm.vertices()]
        stock = (max(coords) - min(coords)) * 1000
        gap = (slot - stock) / 2
        if not 1 <= gap <= 3:
            raise ValueError((axis, slot, stock))
        out.append(
            dict(axis='XY'[axis], slot_mm=round(slot, 3), stock_mm=round(stock, 3), cheek_mm=round(gap, 3))
        )
    return out


def check(detail='web', profiles=CATALOG):
    _pair.cache_clear()
    _shape.cache_clear()
    measured = []
    meshes, signatures = set(), set()
    errors = []
    count = touches = penetrations = detached_count = 0
    for profile in profiles:
        parts = build_cluster(Scene(detail), profile)
        pid = profile['id']
        if pid == 'D05':
            measured = saddle_dimensions(parts)
        if not 1 <= CLEARANCE * profile['fen_mm'] <= 3:
            errors.append((pid, 'joint clearance'))
        if (
            abs(max(p.bounds()[1][2] for p in parts) - height(profile)) > EPS
            or abs(min(p.bounds()[0][2] for p in parts)) > EPS
        ):
            errors.append((pid, 'bearing height'))
        if abs(next(p.pos[1] for p in parts if p.name == '撩檐枋') + reach(profile)) > EPS:
            errors.append((pid, 'bearing projection'))
        if sum(p.name == '下昂' and p.rot[2] == -pi / 2 for p in parts) != profile['ang']:
            errors.append((pid, 'main ang count'))
        for i, p in enumerate(parts):
            if p.mesh not in meshes and not _solid(p.mesh):
                errors.append((pid, i, p.name, 'surface topology'))
            meshes.add(p.mesh)
        # Omit semantic labels, IDs, materials and piece numbers entirely.
        signatures.add(tuple((p.mesh.vertices, p.pos, p.rot, p.scale) for p in parts))
        count += len(parts)
        n, crossings, detached = _contacts(parts)
        touches += n
        penetrations += len(crossings)
        detached_count += len(detached)
        if crossings or detached:
            errors.append((pid, {'piercings': crossings, 'detached': detached}))
    if len(signatures) != len(profiles):
        errors.append('duplicate assembly geometry')
    return dict(
        detail=detail,
        D05=measured,
        profiles=len(profiles),
        distinct=len(signatures),
        meshes=len(meshes),
        pieces=count,
        contact_pairs=touches,
        unique_pairs_tested=_pair.cache_info().misses,
        piercings=penetrations,
        detached=detached_count,
        errors=errors,
    )


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--detail', choices=('web', 'film', 'both'), default='both')
    args = parser.parse_args()
    details = ('web', 'film') if args.detail == 'both' else (args.detail,)
    reports = [check(d) for d in details]
    print(json.dumps(reports, ensure_ascii=False, indent=2))
    sys.exit(int(any(r['errors'] for r in reports)))
