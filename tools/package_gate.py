"""Bundle the public web distribution and a separate Phase B kit. Never contacts any render service."""

import hashlib
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.blender.render_cli import revision


def inputs():
    for pat in (
        'src/**/*.py',
        'cloud_render/*.py',
        'cloud_render/*.sh',
        'cloud_render/*.md',
        'cloud_render/*.txt',
        'docs/dougong_54_catalog.json',
        'docs/audit.md',
        'docs/geometry_*.json',
        'docs/camera_gate.json',
        'docs/kit_checks.json',
        'reference_pack/*json',
        'web/public/assets/signs/*.png',
        'audio/yingxian-1056.wav',
        'audio/cues.json',
        'audio/mastering.json',
    ):
        yield from sorted(ROOT.glob(pat))


def web_archive():
    root = ROOT / 'web/dist'
    target = ROOT / 'handoff/Yingxian1056-Web.zip'
    tmp = target.with_suffix('.part')
    with zipfile.ZipFile(tmp, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for p in sorted(root.rglob('*')):
            if p.is_file() and not p.name.startswith('.'):
                z.write(p, p.relative_to(root).as_posix())
    with zipfile.ZipFile(tmp) as z:
        assert z.testzip() is None and 'index.html' in z.namelist()
        print(target.name, len(z.namelist()), 'site files')
    tmp.replace(target)
    target.with_suffix('.sha256').write_text(
        hashlib.sha256(target.read_bytes()).hexdigest() + '  ' + target.name + '\n'
    )


def main():
    target = ROOT / 'handoff/Yingxian1056-G4.zip'
    target.parent.mkdir(exist_ok=True)
    web_archive()
    tmp = target.with_suffix('.part')
    files = {p.relative_to(ROOT).as_posix(): p for p in inputs()}
    assert 'audio/yingxian-1056.wav' in files
    checks = []
    with zipfile.ZipFile(tmp, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=5) as z:
        for name, p in sorted(files.items()):
            checks.append(hashlib.sha256(p.read_bytes()).hexdigest() + '  ' + name)
            z.write(p, 'Yingxian1056/' + name)
        z.writestr('Yingxian1056/CONTENTS.sha256', '\n'.join(checks) + '\n')
    with zipfile.ZipFile(tmp) as z:
        assert z.testzip() is None
        for line in checks:
            code, name = line.split('  ', 1)
            assert code == hashlib.sha256(z.read('Yingxian1056/' + name)).hexdigest()
    tmp.replace(target)
    target.with_suffix('.sha256').write_text(
        hashlib.sha256(target.read_bytes()).hexdigest() + '  ' + target.name + '\n'
    )
    print(target.name, target.stat().st_size, len(files), 'files', revision())


if __name__ == '__main__':
    main()
