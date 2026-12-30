"""Build a Cycles scene from Python solids. Never import bpy on the modelling host."""

import json
from math import cos, radians, sin, tau
from random import Random

from src.geometry_kernel import model
from src.geometry_kernel.core import box, lathe, sphere
from src.geometry_kernel.section import GROUPS, caps

from . import materials_cc0 as materials
from .cinematography import (
    ACTS,
    DUSK_KEYS,
    FPS,
    IGNITIONS,
    LAST,
    LOCKS,
    ORIGIN,
    SEATS,
    STAGE_Z,
    TITLE_KEYS,
    WARM_KEYS,
    ZERO_MB_FRAMES,
    bell_angle,
    cyclorama,
    flight,
    gate,
    local,
    sun_vector,
    timeline,
    travel,
    value,
)


def optix():
    import os

    import bpy

    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'OPTIX'
    if hasattr(prefs, 'refresh_devices'):
        prefs.refresh_devices()
    else:
        prefs.get_devices()
    active = []
    # Prefer RTX PRO 6000 (G4), otherwise enable all visible OptiX NVIDIA GPUs (e.g. Kaggle Tesla T4).
    # Honors CUDA_VISIBLE_DEVICES automatically; CPU fallback remains strictly disabled.
    optix_gpus = [d for d in prefs.devices if d.type == 'OPTIX']
    pro6000 = [d for d in optix_gpus if 'PRO 6000' in d.name.upper()]
    chosen = pro6000 if pro6000 else optix_gpus
    for device in prefs.devices:
        device.use = device in chosen
        if device.use:
            active.append(device.name)
    if not active:
        raise RuntimeError('No OptiX GPU device found. CPU fallback disabled.')
    print('Verified OptiX devices', active, 'CUDA_VISIBLE_DEVICES=', os.getenv('CUDA_VISIBLE_DEVICES'), flush=True)
    return active


def configure(scene, size, samples):
    import os
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'GPU'
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.020 if samples >= 28 else 0.04
    tex_lim = os.getenv('YINGXIAN_TEX_LIMIT', '').strip()
    if tex_lim:
        try:
            scene.render.use_simplify = True
            if hasattr(scene.cycles, 'texture_limit_render'):
                scene.cycles.texture_limit_render = tex_lim
        except Exception as exc:
            print('Note: texture_limit_render skipped:', exc, flush=True)
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = 'OPENIMAGEDENOISE'
    scene.cycles.caustics_reflective = False
    scene.cycles.caustics_refractive = False
    scene.cycles.sample_clamp_indirect = 8.0
    scene.cycles.blur_glossy = 0.45
    scene.cycles.max_bounces = 8
    scene.cycles.diffuse_bounces = 4
    scene.cycles.glossy_bounces = 3
    scene.cycles.transparent_max_bounces = 220
    scene.cycles.volume_bounces = 0
    scene.render.use_persistent_data = True
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.resolution_percentage = 100
    scene.render.fps = FPS
    scene.frame_start, scene.frame_end = 1, LAST
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.image_settings.color_depth = '8'
    scene.render.dither_intensity = 1.0  # Dither the final 8-bit sky and lens gradients.
    scene.render.image_settings.compression = 26
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.render.film_transparent = False
    scene.render.use_file_extension = True
    scene.render.use_compositing = True
    import bpy

    if hasattr(scene, 'compositing_node_group'):
        tree = bpy.data.node_groups.new('Documentary output', 'CompositorNodeTree')
        scene.compositing_node_group = tree
        tree.interface.new_socket(name='Image', in_out='OUTPUT', socket_type='NodeSocketColor')
        out = tree.nodes.new('NodeGroupOutput')
    else:
        scene.use_nodes = True
        tree = scene.node_tree
        tree.nodes.clear()
        out = tree.nodes.new('CompositorNodeComposite')
    source = tree.nodes.new('CompositorNodeRLayers')
    source.location = (-620, 0)
    out.location = (520, 0)
    current = source.outputs['Image']
    tree.links.new(current, out.inputs['Image'])

    # Stage 1: Filmic Split-Tone Color Grade (Prussian-cool shadows / rich midtones / antique-gold highlights)
    try:
        cb = tree.nodes.new('CompositorNodeColorBalance')
        cb.location = (-360, 0)

        def _color_input(name):
            # Blender can expose scalar and color controls with the same display name.
            return next((s for s in cb.inputs if s.name == name and s.type in ('RGBA', 'VECTOR')), None)

        def _assign_vec(name, rgb):
            socket = _color_input(name)
            obj, prop = (socket, 'default_value') if socket is not None else (cb, name.lower())
            setattr(obj, prop, (*rgb, 1.0) if len(getattr(obj, prop)) == 4 else rgb)

        lift = _color_input('Lift')
        has_lgg = hasattr(cb, 'lift') or (lift is not None and abs(lift.default_value[0] - 1.0) < 0.1)
        method = 'LIFT_GAMMA_GAIN' if has_lgg else 'OFFSET_POWER_SLOPE'
        if hasattr(cb, 'correction_method'):
            cb.correction_method = method
        elif 'Type' in cb.inputs:
            try:
                cb.inputs['Type'].default_value = 'Lift/Gamma/Gain' if has_lgg else 'Offset/Power/Slope (ASC-CDL)'
            except (TypeError, ValueError):
                cb.inputs['Type'].default_value = method

        # Split around the midtones without adding a pedestal or clipping the toe in D05.
        gamma = (0.991, 1.000, 1.009)
        gain = (1.032, 1.008, 0.968)
        if has_lgg:
            _assign_vec('Lift', (1.0, 1.0, 1.0))
            _assign_vec('Gamma', gamma)
            _assign_vec('Gain', gain)
        else:
            _assign_vec('Offset', (0.0, 0.0, 0.0))
            _assign_vec('Power', tuple(1.0 / c for c in gamma))
            _assign_vec('Slope', gain)
        cb_in = cb.inputs.get('Image')
        cb_out = cb.outputs.get('Image') or cb.outputs[0]
        if cb_in is not None:
            tree.links.new(current, cb_in)
            current = cb_out
            tree.links.new(current, out.inputs['Image'])
    except Exception as exc:
        print('Note: CompositorNodeColorBalance skipped:', exc, flush=True)
        if 'cb' in locals():
            try:
                tree.nodes.remove(cb)
            except Exception:
                pass

    # Stage 2: Warm Cinema Halation (`FOG_GLOW` on lanterns, butter lamps, sunbeams & golden rims)
    try:
        glare = tree.nodes.new('CompositorNodeGlare')
        glare.location = (-80, 0)
        if hasattr(glare, 'glare_type'):
            glare.glare_type = 'FOG_GLOW'
        elif 'Type' in glare.inputs:
            try:
                glare.inputs['Type'].default_value = 'Fog Glow'
            except Exception:
                glare.inputs['Type'].default_value = 'FOG_GLOW'
        if hasattr(glare, 'quality'):
            glare.quality = 'HIGH'
        elif 'Quality' in glare.inputs:
            try:
                glare.inputs['Quality'].default_value = 'High'
            except (TypeError, ValueError):
                glare.inputs['Quality'].default_value = 'HIGH'
        threshold, strength = 1.20, 0.19
        if hasattr(glare, 'threshold'):
            glare.threshold = threshold
        if 'Threshold' in glare.inputs:
            glare.inputs['Threshold'].default_value = threshold
        if 'Smoothness' in glare.inputs:
            glare.inputs['Smoothness'].default_value = 0.06
        if 'Strength' in glare.inputs:
            glare.inputs['Strength'].default_value = strength
        elif hasattr(glare, 'mix'):
            glare.mix = strength - 1.0
        elif 'Mix' in glare.inputs:
            glare.inputs['Mix'].default_value = strength - 1.0
        if hasattr(glare, 'size'):
            glare.size = 7
        elif 'Size' in glare.inputs:
            try:
                glare.inputs['Size'].default_value = 0.45
            except Exception:
                pass
        img_in = glare.inputs.get('Image') or glare.inputs[0]
        img_out = glare.outputs.get('Image') or glare.outputs[0]
        tree.links.new(current, img_in)
        current = img_out
        tree.links.new(current, out.inputs['Image'])
    except Exception as exc:
        print('Note: CompositorNodeGlare skipped:', exc, flush=True)
        if 'glare' in locals():
            try:
                tree.nodes.remove(glare)
            except Exception:
                pass

    # Stage 3: Optical falloff in display-pixel distance, normalized to the half-diagonal.
    try:
        import numpy as np

        w_px, h_px = size
        x = (np.arange(w_px, dtype=np.float32) - (w_px - 1) * 0.5) * scene.render.pixel_aspect_x
        y = (np.arange(h_px, dtype=np.float32) - (h_px - 1) * 0.5) * scene.render.pixel_aspect_y
        radius = np.hypot(y[:, None], x)
        radius /= max(float(radius[0, 0]), 1.0e-6)
        # tan(theta) starts at zero at 65% field. cos^4(theta) = (1 + tan^2(theta))^-2.
        radius -= 0.65
        np.maximum(radius, 0.0, out=radius)
        radius *= (0.895 ** -0.5 - 1.0) ** 0.5 / 0.35
        np.square(radius, out=radius)
        radius += 1.0
        np.power(radius, -2.0, out=radius)
        field = np.ones((h_px, w_px, 4), dtype=np.float32)
        field[:, :, :3] = radius[:, :, None]
        del radius
        vig_img = bpy.data.images.new('Cinema lens transmission', w_px, h_px, alpha=True, float_buffer=True)
        vig_img.colorspace_settings.name = 'Non-Color'
        vig_img.pixels.foreach_set(field.ravel())
        vig_img.update()
        vig_img.pack()
        im_node = tree.nodes.new('CompositorNodeImage')
        im_node.location = (-80, -320)
        im_node.image = vig_img
        if bpy.app.version >= (5, 0, 0):
            mul = tree.nodes.new('ShaderNodeMix')
            mul.data_type = 'RGBA'
            in_a, in_b, out_c = mul.inputs[6], mul.inputs[7], mul.outputs[2]
        else:
            mul = tree.nodes.new('CompositorNodeMixRGB')
            in_a, in_b, out_c = mul.inputs[1], mul.inputs[2], mul.outputs[0]
        mul.location = (220, 0)
        mul.blend_type = 'MULTIPLY'
        mul.inputs[0].default_value = 1.0
        tree.links.new(current, in_a)
        tree.links.new(im_node.outputs['Image'], in_b)
        current = out_c
        tree.links.new(current, out.inputs['Image'])
    except Exception as exc:
        print('Note: Optical vignette skipped:', exc, flush=True)


def group(name, parent=None):
    import bpy

    c = bpy.data.collections.new(name)
    if parent is not None:
        parent.children.link(c)
    return c


def link(collection, name, data=None):
    import bpy

    o = bpy.data.objects.new(name, data)
    collection.objects.link(o)
    return o


def mesh_data(name, mesh, material, sign=False, organic=False, instance=None):
    import bpy

    m = bpy.data.meshes.new(name)
    points, coords = materials.vertices_and_uv(instance) if instance else (mesh.vertices, None)
    m.from_pydata(points, [], mesh.faces)
    m.update()
    m.materials.append(material)
    if not sign:
        m.polygons.foreach_set('use_smooth', [True] * len(m.polygons))
        if not organic and hasattr(m, 'set_sharp_from_angle'):
            m.set_sharp_from_angle(angle=radians(42))
    if coords is None:
        return m
    uv = m.uv_layers.new(name='Timber UV')
    if hasattr(uv, 'uv'):
        uv.uv.foreach_set('vector', coords)
    else:
        uv.data.foreach_set('uv', coords)
    return m


