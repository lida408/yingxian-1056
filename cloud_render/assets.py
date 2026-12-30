"""Resolve the reference pack's CC0 files from Poly Haven. Atomic cache with hash checks."""

import argparse
import hashlib
import json
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACK = json.loads((ROOT / 'reference_pack/polyhaven_cc0_catalog.json').read_text())
CURL = [
    'curl',
    '--fail',
    '--silent',
    '--show-error',
    '--location',
    '--retry',
    '3',
    '--connect-timeout',
    '15',
    '--max-time',
    '300',
    '--user-agent',
    'Yingxian1056/1.0 educational rendering',
]
TEXTURES = dict(
    wood='aged_structural_timber_dougong',
    lacquer='vermilion_lacquered_columns',
    clay='liao_clay_roof_tiles',
    stone='stone_podium_and_courtyard',
    plaster='weathered_wall_plaster',
    metal='iron_spire_and_chains',
    bark='ancient_cypress_bark',
    snow='winter_snow_dust',
)


def acquire(entry, dest):
    if not entry['url'].startswith('https://'):
        raise ValueError(entry['url'])

    def valid(p):
        return (
            p.exists()
            and p.stat().st_size == entry['size']
            and hashlib.md5(p.read_bytes()).hexdigest() == entry['md5']
        )

    if not valid(dest):
        with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
            part = Path(tmp) / dest.name
            subprocess.run(CURL + [entry['url'], '-o', str(part)], check=True)
            if not valid(part):
                raise RuntimeError('Incomplete asset ' + entry['url'])
            part.replace(dest)
    print('verified', dest.name, entry['size'], flush=True)


def main(web=False):
    dest = ROOT / ('web/public/assets/pbr' if web else 'cloud_render/cache/pbr')
    dest.mkdir(parents=True, exist_ok=True)
    slugs = {k: PACK['textures'][v][0] for k, v in TEXTURES.items()}
    slugs['paving'] = PACK['textures']['stone_podium_and_courtyard'][2]
    if web:
        slugs = {k: slugs[k] for k in ('wood', 'paving', 'plaster')}
    else:
        slugs.update(
            dawn=PACK['hdris']['shanxi_winter_dawn_hero'], golden=PACK['hdris']['shanxi_golden_hour_1056']
        )
    manifest = {}
    res = '1k' if web else '4k'
    for key, slug in slugs.items():
        tables = json.loads(subprocess.check_output(CURL + ['https://api.polyhaven.com/files/' + slug]))
        for field in (
            ['hdri']
            if 'hdri' in tables
            else ['Diffuse', 'nor_gl']
            if web
            else ['Diffuse', 'nor_gl', 'Rough', 'Displacement', 'AO']
        ):
            files = tables[field][res]
            if not web and field != 'hdri' and 'jpg' not in files:
                raise ValueError(f'{slug}/{field} has no compatible 4K JPG')
            fmt = (
                ('exr' if 'exr' in files else 'hdr')
                if field == 'hdri'
                else ('jpg' if 'jpg' in files else 'png')
            )
            name = f'{key}_{field}.{fmt}'
            acquire(files[fmt], dest / name)
            manifest[name] = dict(asset=slug, **files[fmt])
    (dest / 'sources.json').write_text(json.dumps(manifest, indent=2) + '\n')


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--web', action='store_true')
    main(p.parse_args().web)
