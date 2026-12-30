"""Trace the actual material builder offline without evaluating any shader.

This checks that a file reaches a material output through the intended socket,
including height, normal, leaf alpha and distance-matte paths. Blender API
compatibility and the optical result remain part of the G4 LookDev review.
"""

import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.blender import materials_cc0 as shader
from src.geometry_kernel.cinema_site import PANORAMAS, TREE_CARDS
from src.geometry_kernel.section import GROUPS


class Port:
    def __init__(self, node, output):
        self.node = node
        self.is_output = output
        self.type = 'VALUE'
        self.connected = None

    def keyframe_insert(self, attr, frame):
        assert self.is_output and attr == 'default_value' and 1 <= frame <= 1800
        self.node.animated = True


class Ports(dict):
    def __init__(self, node, output):
        super().__init__()
        self.owner, self.output = node, output

    def __missing__(self, key):
        self[key] = Port(self.owner, self.output)
        return self[key]


class Node:
    def __init__(self, kind):
        self.kind = kind.removeprefix('ShaderNode')
        self.image = None
        self.inputs, self.outputs = Ports(self, False), Ports(self, True)


class Nodes(list):
    def new(self, kind):
        n = Node(kind)
        self.append(n)
        return n


def connect(origin, dest):
    assert origin.is_output and not dest.is_output and dest.connected is None
    dest.connected = origin


def material(label):
    return SimpleNamespace(
        name=label,
        displacement_method='unset',
        node_tree=SimpleNamespace(nodes=Nodes(), links=SimpleNamespace(new=connect)),
    )


def trace(port):
    assert port.connected, (port.node.kind, 'not linked')
    stack = [port.connected.node]
    seen = set()
    while stack:
        n = stack.pop()
        if n in seen:
            continue
        seen.add(n)
        stack.extend(i.connected.node for i in n.inputs.values() if i.connected)
    return seen


def sources(nodes):
    return {n.label for n in nodes if n.kind == 'TexImage'}


