"""Physically based mineral and timber finishes for Cycles 5.2.

No network I/O inside Blender. The cache is populated by cloud_render/assets.py.
Use UVs measured along each individual timber. The moving finish boundary and
cut are evaluated in world space to remain continuous across instances.
"""

from math import atan2, cos, pi, sin, sqrt

from src.geometry_kernel.cinema_site import PANORAMAS, TREE_CARDS, FilmSheet
from src.geometry_kernel.palette import PALETTE, linear
from src.geometry_kernel.section import DECK
from src.geometry_kernel.specs import ROOT

from .cinematography import DUSK_KEYS, LAST, SECTION_KEYS, WARM_KEYS, sun_angles
from .texture_library import CLAMP, DIRECTORY, STRIPS, manifest

CACHE = ROOT / 'cloud_render/cache/pbr'
SIGNS = ROOT / 'web/public/assets/signs'
CATEGORIES = {
    'wood': 'elm elmLight elmRed timber timberDark timberGrey',
    'lacquer': 'lacquer red teal orange blue pigment ochre ochreLight windowGlow lanternGlow',
    'plaster': 'plaster lime cream porcelain gesso mineral bole earthWall',
    'stone': 'ashlar brick stone mountain',
    'metal': 'iron copper bronze gold goldDark',
    'clay': 'tile tileDark tileLight',
    'paving': 'paving walk',
    'bark': 'pine green bark',
    'snow': 'snow ice',
}
FINISH = {name: kind for kind, names in CATEGORIES.items() for name in names.split()}


def rgba(col):
    return (*linear(col), 1.0)


def put(graph, socket, value):
    if hasattr(value, 'is_output'):
        graph.links.new(value, socket)
    elif socket.type == 'RGBA' and isinstance(value, (float, int)):
        socket.default_value = (value, value, value, 1.0)
    else:
        socket.default_value = value


