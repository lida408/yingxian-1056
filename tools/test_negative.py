"""Negative controls. Each deliberately damaged model exists in memory only."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dataclasses import replace

from src.geometry_kernel.core import Mesh, Scene, box
from src.geometry_kernel.dougong_54 import build_cluster
from src.geometry_kernel.interference import neighbours
from src.geometry_kernel.verify_geometry import contacts, topology
from tools.check_joints import _contacts


def controls():
    orig = box(1, 1, 1)
    topology(orig)
    for bad in (
        Mesh(orig.vertices, orig.faces[:-1]),
        Mesh(orig.vertices, orig.faces + orig.faces[:1]),
        Mesh(orig.vertices, [orig.faces[0][::-1], *orig.faces[1:]]),
    ):
        try:
            topology(bad)
        except ValueError:
            pass
        else:
            raise AssertionError('Damaged prototype accepted')
    s = Scene()
    s.add(orig, 'stone', (0, 0, 0.5))
    top = s.add(orig, 'elm', (0, 0, 1.51))
    assert contacts(s.instances, [i.bounds() for i in s.instances]) == [top]
    top.pos = (0, 0, 1.502)
    assert not contacts(s.instances, [i.bounds() for i in s.instances])
    parts = build_cluster(Scene(), 'D05')
    damaged = parts.copy()
    damaged[-1] = replace(parts[-1], pos=(5, 6, 7))
    assert _contacts(damaged)[2]
    moved = parts.copy()
    x, y, z = parts[21].pos
    moved[21] = replace(parts[21], pos=(x + 0.035, y + 0.01, z + 0.032))
    assert _contacts(moved)[1]
    overlap = build_cluster(Scene(), 'D05', (0.105, 0, 0), assembly='second')
    assert next(neighbours(parts + overlap))
    print(
        'PASS: open, duplicate, reversed, unsupported, 2mm tolerance, detached, piercing and neighbouring collision probes'
    )


if __name__ == '__main__':
    controls()
