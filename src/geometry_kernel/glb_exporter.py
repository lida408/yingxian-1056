"""glTF 2.0 with EXT_mesh_gpu_instancing. One SI root converts Z-up to Y-up."""

import json
import sys
from array import array
from collections import Counter, defaultdict
from math import cos, sin, sqrt
from struct import pack

from .core import cross, dot, sub, unit
from .model import museum, tower
from .palette import PALETTE, linear
from .specs import CATALOG, EAVES, ROOT, SPEC, STORIES

OUT = ROOT / 'web/public/assets'
EXT = 'EXT_mesh_gpu_instancing'


def quaternion(rot):
    x, y, z = (a / 2 for a in rot)
    a, b, c = cos(x), cos(y), cos(z)
    d, e, f = sin(x), sin(y), sin(z)
    return (d * b * c - a * e * f, a * e * c + d * b * f, a * b * f - d * e * c, a * b * c + d * e * f)


def attributes(mesh):
    """Split normals at creases and use UVs appropriate to the dominant plane."""
    v = mesh.vertices
    # A UV seam must not become a hard crease across a smooth cheek.
    indices, verts, norms, uv = [], [], [], []
    keys = defaultdict(list)
    uv_keys = {}
    normal_slots = []
    for f in mesh.faces:
        a, b, c = [v[i] for i in f]
        normal = unit(cross(sub(b, a), sub(c, a)))
        axis = max(range(3), key=lambda i: abs(normal[i]))
        for idx in f:
            group = keys[idx]
            key = next((i for i, n in group if dot(normal, n) > 0.743145), None)
            if key is None:
                key = len(norms)
                group.append((key, normal))
                norms.append(normal)
            else:
                norms[key] = tuple(a + b for a, b in zip(norms[key], normal))
            if (key, axis) not in uv_keys:
                uv_keys[key, axis] = len(verts)
                verts.append(v[idx])
                x, y, z = v[idx]
                uv.append(((y if axis == 0 else x) + 0.5, 0.5 - (y if axis == 2 else z)))
                normal_slots.append(key)
            indices.append((uv_keys[key, axis],))
    return verts, [unit(norms[k]) for k in normal_slots], uv, indices


