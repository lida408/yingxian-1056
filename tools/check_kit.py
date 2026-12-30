"""V2 offline acceptance. Does not import bpy or invoke an external renderer."""

import contextlib
import io
import json
import math
import py_compile
import subprocess
import sys
import tempfile
from hashlib import sha256
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from audio.render_audio import WAV
from audio.render_audio import validate as check_audio
from cloud_render.make_tiny_previews import preview
from cloud_render.pack_and_verify import inspect_sequence, inventory
from cloud_render.render_pool import FILE, command, queues, schedule
from cloud_render.short45 import FILE as EDL
from cloud_render.short45 import edl, trim
from src.blender.cinematography import ACTS, ASPECTS, CUTS, LAST, MATCH, SEATS, STILLS, gate, timeline
from src.blender.materials_cc0 import DISPLACEMENT, LIB, treatment, uv_variant, vertices_and_uv
from src.blender.render_cli import (
    frames,
    parse,
    pending_frames,
    resolution,
    revision,
    safe_output,
    valid_png,
)
from src.blender.texture_library import DIRECTORY, checked_files, manifest
from src.geometry_kernel.cinema_site import PANORAMAS, TREE_CARDS, FilmSheet
from src.geometry_kernel.model import tower


def reject(fn, *args):
    try:
        with contextlib.redirect_stderr(io.StringIO()):
            fn(*args)
    except (ValueError, OSError, RuntimeError, SystemExit):
        return
    raise AssertionError('Accepted negative control ' + fn.__name__)


def fixture(folder, aspect, digest):
    size = (160, 90) if aspect == '16x9' else (90, 160)
    opt = parse(
        [
            '--mode',
            'lookdev',
            '--out',
            str(folder),
            '--aspect',
            aspect,
            '--res',
            'x'.join(map(str, size)),
            '--resume',
        ]
    )
    settings = dict(
        revision=digest, aspect=aspect, res=list(size), fps=24, detail='film', mode='lookdev', samples=32
    )
    receipt = folder / 'settings.json'
    receipt.write_text(json.dumps(settings))
    rows = []
    for f in STILLS:
        path = folder / f'{f:04d}.png'
        im = Image.new('RGB', size, '#62503b')
        im.paste('#ffddbb', (2, 7, 64, 74))
        im.save(path)
        rows.append(
            json.dumps(
                dict(frame=f, bytes=path.stat().st_size, sha256=sha256(path.read_bytes()).hexdigest())
            )
        )
    ledger = folder / 'frames.jsonl'
    ledger.write_text('\n'.join(rows[:-1]) + '\n')
    assert not pending_frames(opt, settings)
    assert json.loads(ledger.read_text().splitlines()[-1])['recovered']
    assert not pending_frames(opt, settings)
    reject(pending_frames, opt, dict(settings, samples=33))
    reject(pending_frames, opt, dict(settings, aspect=ASPECTS[1 - ASPECTS.index(aspect)]))
    images, _ = inventory(folder, 'lookdev')
    assert inspect_sequence(images)['mean_luma_delta'] is None
    scratch = folder / 'motion'
    scratch.mkdir()
    for i in range(3):
        im.save(scratch / f'{i + 1:04d}.png')
    assert inspect_sequence(sorted(scratch.glob('*.png')))['mean_luma_delta'] == 0.0
    assert not valid_png(path, size[::-1])
    body = path.read_bytes()
    path.write_bytes(body[:-3])
    reject(inventory, folder, 'lookdev')
    assert pending_frames(opt, settings) == [(STILLS[-1], path)] and not path.exists()
    assert len(list(folder.glob('*.rejected-*.png'))) == 1
    im.paste('#ab2124', (2, 3, 12, 13))
    im.save(path)
    reject(pending_frames, opt, settings)
    path.write_bytes(body)
    receipt.write_text(json.dumps(dict(settings, revision='other')))
    reject(inventory, folder, 'lookdev')
    receipt.write_text(json.dumps(settings))
    path.unlink()
    reject(inventory, folder, 'lookdev')
    # Test 1:1 native crops and sheet size with temporary stand-in frames.
    actual = (1920, 1080) if aspect == '16x9' else (1080, 1920)
    for f in STILLS:
        im.resize(actual).save(folder / f'{f:04d}.png')
    preview(folder, folder / 'tiny', v2=True)
    small = sorted((folder / 'tiny').glob('*.jpg'))
    assert len(small) == 9 and max(p.stat().st_size for p in small) < 600000
    for file in small:
        if file.name.startswith('crop_'):
            with Image.open(file) as crop:
                assert crop.size == ((640, 360) if aspect == '16x9' else (360, 640))