def key(obj, attr, frame, value):
    setattr(obj, attr, value)
    obj.keyframe_insert(data_path=attr, frame=frame)


def shutter_at(frame):
    return 0.0 if frame in ZERO_MB_FRAMES else 0.35


def cut_safe_shutter(scene, depsgraph=None):
    # Pure random access. Never infer a boundary from the previously rendered frame.
    if scene.get('yingxian_shutter'):
        scene.render.motion_blur_shutter = shutter_at(scene.frame_current)


def install_shutter(scene):
    import bpy

    scene.render.use_motion_blur = True
    for owner in (scene.render, scene.cycles):
        if hasattr(owner, 'motion_blur_position'):
            owner.motion_blur_position = 'CENTER'
    scene['yingxian_shutter'] = True
    path = 'render.motion_blur_shutter'
    for f in range(1, LAST + 1):
        scene.render.motion_blur_shutter = shutter_at(f)
        scene.keyframe_insert(data_path=path, frame=f)
    # Blender 5 uses layered actions. Operate only on the scene's own slot.
    ad = scene.animation_data
    curves = [curve for layer in ad.action.layers for strip in layer.strips
              if strip.type == 'KEYFRAME' for bag in strip.channelbags
              if bag.slot_handle == ad.action_slot.handle
              for curve in bag.fcurves if curve.data_path == path]
    (curve,) = curves
    assert len(curve.keyframe_points) == LAST
    for point in curve.keyframe_points:
        point.interpolation = 'CONSTANT'
    curve.update()
    handlers = bpy.app.handlers.frame_change_pre
    for fn in tuple(handlers):
        if getattr(fn, '__module__', None) == __name__ and getattr(fn, '__name__', None) == 'cut_safe_shutter':
            handlers.remove(fn)
    handlers.append(bpy.app.handlers.persistent(cut_safe_shutter))
    cut_safe_shutter(scene)


def place_camera(scene, c, keys, aspect):
    import bpy
    from mathutils import Vector

    cam = link(c, '35 mm gate', bpy.data.cameras.new('Optics'))
    scene.camera = cam
    cam.data.sensor_width = 36
    cam.data.sensor_height = 36
    cam.data.sensor_fit = 'VERTICAL' if aspect == '9x16' else 'HORIZONTAL'
    scene.render.pixel_aspect_x = scene.render.pixel_aspect_y = 1.0
    scene.render.use_border = False
    install_shutter(scene)
    cam.data.clip_start = 0.001
    cam.data.clip_end = 3100
    cam.rotation_mode = 'QUATERNION'
    focus = link(c, 'Rack · focus pull')
    focus.empty_display_size = 0.06
    cam.data.dof.use_dof = True
    cam.data.dof.focus_object = focus
    previous = None
    for k in keys:
        q = (Vector(k.aim) - Vector(k.eye)).to_track_quat('-Z', 'Y')
        if previous is not None and q.dot(previous) < 0:
            q.negate()
        previous = q.copy()
        key(cam, 'location', k.frame, k.eye)
        key(cam, 'rotation_quaternion', k.frame, q)
        key(focus, 'location', k.frame, k.focus)
        key(cam.data, 'lens', k.frame, k.lens)
        key(cam.data.dof, 'aperture_fstop', k.frame, k.aperture if not k.title else 22.0)
    return cam


def light(c, name, kind, p, target, energy, color, size):
    import bpy
    from mathutils import Vector

    data = bpy.data.lights.new(name, kind)
    data.energy = energy
    data.color = color
    if kind == 'SUN':
        data.angle = size
    elif kind == 'AREA':
        data.shape = 'DISK'
        data.size = size
    else:
        data.shadow_soft_size = size
    obj = link(c, name, data)
    obj.location = p
    obj.rotation_euler = (Vector(target) - Vector(p)).to_track_quat('-Z', 'Y').to_euler()
    return obj


def visible_during(o, first, last):
    if first > 1:
        key(o, 'hide_render', 1, True)
    key(o, 'hide_render', first, False)
    if last < LAST:
        key(o, 'hide_render', last + 1, True)


def emission(name, color, power):
    import bpy

    mat = bpy.data.materials.new(name)
    graph = materials.Graph(mat)
    lamp = graph.inputs(graph.node('Emission'), {'Color': color, 'Strength': power})
    graph.inputs(graph.node('OutputMaterial'), {'Surface': lamp.outputs[0]})
    return mat


def air(
    c,
    name,
    p,
    scale,
    strength,
    tint,
    anisotropy,
    *,
    ribbon=False,
    smoke_plume=False,
    spindrift=False,
    drift=0.0,
):
    """Use scattering volumes, including rising helical incense, eave spindrift & hearth-lit chimney plumes."""
    import bpy

    mat = bpy.data.materials.new(name)
    g = materials.Graph(mat)
    M = g.math
    v = g.node('TexCoord').outputs['Generated']
    xyz = g.inputs(g.node('SeparateXYZ'), {0: v})
    z = xyz.outputs['Z']
    warm = g.control('Clearing air', WARM_KEYS)
    vol_shader = None
    if ribbon:
        # Mandorla-like curls travel up an elongated domain without moving
        # the base off the incense burner. A second filament is out of phase.
        t = g.control('Curl travel', [(1, 0.0), (889, 0.0), (1129, 18.0), (LAST, 18.0)])
        turn = M('SUBTRACT', M('ADD', M('MULTIPLY', z, 16.0), drift), t)
        bend = M('SINE', M('ADD', M('MULTIPLY', t, 0.65), M('MULTIPLY', z, 7.4)))
        swirl = M('MULTIPLY', z, M('ADD', 0.23, M('MULTIPLY', 0.066, bend)))
        x = M('ADD', 0.5, M('MULTIPLY', swirl, M('SINE', turn)))
        y = M('ADD', 0.5, M('MULTIPLY', swirl, M('COSINE', turn)))
        mid = g.inputs(g.node('CombineXYZ'), {0: x, 1: y, 2: z}).outputs[0]
        off = g.inputs(g.node('CombineXYZ'), {2: M('MULTIPLY', t, 0.077)}).outputs[0]
        turbulence = g.noise(g.vec('SUBTRACT', v, off), 5.6)
        d = g.vec('DISTANCE', v, mid)
        width = M('ADD', 0.022, M('MULTIPLY', z, 0.152))
        w = M('SUBTRACT', 1.0, M('DIVIDE', d, width), True)
        fade = M('MULTIPLY', w, M('SUBTRACT', 1.0, z))
        density = M('MULTIPLY', M('MULTIPLY', fade, turbulence), strength)
    elif name == 'Air of the nave':
        # Turbulent curling temple-incense density feeding a Dual-Lobe Mie Phase Function
        # with vertical stratification tapering above z_gen=0.58 so Buddha face stays 100% crisp & clear!
        pos_w = g.node('NewGeometry').outputs['Position']
        t_rise = g.control('Nave incense rise', [(1, 0.0), (889, 0.0), (1128, 1.45), (LAST, 1.45)])
        p_scaled = g.vec('MULTIPLY', pos_w, (0.38, 0.38, 0.52))
        p_shift = g.vec('SUBTRACT', p_scaled, g.inputs(g.node('CombineXYZ'), {2: t_rise}).outputs[0])
        n_turb = g.noise(p_shift, 1.0, 4)
        z_fade = M('SUBTRACT', 1.0, M('MULTIPLY', M('SUBTRACT', z, 0.58), 2.5, True), True)
        raw_dens = M('MULTIPLY', strength, M('ADD', 0.42, M('MULTIPLY', 0.88, n_turb)))
        density = M('MULTIPLY', raw_dens, z_fade)
        lobe_back = g.inputs(
            g.node('VolumeScatter', 'Mie back lobe'),
            {'Density': density, 'Color': (1.0, 0.86, 0.62, 1.0), 'Anisotropy': -0.26},
        )
        lobe_fwd = g.inputs(
            g.node('VolumeScatter', 'Mie forward lobe'),
            {'Density': density, 'Color': (1.0, 0.90, 0.72, 1.0), 'Anisotropy': 0.36},
        )
        vol_shader = g.inputs(
            g.node('MixShader'), {0: 0.68, 1: lobe_back.outputs[0], 2: lobe_fwd.outputs[0]}
        ).outputs[0]
    elif smoke_plume:
        # Continuously rising wind-bent lazy curling winter woodsmoke / courtyard incense plume:
        # VolumeScatter + VolumeEmission (warm 2200K hearth-lit amber base z < 0.24 blending into
        # luminous silver-blue twilight sky scatter z >= 0.24 so plumes read naturally with volume_bounces=0!).
        dusk = g.control('Plume dusk', DUSK_KEYS)
        t = g.control('Plume rise', [(1, 0.0), (LAST, 28.0)])
        x_c = M('ADD', 0.16, M('MULTIPLY', M('POWER', z, 0.82), 0.68))
        y_c = M('ADD', 0.50, M('MULTIPLY', M('MULTIPLY', z, 0.14), M('SINE', M('ADD', M('MULTIPLY', z, 8.0), drift))))
        mid = g.inputs(g.node('CombineXYZ'), {0: x_c, 1: y_c, 2: z}).outputs[0]
        off = g.inputs(g.node('CombineXYZ'), {2: M('MULTIPLY', t, 0.14)}).outputs[0]
        turb = M('ADD', 0.35, M('MULTIPLY', 0.90, g.noise(g.vec('SUBTRACT', v, off), 4.2, 4)))
        d = g.vec('DISTANCE', v, mid)
        width = M('ADD', 0.085, M('MULTIPLY', z, 0.35))
        w = M('SUBTRACT', 1.0, M('DIVIDE', d, width), True)
        env = M('MULTIPLY', M('MULTIPLY', w, w), M('SUBTRACT', 1.0, M('POWER', z, 1.4), True))
        env_turb = M('MULTIPLY', M('MULTIPLY', env, turb), strength)
        density = M('MULTIPLY', 0.72, env_turb)
        hearth_zone = M('SUBTRACT', 1.0, M('DIVIDE', z, 0.24), True)
        upper_zone = M('SUBTRACT', 1.0, hearth_zone, True)
        hearth_str = M('MULTIPLY', hearth_zone, M('MULTIPLY', 0.055, M('MULTIPLY', env_turb, dusk)))
        upper_str = M(
            'MULTIPLY', upper_zone, M('MULTIPLY', 0.018, M('MULTIPLY', env_turb, g.lerp(dusk, 0.6, 1.0)))
        )
        em_str = M('ADD', hearth_str, upper_str)
        sky_smoke = g.mix(dusk, (0.86, 0.91, 0.98, 1.0), (0.56, 0.72, 0.98, 1.0))
        hearth_mix = M('DIVIDE', hearth_str, M('ADD', em_str, 1.0e-5), True)
        em_col = g.mix(hearth_mix, sky_smoke, (1.0, 0.42, 0.10, 1.0))
        sc_node = g.inputs(
            g.node('VolumeScatter'), {'Density': density, 'Color': tint, 'Anisotropy': anisotropy}
        )
        em_node = g.inputs(g.node('Emission'), {'Color': em_col, 'Strength': em_str})
        vol_shader = g.inputs(g.node('AddShader'), {0: sc_node.outputs[0], 1: em_node.outputs[0]}).outputs[0]
    elif spindrift:
        # Windblown snow spindrift wisps trailing eastward off upturned pagoda eave corners (Shots 1, 2, 14, 15).
        dusk = g.control('Spindrift dusk', DUSK_KEYS)
        t_w = g.control('Spindrift gust', [(1, 0.0), (LAST, 64.0)])
        x = xyz.outputs['X']
        z_c = M('SUBTRACT', 0.62, M('MULTIPLY', M('POWER', x, 1.35), 0.34))
        y_c = M('ADD', 0.50, M('MULTIPLY', M('MULTIPLY', x, 0.10), M('SINE', M('ADD', M('MULTIPLY', x, 7.0), drift))))
        mid = g.inputs(g.node('CombineXYZ'), {0: x, 1: y_c, 2: z_c}).outputs[0]
        off = g.inputs(
            g.node('CombineXYZ'), {0: M('MULTIPLY', t_w, 0.22), 2: M('MULTIPLY', t_w, -0.04)}
        ).outputs[0]
        turb = g.noise(g.vec('SUBTRACT', v, off), 5.8, 4)
        d = g.vec('DISTANCE', v, mid)
        width = M('ADD', 0.06, M('MULTIPLY', x, 0.32))
        w = M('SUBTRACT', 1.0, M('DIVIDE', d, width), True)
        head_fade = M('MULTIPLY', x, 8.0, True)
        tail_fade = M('SUBTRACT', 1.0, M('POWER', x, 1.25), True)
        env = M('MULTIPLY', M('MULTIPLY', w, w), M('MULTIPLY', head_fade, tail_fade))
        wispy = M('MULTIPLY', M('SUBTRACT', turb, 0.26), 1.6, True)
        density = M('MULTIPLY', M('MULTIPLY', env, wispy), strength)
        sc_node = g.inputs(
            g.node('VolumeScatter'), {'Density': density, 'Color': tint, 'Anisotropy': anisotropy}
        )
        em_col = g.mix(dusk, (0.92, 0.96, 1.0, 1.0), (0.55, 0.70, 0.98, 1.0))
        em_node = g.inputs(
            g.node('Emission'), {'Color': em_col, 'Strength': M('MULTIPLY', density, g.lerp(dusk, 0.055, 0.024))}
        )
        vol_shader = g.inputs(g.node('AddShader'), {0: sc_node.outputs[0], 1: em_node.outputs[0]}).outputs[0]
    elif name.startswith(('Courtyard drift', 'Section shaft', 'Sunbreak air', 'Joinery darkroom air')):
        # Zero density on all six faces. Wind translates the medium, not the box.
        d = g.vec('DISTANCE', v, (0.5, 0.5, 0.5))
        fall = M('SUBTRACT', 1.0, M('MULTIPLY', d, 2.0, True), True)
        if name.startswith('Courtyard drift'):
            t = g.control('Ground snow drift', [(1, 0.0), (LAST, 8.0)])
            offset = g.inputs(g.node('CombineXYZ'), {0: t}).outputs[0]
            wisps = g.vec('SUBTRACT', g.vec('MULTIPLY', v, (1.6, 4.6, 1.1)), offset)
            grain = M('MULTIPLY', M('SUBTRACT', g.noise(wisps, 2.4, 2), 0.39), 4.0, True)
            fall = M('MULTIPLY', fall, M('POWER', M('SUBTRACT', 1.0, z, True), 1.7))
            density = M('MULTIPLY', strength, M('MULTIPLY', fall, grain))
        else:
            turb = M('ADD', 0.68, M('MULTIPLY', 0.45, g.noise(v, 2.6, 2)))
            density = M('MULTIPLY', strength, M('MULTIPLY', fall, turb))
    elif name in ('Valley', 'Low valley mist'):
        t = g.control('Air drift', [(1, 0.0), (LAST, 0.178)])
        drift_v = g.inputs(g.node('CombineXYZ'), {0: t}).outputs[0]
        grain = g.noise(g.vec('ADD', v, drift_v), 5.3, 4)
        low = M('POWER', M('SUBTRACT', 1.0, z, True), 3.5 if name == 'Low valley mist' else 3)
        if name == 'Low valley mist':
            # Keep the veil at the mountain foot, thinning it faster above the roofs.
            pos_w = g.node('NewGeometry').outputs['Position']
            rad_w = g.vec('DISTANCE', pos_w, (0.0, 0.0, 0.0))
            outer = M('MULTIPLY', M('SUBTRACT', rad_w, 210.0), 1.0 / 230.0, True)
            veil = M('MULTIPLY', outer, M('MULTIPLY', low, M('ADD', 0.45, grain)))
            density = M('MULTIPLY', veil, g.lerp(warm, strength, strength * 0.58))
        else:
            density = M('MULTIPLY', M('MULTIPLY', low, M('ADD', 0.43, grain)), g.lerp(warm, strength, 0.00072))
    elif name == 'Thaw vapour':
        t = g.control(
            'Sublimation', [(1, 0.0), (360, 0.0), (405, 0.16), (441, 0.39), (487, 0.0), (LAST, 0.0)]
        )
        d = g.vec('DISTANCE', v, (0.5, 0.5, 0.5))
        density = M('MULTIPLY', t, M('MULTIPLY', M('SUBTRACT', 0.5, d, True), g.noise(v, 9.0)))
    else:
        density = strength
    if vol_shader is None:
        vol_shader = g.inputs(
            g.node('VolumeScatter'), {'Density': density, 'Color': tint, 'Anisotropy': anisotropy}
        ).outputs[0]
    g.inputs(g.node('OutputMaterial'), {'Volume': vol_shader})
    ob = link(c, name, mesh_data(name, box(2, 2, 2), mat))
    ob.location = p
    ob.scale = scale
    # Do not march across a kilometre of valley at the incense step size.
    if hasattr(mat, 'cycles') and hasattr(mat.cycles, 'volume_step_rate'):
        if name in ('Valley', 'Low valley mist'):
            mat.cycles.volume_step_rate = 6.0
        elif name.startswith(('Courtyard drift', 'Sunbreak air')):
            mat.cycles.volume_step_rate = 2.5
    if ribbon and name.startswith('Incense ribbon'):
        visible_during(ob, 889, 1128)
    if name == 'Thaw vapour':
        visible_during(ob, 361, 504)
        for f, h in ((361, 0.0), (420, 0.38), (504, 1.49)):
            key(ob, 'location', f, (p[0], p[1], p[2] + h))
    return ob