class Writer:
    def __init__(self):
        self.data = bytearray()
        self.model = dict(
            asset=dict(version='2.0', generator='Yingxian • timber kernel'),
            scene=0,
            scenes=[dict(nodes=[0])],
            buffers=[{}],
            bufferViews=[],
            accessors=[],
            nodes=[dict(name='Z_UP', children=[], rotation=[-sqrt(0.5), 0, 0, sqrt(0.5)])],
            materials=[],
            meshes=[],
        )
        self.geometry = {}
        self.materials = {}
        self.meshes = {}

    def accessor(self, values, dtype='f', bounds=False):
        dims = len(values[0])
        buf = array(dtype, (x for v in values for x in v))
        if sys.byteorder != 'little':
            buf.byteswap()
        views = self.model['bufferViews']
        args = dict(
            bufferView=len(views),
            componentType={'f': 5126, 'I': 5125}[dtype],
            count=len(values),
            type=['', 'SCALAR', 'VEC2', 'VEC3', 'VEC4'][dims],
        )
        views.append(dict(buffer=0, byteOffset=len(self.data), byteLength=buf.itemsize * len(buf)))
        self.data.extend(buf.tobytes())
        if bounds:
            args.update(min=[min(a) for a in zip(*values)], max=[max(a) for a in zip(*values)])
        self.model['accessors'].append(args)
        return len(self.model['accessors']) - 1

    def primitive(self, mesh, mat):
        if (mesh, mat) in self.meshes:
            return self.meshes[mesh, mat]
        if mesh not in self.geometry:
            pos, norm, uv, idx = attributes(mesh)
            self.geometry[mesh] = dict(
                attributes=dict(
                    POSITION=self.accessor(pos, bounds=True),
                    NORMAL=self.accessor(norm),
                    TEXCOORD_0=self.accessor(uv),
                ),
                indices=self.accessor(idx, 'I'),
            )
        if mat not in self.materials:
            self.materials[mat] = len(self.materials)
            old, new, r, m = PALETTE[mat]
            self.model['materials'].append(
                dict(
                    name=mat,
                    extras=dict(fresh=new, aged=old),
                    pbrMetallicRoughness=dict(
                        baseColorFactor=linear(old) + [1], roughnessFactor=r, metallicFactor=m
                    ),
                )
            )
        self.meshes[mesh, mat] = len(self.meshes)
        self.model['meshes'].append(
            dict(primitives=[dict(**self.geometry[mesh], material=self.materials[mat])])
        )
        return self.meshes[mesh, mat]

    def node(self, batch, study):
        first = batch[0]
        idx = len(self.model['nodes'])
        extras = dict(group=first.group)
        if study:
            extras.update(
                first.meta,
                part=first.name,
                dimensions=[
                    round((b - a) * k * 1000, 2) for (a, b), k in zip(first.mesh.bounds, first.scale)
                ],
            )
        if first.group == 'bells':
            extras.update(first.meta)
        node = dict(name='instance_' + str(idx), mesh=self.primitive(first.mesh, first.mat), extras=extras)
        if len(batch) == 1:
            node.update(translation=first.pos, rotation=quaternion(first.rot), scale=first.scale)
        else:
            self.model.update(extensionsUsed=[EXT], extensionsRequired=[EXT])
            node.update(
                extensions={
                    EXT: dict(
                        attributes=dict(
                            TRANSLATION=self.accessor([i.pos for i in batch], bounds=True),
                            ROTATION=self.accessor([quaternion(i.rot) for i in batch]),
                            SCALE=self.accessor([i.scale for i in batch]),
                        )
                    )
                }
            )
        self.model['nodes'][0]['children'].append(idx)
        self.model['nodes'].append(node)

    def write(self, scene, path, study=False):
        groups = defaultdict(list)
        for i, inst in enumerate(scene.instances):
            groups[(inst.group, inst.mesh, inst.mat, i if study else inst.meta.get('bell_id'))].append(inst)
        for batch in groups.values():
            self.node(batch, study)
        self.model['buffers'][0]['byteLength'] = len(self.data)
        header = json.dumps(self.model, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode()
        header += b' ' * (-len(header) % 4)
        with path.with_suffix('.part').open('wb') as out:
            out.write(pack('<4sII', b'glTF', 2, 28 + len(header) + len(self.data)))
            out.write(pack('<I4s', len(header), b'JSON') + header)
            out.write(pack('<I4s', len(self.data), b'BIN\0'))
            out.write(self.data)
        path.with_suffix('.part').replace(path)
        print(
            path.name,
            path.stat().st_size,
            'bytes',
            len(groups),
            'batches',
            len(self.geometry),
            'geometries',
        )


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    scene = tower()
    from .section import caps

    section = {
        key: dict(positions=[round(x, 6) for v in pts for x in v], indices=[i for t in faces for i in t])
        for key, (pts, faces) in caps(scene).items()
    }
    (OUT / 'section.json').write_text(json.dumps(section, separators=(',', ':')))
    Writer().write(scene, OUT / 'pagoda.glb')
    Writer().write(museum(), OUT / 'museum.glb', True)
    Writer().write(museum('D05'), OUT / 'corner.glb', True)
    graph = dict(
        massTons=SPEC['monument']['estimated_mass_tons'],
        stock=SPEC['cai_fen_module_mm'],
        levels=STORIES,
        eaves=EAVES,
        profiles=CATALOG,
        anchors=scene.anchors,
        palette=PALETTE,
        counts=Counter(i.group for i in scene.instances),
        triangles=sum(len(i.mesh.faces) for i in scene.instances),
        assemblies={},
    )
    for i in scene.instances:
        if i.name == '栌斗':
            graph['assemblies'][i.meta['assembly']] = dict(
                type=i.meta['type_id'], bearing=i.pos, rotation=i.rot
            )
    (OUT / 'scene.json').write_text(json.dumps(graph, ensure_ascii=False, separators=(',', ':')))


if __name__ == '__main__':
    main()
