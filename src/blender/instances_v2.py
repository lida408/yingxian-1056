"""One film instancing plan used by Cycles and the offline transform audit."""

from collections import defaultdict
from dataclasses import dataclass
from math import cos, dist, sin

from src.geometry_kernel.core import Scene
from src.geometry_kernel.dougong_54 import PLINTH, build_cluster
from src.geometry_kernel.specs import CATALOG, DOUGONG_TAXONOMY


@dataclass(frozen=True)
class Placement:
    group: str
    label: str
    name: str
    position: tuple
    angle: float
    scale: float = 1.0


def libraries(scene):
    result = {profile['id']: build_cluster(Scene(scene.detail), profile) for profile in CATALOG}
    result.update({key: p.instances for key, p in scene.film_library.items()})
    return result


def placements(scene):
    for j, spec in enumerate(scene.anchors['collections_v2']):
        kind = spec['label']
        yield Placement(
            'town' if kind.startswith('town/') else 'tree',
            kind,
            f'{kind}.{j:03d}',
            spec['position'],
            spec['yaw'],
            spec['scale'],
        )
    for item in scene.instances:
        if item.group != 'bracket' or item.name != '栌斗' or is_hero(scene, item):
            continue
        tid = item.meta['type_id']
        prof = DOUGONG_TAXONOMY[tid]
        offset = PLINTH[prof['plinth']] * prof['fen_mm'] / 1000
        yield Placement(
            'bracket', tid, item.meta['assembly'], (*item.pos[:2], item.pos[2] - offset), item.rot[2]
        )


def is_hero(scene, item):
    return item.meta.get('assembly') == scene.anchors['hero']['assembly']


def direct(scene):
    for item in scene.instances:
        if 'placement' in item.meta or item.group == 'bracket' and not is_hero(scene, item):
            continue
        yield item


def audit(scene):
    """Re-expand linked transforms, matching each audited kernel item in order."""
    sources = libraries(scene)
    by_key = defaultdict(list)
    for part in scene.instances:
        if 'placement' in part.meta:
            by_key[part.meta['placement']].append(part)
        elif part.group == 'bracket' and not is_hero(scene, part):
            by_key[part.meta['assembly']].append(part)
    emitted = brackets = 0
    placed = set()
    error = 0.0
    for idx, spec in enumerate(placements(scene)):
        proto = sources[spec.label]
        group = by_key.pop(spec.name if spec.group == 'bracket' else idx)
        brackets += int(spec.group == 'bracket')
        placed.add(spec.label)
        c, s = cos(spec.angle), sin(spec.angle)
        for local, world in zip(proto, group, strict=True):
            x, y, z = local.pos
            pos = tuple(
                a + spec.scale * v for a, v in zip(spec.position, (x * c - y * s, x * s + y * c, z))
            )
            rot = (*local.rot[:2], local.rot[2] + spec.angle)
            scale = tuple(k * spec.scale for k in local.scale)
            error = max(error, dist(pos, world.pos), dist(rot, world.rot), dist(scale, world.scale))
            assert (local.name, local.mat, local.group) == (world.name, world.mat, world.group)
            assert (local.mesh.vertices, local.mesh.faces) == (world.mesh.vertices, world.mesh.faces)
            assert local.meta.get('texture') == world.meta.get('texture')
            emitted += 1
    assert not by_key and placed == sources.keys()
    assert brackets == 479 and error < 1.0e-10 and len(sources) == 54 + len(scene.film_library)
    n = sum(1 for _ in direct(scene))
    assert emitted + n == len(scene.instances)
    return dict(
        collections=len(sources),
        bracket_instances=brackets,
        environment_instances=len(scene.anchors['collections_v2']),
        members_represented=emitted,
        linked_source_members=sum(map(len, sources.values())),
        direct_members=n,
        max_transform_error=error,
    )