def inspect(scene):
    hero = scene.anchors['hero']['assembly']
    variants = set()
    for obj in scene.instances:
        cut = (
            ''
            if (obj.group not in GROUPS and obj.name != '内槽斜戗')
            else 'deck'
            if obj.group == 'deck'
            else 'shell'
        )
        variants.add((shader.treatment(obj), cut, obj.meta.get('assembly') == hero))
    expected = {m['file']: m for v in shader.LIB.values() for m in v['maps'].values()}
    base = {
        f'{kind}_{suffix}.jpg'
        for kind in shader.CATEGORIES
        for suffix in ('Diffuse', 'nor_gl', 'Rough', 'Displacement', 'AO')
    }

    def load(name, check_existing):
        p = Path(name)
        assert check_existing
        if p.parent == shader.CACHE:
            assert p.name in base
        else:
            assert p.parent in (shader.DIRECTORY, shader.SIGNS) and p.is_file()
        return SimpleNamespace(colorspace_settings=SimpleNamespace())

    recording = SimpleNamespace(
        data=SimpleNamespace(materials=SimpleNamespace(new=material), images=SimpleNamespace(load=load)),
        types=SimpleNamespace(ShaderNodeMix=True),
    )
    used = set()
    true_variants = 0
    dis_variants = 0
    unsafe = []

    class ExpectedCache(type(ROOT)):
        def is_file(self):
            return self.name in base and self.parent == shader.CACHE

    with patch.dict(sys.modules, bpy=recording), patch.object(shader, 'CACHE', ExpectedCache(shader.CACHE)):
        world = material('Dome')
        recording.data.worlds = SimpleNamespace(new=lambda _: world)
        with (
            patch.object(shader.Graph, 'image', lambda g, *a, **kw: g.node('TexEnvironment')),
            patch.object(shader, 'sky_hotspot', return_value=(0.0, 0.0)),
        ):
            shader.environment(SimpleNamespace())
        (output,) = [n for n in world.node_tree.nodes if n.kind == 'OutputWorld']
        dome = trace(output.inputs['Surface'])
        assert not output.inputs['Volume'].connected and not any(n.kind.startswith('Volume') for n in dome)
        assert sum(n.kind == 'TexNoise' for n in dome) >= 2
        assert sum(n.kind == 'TexEnvironment' for n in dome) == 2
        for (key, asset, true, micro, inside), cut, close in sorted(variants, key=str):
            mat = shader.surface(
                key, cut, (5.0, -12.0, 14.5), asset=asset, true=true, micro=micro, indoor=inside, hero=close
            )
            (out,) = [n for n in mat.node_tree.nodes if n.kind == 'OutputMaterial']
            # Test all displacement paths, including bump-only variants. Constant
            # inputs have no upstream nodes, and time/view signals are forbidden.
            if out.inputs['Displacement'].connected:
                dis_variants += 1
                upstream = trace(out.inputs['Displacement'])
                forbidden = [
                    n for n in upstream if n.kind == 'LayerWeight' or getattr(n, 'animated', False)
                ]
                if forbidden:
                    unsafe.append((mat.name, [(n.kind, n.label) for n in forbidden]))
            surf = trace(out.inputs['Surface'])
            (bs,) = [n for n in surf if n.kind == 'BsdfPrincipled']
            colors = sources(trace(bs.inputs['Base Color']))
            surface_files = sources(surf)
            used.update(surface_files)
            if asset in (*TREE_CARDS, *PANORAMAS):
                assert asset + '_rgba.png' in colors
                if asset in TREE_CARDS:
                    assert any(n.kind == 'BsdfTranslucent' for n in surf)
                    assert bs.inputs['Alpha'].connected.node.label == asset + '_rgba.png'
                    assert asset + '_translucency.jpg' in surface_files
                else:
                    assert any(n.kind == 'Emission' for n in surf)
            elif key.startswith('sign'):
                assert {key + '.png', key + '_height.png'} <= surface_files
            elif key in ('couplet_l', 'couplet_r'):
                assert (key + '.png') in surface_files
            else:
                assert mat.displacement_method == ('BOTH' if true else 'BUMP')
                true_variants += int(true)
                dis = out.inputs['Displacement'].connected.node
                assert (
                    dis.kind == 'Displacement'
                    and dis.space == 'OBJECT'
                    and dis.inputs['Midlevel'].default_value == 0.5
                )
                heights = sources(trace(dis.inputs['Height']))
                kind = shader.FINISH.get(key, 'plaster')
                assert kind + '_AO.jpg' in colors
                if asset:
                    assert dis.inputs['Scale'].default_value == (
                        0.004 if micro else shader.DISPLACEMENT[asset]
                    )
                    assert asset + '_disp.jpg' in heights and asset + '_basecolor.jpg' in colors
                    assert asset + '_normal.jpg' in sources(trace(bs.inputs['Normal']))
                else:
                    assert kind + '_Diffuse.jpg' in colors and kind + '_Displacement.jpg' in heights
                used.update(heights)
            for node in mat.node_tree.nodes:
                if node.kind == 'TexImage' and node.label in expected:
                    assert node.image.colorspace_settings.name == expected[node.label]['colorspace']
                    expected_ext = (
                        'REPEAT'
                        if asset in PANORAMAS
                        else ('EXTEND' if asset in shader.CLAMP | shader.STRIPS else 'REPEAT')
                    )
                    assert node.extension == expected_ext, (asset, node.label, node.extension, expected_ext)
    untextured_kinds = {
        shader.FINISH.get(key, 'plaster')
        for (key, asset, _, _, _), _, _ in variants
        if not asset and not key.startswith('sign') and key not in ('couplet_l', 'couplet_r')
    }
    required_base = {
        f'{kind}_{suffix}.jpg'
        for kind in untextured_kinds
        for suffix in ('Diffuse', 'nor_gl', 'Rough', 'Displacement', 'AO')
    }
    missing = (set(expected) | required_base) - used
    assert not missing, ('Disconnected image paths', missing)
    assert len(variants) == 138 and dis_variants > 0 and not unsafe, (len(variants), unsafe)
    return dict(
        animated_displacement_variants=len(unsafe),
        linked_displacement_variants=dis_variants,
        world_volume=False,
        material_variants=len(variants),
        true_displacement_variants=true_variants,
        v2_maps_reaching_output=len(used & expected.keys()),
        cc0_map_paths_reaching_output=len(used & base),
        note='Offline node trace. G4 optical and performance review pending.',
    )


if __name__ == '__main__':
    from src.geometry_kernel.model import tower

    print(inspect(tower('film')))