def lamps(c):
    import bpy

    # Refined dark patinated Liao bronze lotus butter lamps (zero white-clipped saucer rims!)
    metal = bpy.data.materials.new('Butter lamp bronze')
    g = materials.Graph(metal)
    n = g.inputs(
        g.node('BsdfPrincipled'),
        {'Metallic': 0.82, 'Roughness': 0.38, 'Base Color': (0.14, 0.09, 0.045, 1.0)},
    )
    g.inputs(g.node('OutputMaterial'), {'Surface': n.outputs[0]})
    bowl = mesh_data(
        '酥油盏',
        lathe(
            [
                (0.23, 0),
                (0.23, 0.06),
                (0.1, 0.11),
                (0.047, 0.15),
                (0.055, 0.74),
                (0.23, 0.83),
                (0.306, 0.97),
                (0.282, 0.99),
                (0.247, 0.924),
                (0.05, 0.895),
            ],
            28,
        ),
        metal,
        organic=True,
    )
    oil_mat = bpy.data.materials.new('Butter lamp amber oil')
    go = materials.Graph(oil_mat)
    oil_bs = go.inputs(
        go.node('BsdfPrincipled'),
        {'Base Color': (0.09, 0.032, 0.006, 1.0), 'Roughness': 0.08, 'Metallic': 0.0, 'IOR': 1.47},
    )
    go.inputs(go.node('OutputMaterial'), {'Surface': oil_bs.outputs[0]})
    oil_disc = mesh_data(
        '酥油液面',
        lathe([(0.0, 0.0), (0.252, 0.0), (0.256, 0.012), (0.0, 0.012)], 28),
        oil_mat,
        organic=True,
    )
    wick_mat = bpy.data.materials.new('Charred lamp wick')
    gw = materials.Graph(wick_mat)
    w_bs = gw.inputs(gw.node('BsdfPrincipled'), {'Base Color': (0.025, 0.018, 0.014, 1.0), 'Roughness': 0.92})
    gw.inputs(gw.node('OutputMaterial'), {'Surface': w_bs.outputs[0]})
    wick_stub = mesh_data('灯捻', sphere(0.0045, 0.0045, 0.020, 8, 5), wick_mat, organic=True)

    # Delicate 2-layer teardrop flame (outer warm amber halo + inner luminous golden-ivory core)
    flame_outer = mesh_data(
        'Lamp flame outer',
        lathe(
            [
                (0.0, 0.0),
                (0.012, 0.008),
                (0.0185, 0.022),
                (0.0155, 0.042),
                (0.0085, 0.062),
                (0.0025, 0.076),
                (0.0, 0.082),
            ],
            16,
        ),
        emission('Wick outer', (1.0, 0.34, 0.055, 1.0), 13.5),
        organic=True,
    )
    flame_inner = mesh_data(
        'Lamp flame core',
        lathe(
            [
                (0.0, 0.004),
                (0.007, 0.012),
                (0.0095, 0.022),
                (0.006, 0.036),
                (0.0018, 0.046),
                (0.0, 0.050),
            ],
            14,
        ),
        emission('Wick core', (1.0, 0.78, 0.36, 1.0), 26.0),
        organic=True,
    )
    for j, x in enumerate((-2.14, 2.14)):
        ob = link(c, '酥油灯', bowl)
        ob.location = (x, -2.73, 4.4)
        oil_ob = link(c, '酥油', oil_disc)
        oil_ob.location = (x, -2.73, 5.35)
        stub_ob = link(c, '灯芯捻', wick_stub)
        stub_ob.location = (x, -2.73, 5.362)
        wick_out = link(c, '灯焰外晕', flame_outer)
        wick_out.location = (x, -2.73, 5.374)
        wick_out.visible_shadow = False
        wick_in = link(c, '灯焰内芯', flame_inner)
        wick_in.location = (x, -2.73, 5.374)
        wick_in.visible_shadow = False
        point = light(c, 'Oil bounce', 'POINT', (x, -2.73, 5.64), (0, 0, 9), 185, (1.0, 0.45, 0.12), 0.32)
        if hasattr(point, 'visible_volume_scatter'):
            point.visible_volume_scatter = False
        for f in range(889, 1130, 2):
            lean = 0.062 * sin(f * 0.26 + j * 3.1) + 0.023 * sin(f * 0.69 + j)
            q = 1 + 0.076 * sin(f * 0.48 + j) + 0.039 * sin(f * 0.941 + j * 4)
            key(point.data, 'energy', f, 185 * q * (1.0 + lean * 0.3))
            for wick, stretch in ((wick_out, q), (wick_in, 0.65 + 0.35 * q)):
                key(wick, 'rotation_euler', f, (0.35 * lean, lean, 0.0))
                width = stretch ** -0.36
                key(wick, 'scale', f, (width, width, stretch))


def sunbreak(c, joint):
    # Two shallow ground domains leave a clear central sightline through the gate.
    for side in (-1, 1):
        fog = air(c, f'Courtyard drift {side}', (side * 10, -61, 0.90),
                  (16.0, 32.0, 1.4), 0.064, (0.80, 0.88, 1.0, 1.0), 0.54)
        visible_during(fog, 1, 120)
        for f, hide in ((505, False), (577, True), (1561, False)):
            key(fog, 'hide_render', f, hide)
    # Tangential rakes parallel the low winter sun, clear of the camera near plane.
    for j, target in enumerate((joint, (-6, -11, 23))):
        direction = sun_vector(504)
        origin = tuple(x + 23 * y for x, y in zip(target, direction))
        mid = tuple(x + 6 * y for x, y in zip(target, direction))
        beam = air(c, f'Sunbreak air {j}', mid, (11.5, 13.5, 5.6), 0.012,
                   (1.0, 0.86, 0.64, 1), 0.24)
        spot = light(c, f'Raking sunbreak {j}', 'SPOT', origin, target, 0,
                     (1.0, 0.69, 0.35), 0.38)
        spot.data.spot_size = 0.24 + 0.06 * j
        spot.data.spot_blend = 0.52
        for f, watts in ((396, 0), (447, 4900), (492, 15500), (544, 9600), (576, 0)):
            key(spot.data, 'energy', f, watts)
        for obj in (beam, spot):
            visible_during(obj, 396, 576)


