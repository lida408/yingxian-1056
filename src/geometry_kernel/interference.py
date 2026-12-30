"""Oriented-envelope separation across neighbouring bracket assemblies."""

from collections import defaultdict
from math import cos, floor, sin


def envelope(i):
    a, b = cos(i.rot[2]), sin(i.rot[2])
    bounds = i.mesh.bounds
    x, y, z = [k * (lo + hi) / 2 for (lo, hi), k in zip(bounds, i.scale)]
    w, h, t = [k * (hi - lo) / 2 for (lo, hi), k in zip(bounds, i.scale)]
    return (i.pos[0] + x * a - y * b, i.pos[1] + x * b + y * a, i.pos[2] + z, w, h, t, a, b)


def overlap(u, v):
    x, y, z, w, h, t, c, s = u
    X, Y, Z, W, H, T, C, S = v
    dz = t + T - abs(z - Z)
    if dz <= 1e-6:
        return 0.0
    dx, dy = X - x, Y - y
    a = abs(c * C + s * S)
    b = abs(c * S - s * C)
    return min(
        dz,
        w + W * a + H * b - abs(dx * c + dy * s),
        h + W * b + H * a - abs(dy * c - dx * s),
        W + w * a + h * b - abs(dx * C + dy * S),
        H + w * b + h * a - abs(dy * C - dx * S),
    )


def neighbours(brackets):
    grid = defaultdict(list)
    for it in brackets:
        bounds = envelope(it)
        x, y, z = (floor(v / 2) for v in bounds[:3])
        for i in range(x - 1, x + 2):
            for j in range(y - 1, y + 2):
                for k in range(z - 1, z + 2):
                    for other, box in grid[i, j, k]:
                        if other.meta['assembly'] == it.meta['assembly']:
                            continue
                        delta = overlap(bounds, box)
                        if delta > 1e-6:
                            yield other, it, delta
        grid[x, y, z].append((it, bounds))
