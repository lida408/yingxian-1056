"""Prepare and independently extract the offline G4 V2 handoff. Never build the exhibition."""

import json
import os
import stat
import subprocess
import sys
import tempfile
import zipfile
from hashlib import sha256
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.blender.cinematography import ASPECTS, STILLS_V2
from src.blender.render_cli import revision, safe_output
from src.blender.texture_library import checked_files

NAME = 'Yingxian1056-G4-V2'
DEST = safe_output(ROOT / 'handoff' / f'{NAME}.zip')
DENY = {
    'raw',
    'qc',
    'node_modules',
    'final_deliverables',
    'cache',
    'output',
    'stems',
    '__pycache__',
    '.venv',
}
INCLUDE = (
    'src/**/*.py',
    'requirements.txt',
    'BRIEF_V2_CINEMA_50X_ASTRA63.md',
    'cloud_render/*.py',
    'cloud_render/setup_g4.sh',
    'cloud_render/blender_g4.sh',
    'cloud_render/animatic_540p.sh',
    'cloud_render/lookdev_v2.sh',
    'cloud_render/run_final_v2.sh',
    'cloud_render/short45_edl.json',
    'cloud_render/final_pool_v2.txt',
    'cloud_render/HANDOFF_V2.md',
    'audio/render_audio.py',
    'audio/build_soundscape.py',
    'audio/sources/*.wav',
    'audio/yingxian_master.wav',
    'audio/mastering_v2.json',
    'audio/cues.json',
    'reference_pack/**/*.json',
    'reference_pack/**/*.md',
    'reference_pack/**/*.jpg',
    'web/public/assets/signs/*.png',
    'textures_v2/MANIFEST.json',
    'docs/dougong_54_catalog.json',
    'docs/geometry_film.json',
    'docs/geometry_web.json',
    'docs/assembly_v2.json',
    'docs/camera_gate_v2.json',
    'docs/kit_checks_v2.json',
    'docs/camera_samples_v2.json',
    'docs/MaShanZheng-OFL.txt',
    'tools/check_kit.py',
    'tools/camera_gate.py',
    'tools/film_views.py',
    'tools/check_joints.py',
    'tools/check_assembly_v2.py',
    'tools/check_shaders_v2.py',
    'tools/test_negative.py',
)


def valid_name(name):
    path = PurePosixPath(name)
    if path.is_absolute() or '..' in path.parts or '\\' in name or set(path.parts) & DENY:
        raise ValueError(name)
    if any(p.startswith('.') for p in path.parts) or path.suffix in {'.zip', '.pyc', '.tar', '.mp4'}:
        raise ValueError(name)
    if path.parts[0] == 'web' and not name.startswith('web/public/assets/signs/'):
        raise ValueError(name)


def inputs():
    selected = set(checked_files())
    for pattern in INCLUDE:
        files = list(ROOT.glob(pattern))
        if not files:
            raise FileNotFoundError(pattern)
        selected.update(files)
    paths = {}
    for p in sorted(selected):
        name = p.relative_to(ROOT).as_posix()
        valid_name(name)
        if not p.is_file() or p.is_symlink() or p.resolve() != p:
            raise ValueError(name)
        paths[name] = p
    assert sum(n.startswith('textures_v2/') for n in paths) == 47
    assert sum(n.startswith('audio/sources/') for n in paths) == 5
    assert sum(n.startswith('web/') for n in paths) == 24
    assert sum(n.startswith('reference_pack/photos/') and n.endswith('.jpg') for n in paths) == 14
    return paths


def checks():
    rev = revision()
    for key in ('kit_checks_v2', 'camera_gate_v2', 'geometry_film', 'geometry_web'):
        row = json.loads((ROOT / f'docs/{key}.json').read_text())
        if row['status'] != 'PASS' or (key.endswith('v2') and row['source'] != rev):
            raise ValueError('Stale checks in ' + key)
        if key == 'kit_checks_v2':
            assert row['maps'] == 46 and row['stills'] == list(STILLS_V2)
            totals = row['scene']
        if key == 'geometry_film':
            assert all(totals[k] == row[k] for k in ('instances', 'triangles'))
    return rev