def light_tiers(c):
    # One pilot flame per tier and a linked eight-face ring. All luminaires in a
    # ring share one animated datablock and a single blackbody temperature.
    for level, (hit, z, wall, eave, peak) in enumerate(IGNITIONS, 1):
        core = light(c, f'Pagoda dusk core {z}', 'POINT', (0.8, -2.8, z),
                     (4, -14, z), 0, (1.0, 0.48, 0.14), 1.8)
        pool = light(c, f'Pagoda eave {level}.0', 'POINT', (0, -wall-1.3, eave),
                     (0, 0, z), 0, (1.0, 0.48, 0.14), 0.86)
        for lamp in (core, pool):
            lamp.visible_volume_scatter = False
            if hasattr(lamp.data, 'use_temperature') and hasattr(lamp.data, 'temperature'):
                lamp.data.color = (1.0, 1.0, 1.0)
                lamp.data.use_temperature = True
                lamp.data.temperature = 2200
            else:
                lamp.data.color = (1.0, 0.315, 0.062)
        for face in range(8):
            a = face * tau / 8
            ob = pool if not face else link(c, f'Pagoda eave {level}.{face}', pool.data)
            ob.location = ((wall + 1.3) * sin(a), -(wall + 1.3) * cos(a), eave)
            ob.visible_volume_scatter = False
            visible_during(ob, hit, LAST)
        day_pool = 0.14 * peak
        for f, watts in ((1, day_pool), (240, day_pool), (241, 0), (1128, 0),
                         (1129, 0.7 * day_pool), (1392, 0.7 * day_pool), (1393, 0)):
            key(core.data, 'energy', f, watts)
        for lamp, power, lag in ((core, peak, 0), (pool, 940 - 66 * level, 2)):
            for delta, gain in ((-1, 0), (0, 0.13), (5, 1.12), (12, 0.95), (19, 1)):
                key(lamp.data, 'energy', hit + delta + lag, power * gain)
            for f in range(hit + 29, LAST, 11):
                q = 1 + 0.018 * sin(0.13 * f + level) + 0.009 * sin(f * 0.21)
                key(lamp.data, 'energy', f, power * q)
            key(lamp.data, 'energy', LAST, power)
    halo = light(c, 'Last light on the iron lotus', 'AREA', (-8, 8, 62),
                 (0, 0, 57), 0, (1.0, 0.48, 0.17), 6.0)
    halo.visible_volume_scatter = False
    for f, watts in ((1533, 0), (1552, 4500), (1620, 3400), (LAST, 3150)):
        key(halo.data, 'energy', f, watts)
    visible_during(halo, 1533, LAST)