def scene_contract():
    # Exercise the identical UV builder used to populate the Blender loop layer.
    from src.blender.instances_v2 import audit
    from tools.check_shaders_v2 import inspect

    scene = tower('film')
    linked = audit(scene)
    shaders = inspect(scene)
    from src.geometry_kernel.section import caps

    section = caps(scene, include_truss_bucket=True)
    assert set(section) == {'wood', 'clay', 'truss'}
    for verts, faces in section.values():
        assert verts and faces and all(0 <= i < len(verts) for tri in faces for i in tri)
    cap_counts = {k: len(v[1]) for k, v in section.items()}
    visited = set()
    used = set()
    tags = set()
    for item in scene.instances:
        variant = uv_variant(item)
        spec = treatment(item)
        sig = item.mesh, spec, variant
        if sig in visited:
            continue
        visited.add(sig)
        material, asset, true, micro, inside = spec
        if asset:
            used.add(asset)
        if true:
            assert asset in DISPLACEMENT or material in {'ashlar', 'stone', 'bark'}
            tags.add(asset or material)
        verts, uv = vertices_and_uv(item)
        assert len(uv) == len(item.mesh.faces) * 6 and all(math.isfinite(x) for x in uv)
        if asset in ('mural_liao', *TREE_CARDS, *PANORAMAS) or material == 'bark' and true:
            for channel in (uv[0::2], uv[1::2]):
                assert abs(min(channel)) < 1e-6 and abs(max(channel) - 1) < 1e-6
        if asset in ('red_wall_weathered', 'polychrome_beam'):
            assert min(uv[1::2]) == 0 and max(uv[1::2]) == 1
        if asset == 'liao_caisson_ceiling':
            assert min(uv) > -1e-6 and max(uv) < 1 + 1e-6
        if asset in PANORAMAS:
            assert isinstance(item.mesh, FilmSheet) and item.meta['shadow'] is False
    assert set(LIB) == used
    assert (
        set(
            (
                'stone',
                'ashlar',
                'bark',
                'mural_liao',
                'red_wall_weathered',
                'shanxi_winter_ground',
                'liao_caisson_ceiling',
                'roof_tiles_snow',
                'shanxi_grey_brick',
            )
        )
        <= tags
    )
    l, r = [list(timeline(scene.anchors, k)) for k in ASPECTS]
    assert len(l) == len(r) == 1800 and len(ACTS) == 15
    for a, b in zip(l, r):
        assert (a.shot, a.frame, a.wave, a.wedge, a.title) == (b.shot, b.frame, b.wave, b.wedge, b.title)
    assert l[47].eye != r[47].eye and l[1039].eye != r[1039].eye and l[1679].eye != r[1679].eye
    assert len(CUTS) == len(ACTS) - 1 and MATCH is None
    for track in (l, r):
        assert tuple(y.frame for x, y in zip(track, track[1:]) if x.shot != y.shot) == CUTS
        assert (track[1258].shot, track[1259].shot) == (12, 13)
        assert track[1258].aim == track[1259].aim
    assert [i.shot for i in (l[f - 1] for f in STILLS)] == [1, 4, 5, 7, 8, 9, 10, 15]
    return dict(
        section_cap_triangles=cap_counts,
        instancing=linked,
        shaders=shaders,
        uv_variants=len(visited),
        textures=sorted(used),
        true_displacement=sorted(tags),
        instances=len(scene.instances),
        triangles=sum(len(i.mesh.faces) for i in scene.instances),
    )