def smoke(archive, expected, digest):
    with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(archive) as z:
        root = Path(tmp) / NAME
        items = z.infolist()
        assert len(items) == len(expected) + 1 and z.testzip() is None
        assert all(i.filename.startswith(NAME + '/') for i in items)
        records = z.read(NAME + '/CONTENTS.sha256').decode().splitlines()
        receipts = {name: sha for sha, name in (line.split('  ', 1) for line in records)}
        assert receipts == expected
        for item in items:
            name = item.filename[len(NAME) + 1 :]
            valid_name(name)
            assert stat.S_ISREG(item.external_attr >> 16)
            f = root / name
            f.parent.mkdir(parents=True, exist_ok=True)
            with f.open('xb') as out:
                out.write(z.read(item))
            f.chmod((item.external_attr >> 16) & 0o777)
            if name != 'CONTENTS.sha256':
                assert sha256(f.read_bytes()).hexdigest() == expected[name], name
            if name.endswith('.sh'):
                assert os.access(f, os.X_OK), name
                subprocess.run(['bash', '-n', str(f)], check=True)
        for mode in ('lookdev', 'final'):
            for aspect in ASPECTS:
                cmd = [
                    sys.executable,
                    '-I',
                    '-B',
                    'src/blender/render_cli.py',
                    '--mode',
                    mode,
                    '--aspect',
                    aspect,
                    '--dry-run',
                ]
                if aspect == '9x16':
                    cmd += ['--res', '1080x1920']
                rows = subprocess.check_output(cmd, cwd=root, text=True).splitlines()
                params, report = map(json.loads, rows)
                assert params['revision'] == digest and params['aspect'] == aspect
                assert params['res'] == ([1920, 1080] if aspect == '16x9' else [1080, 1920])
                assert params['frames'] == (8 if mode == 'lookdev' else 1800)
                assert report['status'] == 'PASS' and report['stills'] == list(STILLS_V2)
        assert not (root / 'cloud_render/output').exists()


def add(z, name, data, mode):
    # Use a consistent timestamp for repeatable byte-for-byte builds.
    info = zipfile.ZipInfo(NAME + '/' + name, date_time=(2026, 12, 26, 0, 0, 0))
    info.create_system = 3
    info.external_attr = (stat.S_IFREG | mode) << 16
    z.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=8)


def main():
    if not __debug__:
        raise RuntimeError('Run with assertions enabled')
    digest = checks()
    files = inputs()
    DEST.parent.mkdir(exist_ok=True)
    expected = {}
    with tempfile.TemporaryDirectory(dir=DEST.parent) as tmp:
        archive = Path(tmp) / DEST.name
        with zipfile.ZipFile(archive, 'x') as z:
            for name, p in sorted(files.items()):
                data = p.read_bytes()
                mode = 0o755 if p.suffix == '.sh' else 0o644
                if mode == 0o755 and not os.access(p, os.X_OK):
                    raise ValueError(name)
                add(z, name, data, mode)
                expected[name] = sha256(data).hexdigest()
            rows = ''.join(f'{code}  {name}\n' for name, code in expected.items())
            add(z, 'CONTENTS.sha256', rows.encode(), 0o644)
        smoke(archive, expected, digest)
        if digest != revision():
            raise RuntimeError('Source changed while building the kit')
        sha = sha256(archive.read_bytes()).hexdigest()
        note = archive.with_suffix('.sha256')
        note.write_text(f'{sha}  {DEST.name}\n')
        archive.replace(DEST)
        note.replace(DEST.with_suffix('.sha256'))
    print(
        json.dumps(
            dict(
                status='PASS',
                archive=DEST.name,
                bytes=DEST.stat().st_size,
                payload=len(expected),
                sha256=sha,
                revision=digest,
                extracted_dry_runs=4,
            ),
            indent=2,
        )
    )


if __name__ == '__main__':
    main()
