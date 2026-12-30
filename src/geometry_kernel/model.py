"""Assembly entrypoints shared by Cycles, the verifier and glTF export."""

from . import interior_sanctum, plaques, podium_and_courtyard, roof_and_spire, timber_frame
from .core import Scene
from .dougong_54 import build_cluster
from .specs import CATALOG


def tower(detail='web'):
    s = Scene(detail)
    for module in (podium_and_courtyard, timber_frame, roof_and_spire, interior_sanctum, plaques):
        module.build(s)
    # The removal wedge passes through the painted wall and door leaves, but
    # preserves the freestanding sculpture and lotus platforms in the nave.
    for item in s.instances:
        if item.meta.get('subject') in {'内槽门', '六佛壁画', '斗八藻井'} or item.name.startswith('藻井'):
            item.group = 'lining'
    return s


def museum(profile=None, detail='film'):
    s = Scene(detail)
    for p in CATALOG:
        if profile is None or p['id'] == profile:
            build_cluster(s, p, assembly=p['id'])
    if not s.instances:
        raise ValueError(profile)
    return s