def atmosphere(c, data, quality, keys):
    import bpy
    from mathutils import Vector

    sun_trim = 0.94  # Exterior highlight headroom only. Keep the two interior holds exact.
    solar = light(c, 'South-east dawn', 'SUN', (0, 0, 100), (0, 0, 0), 12.4 * sun_trim, (1.0, 0.72, 0.44), 0.0084)
    schedule = sorted(
        set([f for f, _ in WARM_KEYS] + [f for f, _ in DUSK_KEYS] + list(range(361, 505, 3)) + list(range(1393, 1730, 4)))
    )
    solar.rotation_mode = 'QUATERNION'
    for f in schedule:
        t = value(f, WARM_KEYS)
        dusk = value(f, DUSK_KEYS)
        sun = Vector(sun_vector(f))
        key(solar, 'rotation_quaternion', f, (-sun).to_track_quat('-Z', 'Y'))
        # Dim exterior SUN during isolated D05 (F685..F888, 0.05) darkroom and Sanctum (F889..F1128, 0.12)
        # sanctuary (kills outer-jamb white glare leak).
        dim = 0.05 if 685 <= f <= 888 else (0.12 if 889 <= f <= 1128 else sun_trim)
        day_e = 12.4 + 0.5 * t
        base_e = day_e * (1.0 - dusk) + 5.2 * dusk
        key(solar.data, 'energy', f, base_e * dim)
        g_col = (0.72 + 0.05 * t) * (1.0 - dusk) + 0.35 * dusk
        b_col = (0.44 + 0.06 * t) * (1.0 - dusk) + 0.11 * dusk
        key(solar.data, 'color', f, (1.0, g_col, b_col))
    # Explicit crisp step keys around D05 & Sanctum boundaries (F684->685, F888->889, F1128->1129)
    for f, dim in ((684, sun_trim), (685, 0.05), (888, 0.05), (889, 0.12), (1128, 0.12), (1129, sun_trim)):
        t = value(f, WARM_KEYS)
        key(solar.data, 'energy', f, (12.4 + 0.5 * t) * dim)
    fill_day = 200.0
    blue_bounce = light(c, 'Blue bounce', 'AREA', (-29, 8, 52), (0, 0, 29), fill_day, (0.275, 0.46, 0.94), 17.0)
    if hasattr(blue_bounce, 'visible_volume_scatter'):
        blue_bounce.visible_volume_scatter = False
    for f, d_v in DUSK_KEYS:
        key(blue_bounce.data, 'energy', f, fill_day + 254.0 * d_v)
        key(blue_bounce.data, 'color', f, (0.275 - 0.085 * d_v, 0.46 - 0.10 * d_v, 0.94 - 0.04 * d_v))
    for f, e_v in ((684, fill_day), (685, 0.0), (1128, 0.0), (1129, fill_day)):
        key(blue_bounce.data, 'energy', f, e_v)
    rim_energy = 1530.0
    lac_rim = light(c, 'Old lacquer rim', 'AREA', (-18, 24, 30), (0, 0, 22), rim_energy, (1.0, 0.59, 0.254), 11.0)
    if hasattr(lac_rim, 'visible_volume_scatter'):
        lac_rim.visible_volume_scatter = False
    for f, e_v in ((1, rim_energy), (684, rim_energy), (685, 0.0), (1128, 0.0), (1129, rim_energy)):
        key(lac_rim.data, 'energy', f, e_v)

    # --- SHOTS 10–11 SANCTUARY: Stratified Cathedral Tyndall Sunbeams + Chiaroscuro Golden Shakyamuni Buddha ---
    # Positioned inside clear inner-nave airspace (zero contact with West outer doorway jamb at F1006/F1040!)
    sanctum_bounce = light(
        c, 'Sanctum bounce', 'AREA', (-1.05, -3.50, 10.80), (0, 0.2, 10.6), 65, (0.48, 0.66, 1.0), 2.4
    )
    if hasattr(sanctum_bounce, 'visible_volume_scatter'):
        sanctum_bounce.visible_volume_scatter = False
    visible_during(sanctum_bounce, 889, 1128)
    # 2 clean parallel East-to-West cathedral Tyndall SPOT shafts shifted North past the doorway threshold
    # and lifted above the 18mm upper frustum edge (zero floating spotlight apex nose in 1006/1040, zero
    # blast on x = -1.96m left door leaf!) and ramped smoothly from 0.35x at F0889 -> 1.0x at F0980..F1128.
    for s_name, s_pos, s_tgt, s_e, s_ang, s_bld, s_col in [
        ('Tyndall Hero Chest & Hand', (1.78, -5.95, 12.35), (-1.15, 1.15, 7.55), 28000, 0.30, 0.48, (1.0, 0.70, 0.32)),
        ('Tyndall Altar & Incense', (1.85, -6.45, 12.15), (-0.95, -0.55, 5.20), 24000, 0.28, 0.50, (1.0, 0.67, 0.29)),
    ]:
        shaft = light(c, s_name, 'SPOT', s_pos, s_tgt, s_e, s_col, 0.16)
        shaft.data.spot_size = s_ang
        shaft.data.spot_blend = s_bld
        for f_k, mult in ((889, 0.35), (935, 0.68), (980, 1.0), (1128, 1.0)):
            key(shaft.data, 'energy', f_k, s_e * mult)
        visible_during(shaft, 889, 1128)
    # 4 shadow-only portal lattice gobo slats positioned cleanly along the shifted beam path (y = -4.35)
    gobo_mat = bpy.data.materials.new('Portal lattice gobo')
    gg = materials.Graph(gobo_mat)
    g_bs = gg.inputs(gg.node('BsdfPrincipled'), {'Base Color': (0.04, 0.03, 0.025, 1.0), 'Roughness': 0.95})
    gg.inputs(gg.node('OutputMaterial'), {'Surface': g_bs.outputs[0]})
    gobo_mesh = mesh_data('Portal gobo slat', box(0.11, 0.08, 3.6), gobo_mat)
    for gx in (0.65, 0.98, 1.30, 1.62):
        slat = link(c, f'Portal gobo {gx}', gobo_mesh)
        slat.location = (gx, -4.35, 9.8)
        slat.visible_camera = False
        slat.visible_diffuse = False
        slat.visible_glossy = False
        if hasattr(slat, 'visible_transmission'):
            slat.visible_transmission = False
        slat.visible_shadow = True
        visible_during(slat, 889, 1128)
    for x in (-1.0, 1.0):
        silk = light(
            c,
            'Window silk',
            'AREA',
            (x * 1.95, -5.85, 8.35),
            (x * 0.95, -1.2, 9.2),
            65,
            (1.0, 0.74, 0.42),
            1.4,
        )
        if hasattr(silk.data, 'spread'):
            silk.data.spread = 0.85
        silk.visible_glossy = False
        if hasattr(silk, 'visible_volume_scatter'):
            silk.visible_volume_scatter = False
        visible_during(silk, 889, 1128)
    high = light(
        c,
        'Gold across face',
        'SPOT',
        (2.60, -4.60, 12.35),
        (0.0, 1.15, 12.85),
        2800,
        (1.0, 0.74, 0.38),
        0.24,
    )
    high.data.spot_size = 0.68
    high.data.spot_blend = 0.55
    if hasattr(high, 'visible_volume_scatter'):
        high.visible_volume_scatter = False
    visible_during(high, 889, 1128)
    # Upward Golden Lotus Bounce placed 1.45 m South of the lotus crown (zero clipped petals!) sculpting face & mudra softly
    lotus_bounce = light(
        c,
        'Upward golden lotus bounce',
        'AREA',
        (0.0, -3.65, 5.55),
        (0.0, 1.15, 12.60),
        155,
        (1.0, 0.65, 0.26),
        2.2,
    )
    if hasattr(lotus_bounce, 'visible_volume_scatter'):
        lotus_bounce.visible_volume_scatter = False
    visible_during(lotus_bounce, 889, 1128)

    # --- SHOTS 6–7 CUTAWAY: Spotlight the 4 Hidden Diagonal Truss Rings (外五内九 · 4 层暗层斜撑环) ---
    cut_fill = light(
        c, 'Cutaway interior fill', 'AREA', (-1.8, -5.4, 11.4), (0, 0, 9.6), 320, (1.0, 0.66, 0.34), 3.6
    )
    if hasattr(cut_fill, 'visible_volume_scatter'):
        cut_fill.visible_volume_scatter = False
    visible_during(cut_fill, 505, 684)
    for row, (tz, r_ann) in enumerate(((17.625, 8.2), (28.45, 7.7), (38.275, 7.2), (47.525, 6.7))):
        # One shallow, feathered scattering domain per mezzanine. Do not
        # illuminate the air between floors or fog the exposed Buddha bays.
        haze = air(c, f'Section shaft {row}', (0, 1.55, tz), (6.6, 5.6, 1.45),
                   0.031, (1.0, 0.71, 0.38, 1.0), 0.18)
        rake = light(c, f'Heartwood slit {row}', 'SPOT', (3.6, -2.8, tz + 0.92),
                     (-1.7, r_ann * 0.74, tz - 0.48), 0, (1.0, 0.52, 0.17), 0.24)
        rake.data.spot_size = 0.32
        rake.data.spot_blend = 0.42
        for f, watts in ((524, 0), (540 + 3*row, 3900), (577, 2650), (684, 3200)):
            key(rake.data, 'energy', f, watts)
        for ob in (haze, rake):
            visible_during(ob, 524, 684)
        ml = light(
            c,
            f'Cutaway truss mezzanine {tz}',
            'POINT',
            (0.0, -2.6, tz),
            (0.0, 1.5, tz),
            3600,
            (1.0, 0.56, 0.18),
            0.95,
        )
        if hasattr(ml, 'visible_volume_scatter'):
            ml.visible_volume_scatter = False
        visible_during(ml, 505, 684)
        # Lateral copper-amber raking accents directly inside the octagonal [d0..d1] truss annulus
        # carving every concealed diagonal X-brace (暗层斜撑环) in glowing 3D relief!
        for side_tag, ax, ay in (
            ('L', -3.6, -2.8),
            ('R', 3.6, -2.8),
            ('NL', -0.78 * r_ann, 2.4),
            ('NR', 0.78 * r_ann, 2.4),
        ):
            rl = light(
                c,
                f'Cutaway truss raker {tz} {side_tag}',
                'POINT',
                (ax, ay, tz),
                (ax * 1.15, ay + 2.2, tz),
                1850,
                (1.0, 0.60, 0.21),
                0.78,
            )
            if hasattr(rl, 'visible_volume_scatter'):
                rl.visible_volume_scatter = False
            visible_during(rl, 505, 684)
    for sz_bay in (22.8, 33.2, 42.8, 51.6):
        bl = light(
            c,
            f'Cutaway statue bay {sz_bay}',
            'POINT',
            (0.0, -2.4, sz_bay),
            (0.0, 0.5, sz_bay),
            2100,
            (1.0, 0.70, 0.34),
            1.20,
        )
        if hasattr(bl, 'visible_volume_scatter'):
            bl.visible_volume_scatter = False
        visible_during(bl, 505, 684)

    lamps(c)
    origin = local(data.anchors['hero'], *ORIGIN)
    p = origin
    raker = light(
        c,
        'Frost shoulder raker',
        'AREA',
        (p[0] + 1.28, p[1] - 0.81, p[2] - 0.31),
        p,
        36,
        (1.0, 0.70, 0.40),
        0.54,
    )
    visible_during(raker, 241, 504)
    if hasattr(raker, 'visible_volume_scatter'):
        raker.visible_volume_scatter = False
    sunbreak(c, p)
    valley = air(c, 'Valley', (0, 0, 44), (705, 705, 46), 0.0024, (0.74, 0.83, 0.96, 1.0), 0.62)
    # Low ground-hugging winter valley mist (z = 0..22 m, r = 210..760 m) bridging snow rooftops into Hengshan peaks!
    mist = air(c, 'Low valley mist', (0, 0, 9.5), (720, 720, 12.5), 0.0044, (0.78, 0.86, 0.98, 1.0), 0.68)
    for atmosphere_box in (valley, mist):
        visible_during(atmosphere_box, 1, 684)
        key(atmosphere_box, 'hide_render', 1129, False)
    # Stratified dual-lobe Mie sacred nave incense volume for Sanctum Tyndall beams (0.022 strength, clear face)!
    nave_air = air(c, 'Air of the nave', (0.0, -3.2, 10.0), (6.8, 10.2, 5.6), 0.022, (1.0, 0.88, 0.68, 1.0), 0.36)
    visible_during(nave_air, 889, 1128)
    air(c, 'Thaw vapour', p, (1.5, 1.6, 0.74), 0.12, (0.89, 0.95, 1.0, 1.0), 0.42)
    # Wind-bent curling courtyard stone incense burner smoke (anchored on (0, -39.2) 石香炉)
    c_inc = air(
        c,
        'Courtyard incense',
        (2.18, -39.2, 3.85),
        (3.2, 1.8, 2.35),
        0.85,
        (0.90, 0.92, 0.96, 1.0),
        0.52,
        smoke_plume=True,
        drift=0.8,
    )
    visible_during(c_inc, 1, 240)
    key(c_inc, 'hide_render', 1393, False)
    # 14 wind-bent lazy curling chimney smoke plumes strictly on midground/background town rooftops
    # The town is instanced. Keep the smoke domains fixed to world-space roofs.
    for k_sm, (sx, sy) in enumerate([
        (-133.2, 78.1), (-120.0, 102.8), (-133.8, 125.6), (-120.3, 151.8),
        (-145.1, 151.4), (-132.7, 174.7), (-157.0, 126.4), (-168.9, 102.4),
        (-182.0, 126.8), (-157.2, 174.8), (126.9, 102.7), (126.1, 150.3),
        (150.1, 52.4), (151.3, 150.4),
    ]):
        sm = air(
            c,
            f'Chimney smoke {k_sm}',
            (sx, sy, 8.0),
            (9.2, 4.2, 3.4),
            1.0,
            (0.88, 0.91, 0.97, 1.0),
            0.55,
            smoke_plume=True,
            drift=k_sm * 1.37,
        )
        key(sm, 'hide_render', 1, False)
        key(sm, 'hide_render', 241, True)
        key(sm, 'hide_render', 505, False)
        key(sm, 'hide_render', 685, True)
        key(sm, 'hide_render', 1393, False)
    # 6 windblown volumetric eave spindrift wisps trailing off eastern pagoda corners in Shots 1, 2, 14 & 15!
    for k_sp, (ex, ey, ez, sx_sc, sy_sc, sz_sc) in enumerate([
        (18.6, -6.8, 11.4, 3.2, 1.40, 0.85),
        (16.5, -5.9, 15.9, 3.1, 1.35, 0.82),
        (15.7, -5.6, 26.3, 3.0, 1.30, 0.80),
        (14.9, -5.3, 35.9, 2.9, 1.25, 0.78),
        (14.0, -4.95, 45.2, 2.8, 1.20, 0.75),
        (13.3, -4.65, 53.1, 2.7, 1.15, 0.72),
    ]):
        wisp = air(
            c,
            f'Eave spindrift {k_sp}',
            (ex, ey, ez),
            (sx_sc, sy_sc, sz_sc),
            0.52,
            (0.94, 0.97, 1.0, 1.0),
            0.42,
            spindrift=True,
            drift=k_sp * 1.63,
        )
        key(wisp, 'hide_render', 1, False)
        key(wisp, 'hide_render', 241, True)
        key(wisp, 'hide_render', 1393, False)
    # 16 warm 2200K practical twilight courtyard POINT lights spilling golden pools across snowy roofs & cypresses!
    for k_cy, (cx, cy) in enumerate([
        (60.2, -121.1), (74.4, -97.6), (49.1, -147.1), (97.9, -194.6),
        (110.0, -73.7), (-123.9, 49.0), (-111.7, 72.7), (-136.4, 73.6),
        (-123.2, 98.3), (-87.1, 121.1), (-62.1, 121.9), (35.7, 122.7),
        (-48.3, 147.1), (-61.8, 169.9), (-13.1, 170.1), (11.6, 170.4),
    ]):
        cl = light(
            c,
            f'Courtyard twilight pool {k_cy}',
            'POINT',
            (cx, cy, 5.4),
            (cx, cy, 0.0),
            0.0,
            (1.0, 0.45, 0.12),
            1.4,
        )
        if hasattr(cl, 'visible_volume_scatter'):
            cl.visible_volume_scatter = False
        for f, d_v in DUSK_KEYS:
            key(cl.data, 'energy', f, 1650.0 * d_v)
    # Warm practical lantern pools under the Mountain Gate at lx = -3.15, +3.15 (glowing out of shadowed timber)
    for lx in (-3.15, 3.15):
        gl = light(c, f'Gate lantern {lx}', 'POINT', (lx, -78.3, 6.8), (lx, -78.3, 0.0), 920, (1.0, 0.40, 0.10), 0.52)
        if hasattr(gl, 'visible_volume_scatter'):
            gl.visible_volume_scatter = False
        for f, e_val in [(1, 920), (120, 640), (241, 0), (1392, 0), (1520, 1050), (1680, 2350), (1800, 2650)]:
            key(gl.data, 'energy', f, e_val)
    light_tiers(c)
    x, y, z = data.anchors['incense']
    for j in range(3):
        air(
            c,
            'Incense ribbon ' + str(j),
            (x + 0.045 * (j - 1), y + 0.023 * j, z + 1.86),
            (0.59, 0.47, 1.87),
            0.52,
            (0.86, 0.87, 0.86, 1.0),
            0.34,
            ribbon=True,
            drift=j * 2.38,
        )

    # --- SHOTS 8–9 BLACK-MYTH / LEICA DARKROOM: Smoked Obsidian Void + Copper/Slate Chiaroscuro ---
    backdrop = bpy.data.materials.new('Charcoal cyclorama')
    g = materials.Graph(backdrop)
    gen = g.node('TexCoord').outputs['Generated']
    rad = g.vec('DISTANCE', gen, (0.5, 0.5, 0.5))
    vig = g.math('SUBTRACT', 1.0, g.math('MULTIPLY', rad, 1.55, True), True)
    pool = g.math('POWER', vig, 2.2)
    tone = g.mix(pool, (0.0025, 0.0024, 0.0026, 1.0), (0.020, 0.016, 0.013, 1.0))
    em_bg = g.inputs(g.node('Emission', 'Darkroom halo'), {'Color': tone, 'Strength': 0.52})
    bs_bg = g.inputs(g.node('BsdfPrincipled', 'Obsidian matte'), {'Base Color': tone, 'Roughness': 0.98})
    bg_mix = g.inputs(g.node('MixShader'), {0: 0.78, 1: bs_bg.outputs[0], 2: em_bg.outputs[0]})
    g.inputs(g.node('OutputMaterial'), {'Surface': bg_mix.outputs[0]})
    origin_bg, yaw_bg, dimensions = cyclorama(data.anchors['hero'])
    ob = link(c, 'Joinery backdrop', mesh_data('backdrop', box(*dimensions), backdrop))
    ob.location = origin_bg
    ob.rotation_euler = (0.0, 0.0, yaw_bg)
    ob.visible_shadow = False
    visible_during(ob, 685, 888)
    center = (p[0], p[1], p[2] + STAGE_Z)
    for j, (dx, dy, dz, power, col, sz, spr) in enumerate(
        [
            (-3.5, -2.4, 4.3, 350.0, (1.0, 0.72, 0.42), 1.6, 0.48),
            (2.8, 3.4, 3.2, 540.0, (1.0, 0.56, 0.20), 1.4, 0.45),
            (3.8, 2.2, 0.8, 26.0, (0.62, 0.76, 0.98), 2.8, 0.68),
        ]
    ):
        o = light(
            c,
            'Carpenter ' + str(j),
            'AREA',
            (p[0] + dx, p[1] + dy, p[2] + STAGE_Z + dz),
            center,
            power,
            col,
            sz,
        )
        if hasattr(o.data, 'spread'):
            o.data.spread = spr
        if hasattr(o, 'visible_volume_scatter'):
            o.visible_volume_scatter = False
        if j == 2:
            o.visible_glossy = False
        if j == 1:
            # Follow the tenon as the courses settle, then graze the final cheek.
            o.rotation_mode = 'QUATERNION'
            for f, dx, dz, watts in ((685, -0.44, 1.59, 480), (764, -0.28, 1.24, 535),
                                     (805, 0, 0.85, 570), (828, 0.18, 0.61, 520),
                                     (850, 0.25, 0.55, 635), (861, 0.19, 0.43, 515),
                                     (875, 0.02, 0.18, 735), (888, 0, 0.32, 540)):
                target = Vector(center) + Vector((dx, 0, dz))
                key(o, 'rotation_quaternion', f, (target - o.location).to_track_quat('-Z', 'Y'))
                key(o.data, 'energy', f, watts)
        visible_during(o, 685, 888)
    dk_air = air(
        c,
        'Joinery darkroom air',
        (p[0] + 0.25, p[1] + 0.15, p[2] + STAGE_Z + 1.8),
        (3.9, 3.8, 4.08),
        0.026,
        (1.0, 0.86, 0.66, 1.0),
        0.44,
    )
    visible_during(dk_air, 685, 888)
    dk_spot = light(
        c,
        'Darkroom overhead cone',
        'SPOT',
        (p[0] + 0.85, p[1] + 2.35, p[2] + STAGE_Z + 5.8),
        (p[0] + 0.15, p[1] - 0.35, p[2] + STAGE_Z + 0.85),
        3800.0,
        (1.0, 0.76, 0.44),
        0.20,
    )
    dk_spot.data.spot_size = 0.69
    dk_spot.data.spot_blend = 0.32
    for f, watts in ((685, 3450), (780, 3700), (829, 3150), (850, 3500), (888, 3200)):
        key(dk_spot.data, 'energy', f, watts)
    visible_during(dk_spot, 685, 888)
    particles(c, keys, data, quality)


