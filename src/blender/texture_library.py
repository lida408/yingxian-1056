"""Immutable V2 asset contract, usable by stock Python and Blender's Python."""

import json
from hashlib import sha256

from src.geometry_kernel.specs import ROOT

DIRECTORY = ROOT / 'textures_v2'
PBR = {'basecolor', 'normal', 'roughness', 'disp'}
GILDING = {'mural_liao', 'liao_caisson_ceiling', 'polychrome_beam', 'buddha_gold_patina'}
CLAMP = {'mural_liao', 'liao_caisson_ceiling', 'cypress_branch_a', 'cypress_branch_b'}
STRIPS = {'red_wall_weathered', 'polychrome_beam', 'hengshan_skyline_near', 'hengshan_skyline_far'}
MAPS = {
    **{k: PBR | {'metallic'} for k in GILDING},
    **{
        k: PBR
        for k in (
            'red_wall_weathered',
            'roof_tiles_snow',
            'shanxi_grey_brick',
            'shanxi_winter_ground',
            'shanxi_snow_fields_aerial',
            'courtyard_bluestone_snow',
        )
    },
    **{
        k: {'rgba', 'normal', 'roughness', 'translucency'} for k in ('cypress_branch_a', 'cypress_branch_b')
    },
    'hengshan_skyline_near': {'rgba'},
    'hengshan_skyline_far': {'rgba'},
}


def manifest(directory=DIRECTORY):
    data = json.loads((directory / 'MANIFEST.json').read_bytes())
    if data.get('version') != 'v2.0' or set(data['assets']) != set(MAPS):
        raise ValueError('Expected all fourteen V3 texture families')
    for key, asset in data['assets'].items():
        repeat = 'clamp_xy' if key in CLAMP else 'wrap_x_clamp_y' if key in STRIPS else 'wrap_xy'
        if asset['tiling'] != repeat or set(asset['maps']) != MAPS[key]:
            raise ValueError('Texture or UV contract: ' + key)
        for role, entry in asset['maps'].items():
            expected = key + '_' + role + ('.png' if role == 'rgba' else '.jpg')
            if entry['file'] != expected or entry['colorspace'] != (
                'sRGB' if role in ('rgba', 'basecolor') else 'Non-Color'
            ):
                raise ValueError('Invalid map: ' + expected)
            if role == 'disp' and entry.get('midlevel') != 0.5:
                raise ValueError(expected)
    return data['assets']


def checked_files(directory=DIRECTORY, decode=False):
    assets = manifest(directory)
    paths = []
    for family in assets.values():
        for entry in family['maps'].values():
            p = directory / entry['file']
            if p.is_symlink() or not p.is_file() or p.stat().st_size != entry['bytes']:
                raise ValueError('Missing or truncated V2 map: ' + p.name)
            h = sha256()
            with p.open('rb') as stream:
                for chunk in iter(lambda: stream.read(1024**2), b''):
                    h.update(chunk)
            if h.hexdigest() != entry['sha256']:
                raise ValueError('V2 texture SHA-256 mismatch: ' + p.name)
            if decode:
                from PIL import Image

                with Image.open(p) as im:
                    im.load()
                    if im.size != (entry['width'], entry['height']) or im.mode != entry['mode']:
                        raise ValueError('Invalid texture metadata: ' + p.name)
                    if im.mode == 'RGBA' and im.getextrema()[3] != (0, 255):
                        raise ValueError('Lost cutout: ' + p.name)
            paths.append(p)
    if len(set(paths)) != 54:
        raise ValueError('Expected 54 distinct files')
    return sorted(paths)
