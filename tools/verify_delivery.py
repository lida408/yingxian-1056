"""Check published bundle, aligned PCM, cue-to-hinge mapping and gate records."""

import json
import subprocess
import sys
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from audio.build_soundscape import measure
from src.blender.cinematography import FPS, LAST, STEPS, STILLS, TEMPLE, WIND_BELLS, WOOD
from src.blender.render_cli import revision


def read(name):
    return json.loads((ROOT / name).read_text())


def media(path):
    output = json.loads(
        subprocess.check_output(
            [
                'ffprobe',
                '-v',
                'error',
                '-select_streams',
                'a:0',
                '-show_entries',
                'stream=sample_rate,codec_name,duration,channels,nb_frames,duration_ts,time_base',
                '-of',
                'json',
                str(path),
            ]
        )
    )
    return output['streams'][0]


def check_audio():
    out = ROOT / 'audio'
    wav = out / 'yingxian-1056.wav'
    sheet = read('audio/cues.json')
    cues = sheet['events']
    assert [(e['frame'], e['bell_id']) for e in cues if e['layer'] == 'eaves'] == WIND_BELLS
    for layer, wanted in [('steps', STEPS), ('timber', WOOD), ('temple', TEMPLE)]:
        assert tuple(e['frame'] for e in cues if e['layer'] == layer) == wanted
    for e in cues:
        assert e['sample'] == (e['frame'] - 1) * 48000 // FPS
        assert e['sample'] >= 0 and e['sample'] + round(e['duration'] * 48000) <= LAST * 2000
    master = read('audio/mastering.json')
    assert sha256(wav.read_bytes()).hexdigest() == master['master_sha256']
    for name, digest in master['sources'].items():
        assert sha256((out / 'sources' / name).read_bytes()).hexdigest() == digest
    for path in [wav, *sorted((out / 'stems').glob('*.wav'))]:
        meta = media(path)
        assert (
            meta['codec_name'] == 'pcm_s24le' and meta['channels'] == 2 and meta['sample_rate'] == '48000'
        )
        assert meta['duration_ts'] == 3600000
    mp3 = wav.with_suffix('.mp3')
    assert abs(float(media(mp3)['duration']) - 75) < 0.1
    subprocess.run(['ffmpeg', '-v', 'error', '-xerror', '-i', str(mp3), '-f', 'null', '-'], check=True)
    stats = measure(path=wav)
    assert abs(stats['i'] + 14) < 0.1 and -1.61 <= stats['tp'] <= -1.49
    assert len(cues) == master['cues']
    return dict(events=len(cues), peak=stats['tp'], lufs=stats['i'], seconds=75)


def check_web():
    prod = ROOT / 'web/dist'
    assert (prod / 'index.html').is_file()
    for sub in (ROOT / 'web/public').rglob('*'):
        if sub.is_file() and not sub.name.startswith('.'):
            rel = sub.relative_to(ROOT / 'web/public')
            assert (prod / rel).read_bytes() == sub.read_bytes(), rel
    zpath = ROOT / 'handoff/Yingxian1056-Web.zip'
    assert sha256(zpath.read_bytes()).hexdigest() == zpath.with_suffix('.sha256').read_text().split()[0]
    with ZipFile(zpath) as z:
        site = {
            p.relative_to(prod).as_posix(): p
            for p in prod.rglob('*')
            if p.is_file() and not p.name.startswith('.')
        }
        assert set(z.namelist()) == set(site)
        for f, p in site.items():
            assert z.read(f) == p.read_bytes(), f
    glb = read('docs/glb_checks.json')
    geo = read('docs/geometry_web.json')
    assert glb['pagoda']['instances'] == geo['instances'] and glb['pagoda']['triangles'] == geo['triangles']
    ux = read('renders_local_check/ux.json')
    assert not ux['errors']
    assert any(len(r.get('levels', [])) == 9 for r in ux['metrics'])
    assert any(
        r.get('profiles') == 54 and r['timbers'] == glb['museum']['instances'] for r in ux['metrics']
    )
    for entry in ux['metrics']:
        if 'name' in entry:
            assert (ROOT / 'renders_local_check' / ('web-' + entry['name'] + '.png')).is_file()
    return dict(
        archive=zpath.name,
        bytes=zpath.stat().st_size,
        browser=ux['browser'],
        captured=sum('name' in r for r in ux['metrics']),
        glb=glb,
    )


def check_package():
    zpath = ROOT / 'handoff/Yingxian1056-G4.zip'
    assert sha256(zpath.read_bytes()).hexdigest() == zpath.with_suffix('.sha256').read_text().split()[0]
    assert revision() == read('docs/kit_checks.json')['source']
    with TemporaryDirectory() as temp, ZipFile(zpath) as z:
        assert not z.testzip()
        for p in z.namelist():
            assert p.startswith('Yingxian1056/') and '..' not in Path(p).parts
            if p.endswith('.sh'):
                assert (z.getinfo(p).external_attr >> 16) & 0o111
        z.extractall(temp)
        base = Path(temp) / 'Yingxian1056'
        for line in (base / 'CONTENTS.sha256').read_text().splitlines():
            code, name = line.split('  ', 1)
            assert sha256((base / name).read_bytes()).hexdigest() == code
        for mode, total in [('lookdev', 6), ('animatic', 900), ('final', 1800)]:
            cmd = [sys.executable, 'src/blender/render_cli.py', '--mode', mode, '--dry-run']
            parsed = json.loads(subprocess.check_output(cmd, cwd=base))
            assert parsed['revision'] == revision() and parsed['frames'] == total
        assert (
            len(
                subprocess.check_output(
                    [sys.executable, 'cloud_render/render_pool.py'], cwd=base
                ).splitlines()
            )
            == 4
        )
    return dict(name=zpath.name, bytes=zpath.stat().st_size, source=revision())


if __name__ == '__main__':
    assert all(
        read('docs/' + name + '.json')['status'] == 'PASS'
        for name in ('kit_checks', 'motion_checks', 'geometry_web', 'geometry_film', 'camera_gate')
    )
    assert read('docs/camera_gate.json')['lookdev'] == list(STILLS)
    assert not read('renders_local_check/views.json')['errors']
    payload = dict(audio=check_audio(), web=check_web(), package=check_package())
    (ROOT / 'docs/delivery_checks.json').write_text(json.dumps(payload, indent=2) + '\n')
    print(json.dumps(payload, ensure_ascii=False))