def particles(c, keys, data, quality):
    import bpy
    from mathutils import Vector

    rng = Random(1056)
    # Optical bokeh soft-feathered translucent snowflake shader: LayerWeight Facing falloff fades
    # every 3D crystal smoothly to 0% invisible rim (zero white Tic-Tac pills!).
    frost = bpy.data.materials.new('Dendritic snow')
    g = materials.Graph(frost)
    M = g.math
    dusk_ctrl = g.control('Snow dusk glow', DUSK_KEYS)
    snow_col = g.mix(dusk_ctrl, (0.94, 0.97, 1.0, 1.0), (0.76, 0.86, 1.0, 1.0))
    bs = g.inputs(g.node('BsdfPrincipled'), {'Base Color': snow_col, 'Roughness': 0.48})
    tr = g.inputs(g.node('BsdfTranslucent'), {'Color': snow_col})
    diff_tr = g.inputs(g.node('MixShader'), {0: 0.35, 1: bs.outputs[0], 2: tr.outputs[0]})
    # A small amber return at blue hour. Keep ice blue on the diffuse side.
    amber = g.mix(dusk_ctrl, snow_col, (1.0, 0.61, 0.24, 1.0))
    em = g.inputs(g.node('Emission'), {'Color': amber, 'Strength': g.lerp(dusk_ctrl, 0.036, 0.14)})
    lit_flake = g.inputs(g.node('AddShader'), {0: diff_tr.outputs[0], 1: em.outputs[0]})
    lw = g.inputs(g.node('LayerWeight'), {'Blend': 0.45})
    core_alpha = M('POWER', M('SUBTRACT', 1.0, lw.outputs['Facing'], True), 2.4)
    alpha = M('MULTIPLY', core_alpha, g.lerp(dusk_ctrl, 0.52, 0.43))
    tot = g.inputs(
        g.node('MixShader'),
        {0: alpha, 1: g.node('BsdfTransparent').outputs[0], 2: lit_flake.outputs[0]},
    )
    g.inputs(g.node('OutputMaterial'), {'Surface': tot.outputs[0]})
    flake = mesh_data('Snow crystal', sphere(0.62, 0.50, 0.34, 10, 6), frost, organic=True)
    wind_tilt = (0.12, 0.46, 0.22)

    # LAYER 2: Delicate midground 3D snowfall (2,176 flakes in film detail, size 0.017..0.034 m),
    # active across ALL winter exterior shots while keeping G4 worker RAM peak lean!
    n_mid = 2176 if quality == 'film' else 440
    for j in range(n_mid):
        ob = link(c, 'Snow', flake)
        ob.rotation_euler = wind_tilt
        ob.visible_shadow = False
        if j % 3 == 0:
            # Foreground/midground South avenue & SE twilight approach sector (Shot 1, section, twilight)
            x, y, z0 = rng.uniform(-48, 145), rng.uniform(-345, -75), rng.uniform(4, 72)
        else:
            # Pagoda precinct, courtyard cypresses & upper spire envelope
            x, y, z0 = rng.uniform(-85, 95), rng.uniform(-115, 85), rng.uniform(4, 96)
        if x * x + y * y < 20.5 * 20.5 and z0 < 56:
            y -= 36
        phase = rng.uniform(0, tau)
        size = rng.uniform(0.017, 0.034)
        # First exterior pass (F1..F684)
        for f in range(1, 700, 68):
            dt = (f - 1) / FPS
            key(
                ob,
                'location',
                f,
                (
                    x + 3.8 * sin(0.15 * dt + phase) + dt * 0.42,
                    y + 1.7 * cos(0.13 * dt + phase),
                    z0 - 0.68 * dt,
                ),
            )
        # Recycle elevation cleanly while hidden during the studio and sanctuary interlude.
        for f in range(1129, 1840, 68):
            dt = (f - 1129) / FPS
            key(
                ob,
                'location',
                f,
                (
                    x + 3.8 * sin(0.15 * dt + phase + 1.7) + dt * 0.42,
                    y + 1.7 * cos(0.13 * dt + phase + 1.7),
                    z0 - 0.68 * dt,
                ),
            )
        for f in (1, 361, 504, 684, 1129, 1393, 1560, 1680, LAST):
            w = max(0.004, (1.0 - 0.32 * value(f, WARM_KEYS))) * size
            key(ob, 'scale', f, (w, w, w))
        key(ob, 'hide_render', 1, False)
        key(ob, 'hide_render', 685, True)
        key(ob, 'hide_render', 1129, False)

    # Reallocate 24 far flakes to the foreground. End every drift at its
    # own cut. No trajectory can bridge unrelated camera coordinate systems.
    winter_segments = [(max(a, 1246) if a == 1129 else a, b)
                       for a, b, _ in ACTS if a <= 240 or 361 <= a <= 684 or a >= 1129]
    cycle_len = 48
    for j in range(52 if quality == 'film' else 16):
        o = link(c, f'Hero near snow {j}', flake)
        o.rotation_euler = wind_tilt
        o.visible_shadow = False
        key(o, 'hide_render', 1, False)
        key(o, 'hide_render', 241, True)
        key(o, 'hide_render', 361, False)
        key(o, 'hide_render', 685, True)
        key(o, 'hide_render', 1246, False)
        for seg_a, seg_b in winter_segments:
            # Partition [seg_a..seg_b] into contiguous >=18-frame wind-drift cycles so every cut boundary has an exact key!
            cuts = [seg_a]
            t_cut = seg_a + 18 + ((j * 37) % 34)
            while t_cut <= seg_b - 22:
                cuts.append(t_cut)
                t_cut += cycle_len
            cuts.append(seg_b + 1)
            for ca, cb_plus in zip(cuts, cuts[1:]):
                cb = cb_plus - 1
                f_mid = (ca + cb) // 2
                k_mid = keys[f_mid - 1]
                normal = (Vector(k_mid.aim) - Vector(k_mid.eye)).normalized()
                right = normal.cross(Vector((0, 0, 1))).normalized()
                up = right.cross(normal)
                d = rng.uniform(6.2, 14.5)
                w_gate, h_gate = gate(k_mid.aspect)
                ux = rng.uniform(-0.48, 0.48)
                uy = rng.uniform(-0.40, 0.46)
                if d < 9.5 and abs(ux) < 0.22:
                    ux = 0.26 if ux >= 0 else -0.26
                anchor = Vector(k_mid.eye) + d * (
                    normal + right * (ux * w_gate / k_mid.lens) + up * (uy * h_gate / k_mid.lens)
                )
                gust = 1.9 if 26 <= f_mid <= 74 else 1.0
                vel = Vector((gust * rng.uniform(0.34, 0.72), rng.uniform(-0.16, 0.22), -rng.uniform(0.58, 0.96)))
                r_sz = rng.uniform(0.0042, 0.0088) * max(0.68, 1.0 - 0.28 * k_mid.wave)
                pos_a = anchor + vel * ((ca - f_mid) / FPS)
                pos_b = anchor + vel * ((cb - f_mid) / FPS)
                key(o, 'location', ca, tuple(pos_a))
                key(o, 'location', cb, tuple(pos_b))
                if ca == seg_a:
                    key(o, 'scale', ca, (r_sz, r_sz, r_sz))
                else:
                    key(o, 'scale', ca, (0.000001, 0.000001, 0.000001))
                    key(o, 'scale', min(cb, ca + 3), (r_sz, r_sz, r_sz))
                if cb == seg_b:
                    key(o, 'scale', cb, (r_sz, r_sz, r_sz))
                else:
                    key(o, 'scale', max(ca, cb - 3), (r_sz, r_sz, r_sz))
                    key(o, 'scale', cb, (0.000001, 0.000001, 0.000001))

    # Optical bokeh feathered sawdust/incense mote shader: LayerWeight Facing falloff fades
    # every mote smoothly to 0% transparent rim so D05 motes read as delicate Leica bokeh rather than hard dots!
    dust_mat = bpy.data.materials.new('Backlit dust')
    gd = materials.Graph(dust_mat)
    lw_d = gd.inputs(gd.node('LayerWeight'), {'Blend': 0.48})
    core_d = gd.math('POWER', gd.math('SUBTRACT', 1.0, lw_d.outputs['Facing'], True), 2.6)
    alpha_d = gd.math('MULTIPLY', core_d, 0.56)
    glint = gd.control('Dust rim', [(1, 2.55), (862, 2.55), (873, 4.1), (888, 2.55), (LAST, 2.55)])
    em_d = gd.inputs(gd.node('Emission'), {'Color': (1.0, 0.62, 0.24, 1.0), 'Strength': glint})
    mix_d = gd.inputs(
        gd.node('MixShader'),
        {0: alpha_d, 1: gd.node('BsdfTransparent').outputs[0], 2: em_d.outputs[0]},
    )
    gd.inputs(gd.node('OutputMaterial'), {'Surface': mix_d.outputs[0]})
    dust = mesh_data('Wood dust', sphere(1, 1, 1, 10, 6), dust_mat, organic=True)
    hero = data.anchors['hero']
    hero_orig = local(hero, *ORIGIN)
    # Track C5: 172 continuously drifting warm backlit micro-sawdust motes in D05 Leica darkroom (F685–888)!
    for j in range(172):
        mx = hero_orig[0] + rng.uniform(-2.3, 2.7)
        my = hero_orig[1] + rng.uniform(-2.5, 2.1)
        mz = hero_orig[2] + STAGE_Z + rng.uniform(-0.7, 3.5)
        mote = link(c, 'Darkroom sawdust mote', dust)
        mote.visible_shadow = False
        visible_during(mote, 685, 888)
        msz = rng.uniform(0.0016, 0.0042)
        mote.scale = (msz, msz * 0.78, msz * 0.68)
        ph = rng.uniform(0, tau)
        for f in range(685, 895, 20):
            dt = (f - 685) / FPS
            key(
                mote,
                'location',
                f,
                (
                    mx + 0.14 * sin(0.52 * dt + ph) + 0.035 * dt,
                    my + 0.12 * cos(0.46 * dt + ph),
                    mz + 0.055 * dt + 0.07 * sin(0.68 * dt + j),
                ),
            )
    for stage, hit in enumerate(SEATS, 1):
        parts = [
            p
            for p in data.instances
            if p.meta.get('assembly') == hero['assembly'] and LOCKS[p.meta['piece']][1] == hit
        ]
        for j in range(34):
            part = rng.choice(parts)
            x, y, z = part.pos
            z += STAGE_Z
            a = rng.uniform(0, tau)
            r = rng.uniform(0.0009, 0.0037)
            o = link(c, 'Wood impact ' + str(hit), dust)
            o.visible_shadow = False
            visible_during(o, hit, hit + 21)
            v = rng.uniform(0.14, 0.39)
            for n in (0, 3, 8, 15, 21):
                t = n / FPS
                key(
                    o,
                    'location',
                    hit + n,
                    (
                        x + cos(a) * (0.089 + t * v),
                        y + sin(a) * (0.089 + t * v),
                        z + 0.017 + 0.31 * t - 0.42 * t * t,
                    ),
                )
                size = max(0.000001, r * (1 - n / 21) ** 0.72)
                key(o, 'scale', hit + n, (size, 0.56 * size, 0.78 * size))
    # Two friction fronts shed filings from the exposed lips of both
    # cross saddles. Use local wood coordinates and the actual shear transform.
    saddles = [part for part in data.instances
               if part.meta.get('assembly') == hero['assembly'] and part.name == '交互斗']
    assert len(saddles) == 2
    for j in range(108):
        part = saddles[j % 2]
        hit = (865 if j < 60 else 873) + rng.randrange(4)
        side = rng.choice((-1, 1))
        phi = hero['angle'] + rng.uniform(-1.0, 0.32)
        motion = travel(part, hero, hit)
        lip = Vector((side * 0.081, -0.129, 0.145))
        start = Vector(part.pos) + Vector(motion) + Vector((
            lip.x * cos(hero['angle']) - lip.y * sin(hero['angle']),
            lip.y * cos(hero['angle']) + lip.x * sin(hero['angle']), lip.z))
        velocity = Vector((side*cos(phi), -abs(sin(phi))-0.35, rng.uniform(0.12, 0.74)))
        velocity *= rng.uniform(0.26, 0.84)
        radius = rng.uniform(0.0014, 0.0048)
        mote = link(c, 'Seismic friction dust', dust)
        mote.visible_shadow = False
        visible_during(mote, hit, 888)
        life = 888 - hit
        for n in (0, 3, 7, 11, life):
            t = n / FPS
            pos = start + velocity * (t / (1 + 0.54 * t)) - Vector((0, 0, 0.58 * t * t))
            size = max(1e-6, radius * (1 - n / life) ** 0.68)
            key(mote, 'location', hit + n, tuple(pos))
            key(mote, 'scale', hit + n, (size, 0.62 * size, 0.8 * size))
    for j in range(144):
        x, y, z = rng.uniform(-1.7, 1.7), rng.uniform(-5.0, 0.38), rng.uniform(5.1, 12.4)
        ob = link(c, 'Incense dust', dust)
        ob.visible_shadow = False
        visible_during(ob, 889, 1128)
        ob.scale = (0.0014,) * 3
        for f in range(889, 1141, 25):
            key(
                ob,
                'location',
                f,
                (x + 0.075 * sin(0.04 * f + j), y + 0.08 * cos(0.037 * f + j), z + 0.0015 * (f - 889)),
            )