class Graph:
    """Compact socket helpers for reproducible graphs with labelled nodes."""

    def __init__(self, block):
        self.block = block
        block.use_nodes = True
        self.tree = block.node_tree
        self.tree.nodes.clear()
        self.sequence = 0

    def node(self, kind, label=''):
        self.sequence += 1
        n = self.tree.nodes.new('ShaderNode' + kind)
        n.location = ((self.sequence // 6) * 263, -(self.sequence % 6) * 365)
        n.label = label
        return n

    def inputs(self, n, values):
        for k, v in values.items():
            put(self.tree, n.inputs[k], v)
        return n

    def opt_inputs(self, n, values, fallbacks=()):
        fb = dict(fallbacks)
        for k, v in values.items():
            try:
                sock = n.inputs[k]
            except KeyError:
                alt = fb.get(k)
                if alt is None:
                    continue
                try:
                    sock = n.inputs[alt]
                except KeyError:
                    continue
            put(self.tree, sock, v)
        return n

    def math(self, op, a, b=0, clamp=False):
        n = self.node('Math')
        n.operation = op
        n.use_clamp = clamp
        self.inputs(n, {0: a, 1: b})
        return n.outputs[0]

    def vec(self, op, a, b):
        n = self.node('VectorMath')
        n.operation = op
        self.inputs(n, {0: a, 1: b})
        return n.outputs['Value' if op in ('DISTANCE', 'DOT_PRODUCT') else 'Vector']

    def mix(self, t, a, b, blend='MIX', label=''):
        import bpy

        if hasattr(bpy.types, 'ShaderNodeMix'):
            n = self.node('Mix', label)
            n.data_type = 'RGBA'
            n.blend_type = blend
            self.inputs(n, {0: t, 6: a, 7: b})
            return n.outputs[2]
        n = self.node('MixRGB', label)
        n.blend_type = blend
        self.inputs(n, {0: t, 1: a, 2: b})
        return n.outputs[0]

    def control(self, name, keys):
        n = self.node('Value', name)
        n.name = name
        sock = n.outputs[0]
        for f, v in keys:
            sock.default_value = v
            sock.keyframe_insert('default_value', frame=f)
        return sock

    def noise(self, uv, scale, detail=4):
        n = self.node('TexNoise')
        self.inputs(n, {'Vector': uv, 'Scale': scale, 'Detail': detail, 'Roughness': 0.65})
        return n.outputs['Fac']

    def image(self, path, uv, raw=False, sky=False, clamp=False, box_proj=False):
        import bpy

        if not path.is_file():
            raise FileNotFoundError(path)
        n = self.node('TexEnvironment' if sky else 'TexImage', path.name)
        n.image = bpy.data.images.load(str(path), check_existing=True)
        if not sky:
            n.image.colorspace_settings.name = 'Non-Color' if raw else 'sRGB'
            n.extension = 'EXTEND' if clamp else 'REPEAT'
            if box_proj:
                n.projection = 'BOX'
                n.projection_blend = 0.28
            if path.suffix == '.png':
                n.image.alpha_mode = 'STRAIGHT'
        if uv is not None:
            self.inputs(n, {'Vector': uv})
        return n

    def lerp(self, t, a, b):
        return self.math('ADD', a, self.math('MULTIPLY', t, self.math('SUBTRACT', b, a)))

    def weather(self, p, origin, uv, wood):
        # Broken capillary edges follow grain and salt blooms. The outer plain
        # also returns to winter, rather than remaining outside a small sphere.
        r = self.control(
            'Healing front / m',
            [
                (1, -5),
                (361, -5),
                (384, 0.1),
                (400, 0.37),
                (425, 0.74),
                (445, 1.31),
                (473, 9.45),
                (496, 275.0),
                (504, 1300.0),
                (1393, 1300.0),
                (1460, 430.0),
                (1528, 172.0),
                (1590, 54.0),
                (1645, 24.0),
                (1680, 6.0),
                (1696, -5.0),
                (1800, -5.0),
            ],
        )
        fibre = self.vec('MULTIPLY', uv, (3.7, 32.0, 3.0) if wood else (6.0, 6.0, 6.0))
        ripple = self.math('SUBTRACT', self.noise(fibre, 1.15), 0.5)
        weather = self.math('SUBTRACT', self.noise(self.vec('SUBTRACT', p, origin), 0.34, 5), 0.5)
        distortion = self.math(
            'ADD', self.math('MULTIPLY', ripple, 0.81), self.math('MULTIPLY', weather, 4.9)
        )
        field = self.math('ADD', self.vec('DISTANCE', p, origin), distortion)
        return self.math('ADD', 0.5, self.math('MULTIPLY', self.math('SUBTRACT', r, field), 0.93), True)

    def section(self, shader, p, cut):
        n = self.inputs(self.node('SeparateXYZ'), {0: p})
        edge = self.math(
            'ADD',
            self.math('MULTIPLY', self.math('ABSOLUTE', n.outputs['X']), 0.5),
            self.math('MULTIPLY', n.outputs['Y'], sqrt(3) / 2),
        )
        edge = self.math('ADD', edge, DECK if cut == 'deck' else 0.0)
        slide = self.control('South wedge', SECTION_KEYS)
        removed = self.math('LESS_THAN', self.math('ADD', edge, slide), 0.0)
        return self.inputs(
            self.node('MixShader'), {0: removed, 1: shader, 2: self.node('BsdfTransparent').outputs[0]}
        ).outputs[0]


# Scales in object metres. Non-uniform transforms are baked into the mesh on
# true-displacement objects. Tiny bracket stock retains the bump-only path.
DISPLACEMENT = {
    'red_wall_weathered': 0.022,
    'shanxi_grey_brick': 0.020,
    'shanxi_winter_ground': 0.04,
    'shanxi_snow_fields_aerial': 0.16,
    'courtyard_bluestone_snow': 0.028,
    'liao_caisson_ceiling': 0.012,
    'mural_liao': 0.008,
    'polychrome_beam': 0.004,
    'buddha_gold_patina': 0.004,
    'roof_tiles_snow': 0.018,
    'wood': 0.005,
    'lacquer': 0.004,
    'plaster': 0.009,
    'metal': 0.004,
    'stone': 0.022,
    'paving': 0.029,
    'snow': 0.014,
    'bark': 0.036,
    'clay': 0.006,
}
LIB = manifest()


def treatment(it):
    """Material, scan family, actual relief, hero microtiles, and indoor snow exclusion."""
    asset = it.meta.get('texture')
    # The individually modelled barrel and pan tiles already have curved
    # silhouettes. Preserve their shared geometry and add only pore-scale
    # bump. The broad tiled roofs and masonry are tessellated separately.
    true = bool(it.meta.get('subdivide'))
    inside = it.group in ('interior', 'lining') or (it.group == 'deck' and it.level == 1)
    return it.mat, asset, true, it.meta.get('micro', False), inside


def uv_variant(it):
    """UV variations that must not share a cached Blender mesh."""
    key, asset, true, micro, _ = treatment(it)
    if asset == 'liao_caisson_ceiling':
        return ('ceiling', it.rot[2])
    if micro:
        return ('clay',)
    if asset in TREE_CARDS or asset in PANORAMAS:
        return ('sheet',)
    if true or asset == 'polychrome_beam':
        if it.name == '殿瓦':
            return ('hall', it.rot[2], it.pos[0], it.pos[1])
        return (asset, it.scale)
    if key.startswith('sign') or key in ('couplet_l', 'couplet_r'):
        return ('sign',)
    # Bake exact real-world metric grain scaling into UV (rounded to 5 cm) so collection-instanced
    # brackets (479 sets!), town timber & hero D05 ALL get crisp metric wood grain without ObjectInfo.Color!
    lengths = sorted(((b - a) * s for (a, b), s in zip(it.mesh.bounds, it.scale)), reverse=True)
    return ('standard', axis_order(it), round(lengths[0] * 20), round(lengths[1] * 20))


def axis_order(it):
    lengths = [(b - a) * s for (a, b), s in zip(it.mesh.bounds, it.scale)]
    return tuple(sorted(range(3), key=lambda j: lengths[j], reverse=True))


def vertices_and_uv(it):
    """Per-loop UVs including explicit 1→0 seam at each horizon's closing edge."""
    key, asset, true, micro, _ = treatment(it)
    m = it.mesh
    if isinstance(m, FilmSheet):
        return m.vertices, [x for uv in m.uv for x in uv]
    if key == 'bark' and true:
        # The authored trunk consists of 33 transverse sections. Unwrap
        # around their local centres in [0, 1] (scaled to 2x4.6 repeats in shader so collection instances work!).
        n, remainder = divmod(len(m.vertices), 33)
        if remainder or n not in (12, 24):
            raise ValueError('Unexpected trunk loft')
        uv = []
        for face in m.faces:
            seam = min(j % n for j in face) == 0 and max(j % n for j in face) == n - 1
            for index in face:
                row, j = divmod(index, n)
                uv.extend((1.0 if seam and not j else j / n, row / 32))
        return [tuple(x * k for x, k in zip(p, it.scale)) for p in m.vertices], uv
    bake = true and not micro
    lengths = [(b - a) * s for (a, b), s in zip(m.bounds, it.scale)]
    shape = [tuple(x * k for x, k in zip(p, it.scale)) for p in m.vertices] if bake else m.vertices
    if micro:
        lengths = [hi - lo for lo, hi in m.bounds]
    coords = []
    for tri in m.faces:
        from src.geometry_kernel.core import cross, sub

        a, b, c = [shape[j] for j in tri]
        n = cross(sub(b, a), sub(c, a))
        dominant = max(range(3), key=lambda j: abs(n[j]))
        axes = [j for j in range(3) if j != dominant]
        if lengths[axes[1]] > lengths[axes[0]]:
            axes.reverse()
        for j in tri:
            x, y, z = shape[j]
            if key.startswith('sign') or key in ('couplet_l', 'couplet_r'):
                u, v = x + 0.5, z + 0.5
            elif asset == 'mural_liao':
                u, v = x / 4.65 + 0.5, z / 7.18 + 0.5
            elif asset == 'liao_caisson_ceiling':
                ang = it.rot[2]
                span = 2 * it.meta['coffer_radius']
                u = 0.5 + (x * cos(ang) - y * sin(ang)) / span
                v = 0.5 + (x * sin(ang) + y * cos(ang)) / span
            elif asset in STRIPS:
                if dominant == 2:
                    axis = int(lengths[1] > lengths[0])
                    other = 1 - axis
                    lo, hi = m.bounds[other]
                    u = m.vertices[j][axis] * it.scale[axis] / LIB[asset]['physical_size_m'][0]
                    v = (m.vertices[j][other] - lo) / max(1.0e-6, hi - lo)
                else:
                    axis = 1 if dominant == 0 else 0
                    lo, hi = m.bounds[2]
                    u = m.vertices[j][axis] * it.scale[axis] / LIB[asset]['physical_size_m'][0]
                    v = (m.vertices[j][2] - lo) / max(1.0e-6, hi - lo)
            elif asset == 'shanxi_winter_ground':
                u, v = x / 8.0, y / 8.0
            elif asset == 'shanxi_snow_fields_aerial':
                u, v = x / 180.0, y / 180.0
            elif asset == 'courtyard_bluestone_snow':
                u, v = x / 6.8, y / 6.8
            elif asset == 'shanxi_grey_brick':
                u = (y if dominant == 0 else x) / 2.6
                v = (y if dominant == 2 else z) / 2.6
            elif asset == 'roof_tiles_snow' and not micro:
                if it.name == '殿瓦':
                    # Local X runs down the slope. Align neighbouring strips
                    # to one uninterrupted 2.4 m tiled field.
                    a0 = it.rot[2]
                    u = (y - sin(a0) * it.pos[0] + cos(a0) * it.pos[1]) / 2.4
                    v = x / 2.4
                else:
                    u, v = (x / 2.4, y / 2.4) if lengths[0] >= lengths[1] else (y / 2.4, x / 2.4)
            else:
                pitch = LIB[asset]['physical_size_m'][0] if asset else 2.0
                u, v = [
                    (m.vertices[j][axis] - m.bounds[axis][0]) * it.scale[axis] / pitch
                    if m.bounds[axis][1] != m.bounds[axis][0]
                    else 0.0
                    for axis in axes
                ]
            coords.extend((u, v))
    return shape, coords


def bundle(g, asset, uv, *, box_proj=False, repeat_uv=False):
    if asset in STRIPS and not repeat_uv:
        # Only repeat U. Never fold the dark top streaks onto the salt line.
        sep = g.inputs(g.node('SeparateXYZ'), {0: uv})
        uv = g.inputs(
            g.node('CombineXYZ'),
            {0: g.math('FRACT', sep.outputs[0]), 1: g.math('ADD', sep.outputs[1], 0.0, True)},
        ).outputs[0]
    maps = {}
    for role, m in LIB[asset]['maps'].items():
        image = g.image(
            DIRECTORY / m['file'],
            uv,
            raw=m['colorspace'] == 'Non-Color',
            clamp=(asset in CLAMP | STRIPS) and not repeat_uv,
            box_proj=box_proj,
        )
        maps[role] = image.outputs['Color']
        if role == 'rgba':
            maps['alpha'] = image.outputs['Alpha']
    return maps


def pbr(g, kind, uv):
    return {
        k: g.image(CACHE / f'{kind}_{k}.jpg', uv, raw=k != 'Diffuse').outputs['Color']
        for k in ('Diffuse', 'nor_gl', 'Rough', 'Displacement', 'AO')
    }


def set_relief(mat, true):
    if hasattr(mat, 'displacement_method'):
        mat.displacement_method = 'BOTH' if true else 'BUMP'
    elif hasattr(mat, 'cycles') and hasattr(mat.cycles, 'displacement_method'):
        mat.cycles.displacement_method = 'BOTH' if true else 'BUMP'
    elif true:
        raise RuntimeError('This Blender cannot enable true displacement')


def surface(key, cut, origin, *, asset=None, true=False, micro=False, indoor=False, hero=False):
    import bpy

    mat = bpy.data.materials.new(' / '.join(filter(None, (key, asset, cut, 'D05' if hero else ''))))
    g = Graph(mat)
    M = g.math
    out = g.node('OutputMaterial')
    bs = g.node('BsdfPrincipled', 'Mineral surface')
    geo = g.node('NewGeometry')
    pos = geo.outputs['Position']
    uv = g.node('TexCoord').outputs['UV']
    obj = g.node('ObjectInfo')
    rand = obj.outputs['Random']
    old, new, rough, metal = PALETTE[key]
    kind = FINISH.get(key, 'plaster')
    wood = kind in ('wood', 'bark', 'lacquer')
    # Metric UV is already baked in physical metres per vertex loop — works identically on BOTH
    # hero direct objects AND all 479 collection-instanced dougong brackets (zero matte clay aliasing!).
    metric = g.vec('MULTIPLY', uv, (2.0, 4.6, 1.0)) if (key == 'bark' and true) else uv
    offset = g.inputs(g.node('CombineXYZ'), {0: rand, 1: M('MULTIPLY', rand, 0.411)})
    grain_uv = g.vec('ADD', metric, offset.outputs[0])
    wave = g.weather(pos, origin, grain_uv, wood)
    winter = M('SUBTRACT', 1.0, wave)
    up = g.vec('DOT_PRODUCT', geo.outputs['Normal'], (0.0, 0.0, 1.0))
    if asset in PANORAMAS:
        far = asset.endswith('far')
        # Exact integer U repeat (3x near / 4x far) with REPEAT mode eliminates any wrap seam across 360°.
        # Clamp V cleanly to [0.002, 0.998] so top sky stays transparent and bottom never wraps into top.
        sep_p = g.inputs(g.node('SeparateXYZ'), {0: uv})
        rep = 4.0 if far else 3.0
        u_rep = M('ADD', M('MULTIPLY', sep_p.outputs['X'], rep), 0.22)
        v = sep_p.outputs['Y']
        v_safe = M('MINIMUM', M('MAXIMUM', v, 0.002), 0.998)
        pano_uv = g.inputs(g.node('CombineXYZ'), {0: u_rep, 1: v_safe}).outputs[0]
        tex = bundle(g, asset, pano_uv, repeat_uv=True)
        # V4.0 Kyoto chiaroscuro mountain atmosphere via WARM_KEYS + DUSK_KEYS:
        # Deeper Prussian winter mist + crisp snow-capped Hengshan ridges in steel-blue twilight!
        pano_warm = g.control('Panorama warmth', WARM_KEYS)
        pano_dusk = g.control('Panorama dusk', DUSK_KEYS)
        day_mist = g.mix(pano_warm, rgba('6d87a6'), rgba('b8aa98'))
        mist = g.mix(pano_dusk, day_mist, rgba('192a45'), label='Twilight mountain mist')
        base_haze = M('SUBTRACT', 1.0, M('MULTIPLY', v, 2.85, True))
        depth = g.lerp(M('POWER', base_haze, 1.35), 0.42 if far else 0.24, 0.985)
        mtn_val = g.lerp(pano_dusk, 0.68 if far else 0.78, 0.32 if far else 0.40)
        mtn_col = g.inputs(
            g.node('HueSaturation', 'Mountain atmosphere'),
            {'Color': tex['rgba'], 'Saturation': 0.56 if far else 0.70, 'Value': mtn_val},
        ).outputs['Color']
        # Sculpt snow-crest vs shadow-cliff relief & luminous steel-blue twilight snow ridges
        c_mtn = g.inputs(g.node('SeparateXYZ'), {0: tex['rgba']})
        snow_crest = M('MULTIPLY', M('SUBTRACT', c_mtn.outputs[2], 0.56), 2.8, True)
        crest_tint = g.mix(pano_dusk, rgba('dce8f6'), rgba('668ec4'))
        mtn_col = g.mix(M('MULTIPLY', snow_crest, 0.28 if far else 0.34), mtn_col, crest_tint, label='Hengshan snow ridges')
        mtn_col = g.mix(M('MULTIPLY', pano_dusk, 0.54), mtn_col, rgba('486ca3'), 'MULTIPLY')
        # Separate lit snow from rock before the atmospheric wash. Keep the foot in mist.
        luminance = g.inputs(g.node('RGBToBW'), {'Color': tex['rgba']}).outputs[0]
        ridge = M('MULTIPLY', M('SUBTRACT', luminance, 0.18), 1.65, True)
        contrast = g.lerp(ridge, 0.965 if far else 0.92, 1.03 if far else 1.065)
        mtn_col = g.mix(1.0, mtn_col, contrast, 'MULTIPLY', 'Hengshan cliff and snow relief')
        depth = M('POWER', depth, 1.055 if far else 1.16)
        col = g.mix(depth, mtn_col, mist, label='Aerial perspective')
        g.inputs(bs, {'Base Color': col, 'Roughness': 1.0})
        emit_str = g.lerp(pano_dusk, 0.36 if far else 0.48, 0.14 if far else 0.20)
        light = g.inputs(g.node('Emission'), {'Color': col, 'Strength': emit_str})
        wash = g.inputs(g.node('MixShader'), {0: 0.68, 1: bs.outputs[0], 2: light.outputs[0]})
        alpha_clean = M('MULTIPLY', M('SUBTRACT', tex['alpha'], 0.04), 1.05, True)
        result = g.inputs(
            g.node('MixShader'),
            {0: alpha_clean, 1: g.node('BsdfTransparent').outputs[0], 2: wash.outputs[0]},
        )
        g.inputs(out, {'Surface': result.outputs[0]})
        return mat
    if asset in TREE_CARDS:
        tex = bundle(g, asset, uv)
        # Preserve sparkling crisp snow pillows ONLY on sky-facing upper boughs while branch undersides stay deep olive-emerald shadow!
        cparts = g.inputs(g.node('SeparateXYZ'), {0: tex['rgba']})
        cmin = M('MINIMUM', cparts.outputs[0], M('MINIMUM', cparts.outputs[1], cparts.outputs[2]))
        raw_pillows = M('MULTIPLY', M('SUBTRACT', cmin, 0.59), 4.8, True)
        sky_face = M('MULTIPLY', M('SUBTRACT', up, 0.27), 1.66, True)
        snow_pillows = M('MULTIPLY', raw_pillows, M('MULTIPLY', sky_face, sky_face))
        dark_pine = g.inputs(
            g.node('HueSaturation', 'Winter cypress grading'),
            {
                'Color': tex['rgba'],
                'Hue': 0.488,
                'Saturation': g.lerp(wave, 0.74, 0.83),
                'Value': g.lerp(wave, 0.31, 0.36),
            },
        ).outputs['Color']
        # Ice pixels below the crest still contain white albedo. Tint the
        # branch first so these do not bloom into a second blanket of snow.
        dark_pine = g.mix(0.64, dark_pine, rgba('597969'), 'MULTIPLY', 'Needle shadow')
        snow_col = g.mix(wave, rgba('c3d7e9'), rgba('e3e2dc'))
        leaves = g.mix(snow_pillows, dark_pine, snow_col, label='Snow-laden boughs')
        crown_ao = g.node('AmbientOcclusion', 'Crown depth')
        crown_ao.samples = 3
        g.inputs(crown_ao, {'Distance': 1.8})
        leaves = g.mix(0.70, leaves, g.lerp(crown_ao.outputs['AO'], 0.25, 1.0), 'MULTIPLY')
        normal = g.inputs(g.node('NormalMap'), {'Color': tex['normal'], 'Strength': 0.65})
        g.inputs(
            bs,
            {
                'Base Color': leaves,
                'Alpha': tex['alpha'],
                'Roughness': tex['roughness'],
                'Normal': normal.outputs[0],
            },
        )
        trans = g.inputs(g.node('BsdfTranslucent'), {'Color': leaves, 'Normal': normal.outputs[0]})
        f = M('MULTIPLY', M('MULTIPLY', tex['alpha'], tex['translucency']), 0.24)
        mix = g.inputs(g.node('MixShader'), {0: f, 1: bs.outputs[0], 2: trans.outputs[0]})
        g.inputs(out, {'Surface': mix.outputs[0]})
        return mat
    if key.startswith('sign'):
        raw_sign = g.image(SIGNS / (key + '.png'), uv, clamp=True).outputs['Color']
        # Preserve authentic historical brushwork legibility & mineral-blue/black-lacquer richness + museum gilt luster!
        aged_sign = g.inputs(
            g.node('HueSaturation', 'Authentic carved plaque'),
            {'Color': raw_sign, 'Saturation': 0.94, 'Value': g.lerp(wave, 0.80, 0.90)},
        ).outputs['Color']
        sign_ao = g.node('AmbientOcclusion', 'Plaque frame patina')
        sign_ao.samples = 3
        g.inputs(sign_ao, {'Distance': 0.16})
        aged_sign = g.mix(0.24, aged_sign, g.lerp(sign_ao.outputs['AO'], 0.42, 1.0), 'MULTIPLY')
        mask = g.image(SIGNS / (key + '_height.png'), uv, raw=True, clamp=True).outputs['Color']
        carved = g.inputs(g.node('Bump'), {'Strength': 0.96, 'Distance': 0.0085, 'Height': mask})
        rough_p = SIGNS / (key + '_rough.png')
        metal_p = SIGNS / (key + '_metal.png')
        r_raw = g.image(rough_p, uv, raw=True, clamp=True).outputs['Color'] if rough_p.is_file() else 0.72
        if metal_p.is_file():
            m_raw = g.image(metal_p, uv, raw=True, clamp=True).outputs['Color']
            m_val = g.inputs(g.node('SeparateXYZ'), {0: m_raw}).outputs[0]
            m_sock = M('MINIMUM', 1.0, M('MULTIPLY', m_val, 1.16))
            r_sock = g.lerp(m_val, r_raw, 0.30)
            raised = m_sock
        else:
            m_sock = 0.0
            r_sock = r_raw
            raised = mask
        _carved_lacquer(g, bs, aged_sign, r_sock, m_sock, raised, carved.outputs[0])
    elif key in ('couplet_l', 'couplet_r'):
        raw_cp = g.image(SIGNS / (key + '.png'), uv, clamp=True).outputs['Color']
        cp_col = g.inputs(
            g.node('HueSaturation', 'Carved couplet'),
            {'Color': raw_cp, 'Saturation': 0.94, 'Value': g.lerp(wave, 0.80, 0.90)},
        ).outputs['Color']
        cp_ao = g.node('AmbientOcclusion', 'Couplet frame patina')
        cp_ao.samples = 3
        g.inputs(cp_ao, {'Distance': 0.14})
        cp_col = g.mix(0.22, cp_col, g.lerp(cp_ao.outputs['AO'], 0.44, 1.0), 'MULTIPLY')
        cp_h = SIGNS / (key + '_height.png')
        cp_r = SIGNS / (key + '_rough.png')
        r_sock = g.image(cp_r, uv, raw=True, clamp=True).outputs['Color'] if cp_r.is_file() else 0.72
        cp_mask, cp_bump = 0.0, None
        if cp_h.is_file():
            cp_mask = g.image(cp_h, uv, raw=True, clamp=True).outputs['Color']
            cp_bump = g.inputs(g.node('Bump'), {'Strength': 0.92, 'Distance': 0.0075, 'Height': cp_mask}).outputs[0]
        _carved_lacquer(g, bs, cp_col, r_sock, 0.0, cp_mask, cp_bump)
    else:
        if asset and asset != 'polychrome_beam':
            # The bundle replaces the scan except for AO. Micro-tiles also retain
            # the original clay pigment, normal and relief under the snow.
            maps = ('AO', 'Diffuse', 'nor_gl', 'Displacement') if micro else ('AO',)
            base = {
                suffix: g.image(CACHE / f'{kind}_{suffix}.jpg', grain_uv, raw=suffix != 'Diffuse').outputs['Color']
                for suffix in maps
            }
        else:
            base = pbr(g, kind, grain_uv)
        is_iron = key == 'iron'
        is_timber = kind == 'wood'
        is_ext_lacquer = (not indoor) and key in ('lacquer', 'red')
        ao_scalar = g.inputs(g.node('SeparateXYZ'), {0: base['AO']}).outputs[0]
        indoor_poly = indoor and key in (
            'lacquer',
            'red',
            'teal',
            'green',
            'blue',
            'cream',
            'orange',
            'gesso',
            'bole',
            'porcelain',
            'mineral',
            'ochre',
            'ochreLight',
        )
        scan_sat = (
            0.22
            if is_iron
            else (
                0.50
                if (is_timber or is_ext_lacquer)
                else (0.52 if kind == 'bark' else (0.62 if wood else 0.76))
            )
        )
        scan_val = (
            0.28
            if is_iron
            else (
                0.80
                if (is_timber or is_ext_lacquer)
                else (0.78 if kind == 'bark' else (0.96 if wood else 1.02))
            )
        )
        # V4.0 Digital Yuanmingyuan x Black Myth 970-year weathered Hengshan larch/elm & aged oxblood lacquer:
        # Completely eliminates peach/salmon terracotta wood across ALL frames (both winter=1 and wave=1!).
        old_col = rgba('181a1e') if is_iron else rgba(old)
        fresh_col = rgba('22252b') if is_iron else rgba(new)
        if is_timber:
            old_col = g.mix(0.35, rgba(old), rgba('2e1f16'))
            if key == 'elmRed':
                fresh_col = g.mix(0.58, rgba(new), rgba('541f18'))
            else:
                fresh_col = g.mix(0.62, rgba(new), rgba('4c2f1d'))
        elif is_ext_lacquer:
            old_col = g.mix(0.42, rgba(old), rgba('3d1712'))
            fresh_col = g.mix(0.45, rgba(new), rgba('5a1c15'))
        elif not indoor and kind == 'clay' and not asset:
            # Harmonize hip ridges (垂脊/脊筒), ridge beasts (脊兽) & lotus roundels (莲瓣) with wet dark-slate tiles!
            if key == 'tileDark':
                old_col, fresh_col = rgba('1e2127'), rgba('1a1d22')
            elif key == 'tile':
                old_col, fresh_col = rgba('242830'), rgba('20242b')
            else:
                old_col, fresh_col = rgba('2c313a'), rgba('262a32')
        elif not indoor and kind == 'stone' and not asset and key != 'mountain':
            old_col = g.mix(0.24, rgba(old), rgba('757066'))
            fresh_col = g.mix(0.22, rgba(new), rgba('857f73'))
        elif indoor and key in ('gesso', 'bole'):
            fresh_col = rgba('7f2a1d') if key == 'bole' else rgba('933524')
        if 'Diffuse' in base:
            raw = g.inputs(
                g.node('HueSaturation', 'Scanned chroma'),
                {'Color': base['Diffuse'], 'Saturation': scan_sat, 'Value': scan_val},
            )
            tint = g.mix(wave, old_col, fresh_col, label='Liao mineral tint')
            color = g.mix(0.56 if is_iron else (0.50 if wood else 0.36), raw.outputs['Color'], tint, 'MULTIPLY')
            color = g.mix(0.68 if is_iron else (0.42 if wood else 0.28), color, tint)
            color = g.mix(1.0, color, M('ADD', 0.85, M('MULTIPLY', rand, 0.25)), 'MULTIPLY')
            norm = base['nor_gl']
            height = base['Displacement']
        if 'Rough' in base:
            roughness = g.lerp(0.6, rough, base['Rough'])
        coat_w = 0.0
        coat_r = 0.36
        crystal_mask = None
        if is_timber or is_ext_lacquer:
            # Aged tung-oil / wood-oil sheen along grain pores (0.48-0.72) — never flat matte clay!
            roughness = g.lerp(0.66, max(0.46, rough - 0.14), base['Rough'])
            coat_w = 0.20 if (hero or is_ext_lacquer or key == 'elmRed') else 0.14
            coat_r = 0.36
        elif not indoor and kind == 'clay' and not asset:
            roughness = g.lerp(0.30, 0.43, base['Rough'])
        # Museum hero metals: forged 11m wrought-iron spire, patinated bronze wind-bells & antique gold accents.
        if is_iron:
            metal = 0.86
            rust_rec = M(
                'MULTIPLY',
                M('SUBTRACT', 1.0, ao_scalar),
                M('ADD', 0.52, M('MULTIPLY', g.noise(pos, 6.2, 4), 0.68)),
                True,
            )
            color = g.mix(M('MULTIPLY', rust_rec, 0.26), color, rgba('3d2718'), label='Spire oxidized rust-bronze')
            roughness = g.lerp(M('MULTIPLY', rust_rec, 0.45), g.lerp(0.30, 0.45, base['Rough']), 0.64)
        elif key in ('bronze', 'copper'):
            metal = 0.88
            verd_rec = M(
                'MULTIPLY',
                M('SUBTRACT', 1.0, ao_scalar),
                M('ADD', 0.48, M('MULTIPLY', g.noise(pos, 8.5, 4), 0.68)),
                True,
            )
            color = g.mix(M('MULTIPLY', verd_rec, 0.18), color, rgba('3b594e'), label='Antique bronze verdigris')
            roughness = g.lerp(M('MULTIPLY', verd_rec, 0.40), g.lerp(0.26, 0.38, base['Rough']), 0.58)
        elif key in ('gold', 'goldDark') and not asset:
            metal = 0.88 if key == 'gold' else 0.78
            roughness = g.lerp(0.28, 0.42 if key == 'gold' else 0.48, base['Rough'])
        # Authentic aged 970-year Liao mineral clay pigment on 1F–5F statues & lotus pedestals
        # (muted antique clay chroma + matte dust/AO patina harmonizing 100% with the 2.5D museum Buddha).
        if indoor_poly and 'Diffuse' in base:
            lotus_clay = key in ('orange', 'teal', 'red', 'cream', 'gesso')
            color = g.inputs(
                g.node('HueSaturation', 'Aged Liao polychrome'),
                {
                    'Color': color,
                    'Saturation': 0.64 if lotus_clay else 0.74,
                    'Value': 0.76 if lotus_clay else 0.84,
                },
            ).outputs['Color']
            roughness = g.lerp(0.46, 0.84 if lotus_clay else 0.78, base['Rough'])
            coat_w = 0.0
            poly_ao = g.node('AmbientOcclusion', 'Lotus clay patina')
            poly_ao.samples = 3
            g.inputs(poly_ao, {'Distance': 0.28})
            color = g.mix(0.34 if lotus_clay else 0.24, color, g.lerp(poly_ao.outputs['AO'], 0.36, 1.0), 'MULTIPLY')
            dust_up = M('MULTIPLY', M('SUBTRACT', up, 0.40 if lotus_clay else 0.50), 1.9, True)
            color = g.mix(
                M('MULTIPLY', dust_up, 0.24 if lotus_clay else 0.18),
                color,
                rgba('8e806b'),
                label='Settled temple dust',
            )
        if indoor and key == 'stone':
            color = g.inputs(
                g.node('HueSaturation', 'Dark sanctum jinzhuan'),
                {'Color': color, 'Saturation': 0.35, 'Value': 0.26},
            ).outputs['Color']
            roughness = g.lerp(0.38, 0.46, base['Rough'])
        relief = DISPLACEMENT.get(asset or kind, 0.007)
        if asset:
            if asset == 'buddha_gold_patina':
                # Finer 1.25/m triplanar BOX projection eliminates UV pinstripes & oversized tarnish islands.
                tri_vec = g.vec('MULTIPLY', pos, (1.25, 1.25, 1.25))
                tex = bundle(g, asset, tri_vec, box_proj=True)
            else:
                tex = bundle(g, asset, grain_uv if micro else uv)
            detail = tex['basecolor']
            norm = tex['normal']
            height = tex['disp']
            roughness = tex['roughness']
            metal = tex.get('metallic', metal)
            if asset == 'buddha_gold_patina':
                # Retain smooth warm antique gold leaf coverage with luminous museum patina & static height!
                leaf = g.lerp(0.45, tex['metallic'], 0.94)
                restored = g.mix(0.28, rgba('c49342'), detail, 'MULTIPLY')
                gold_col = g.mix(M('MULTIPLY', wave, 0.52), detail, restored, label='Aged antique leaf')
                gold_col = g.inputs(
                    g.node('HueSaturation', 'Muted Liao antique gilt'),
                    {
                        'Color': gold_col,
                        'Saturation': 0.84,
                        'Value': 0.80 if key == 'goldDark' else 0.90,
                    },
                ).outputs['Color']
                gilt_ao = g.node('AmbientOcclusion', 'Gilt crevice patina')
                gilt_ao.samples = 3
                g.inputs(gilt_ao, {'Distance': 0.30})
                gold_col = g.mix(0.34, gold_col, g.lerp(gilt_ao.outputs['AO'], 0.36, 1.0), 'MULTIPLY')
                gilt_dust = M('MULTIPLY', M('SUBTRACT', up, 0.44), 1.85, True)
                color = g.mix(M('MULTIPLY', gilt_dust, 0.20), gold_col, rgba('8c7e68'))
                metal = M('MULTIPLY', leaf, 0.88)
                roughness = g.lerp(leaf, 0.85, 0.38)
                roughness = g.lerp(0.36, roughness, tex['roughness'])
                # Keep height = tex['disp'] strictly static (zero animated wave on Displacement!)
            elif asset == 'polychrome_beam':
                # Isotropic world-space flaking mask + strict True-Normal VERTICAL-FACE-ONLY mask so horizontal
                # top/bottom beam ledges ALWAYS show plain dark walnut timber (zero peony specular ghosts!).
                flake = g.noise(pos, 2.35, 5)
                mask = M('ADD', 0.34, M('MULTIPLY', M('SUBTRACT', flake, 0.34), 3.2, True), True)
                true_up = g.vec('DOT_PRODUCT', geo.outputs['True Normal'], (0.0, 0.0, 1.0))
                flat_cap = M('MULTIPLY', M('SUBTRACT', M('ABSOLUTE', true_up), 0.45), 6.0, True)
                side_only = M('SUBTRACT', 1.0, flat_cap, True)
                static_ret = M('MULTIPLY', mask, side_only)
                retain = M('MULTIPLY', g.lerp(wave, mask, 0.88), side_only)
                aged_beam = g.inputs(
                    g.node('HueSaturation', 'Muted Liao beam pigment'),
                    {'Color': detail, 'Saturation': 0.78, 'Value': 0.76},
                ).outputs['Color']
                color = g.mix(retain, color, aged_beam, label='Weathered Liao polychrome')
                metal = M('MULTIPLY', metal, retain)
                roughness = g.lerp(retain, g.lerp(0.64, 0.56, base['Rough']), roughness)
                coat_w = 0.14
                height = g.lerp(static_ret, base['Displacement'], height)
                norm = g.mix(static_ret, base['nor_gl'], norm)
            elif asset == 'red_wall_weathered':
                # Deeper weathered Shanxi imperial crimson plaster wall with rain streaks & basal salt patina (static height!).
                weathered_red = g.inputs(
                    g.node('HueSaturation', 'Muted Shanxi wall'),
                    {'Color': detail, 'Saturation': 0.84, 'Value': 0.72},
                ).outputs['Color']
                color = g.mix(
                    M('MULTIPLY', wave, 0.24), weathered_red, rgba('6e2318'), label='Weathered earth wall'
                )
            elif asset in ('roof_tiles_snow', 'shanxi_winter_ground', 'shanxi_snow_fields_aerial', 'courtyard_bluestone_snow'):
                if micro:
                    # V4.0 Wet Dark-Slate Hero Pagoda Tiles vs Crisp Frost/Snow Glaze:
                    # Convex cover tiles ('tileDark') hold wet obsidian-slate #1e2228 (roughness 0.28-0.40) + crisp top rime;
                    # Concave pan tile valleys ('tile', 'tileLight') hold wet dark slate #22262c + bright matte snow ribbons (#eff5fc)!
                    coat_w = 0.0
                    if key == 'tileDark':
                        dark_tile = g.inputs(
                            g.node('HueSaturation', 'Wet obsidian cover tile'),
                            {'Color': detail, 'Saturation': 0.18, 'Value': 0.32},
                        ).outputs['Color']
                        slate_col = g.mix(0.78, dark_tile, rgba('1e2228'))
                        color = g.mix(0.82, color, slate_col)
                        top_rime = M('MULTIPLY', M('SUBTRACT', up, 0.91), 11.0, True)
                        rime_break = M('ADD', 0.45, M('MULTIPLY', g.noise(pos, 14.0, 4), 0.55))
                        rime_amt = M('MULTIPLY', M('MULTIPLY', top_rime, rime_break), g.lerp(wave, 0.26, 0.10))
                        color = g.mix(rime_amt, color, rgba('edf4fc'), label='Cover tile rime')
                        roughness = g.lerp(rime_amt, g.lerp(0.28, 0.40, roughness), 0.86)
                        tile_frost = M('MULTIPLY', rime_amt, 1.0 / 0.26, True)
                    else:
                        pan_tile = g.inputs(
                            g.node('HueSaturation', 'Wet charcoal pan tile valley'),
                            {'Color': detail, 'Saturation': 0.20, 'Value': 0.34},
                        ).outputs['Color']
                        pan_base = g.mix(0.76, pan_tile, rgba('22262c'))
                        color = g.mix(0.78, color, pan_base)
                        pan_up = M('MULTIPLY', M('SUBTRACT', up, 0.85), 7.4, True)
                        pan_break = M('ADD', 0.80, M('MULTIPLY', g.noise(pos, 3.2, 4), 0.20))
                        snow_ribbon = M('MULTIPLY', M('MULTIPLY', pan_up, pan_break), g.lerp(wave, 0.86, 0.70))
                        color = g.mix(snow_ribbon, color, rgba('eff5fc'), label='Pan tile snow ribbon')
                        roughness = g.lerp(snow_ribbon, g.lerp(0.30, 0.42, roughness), 0.85)
                        tile_frost = snow_ribbon
                    if not indoor and asset == 'roof_tiles_snow':
                        crystal_mask = M('MULTIPLY', winter, tile_frost)
                    height = g.lerp(0.38, base['Displacement'], height)
                    norm = g.mix(0.38, base['nor_gl'], norm)
                    relief = 0.004
                elif asset == 'roof_tiles_snow':
                    # V4.0 Digital Yuanmingyuan Aerial Snow Roofs: wet dark-slate charcoal ribs (roughness 0.28-0.40)
                    # vs crisp bright matte snow troughs (#eff5fc, roughness 0.85) across all 300 compounds & halls!
                    c_rt = g.inputs(g.node('SeparateXYZ'), {0: detail})
                    snow_trough = M('MULTIPLY', M('SUBTRACT', c_rt.outputs[1], 0.46), 3.1, True)
                    rib_dark = g.inputs(
                        g.node('HueSaturation', 'Wet Shanxi charcoal tile rib'),
                        {'Color': detail, 'Saturation': 0.72, 'Value': 0.64},
                    ).outputs['Color']
                    rib_slate = g.mix(0.42, rib_dark, rgba('1d2128'))
                    rib_varied = g.mix(1.0, rib_slate, M('ADD', 0.72, M('MULTIPLY', rand, 0.34)), 'MULTIPLY')
                    snow_bright = g.mix(0.32, detail, rgba('eff5fc'))
                    color = g.mix(snow_trough, rib_varied, snow_bright, label='Wet slate vs snow trough')
                    roughness = g.lerp(snow_trough, g.lerp(0.28, 0.40, roughness), 0.85)
                elif asset == 'courtyard_bluestone_snow':
                    # Grand damp swept bluestone courtyard slabs (wet sheen 0.34-0.48) + broad wind-drifted snow patches!
                    mac = g.noise(pos, 0.042, 4)
                    drift_n = g.noise(pos, 0.088, 4)
                    patina = g.mix(mac, rgba('555d67'), rgba('8a939e'))
                    stone_col = g.inputs(
                        g.node('HueSaturation', 'Bluestone courtyard'),
                        {'Color': detail, 'Saturation': 0.78, 'Value': 0.64},
                    ).outputs['Color']
                    color = g.mix(0.48, stone_col, patina, 'MULTIPLY')
                    snow_drift = M('MULTIPLY', M('SUBTRACT', drift_n, 0.54), 3.4, True)
                    drift_w = M('MULTIPLY', snow_drift, 0.66)
                    color = g.mix(drift_w, color, rgba('e2eaf4'), label='Courtyard snow drifts')
                    roughness = g.lerp(drift_w, g.lerp(0.34, 0.52, roughness), 0.86)
                elif asset == 'shanxi_snow_fields_aerial':
                    # V4 Macro Aerial Snow-Blanketed Shanxi Terraced Loess + Distant Winter Valley Mist!
                    warm_snow = g.mix(wave, rgba('d0ddec'), rgba('e8dccb'))
                    fields = g.mix(0.30, detail, warm_snow, 'MULTIPLY')
                    macro_mod = g.noise(g.vec('MULTIPLY', pos, (0.0055, 0.0072, 0.01)), 1.0, 5)
                    fields = g.mix(0.36, fields, g.mix(macro_mod, rgba('5e5d5b'), rgba('d4dfea')), 'MULTIPLY')
                    steep = M('MULTIPLY', M('SUBTRACT', 0.96, up), 6.5, True)
                    fields = g.mix(M('MULTIPLY', steep, 0.58), fields, rgba('433b32'))
                    distance = g.vec('DISTANCE', pos, (0.0, 0.0, 0.0))
                    far = M('MULTIPLY', M('SUBTRACT', distance, 270.0), 0.0020, True)
                    haze = g.mix(wave, rgba('8aa4bf'), rgba('bfb4a6'))
                    color = g.mix(M('MULTIPLY', far, 0.66), fields, haze, label='Winter valley mist')
                else:  # shanxi_winter_ground (lanes & axial roads)
                    road_col = g.inputs(
                        g.node('HueSaturation', 'Frozen Shanxi winter road'),
                        {'Color': detail, 'Saturation': 0.78, 'Value': 0.66},
                    ).outputs['Color']
                    snow_edge = M('MULTIPLY', M('SUBTRACT', g.noise(pos, 0.14, 5), 0.48), 3.2, True)
                    edge_w = M('MULTIPLY', snow_edge, 0.54)
                    color = g.mix(edge_w, road_col, rgba('dce5ef'))
                    roughness = g.lerp(edge_w, g.lerp(0.42, 0.68, roughness), 0.86)
            elif asset == 'shanxi_grey_brick':
                # Rich per-house wall color diversity (dark weathered grey brick vs warm rammed-earth ochre)
                if key == 'earthWall':
                    wall_tint = g.mix(rand, rgba('7a6349'), rgba('967b5c'))
                    color = g.mix(0.72, detail, wall_tint, 'MULTIPLY', 'Shanxi loess rammed earth')
                else:
                    brick_tint = g.mix(rand, rgba('4e5359'), rgba('79766f'))
                    color = g.mix(0.78, detail, brick_tint, 'MULTIPLY', 'Weathered Shanxi grey brick')
            else:
                color = detail
        if indoor and key == 'tileDark':
            # Authentic worn Liao 方砖墁地 1F sanctuary floor: dark charcoal slate patina with subtle lamp reflection.
            color = g.mix(0.48, color, rgba('262422'), 'MULTIPLY')
            color = g.mix(0.78, color, rgba('262422'), label='Worn Liao sanctuary brick')
            roughness = g.lerp(0.38, 0.46, base['Rough'])
        if key == 'snow' and not asset:
            # Tone down pure chalk-white cart tracks on town lanes so they blend naturally into frozen loess.
            track_break = g.noise(pos, 0.35, 5)
            color = g.mix(0.42, color, g.mix(track_break, rgba('6a655d'), rgba('c6d0d9')))
            roughness = g.lerp(0.55, 0.86, base['Rough'])
        if key in ('paving', 'walk') and not asset:
            mac = g.noise(pos, 0.055, 5)
            mic = g.noise(pos, 0.26, 4)
            patina = g.mix(mac, rgba('5c5750'), rgba('8d8579'))
            color = g.mix(0.46, color, patina, 'MULTIPLY', 'Courtyard macro weathering')
            frost_patch = M('MULTIPLY', winter, M('MULTIPLY', M('SUBTRACT', mic, 0.56), 3.4, True))
            color = g.mix(M('MULTIPLY', frost_patch, 0.30), color, rgba('d4dce3'))
        if wood and not asset and key not in ('windowGlow', 'lanternGlow'):
            # Multi-scale 970-year Hengshan larch/elm grain: cathedral latewood bands + fine age checking
            # (retains 38% tactile checking even during wave=1 cutaway/darkroom shots!).
            cathedral = g.noise(
                g.vec('MULTIPLY', grain_uv, (9.5, 0.75, 1.0) if kind == 'bark' else (0.75, 9.5, 1.0)), 4.6, 5
            )
            latewood = M('MULTIPLY', M('SUBTRACT', cathedral, 0.48), 3.2, True)
            color = g.mix(M('MULTIPLY', latewood, 0.24), color, rgba('26170f'), label='Heartwood ring grain')
            fibres = g.noise(
                g.vec('MULTIPLY', grain_uv, (31.0, 1.8, 1.0) if kind == 'bark' else (1.8, 31.0, 1.0)), 17, 6
            )
            checks = M('MULTIPLY', M('SUBTRACT', 0.383, fibres), 17.0, True)
            peel = M('MULTIPLY', M('SUBTRACT', fibres, 0.49), 6.0, True)
            check_era = g.lerp(winter, 0.38, 0.78)
            color = g.mix(M('MULTIPLY', check_era, checks), color, rgba('1e120b'))
            color = g.mix(M('MULTIPLY', g.lerp(winter, 0.14, 0.30), peel), color, rgba('856c52'))
            # Worn chamfer edge rub via Geometry.Pointiness (oxblood lacquer & aged walnut arris polish!)
            if is_timber or is_ext_lacquer:
                pt = geo.outputs['Pointiness']
                rub_n = g.noise(g.vec('MULTIPLY', grain_uv, (4.0, 18.0, 1.0)), 6.0, 3)
                edge_rub = M('MULTIPLY', M('MULTIPLY', M('SUBTRACT', pt, 0.518), 15.0, True), rub_n)
                rub_col = rgba('755138') if is_ext_lacquer else rgba('7d5c41')
                rub_w = M('MULTIPLY', edge_rub, g.lerp(winter, 0.16, 0.28 if is_ext_lacquer else 0.26))
                color = g.mix(rub_w, color, rub_col, label='Worn chamfer edge rub')
                roughness = M('MAXIMUM', 0.34, M('SUBTRACT', roughness, M('MULTIPLY', edge_rub, 0.10)))
            # Strictly STATIC displacement height on all 1,278 bark trunks & wood timbers preserves persistent OptiX BVH!
            grain_h = g.lerp(M('MULTIPLY', 0.18, latewood), height, 0.36)
            height = g.lerp(M('MULTIPLY', 0.52, checks), grain_h, 0.19)
            if not indoor:
                loess_up = M('MULTIPLY', M('SUBTRACT', up, 0.65), 2.85, True)
                color = g.mix(M('MULTIPLY', loess_up, 0.14), color, rgba('a89a86'), label='Shanxi loess dust')
        if not indoor and (is_timber or is_ext_lacquer or asset == 'polychrome_beam'):
            # V4.0 Black Myth x Kyoto In'ei Under-Eave Soot & Sheltered Shadow Patina (檐下烟炱, up < 0.22)!
            soot_up = M('MULTIPLY', M('SUBTRACT', 0.22, up), 2.3, True)
            soot_n = M('ADD', 0.65, M('MULTIPLY', g.noise(pos, 1.85, 4), 0.35))
            soot_scale = 0.22 if hero else (0.28 if asset == 'polychrome_beam' else 0.44)
            soot_w = M('MULTIPLY', M('MULTIPLY', soot_up, soot_n), soot_scale)
            color = g.mix(soot_w, color, rgba('1b110b'), label='Under-eave charred soot')
        if not indoor and (kind == 'stone' or asset == 'red_wall_weathered') and key != 'mountain':
            # V4.0 Basal Stone & Wall Patina: capillary rising damp (0..0.75m), mineral salt efflorescence (0.55..1.25m),
            # and dormant winter olive moss/lichen in sheltered lower stone crevices (z <= 2.4m)!
            z_w = g.inputs(g.node('SeparateXYZ'), {0: pos}).outputs['Z']
            z_pos = M('MAXIMUM', z_w, 0.0)
            damp_base = M('SUBTRACT', 1.0, M('DIVIDE', z_pos, 0.78), True)
            damp_wav = M('ADD', damp_base, M('MULTIPLY', M('SUBTRACT', g.noise(pos, 1.9, 4), 0.5), 0.28))
            damp_mask = M('MULTIPLY', damp_wav, 1.25, True)
            color = g.mix(damp_mask, color, g.mix(1.0, color, 0.70, 'MULTIPLY'), label='Basal capillary damp')
            roughness = M('MAXIMUM', 0.24, M('SUBTRACT', roughness, M('MULTIPLY', damp_mask, 0.14)))
            salt_band = M('SUBTRACT', 1.0, M('MULTIPLY', M('ABSOLUTE', M('SUBTRACT', z_w, 0.90)), 2.5), True)
            salt_n = M('MULTIPLY', M('SUBTRACT', g.noise(pos, 2.6, 5), 0.47), 3.2, True)
            salt_amt = M('MULTIPLY', M('MULTIPLY', salt_band, salt_n), 0.20)
            color = g.mix(salt_amt, color, rgba('cfc9be'), label='Mineral salt efflorescence')
            roughness = g.lerp(salt_amt, roughness, 0.90)
            if kind == 'stone':
                moss_z = M('SUBTRACT', 1.0, M('DIVIDE', z_pos, 2.4), True)
                moss_up = M('MULTIPLY', M('SUBTRACT', up, 0.25), 2.2, True)
                moss_ao = M('MULTIPLY', M('SUBTRACT', 0.62, ao_scalar), 3.2, True)
                moss_n = M('MULTIPLY', M('SUBTRACT', g.noise(pos, 3.4, 5), 0.44), 3.0, True)
                moss_amt = M(
                    'MULTIPLY',
                    M('MULTIPLY', moss_z, moss_up),
                    M('MULTIPLY', M('MULTIPLY', moss_ao, moss_n), 0.22),
                )
                color = g.mix(moss_amt, color, rgba('3a4430'), label='Winter stone moss & lichen')
        if (
            not indoor
            and kind in ('stone', 'wood', 'metal', 'paving', 'bark', 'clay')
            and asset != 'buddha_gold_patina'
            and not (asset == 'roof_tiles_snow' and micro)
        ):
            frost = M('MULTIPLY', winter, M('MULTIPLY', M('SUBTRACT', up, 0.76), 4.2, True))
            mask = M('MULTIPLY', M('SUBTRACT', g.noise(pos, 2.71), 0.46), 5.5, True)
            snow = g.image(CACHE / 'snow_Diffuse.jpg', g.vec('MULTIPLY', pos, (0.6, 0.6, 0.6))).outputs[
                'Color'
            ]
            if hero:
                # Ultra-fine hoarfrost ONLY on genuinely upward ledges (up > 0.78); kills leopard-spot blotches on sloped ang noses!
                fine_rime = g.noise(pos, 260.0, 4)
                crystals = M('MULTIPLY', M('SUBTRACT', fine_rime, 0.58), 5.0, True)
                ledge = M('MULTIPLY', M('SUBTRACT', up, 0.78), 4.5, True)
                rime = M('MULTIPLY', winter, M('MULTIPLY', ledge, crystals))
                color = g.mix(M('MULTIPLY', rime, 0.32), color, snow)
                roughness = g.lerp(rime, roughness, 0.88)
            if kind == 'stone' and not asset and key != 'mountain':
                # Soft wind-feathered winter snow dusting on pagoda stone podium (上台面/下台/踏跺)
                up_flat = M('MULTIPLY', M('SUBTRACT', up, 0.80), 4.0, True)
                broad_patch = M('MULTIPLY', M('SUBTRACT', g.noise(pos, 0.12, 4), 0.42), 2.1, True)
                edge_break = g.noise(pos, 0.55, 3)
                podium_snow = M('MULTIPLY', up_flat, M('MULTIPLY', broad_patch, M('ADD', 0.48, M('MULTIPLY', edge_break, 0.52))))
                snow_amt = M('MULTIPLY', podium_snow, g.lerp(wave, 0.62, 0.38))
                color = g.mix(snow_amt, color, rgba('e4ecf5'), label='Podium winter snow patches')
                roughness = g.lerp(snow_amt, roughness, 0.84)
            frost_cover = M('MULTIPLY', frost, mask)
            if kind == 'clay' or is_iron or key in ('bronze', 'copper'):
                crystal_mask = frost_cover
            frost_amt = M('MULTIPLY', frost_cover, 0.26)
            color = g.mix(frost_amt, color, snow)
            roughness = g.lerp(frost_amt, roughness, 0.86)
        color = g.mix(0.36, color, g.lerp(base['AO'], 0.26, 1.0), 'MULTIPLY', 'Baked occlusion')
        if hero or ((is_timber or is_ext_lacquer) and not asset):
            occ = g.node('AmbientOcclusion', 'Tight contacts')
            occ.samples = 5 if hero else 3
            g.inputs(occ, {'Distance': 0.090})
            # Deep Kyoto In'ei mortise/bracket crevice shadow (0.18 exterior, 0.24 darkroom hero D05).
            color = g.mix(
                0.54 if hero else 0.58,
                color,
                g.lerp(occ.outputs['AO'], 0.24 if hero else 0.18, 1.0),
                'MULTIPLY',
            )
        elif not indoor and kind == 'stone' and not asset and key != 'mountain':
            st_occ = g.node('AmbientOcclusion', 'Stone podium relief AO')
            st_occ.samples = 3
            g.inputs(st_occ, {'Distance': 0.26})
            color = g.mix(0.42, color, g.lerp(st_occ.outputs['AO'], 0.28, 1.0), 'MULTIPLY')
        mapped = g.inputs(
            g.node('NormalMap'), {'Color': norm, 'Strength': 0.38 if micro else 0.68}
        ).outputs[0]
        if hero:
            bevel = g.node('Bevel', 'Worn elm edge')
            bevel.samples = 4
            mapped = g.inputs(bevel, {'Normal': mapped, 'Radius': 0.0032}).outputs['Normal']
        if key == 'ice':
            g.inputs(bs, {'IOR': 1.31, 'Transmission Weight': 0.66})
        if crystal_mask is not None:
            # Sparse, fixed world-space facets. Only the surface lobes follow winter and view.
            facets = M('MULTIPLY', M('SUBTRACT', g.noise(pos, 180.0, 1), 0.63), 6.0, True)
            layer = g.inputs(g.node('LayerWeight', 'Grazing frost'), {'Blend': 0.5, 'Normal': mapped})
            grazing = layer.outputs['Facing']
            glint = M('MULTIPLY', M('MULTIPLY', crystal_mask, facets), M('MULTIPLY', grazing, grazing))
            roughness = g.lerp(M('MULTIPLY', glint, 0.42), roughness, 0.22)
            coat_w = g.lerp(glint, coat_w, 0.18)
            coat_r = g.lerp(glint, coat_r, 0.16)
        if crystal_mask is not None or coat_w > 0.0:
            g.opt_inputs(
                bs,
                {'Coat Weight': coat_w, 'Coat Roughness': coat_r},
                (('Coat Weight', 'Clearcoat'), ('Coat Roughness', 'Clearcoat Roughness')),
            )
        if key == 'windowGlow':
            # Warm 2200K oiled-paper Shanxi lattice windows: strictly 0.0 during daytime (F0001..F1392),
            # ramping smoothly to warm candle-amber dusk glow with mulberry-paper grain & 0.28m FRACT mullion grid (窗棂格栅)!
            # All 300 compounds keep low hearth light. Phase varies per instance.
            clock = g.control('Wick time', [(1, 0), (1392, 0), (LAST, 39.0)])
            phase = M('ADD', clock, M('MULTIPLY', rand, 23.0))
            flicker = M('ADD', 1.0, M('MULTIPLY', 0.055, M('SINE', phase)))
            lit_house = M('MULTIPLY', flicker, g.lerp(M('GREATER_THAN', rand, 0.32), 0.24, 1.0))
            per_house = M('ADD', 0.54, M('MULTIPLY', rand, 0.88))
            dusk_power = g.control(
                'Town window twilight',
                [(1, 0.0), (1392, 0.0), (1490, 3.4), (1620, 9.2), (1680, 11.5), (1800, 12.0)],
            )
            # uv is baked in physical metres / 2.0 along window width & height; 2.0 / 0.28m = 7.142857 repeats per 2m
            sep_win = g.inputs(g.node('SeparateXYZ'), {0: uv})
            fu = M('FRACT', M('MULTIPLY', sep_win.outputs['X'], 2.0 / 0.28))
            fv = M('FRACT', M('MULTIPLY', sep_win.outputs['Y'], 2.0 / 0.28))
            pane_u = M('MULTIPLY', M('SUBTRACT', 0.44, M('ABSOLUTE', M('SUBTRACT', fu, 0.5))), 35.0, True)
            pane_v = M('MULTIPLY', M('SUBTRACT', 0.44, M('ABSOLUTE', M('SUBTRACT', fv, 0.5))), 35.0, True)
            mullion_grid = M('MULTIPLY', pane_u, pane_v)
            paper_grain = M(
                'ADD',
                0.76,
                M('MULTIPLY', g.noise(g.vec('MULTIPLY', uv, (14.0, 14.0, 1.0)), 3.0, 3), 0.34),
            )
            color = g.mix(M('SUBTRACT', 1.0, mullion_grid), color, rgba('160e09'), label='Shanxi window mullions')
            emit_raw = M('MULTIPLY', M('MULTIPLY', lit_house, per_house), dusk_power)
            emit_str = M('MULTIPLY', M('MULTIPLY', emit_raw, paper_grain), g.lerp(mullion_grid, 0.02, 1.0))
            g.inputs(bs, {'Emission Color': (1.0, 0.42, 0.09, 1.0), 'Emission Strength': emit_str})
        elif key == 'lanternGlow':
            # Glowing crimson temple gate palace lanterns (very dim in midday, warm in dawn, jewel-like in dusk!)
            l_power = g.control(
                'Temple lantern twilight',
                [(1, 5.2), (120, 3.8), (240, 0.12), (1392, 0.12), (1500, 9.5), (1680, 22.0), (1720, 24.0), (1800, 24.0)],
            )
            g.inputs(bs, {'Emission Color': (1.0, 0.30, 0.055, 1.0), 'Emission Strength': l_power})
        g.inputs(bs, {'Base Color': color, 'Roughness': roughness, 'Metallic': metal, 'Normal': mapped})
        dis = g.node('Displacement', 'Object-space metre relief')
        dis.space = 'OBJECT'
        g.inputs(dis, {'Height': height, 'Midlevel': 0.5, 'Scale': relief})
        set_relief(mat, true)
        g.inputs(out, {'Displacement': dis.outputs['Displacement']})
    final = bs.outputs[0]
    # Keep solid snow blankets intact throughout the entire winter snowscape! Only icicles melt in golden sunbreak.
    if key == 'ice':
        final = g.inputs(
            g.node('MixShader'), {0: wave, 1: final, 2: g.node('BsdfTransparent').outputs[0]}
        ).outputs[0]
    if cut:
        final = g.section(final, pos, cut)
    g.inputs(out, {'Surface': final})
    return mat


def _carved_lacquer(g, bs, color, roughness, metal, relief, normal):
    # Read the angle on the carving itself. Keep the scanned pigment and metal intact.
    M = g.math
    layer = g.inputs(g.node('LayerWeight', 'Carved gilt edges'), {'Blend': 0.5})
    if normal is not None:
        g.inputs(layer, {'Normal': normal})
        g.inputs(bs, {'Normal': normal})
    grazing = layer.outputs['Facing']
    raised = M('MULTIPLY', M('SUBTRACT', relief, 0.38), 2.0, True)
    edge = M('MULTIPLY', raised, grazing)
    board = M('MULTIPLY', M('SUBTRACT', 1.0, raised), M('SUBTRACT', 1.0, grazing))
    matte = g.lerp(board, roughness, M('MAXIMUM', roughness, 0.72))
    polish = g.lerp(M('MULTIPLY', edge, 0.72), matte, 0.24)
    g.inputs(bs, {'Base Color': color, 'Roughness': polish, 'Metallic': metal})
    g.opt_inputs(
        bs,
        {'Coat Weight': g.lerp(edge, 0.085, 0.28), 'Coat Roughness': g.lerp(edge, 0.42, 0.23)},
        (('Coat Weight', 'Clearcoat'), ('Coat Roughness', 'Clearcoat Roughness')),
    )


def sky_hotspot(image):
    """Measure the radiance centroid of the bright sky lobe in linear EXR pixels.

    Blender's panorama longitude increases to the left, V rises from the nadir.
    Circular longitude statistics keep the seam out of the calculation.
    """
    import numpy as np

    w, h = image.size
    pixels = np.empty(len(image.pixels), dtype=np.float32)
    image.pixels.foreach_get(pixels)
    sky = pixels.reshape(h, w, -1)[h // 2 :, :, :3]
    lum = sky @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    weights = np.maximum(lum - np.percentile(lum, 99.97), 0)
    if weights.sum() < 1.0e-8:
        y, x = np.unravel_index(int(lum.argmax()), lum.shape)
        return pi - 2 * pi * (x + 0.5) / w, pi * ((y + h // 2 + 0.5) / h - 0.5)
    theta = pi - 2 * pi * (np.arange(w) + 0.5) / w
    l = weights.sum(axis=0)
    az = atan2(float(np.dot(l, np.sin(theta))), float(np.dot(l, np.cos(theta))))
    alt = float(
        np.average(
            pi * ((np.arange(weights.shape[0]) + h // 2 + 0.5) / h - 0.5), weights=weights.sum(axis=1)
        )
    )
    return az, alt


def winter_dome(g, vec, solar_cos, day, dusk, z, hdri):
    """Two flat cloud decks at infinity, evaluated on exterior camera rays only."""
    m = g.math

    def band(x, low, high):
        return m('MULTIPLY', m('SUBTRACT', x, low), 1.0 / (high - low), True)

    # The denominator floor bounds texture frequency on the mountain skyline.
    direction = g.inputs(g.node('SeparateXYZ'), {0: vec})
    h = m('MAXIMUM', z, 0.06)
    u = m('DIVIDE', direction.outputs['X'], h)
    v = m('DIVIDE', direction.outputs['Y'], h)
    drift = g.control('Westerly cloud advection', [(1, 0), (684, 0.37), (1392, 0.72), (LAST, 0.98)])

    def deck(x, y, level, speed):
        along = m('SUBTRACT', m('MULTIPLY', u, x), m('MULTIPLY', drift, speed))
        across = m('ADD', m('MULTIPLY', v, y), m('MULTIPLY', u, 0.13))
        return g.inputs(g.node('CombineXYZ'), {0: along, 1: across, 2: level}).outputs[0]

    low = deck(0.31, 0.92, 5.1, 1.0)
    high = deck(0.18, 1.68, 18.7, 0.41)
    body = g.noise(low, 0.86, 4)
    veil = band(g.noise(high, 1.65, 2), 0.44, 0.66)
    cover = band(body, 0.405, 0.595)
    edge = m('MULTIPLY', m('MULTIPLY', cover, m('SUBTRACT', 1, cover)), 4.0)
    altitude = m('POWER', band(z, 0.0, 0.69), 0.65)
    horizon = m('POWER', m('SUBTRACT', 1.0, band(z, 0, 0.34)), 2.2)
    sunward = m('MAXIMUM', solar_cos, 0.0)
    forward = m('POWER', sunward, 12.0)
    corona = m('POWER', sunward, 190.0)
    # Amber extends along the horizon even looking north, away from the key.
    daylight = g.mix(altitude, g.mix(day, rgba('e2e7ed'), rgba('f7dfc1')), rgba('254568'))
    night = g.mix(horizon, rgba('202b56'), (1.17, 0.30, 0.068, 1.0))
    sky = g.mix(dusk, daylight, night)
    silk = g.mix(dusk, (1.36, 1.40, 1.50, 1.0), rgba('88768e'))
    sky = g.mix(m('MULTIPLY', veil, 0.42), sky, silk, label='Sheared cirrus')
    bank_day = g.mix(band(body, 0.48, 0.70), rgba('a6b8c8'), rgba('415573'))
    bank_dusk = g.mix(horizon, rgba('101735'), rgba('a24f37'))
    cloud = g.mix(cover, sky, g.mix(dusk, bank_day, bank_dusk), label='Winter stratocumulus')
    glint = m('MULTIPLY', edge, g.lerp(forward, g.lerp(dusk, 0.19, 0.035), 1.0))
    silver = g.mix(dusk, (1.24, 1.09, 0.84, 1.0), (1.0, 0.43, 0.13, 1.0))
    cloud = g.mix(glint, cloud, silver, 'ADD', 'Sunlit cloud edge')
    cloud = g.mix(corona, cloud, (6.0, 4.2, 2.3, 1.0), 'ADD', 'Solar aureole')
    # Fade compressed detail before it aliases against the distant ridge.
    dome = g.mix(band(z, 0.005, 0.12), sky, cloud)
    return g.mix(band(z, 0.0, 0.045), hdri,
                 g.mix(g.lerp(dusk, 0.80, 0.92), hdri, dome), label='Hengshan horizon')


def environment(scene):
    import bpy

    scene.world = bpy.data.worlds.new('恒山 · 冬晓')
    g = Graph(scene.world)
    vec = g.node('TexCoord').outputs['Generated']
    # Sample the exact same solar path as the SUN. Use the inverse transform
    # since environment nodes transform lookup directions, not light sources.
    points = sorted(
        set([f for f, _ in WARM_KEYS] + [f for f, _ in DUSK_KEYS] + list(range(361, 505, 3)) + list(range(1393, 1730, 4)))
    )
    az = g.control('Inverse sun azimuth', [(f, -sun_angles(f)[0]) for f in points])
    alt = g.control('Sun altitude', [(f, sun_angles(f)[1]) for f in points])

    def rotate(v, axis, angle):
        n = g.node('VectorRotate')
        n.rotation_type = 'AXIS_ANGLE'
        g.inputs(n, {'Vector': v, 'Axis': axis, 'Angle': angle})
        return n.outputs['Vector']

    ground = rotate(vec, (0, 0, 1), az)

    def calibrated(key):
        path = CACHE / f'{key}_hdri.exr'
        tex = g.image(path if path.is_file() else path.with_suffix('.hdr'), None, sky=True)
        yaw, pitch = sky_hotspot(tex.image)
        print('HDRI_CALIBRATION', key, yaw, pitch, flush=True)
        v = rotate(ground, (0, 1, 0), g.math('SUBTRACT', alt, pitch))
        g.inputs(tex, {'Vector': rotate(v, (0, 0, 1), yaw)})
        return tex.outputs['Color']

    day = g.control('Warm daylight', WARM_KEYS)
    dusk = g.control('Winter dusk', DUSK_KEYS)
    sky = g.mix(day, calibrated('dawn'), calibrated('golden'))
    # Derive exterior coverage from the existing hold so Shots 6 and 7 keep their HDRI.
    indoor_dim = g.control(
        'Indoor world dim',
        [(1, 1.0), (684, 1.0), (685, 0.03), (1128, 0.03), (1129, 1.0), (1800, 1.0)],
    )
    exterior = g.math('DIVIDE', g.math('SUBTRACT', indoor_dim, 0.03), 0.97, True)
    dawn_tint = g.mix(exterior, rgba('5e8fd4'), rgba('638fca'))
    sunbreak_tint = g.mix(exterior, rgba('ffd494'), rgba('ffd49b'))
    day_tint = g.mix(day, dawn_tint, sunbreak_tint)
    z_sky = g.inputs(g.node('SeparateXYZ'), {0: vec}).outputs['Z']
    horizon_band = g.math('SUBTRACT', 1.0, g.math('MULTIPLY', g.math('MAXIMUM', z_sky, 0.0), 7.2, True), True)
    wsw_dot = g.vec('DOT_PRODUCT', vec, (-0.91, -0.41, 0.0))
    wsw_bias = g.math('ADD', 0.34, g.math('MULTIPLY', g.math('ADD', wsw_dot, 1.0), 0.33), True)
    horizon_ember = g.mix(wsw_bias, rgba('264473'), rgba('d4723c'))
    zenith = g.mix(exterior, rgba('102247'), rgba('112444'))
    twilight_tint = g.mix(g.math('POWER', horizon_band, 2.3), zenith, horizon_ember)
    final_tint = g.mix(dusk, day_tint, twilight_tint, label='Dawn to blue-hour twilight')
    cooled = g.mix(g.lerp(dusk, 0.58, 0.88), sky, final_tint, 'MULTIPLY')
    light = g.node('LightPath').outputs['Is Camera Ray']
    # Open shaded timber slightly while holding down the visible sky behind the snow.
    lit_str = g.math('MULTIPLY', g.lerp(dusk, g.lerp(day, 0.13, 0.21), 0.095), indoor_dim)
    lit_str = g.math('MULTIPLY', lit_str, g.lerp(exterior, 1.0, 1.06))
    cam_str = g.lerp(dusk, g.lerp(day, 0.54, 0.72), 0.24)
    cam_str = g.math('MULTIPLY', cam_str, g.lerp(exterior, 1.0, 0.94))
    # Rotating the ray by -azimuth gives dot(ray, sun) in the local XZ plane.
    solar_local = g.inputs(g.node('CombineXYZ'), {
        0: g.math('COSINE', alt), 2: g.math('SINE', alt),
    }).outputs[0]
    solar_cos = g.vec('DOT_PRODUCT', ground, solar_local)
    vista = winter_dome(g, vec, solar_cos, day, dusk, z_sky, cooled)
    physical = g.inputs(g.node('Background', 'Calibrated HDRI'), {
        'Color': cooled, 'Strength': g.lerp(light, lit_str, cam_str),
    })
    camera = g.inputs(g.node('Background', 'Winter dome'), {'Color': vista, 'Strength': cam_str})
    branch = g.inputs(g.node('MixShader'), {
        0: g.math('MULTIPLY', light, exterior), 1: physical.outputs[0], 2: camera.outputs[0],
    })
    g.inputs(g.node('OutputWorld'), {'Surface': branch.outputs[0]})
