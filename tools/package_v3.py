"""Prepare and independently extract the offline G4 V3 Snowscape & Authentic Plaques handoff."""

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

NAME = 'Yingxian1056-G4-V3'
DEST = safe_output(ROOT / 'handoff' / f'{NAME}.zip')
DENY = {
    'raw',
    'qc',
    'node_modules',
    'final_deliverables',
    'final_deliverables_v2',
    'cache',
    'output',
    'stems',
    '__pycache__',
    '.venv',
}
INCLUDE = (
    'src/**/*.py',
    'requirements.txt',
    'cloud_render/*.py',
    'cloud_render/setup_g4.sh',
    'cloud_render/blender_g4.sh',
    'cloud_render/animatic_540p.sh',
    'cloud_render/lookdev_v2.sh',
    'cloud_render/run_final_v2.sh',
    'cloud_render/short45_edl.json',
    'cloud_render/final_pool_v2.txt',
    'audio/render_audio.py',
    'audio/build_soundscape.py',
    'audio/sources/*.wav',
    'audio/yingxian_master.wav',
    'audio/mastering_v2.json',
    'audio/cues.json',
    'reference_pack/**/*.json',
    'web/public/assets/signs/*.png',
    'textures_v2/MANIFEST.json',
    'docs/dougong_54_catalog.json',
    'docs/geometry_film.json',
    'docs/assembly_v2.json',
    'docs/camera_gate_v2.json',
    'docs/kit_checks_v2.json',
    'tools/check_kit.py',
    'tools/camera_gate.py',
    'tools/check_assembly_v2.py',
    'tools/check_shaders_v2.py',
    'tools/add_titles_v3.py',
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
    assert sum(n.startswith('textures_v2/') for n in paths) == 55
    assert sum(n.startswith('web/') for n in paths) >= 50
    return paths


def checks():
    rev = revision()
    for key in ('kit_checks_v2', 'camera_gate_v2', 'geometry_film'):
        row = json.loads((ROOT / f'docs/{key}.json').read_text())
        if row['status'] != 'PASS' or (key.endswith('v2') and row['source'] != rev):
            raise ValueError('Stale checks in ' + key)
        if key == 'kit_checks_v2':
            assert row['maps'] == 54 and row['stills'] == list(STILLS_V2)
            totals = row['scene']
        if key == 'geometry_film':
            assert all(totals[k] == row[k] for k in ('instances', 'triangles'))
    return rev


def smoke(archive, expected, digest):
    with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(archive) as z:
        root = Path(tmp) / NAME
        items = z.infolist()
        assert len(items) == len(expected) + 1 and z.testzip() is None
        records = z.read(NAME + '/CONTENTS.sha256').decode().splitlines()
        receipts = {name: sha for sha, name in (line.split('  ', 1) for line in records)}
        assert receipts == expected
        for item in items:
            name = item.filename[len(NAME) + 1 :]
            valid_name(name)
            f = root / name
            f.parent.mkdir(parents=True, exist_ok=True)
            with f.open('xb') as out:
                out.write(z.read(item))
            f.chmod((item.external_attr >> 16) & 0o777)
            if name != 'CONTENTS.sha256':
                assert sha256(f.read_bytes()).hexdigest() == expected[name], name
        for mode in ('lookdev', 'final'):
            for aspect in ASPECTS:
                cmd = [
                    sys.executable, '-I', '-B',
                    'src/blender/render_cli.py', '--mode', mode, '--aspect', aspect, '--dry-run',
                ]
                if aspect == '9x16':
                    cmd += ['--res', '1080x1920']
                rows = subprocess.check_output(cmd, cwd=root, text=True).splitlines()
                params, report = map(json.loads, rows)
                assert params['revision'] == digest and params['aspect'] == aspect
                assert report['status'] == 'PASS' and report['verified_maps'] == 54


def add(z, name, data, mode):
    info = zipfile.ZipInfo(NAME + '/' + name, date_time=(2026, 12, 27, 0, 0, 0))
    info.create_system = 3
    info.external_attr = (stat.S_IFREG | mode) << 16
    z.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=8)


def main():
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
                add(z, name, data, mode)
                expected[name] = sha256(data).hexdigest()
            rows = ''.join(f'{code}  {name}\n' for name, code in expected.items())
            add(z, 'CONTENTS.sha256', rows.encode(), 0o644)
        smoke(archive, expected, digest)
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
                mb=round(DEST.stat().st_size / 1048576, 1),
                payload=len(expected),
                sha256=sha,
                revision=digest,
            ),
            indent=2,
        )
    )


if __name__ == '__main__':
    main()