def add_hero_buddha_25d(scene, collections, data):
    """Toggleable Cycles loader for the museum-grade 2.5D True-Displacement 1F Shakyamuni Buddha.

    Gracefully no-ops (leaving the procedural 1F statue 100% visible) when
    YINGXIAN_HERO_BUDDHA_25D=0 or when textures_v2/buddha_1f_hero maps are absent.
    """
    import os

    import bpy

    if os.getenv('YINGXIAN_HERO_BUDDHA_25D', '1').strip() == '0':
        return None
    if 'interior' not in collections:
        return None

    hero_dir = materials.ROOT / 'textures_v2/buddha_1f_hero'
    flat_dir = materials.ROOT / 'textures_v2'

    def resolve_map(stem, exts=('.png', '.jpg'), aliases=()):
        for name in (stem, *aliases):
            for ext in exts:
                cand = hero_dir / f'{name}{ext}'
                if cand.is_file():
                    return cand
                cand_flat = flat_dir / f'buddha_1f_hero_{name}{ext}'
                if cand_flat.is_file():
                    return cand_flat
        return None

    rgba_path = resolve_map('rgba', ('.png',))
    disp_path = resolve_map('disp')
    norm_path = resolve_map('normal')
    rough_path = resolve_map('rough', aliases=('roughness',))
    metal_path = resolve_map('metal', aliases=('metallic',))
    if not all((rgba_path, disp_path, norm_path, rough_path, metal_path)):
        return None

    meta = {}
    for meta_cand in (hero_dir / 'meta.json', flat_dir / 'buddha_1f_hero_meta.json'):
        if meta_cand.is_file():
            try:
                meta = json.loads(meta_cand.read_text())
                break
            except Exception:
                pass

    # 1. Hide ONLY the procedural 1F Shakyamuni upper seated figure while keeping the entire
    # 1F Sumeru pedestal + 3-tier polychrome lotus throne, censer, lamps, murals, caisson & 2F-5F statues visible!
    throne_keep = {
        '须弥座',
        '束腰下枋',
        '叠涩',
        '束腰间柱',
        '束腰',
        '卷草',
        '壶门',
        '上枋',
        '连珠',
        '仰莲',
        '莲台',
        '莲瓣彩心',
        '莲座',
        '莲心',
        '八角佛坛',
        '方坛',
    }
    hidden_parts = 0
    for obj in collections['interior'].objects:
        if (
            obj.get('level') == 1
            and obj.get('subject') == '释迦牟尼'
            and obj.get('part_name') not in throne_keep
        ):
            obj.hide_render = True
            obj.hide_viewport = True
            hidden_parts += 1

    # 2. Build Cycles True-Displacement PBR material (Midlevel=0.5 pinned silhouette edge, Scale=1.15).
    mat = bpy.data.materials.new('1F Liao Shakyamuni 2.5D Museum Relief')
    materials.set_relief(mat, True)
    g = materials.Graph(mat)
    uv = g.node('TexCoord').outputs['UV']
    rgba_node = g.image(rgba_path, uv, raw=False, clamp=True)
    disp_node = g.image(disp_path, uv, raw=True, clamp=True)
    norm_node = g.image(norm_path, uv, raw=True, clamp=True)
    rough_node = g.image(rough_path, uv, raw=True, clamp=True)
    metal_node = g.image(metal_path, uv, raw=True, clamp=True)

    graded = g.inputs(
        g.node('HueSaturation', 'Aged Liao museum grading'),
        {'Color': rgba_node.outputs['Color'], 'Saturation': 0.95, 'Value': 0.96},
    ).outputs['Color']
    ao = g.node('AmbientOcclusion', 'Sculptural crevice depth')
    ao.samples = 4
    g.inputs(ao, {'Distance': 0.45})
    base_col = g.mix(0.30, graded, g.lerp(ao.outputs['AO'], 0.40, 1.0), 'MULTIPLY')
    nmap = g.inputs(g.node('NormalMap'), {'Color': norm_node.outputs['Color'], 'Strength': 0.72}).outputs[0]
    bs = g.inputs(
        g.node('BsdfPrincipled', 'Liao 1F gilded polychrome'),
        {
            'Base Color': base_col,
            'Alpha': rgba_node.outputs['Alpha'],
            'Roughness': rough_node.outputs['Color'],
            'Metallic': metal_node.outputs['Color'],
            'Normal': nmap,
        },
    )
    # Feed 28px-extrapolated disp directly into Height (zero Alpha lerp cliff across 0 < Alpha < 1 fringe!)
    dis = g.node('Displacement', '2.5D sculptural relief')
    dis.space = 'OBJECT'
    g.inputs(dis, {'Height': disp_node.outputs['Color'], 'Midlevel': 0.5, 'Scale': 1.15})
    g.inputs(g.node('OutputMaterial'), {'Surface': bs.outputs[0], 'Displacement': dis.outputs['Displacement']})

    # 3. Build gently curved 64x96 volumetric 2.5D relief grid (+ SUBSURF SIMPLE render_levels=3 -> 512x768),
    # bowed forward in a natural cylindrical arc facing -Y South, lowered to z_min=6.28 and shrunk 3.5%
    # (keeping exact aspect ratio + subtle lower-rim tuck) so the far-left robe corner tucks cleanly inside the lotus bowl!
    img_w, img_h = rgba_node.image.size
    aspect_wh = float(meta.get('aspect_w_over_h') or (img_w / img_h if img_h > 0 else 5.8 / 8.55))
    z_min = float(meta.get('z_min', 6.28))
    base_span = (14.80 if aspect_wh > 0.82 else 15.40) - 6.38
    height_m = float(meta.get('height_m', base_span * 0.965))
    z_max = float(meta.get('z_max', z_min + height_m))
    width_m = float(meta.get('width_m', height_m * aspect_wh))
    y_center = float(meta.get('y_center', 0.80 if aspect_wh > 0.82 else 0.15))
    radius_m = float(meta.get('arc_radius_m', 5.2 if aspect_wh > 0.82 else 3.8))

    nx, ny = 64, 96
    verts = []
    for j in range(ny + 1):
        v = j / ny
        z = z_min + v * height_m
        hem_tuck = 1.0 - 0.020 * (1.0 - min(1.0, v / 0.12)) ** 2
        for i in range(nx + 1):
            u = i / nx
            sx = (u - 0.5) * width_m * hem_tuck
            theta = sx / radius_m
            verts.append((radius_m * sin(theta), y_center + radius_m * (1.0 - cos(theta)), z))

    faces = []
    uv_coords = []
    stride = nx + 1
    for j in range(ny):
        v0, v1 = j / ny, (j + 1) / ny
        for i in range(nx):
            u0, u1 = i / nx, (i + 1) / nx
            v00 = j * stride + i
            v10 = v00 + 1
            v11 = v00 + stride + 1
            v01 = v00 + stride
            faces.append((v00, v10, v11, v01))
            uv_coords.extend((u0, v0, u1, v0, u1, v1, u0, v1))

    mesh = bpy.data.meshes.new('释迦牟尼 2.5D 真浮雕网格')
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    mesh.materials.append(mat)
    mesh.polygons.foreach_set('use_smooth', [True] * len(mesh.polygons))
    uv_layer = mesh.uv_layers.new(name='UVMap')
    if hasattr(uv_layer, 'uv'):
        uv_layer.uv.foreach_set('vector', uv_coords)
    else:
        uv_layer.data.foreach_set('uv', uv_coords)

    hero_obj = link(collections['interior'], '释迦牟尼 2.5D 真浮雕主尊', mesh)
    mod = hero_obj.modifiers.new('Buddha 2.5D relief tessellation', 'SUBSURF')
    mod.subdivision_type = 'SIMPLE'
    mod.levels = 2
    mod.render_levels = 3
    if hasattr(mod, 'uv_smooth'):
        mod.uv_smooth = 'NONE'
    print(
        'HERO_BUDDHA_25D_ACTIVE',
        dict(hidden_1f_parts=hidden_parts, width_m=round(width_m, 3), z_span=(z_min, z_max)),
        flush=True,
    )
    return hero_obj