def motion_contract():
    """Record the actual install path and replay four shuffled worker stripes without Blender."""
    from types import SimpleNamespace as Item
    from unittest.mock import patch

    from src.blender.build_pagoda_cycles import install_shutter, light_tiers
    from src.blender.cinematography import IGNITIONS

    class Scene(dict):
        def keyframe_insert(self, data_path, frame):
            assert data_path == curve.data_path
            curve.keyframe_points.append(Item(frame=frame, value=self.render.motion_blur_shutter))

    scene = Scene()
    scene.frame_current = 1
    scene.render = Item(motion_blur_position='START')
    scene.cycles = Item()
    curve = Item(data_path='render.motion_blur_shutter', keyframe_points=[], update=lambda: None)
    bag = Item(slot_handle=7, fcurves=[curve])
    layer = Item(strips=[Item(type='KEYFRAME', channelbags=[bag])])
    scene.animation_data = Item(action=Item(layers=[layer]), action_slot=Item(handle=7))
    handlers = Item(frame_change_pre=[], persistent=lambda fn: fn)
    recorded = Item(app=Item(handlers=handlers))
    with patch.dict(sys.modules, bpy=recorded):
        install_shutter(scene)
    assert scene.render.use_motion_blur and scene.render.motion_blur_position == 'CENTER'
    (pre,) = handlers.frame_change_pre
    boundary = {1, LAST} | {n for f in CUTS for n in (f - 1, f)}
    assert len(boundary) == 30
    for worker in (3, 1, 4, 2):
        for f in reversed(range(worker, LAST + 1, 4)):
            scene.frame_current = f
            scene.render.motion_blur_shutter = -1
            pre(scene, None)
            point = curve.keyframe_points[f - 1]
            assert point.frame == f and point.interpolation == 'CONSTANT'
            assert point.value == scene.render.motion_blur_shutter == (0 if f in boundary else 0.35)

    lamps = {}

    def attach(c, name, data):
        lamps[name] = Item(data=data, keys={})
        return lamps[name]

    def lamp(c, name, *args):
        return attach(c, name, Item(use_temperature=False, temperature=0, keys={}))

    def record(obj, attr, frame, value):
        obj.keys.setdefault(attr, {})[frame] = value

    with patch.multiple('src.blender.build_pagoda_cycles', light=lamp, link=attach, key=record):
        light_tiers(None)
    assert len(lamps) == 46
    for tier, (hit, z, _, _, peak) in enumerate(IGNITIONS, 1):
        lamp = lamps[f'Pagoda dusk core {z}'].data
        rings = [lamps[f'Pagoda eave {tier}.{j}'] for j in range(8)]
        assert all(o.data is rings[0].data and not o.keys['hide_render'][hit] for o in rings)
        for light, f in ((lamp, hit), (rings[0].data, hit + 2)):
            assert light.use_temperature and light.temperature == 2200
            watts = light.keys['energy']
            assert watts[f - 1] == 0 < watts[f] < watts[f + 5]
            assert watts[f + 5] > watts[LAST] > 0
        assert lamp.keys['energy'][LAST] == peak
    return dict(
        shutter_samples=LAST,
        zero_frames=len(boundary),
        full_shutter=LAST - len(boundary),
        lit_eaves=40,
        ignitions=[a[0] for a in IGNITIONS],
        method='offline RNA doubles',
    )


