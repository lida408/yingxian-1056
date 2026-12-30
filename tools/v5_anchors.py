"""Project Wave 2B targets from the master tracks. No render or screen-space tweening."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.blender.cinematography import ASPECTS, CHEEK, FPS, local, timeline, travel
from src.geometry_kernel import plaques, timber_frame
from src.geometry_kernel.core import Scene
from tools.camera_gate import inner_rings, project

OUTPUT = ROOT / 'docs/v5_cad_tracks.json'
# Integer frame ranges, with one representative frame for the printed contract.
TRACKS = (
    (1, 'axis', 12, 115, 48),
    (1, 'foot', 12, 115, 48),
    (1, 'spire', 12, 115, 48),
    (2, 'cheek', 305, 358, 316),
    (3, 'truss', 589, 675, 636),
    (4, 'saddle21', 720, 781, 754),
    (4, 'saddle47', 782, 825, 790),
    (4, 'saddle47', 835, 885, 875),
    (5, 'buddha', 972, 1044, 1040),
    (5, 'caisson', 1080, 1126, 1112),
    (6, 'sign2', 1132, 1156, 1148),
    (6, 'sign4', 1188, 1199, 1193),
    (6, 'sign5', 1223, 1243, 1233),
)


def make():
    scene = Scene('film')
    timber_frame.build(scene)
    plaques.build(scene)
    hero = scene.anchors['hero']
    saddles = {
        f'saddle{i.meta["piece"]}': i
        for i in scene.instances
        if i.meta.get('assembly') == hero['assembly'] and i.name == '交互斗'
    }
    static = {
        'axis': (0, 0, 33.655),
        'foot': (0, 0, 0),
        'spire': (0, 0, 67.31),
        'cheek': local(hero, *CHEEK),
        'truss': inner_rings(scene)[1],
        'buddha': (0, 0.80, 13.0),
        'caisson': (0, 0, 15.591),
        **{name: point for name, point in scene.anchors.items() if name.startswith('sign')},
    }
    tracks = {aspect: list(timeline(scene.anchors, aspect)) for aspect in ASPECTS}
    out = dict(fps=FPS, frame_origin=1, fields=['f', 'u_right', 'v_up', 'px_right', 'py_down'], tracks=[])
    for card, target, first, last, hero_f in TRACKS:
        row = dict(card=card, target=target, first=first, last=last, key=hero_f)
        if target in static:
            row['xyz_m'] = static[target]
        for aspect, keys in tracks.items():
            width, height = (1920, 1080) if aspect == '16x9' else (1080, 1920)
            assert keys[first - 1].shot == keys[last - 1].shot
            frames = []
            for k in keys[first - 1 : last]:
                if target in saddles:
                    part = saddles[target]
                    side = -1 if k.shot == 8 else 1
                    lip = local(dict(origin=part.pos, angle=hero['angle']), side * 0.08192, -0.128, 0.145)
                    point = tuple(a + b for a, b in zip(lip, travel(part, hero, k.frame)))
                else:
                    point = static[target]
                u, v = project(k, point)
                assert 0 < u < 1 and 0 < v < 1, (target, k.frame, aspect, u, v)
                frames.append(
                    [k.frame, round(u, 8), round(v, 8), round(width * u), round(height * (1 - v))]
                )
            row[aspect] = frames
        out['tracks'].append(row)
    return out


def contract(data):
    for row in data['tracks']:
        fields = [str(row['card']), row['target'], str(row['key'])]
        for aspect in ASPECTS:
            _, u, v, x, y = row[aspect][row['key'] - row['first']]
            fields.append(f'{u:.6f}, {v:.6f} → {x}, {y}')
        yield '| ' + ' | '.join(fields) + ' |'


if __name__ == '__main__':
    data = make()
    OUTPUT.write_text(json.dumps(data, separators=(',', ':')) + '\n')
    print(*contract(data), sep='\n')