def titles(camera, c, keys, aspect):
    # V3 Clean Textless Master Mode: render F1680-F1800 clean textless in Cycles so we composite
    # razor-sharp anti-aliased Dual-Contest Titles (YC Edition + Domestic/UNESCO Clean Edition)
    # with ZERO trailing dot and ZERO extra GPU render time! Set YINGXIAN_3D_TITLES=1 to enable legacy 3D text.
    import os

    import bpy
    if os.getenv('YINGXIAN_3D_TITLES') != '1':
        return
    mat = bpy.data.materials.new('End card · warm ivory')
    g = materials.Graph(mat)
    alpha = g.control('Title fade', TITLE_KEYS)
    primary = g.node('LightPath').outputs['Is Camera Ray']
    lit = g.inputs(g.node('Emission'), {'Color': (1.0, 0.92, 0.74, 1.0), 'Strength': 3.4})
    mix = g.inputs(
        g.node('MixShader'),
        {0: g.math('MULTIPLY', alpha, primary), 1: g.node('BsdfTransparent').outputs[0], 2: lit.outputs[0]},
    )
    g.inputs(g.node('OutputMaterial'), {'Surface': mix.outputs[0]})
    # Dark cinema drop-shadow backing ensures crisp legibility over pale stone/snow on 16:9 and 9:16 mobile.
    shadow_mat = bpy.data.materials.new('End card · shadow')
    gs = materials.Graph(shadow_mat)
    sa = gs.control('Title shadow fade', TITLE_KEYS)
    sp = gs.node('LightPath').outputs['Is Camera Ray']
    sd = gs.inputs(gs.node('Emission'), {'Color': (0.015, 0.012, 0.010, 1.0), 'Strength': 0.02})
    sm = gs.inputs(
        gs.node('MixShader'),
        {
            0: gs.math('MULTIPLY', gs.math('MULTIPLY', sa, 0.78), sp),
            1: gs.node('BsdfTransparent').outputs[0],
            2: sd.outputs[0],
        },
    )
    gs.inputs(gs.node('OutputMaterial'), {'Surface': sm.outputs[0]})

    vertical = aspect == '9x16'
    body = 'Built with GPT-6.3 Astra · 12 Days of Astra'
    lines = (
        [
            ('YINGXIAN · 1056', 0.067, -0.303),
            ('Built with GPT-6.3 Astra ·', 0.033, -0.353),
            ('12 Days of Astra', 0.033, -0.381),
        ]
        if vertical
        else [('YINGXIAN · 1056', 0.044, -0.308), (body, 0.018, -0.398)]
    )
    # Width is measured from the actual Blender font, then bounded in
    # screen-space, even as the camera breathes through the pullback.
    for text, size, y in lines:
        font = bpy.data.curves.new(text, 'FONT')
        font.body = text
        font.align_x = font.align_y = 'CENTER'
        font.space_character = 1.08
        font.materials.append(mat)
        obj = link(c, 'Title', font)
        bpy.context.view_layer.update()
        width_at_unit = max(0.01, obj.dimensions.x)
        obj.parent = camera
        obj.visible_shadow = False
        visible_during(obj, 1680, 1800)

        sfont = bpy.data.curves.new(text + ' shadow', 'FONT')
        sfont.body = text
        sfont.align_x = sfont.align_y = 'CENTER'
        sfont.space_character = 1.08
        sfont.materials.append(shadow_mat)
        sobj = link(c, 'Title shadow', sfont)
        sobj.parent = camera
        sobj.visible_shadow = False
        visible_during(sobj, 1680, 1800)

        for k in keys[1679:]:
            w, h = (v * 5.0 / k.lens for v in gate(aspect))
            fsize = w * min(size, 0.82 / width_at_unit)
            key(font, 'size', k.frame, fsize)
            key(obj, 'location', k.frame, (0, h * y, -5.0))
            key(sfont, 'size', k.frame, fsize)
            key(sobj, 'location', k.frame, (fsize * 0.042, h * y - fsize * 0.048, -5.012))


def build(size, samples, detail='film', aspect='16x9'):
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    configure(scene, size, samples)
    devices = optix()
    data = model.tower(detail)
    hero = data.anchors['hero']
    keys = list(timeline(data.anchors, aspect))
    root = scene.collection
    collections = {k: group(k, root) for k in sorted({i.group for i in data.instances})}
    camera = place_camera(scene, group('Camera rig', root), keys, aspect)
    titles(camera, group('Title', root), keys, aspect)
    mat_cache = {}
    mesh_cache = {}
    origin = local(hero, *ORIGIN)

    def make(inst, collection, close=False):
        cut = (
            ''
            if (inst.group not in GROUPS and inst.name != '内槽斜戗')
            else 'deck'
            if inst.group == 'deck'
            else 'shell'
        )
        finish = materials.treatment(inst)
        key_name, asset, true, micro, indoor = finish
        mid = (finish, cut, close)
        if mid not in mat_cache:
            mat_cache[mid] = materials.surface(
                key_name, cut, origin, asset=asset, true=true, micro=micro, indoor=indoor, hero=close
            )
        is_organic = (inst.group == 'interior') or (
            key_name
            in (
                'mountain',
                'pine',
                'green',
                'bark',
                'gold',
                'goldDark',
                'red',
                'teal',
                'cream',
                'porcelain',
                'gesso',
                'bole',
                'mineral',
                'orange',
                'blue',
            )
        )
        mk = (inst.mesh, mid, materials.uv_variant(inst), is_organic)
        if mk not in mesh_cache:
            mesh_cache[mk] = mesh_data(
                inst.name,
                inst.mesh,
                mat_cache[mid],
                key_name.startswith('sign'),
                organic=is_organic,
                instance=inst,
            )
        o = link(collection, inst.name, mesh_cache[mk])
        o.location = inst.pos
        o.rotation_euler = inst.rot
        o.scale = (1, 1, 1) if true and not micro else inst.scale
        o.visible_shadow = inst.meta.get('shadow', True)
        if inst.group == 'interior':
            o['level'] = inst.level
            o['part_name'] = inst.name
            if 'subject' in inst.meta:
                o['subject'] = inst.meta['subject']
        lengths = sorted(((b - a) * t for (a, b), t in zip(inst.mesh.bounds, inst.scale)), reverse=True)
        pitch = materials.LIB[asset]['physical_size_m'][0] if asset else 2.0
        if key_name == 'bark' and true:
            # Two integer repeats around each fluted trunk. Vertical distance
            # follows the stem, not the bounding box of the upper canopy.
            o.color = (2.0 / 1024, lengths[0] / (pitch * 1024), 1.0, 1.0)
        else:
            o.color = (lengths[0] / (pitch * 1024), lengths[1] / (pitch * 1024), 1.0, 1.0)
        hero_sculpt = {
            '佛身',
            '佛面',
            '手掌',
            '手印',
            '宽袖',
            '通肩袈裟',
            '左胫',
            '右胫',
            '踝足',
            '仰莲',
            '莲瓣彩心',
        }
        n = inst.meta.get('subdivide', 0)
        if inst.level == 1 and inst.group == 'interior' and inst.name in hero_sculpt:
            mod = o.modifiers.new('Hero statue smooth', 'SUBSURF')
            mod.subdivision_type = 'CATMULL_CLARK'
            mod.levels = mod.render_levels = 1
        elif true and n:
            mod = o.modifiers.new('Relief tessellation', 'SUBSURF')
            mod.subdivision_type = 'SIMPLE'
            mod.levels = mod.render_levels = n
            if hasattr(mod, 'uv_smooth'):
                mod.uv_smooth = 'NONE'
        return o

    def instance(coll, source, name, p, a, scale=1.0):
        o = link(coll, name)
        o.instance_type = 'COLLECTION'
        o.instance_collection = source
        o.location = p
        o.rotation_euler = (0, 0, a)
        o.scale = (scale,) * 3
        return o

    from .instances_v2 import direct, libraries, placements

    templates = {}
    for label, items in libraries(data).items():
        proto = group(label)
        for part in items:
            make(part, proto)
        templates[label] = proto
    for spec in placements(data):
        instance(
            collections[spec.group], templates[spec.label], spec.name, spec.position, spec.angle, spec.scale
        )
    bells = {}
    birds = {}
    for inst in direct(data):
        coll = collections[inst.group]
        if inst.group == 'bracket':
            obj = make(inst, coll, True)
            obj['lock_stage'], obj['lock_frame'] = LOCKS[inst.meta['piece']]
            for f in (1, 684, *range(685, 889), 889, LAST):
                d = travel(inst, hero, f)
                key(obj, 'location', f, tuple(x + y for x, y in zip(inst.pos, d)))
        elif inst.group == 'bells':
            b = inst.meta['bell_id']
            p = inst.meta['pivot']
            if b not in bells:
                pivot = bells[b] = link(coll, 'Bell ' + str(b))
                pivot.location = p
                for f in range(1, LAST + 1, 3):
                    angle = bell_angle(f, b)
                    key(pivot, 'rotation_euler', f, (angle, 0.42 * angle, 0))
            obj = make(inst, coll)
            obj.parent = bells[b]
            obj.location = tuple(x - y for x, y in zip(inst.pos, p))
        elif inst.group == 'swift':
            j = inst.meta['bird']
            if j not in birds:
                center = inst.pos
                axis = link(coll, 'Swift ' + str(j))
                birds[j] = axis, center
                for f in [*range(1, LAST, 5), LAST]:
                    pos, rot = flight(f, j, center)
                    key(axis, 'location', f, pos)
                    key(axis, 'rotation_euler', f, rot)
            o = make(inst, coll)
            o.parent, center = birds[j]
            o.location = tuple(a - b for a, b in zip(inst.pos, center))
        else:
            make(inst, coll)
    for name, (verts, faces) in caps(data, include_truss_bucket=True).items():
        if not verts or not faces:
            continue
        m = bpy.data.meshes.new('Cut ' + name)
        m.from_pydata(verts, [], faces)
        m.update()
        mat = bpy.data.materials.new('Cut face ' + name)
        g = materials.Graph(mat)
        bs = g.node('BsdfPrincipled', 'Architectural section ' + name)
        if name == 'truss':
            col = (0.42, 0.19, 0.062, 1.0)
            rough = 0.48
            em_col, em_str = (1.0, 0.54, 0.16, 1.0), 0.74
        elif name == 'wood':
            col = (0.28, 0.12, 0.042, 1.0)
            rough = 0.58
            em_col, em_str = (1.0, 0.48, 0.14, 1.0), 0.33
        else:
            col = (0.15, 0.16, 0.18, 1.0)
            rough = 0.60
            em_col, em_str = (0.0, 0.0, 0.0, 1.0), 0.0
        g.inputs(bs, {'Base Color': col, 'Roughness': rough})
        surf_out = bs.outputs[0]
        if em_str > 0.0:
            if 'Emission Color' in bs.inputs and 'Emission Strength' in bs.inputs:
                g.inputs(bs, {'Emission Color': em_col, 'Emission Strength': em_str})
            else:
                em_cap = g.inputs(g.node('Emission', 'Section accent'), {'Color': em_col, 'Strength': em_str})
                surf_out = g.inputs(g.node('AddShader'), {0: bs.outputs[0], 1: em_cap.outputs[0]}).outputs[0]
        g.inputs(g.node('OutputMaterial'), {'Surface': surf_out})
        m.materials.append(mat)
        visible_during(link(collections['frame'], 'Section ' + name, m), 544, 684)
    add_hero_buddha_25d(scene, collections, data)
    materials.environment(scene)
    atmosphere(group('Air and light', root), data, detail, keys)
    scene.frame_set(1)
    print(
        json.dumps(
            dict(
                cycles='OPTIX',
                devices=devices,
                detail=detail,
                aspect=aspect,
                instances=len(data.instances),
                prototypes=len(mesh_cache),
                collections=len(templates),
                effective_tris=sum(len(i.mesh.faces) for i in data.instances),
            )
        ),
        flush=True,
    )
    return scene