def main():
    info = {'motion': motion_contract()}
    sources = [
        f
        for d in ('src', 'tools', 'cloud_render', 'audio')
        for f in (ROOT / d).rglob('*.py')
        if not {'output', 'cache', '__pycache__'} & set(f.relative_to(ROOT).parts)
    ]
    for f in sources:
        py_compile.compile(str(f), doraise=True)
    info['compiled'] = len(sources)
    scripts = list((ROOT / 'cloud_render').glob('*.sh'))
    for p in scripts:
        subprocess.run(['bash', '-n', str(p)], check=True)
        assert p.stat().st_mode & 0o111
    info['shell_syntax'] = len(scripts)
    files = checked_files(decode=True)
    info['maps'] = len(files)
    info['map_bytes'] = sum(f.stat().st_size for f in files)
    assert FILE.read_text() == schedule()
    lookdev = (ROOT / 'cloud_render/lookdev_v2.sh').read_text()
    assert ' '.join(f'{f:04d}' for f in STILLS) in lookdev
    assert 'v2_review_jpeg.tar' in lookdev and '*.png' not in lookdev
    from cloud_render.perf_v2 import stats

    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        assert stats(folder)['within_18_seconds'] is None and stats(folder)['within_9_seconds'] is None
        (folder / 'gpu-mib.log').write_text('13000\n46101\n')
        (folder / 'frames.jsonl').write_text('{"frame": 1, "seconds": 17}\n{"frame": 2, "seconds": 20}\n')
        perf = stats(folder)
        assert (
            not perf['within_9_seconds']
            and not perf['within_18_seconds']
            and not perf['under_45_GiB']
            and perf['mean_seconds_per_frame'] == 18.5
        )
    q = queues()
    pool = [frames(','.join(z)) for z in q.values()]
    assert sorted(sum(pool, [])) == list(range(1, LAST + 1))
    info['pool'] = [len(r) for r in pool]
    assert json.loads(EDL.read_text()) == edl()
    for wrong in ('0', '1801', '1,1', '1:4:0', '90:20', '2:5,4'):
        reject(frames, wrong)
    for wrong in (
        '0p',
        '1081v',
        '1080x1080',
        '1280x900',
        '1201x675',
        '1920x1920',
        '1920x1079',
        '16x9',
        '1080',
        '9:16',
    ):
        reject(resolution, wrong)
    for path in ('web/dist', 'final_deliverables', 'textures_v2', 'web/../final_deliverables/child'):
        reject(safe_output, ROOT / path)
    for j in range(12):
        with (
            Image.open(ROOT / f'web/public/assets/signs/sign{j}.png') as p,
            Image.open(ROOT / f'web/public/assets/signs/sign{j}_height.png') as mask,
        ):
            assert p.size == mask.size and mask.getextrema() == (0, 255)
    info['audio'] = check_audio()
    info['scene'] = scene_contract()
    digest = revision()
    with tempfile.TemporaryDirectory() as tmp:
        test = Path(tmp).resolve()
        meta = json.loads((DIRECTORY / 'MANIFEST.json').read_text())
        (test / 'MANIFEST.json').write_text(json.dumps(meta))
        reject(checked_files, test)
        first = next(iter(next(iter(meta['assets'].values()))['maps'].values()))
        bad = test / first['file']
        invalid = bytearray((DIRECTORY / bad.name).read_bytes())
        invalid[len(invalid) // 2] ^= 1
        bad.write_bytes(invalid)
        try:
            checked_files(test)
        except ValueError as exc:
            assert 'SHA-256 mismatch' in str(exc)
        else:
            raise AssertionError('Silent single-byte corruption')
        meta['assets']['mural_liao']['maps']['normal']['colorspace'] = 'sRGB'
        (test / 'MANIFEST.json').write_text(json.dumps(meta))
        reject(manifest, test)
        trim(edl(), WAV, test / 'short.wav')
        info['edl'] = dict(frames=edl()['frames'], seconds=edl()['duration_s'], samples=2304000)
        for aspect in ASPECTS:
            other = ASPECTS[1 - ASPECTS.index(aspect)]
            for w, h in ((1920, 1080), (2560, 1440), (960, 540)):
                expected = (w, h) if aspect == '16x9' else (h, w)
                assert resolution('x'.join(map(str, expected))) == expected
                short = f'{h}' + ('p' if aspect == '16x9' else 'v')
                assert resolution(short) == expected
                assert parse(['--mode', 'final', '--res', short]).aspect == aspect
                reject(parse, ['--mode', 'final', '--aspect', other, '--res', short])
            for mode, num in (('lookdev', 8), ('animatic', 900), ('final', 1800)):
                opt = parse(['--mode', mode, '--aspect', aspect, '--dry-run'])
                assert len(opt.frames) == num and opt.out.name == f'v2_{mode}_{aspect}'
                assert opt.res[0] / opt.res[1] == gate(aspect)[0] / gate(aspect)[1]
                if mode != 'animatic':
                    assert opt.samples == 32
                if mode == 'lookdev':
                    assert opt.frames == list(STILLS)
            for worker in range(1, 5):
                cmd = command(worker, aspect)
                o = parse(cmd[cmd.index('--') + 1 :])
                assert (
                    o.frames == pool[worker - 1]
                    and o.samples == 32
                    and o.out.name == f'w{worker}'
                    and o.out.parent.name == f'v2_final_{aspect}'
                )
            folder = test / aspect
            folder.mkdir()
            fixture(folder, aspect, digest)
            info[aspect] = 'PASS'
    assert revision() == digest
    info.update(
        status='PASS',
        source=digest,
        stills=STILLS,
        shots=len(ACTS),
        cuts=CUTS,
        match=MATCH,
        locks=SEATS,
        negative_controls=[
            'frame ranges',
            'orientation',
            'non-native aspect',
            'protected paths',
            'missing files',
            'single byte corruption',
            'colour space',
            'truncation',
            'resume and receipt mismatch',
        ],
        scope='Offline asset, kinematic, CLI, schedule, playback and resume checks. No Cycles or GPU performance claim.',
    )
    (ROOT / 'docs/kit_checks_v2.json').write_text(json.dumps(info, indent=2) + '\n')
    print(json.dumps(info, indent=2))


if __name__ == '__main__':
    main()
