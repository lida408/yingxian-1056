"""Shared datums. World units are metres. Stock and catalogue dimensions are mm."""

import json
from math import cos, pi
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = json.loads((ROOT / 'reference_pack/yingxian_measurements.json').read_text())
STORIES = SPEC['stories']
SPIRE = SPEC['iron_spire_m']
PODIUM = SPEC['podium_m']
CATALOG = json.loads((ROOT / 'docs/dougong_54_catalog.json').read_text())['profiles']
DOUGONG_TAXONOMY = {p['id']: p for p in CATALOG}
COS = cos(pi / 8)


def _bands():
    for idx, (lev, drop, pitch, rise, inset) in enumerate(
        [
            (1, 4.56, 1.84, 0.53, 1.66),
            (1, 0.04, 1.91, 0.49, 1.35),
            (3, 0.69, 2.30, 0.48, 1.70),
            (5, 0.96, 2.41, 0.46, 1.64),
            (7, 1.03, 2.30, 0.44, 1.57),
            (9, 0, None, 0.46, 1.90),
        ]
    ):
        st = STORIES[lev - 1]
        key = 'veranda' if not idx else 'outer'
        overhang = st['eave_overhang_' + ('main' if idx else 'veranda') + '_m']
        outer = st[key + '_diameter_m'] * COS / 2 + overhang
        if not idx:
            inner = st['outer_diameter_m'] * COS / 2
        elif lev == 9:
            inner = SPIRE['elements'][0]['radius_m'] * COS - 0.12
        else:
            inner = STORIES[lev]['outer_diameter_m'] * COS / 2 - 0.04
        z = st.get('z_top_m', st.get('z_eave_m')) - drop
        top = z + pitch if pitch else st['z_roof_apex_m']
        t = inset / (outer - inner)
        yield dict(
            level=lev,
            outer=outer,
            inner=inner,
            z=z,
            top=top,
            rise=rise,
            bearing=outer - inset,
            seat=z + (top - z) * (0.46 * t + 0.54 * t * t) - 0.76,
        )


EAVES = list(_bands())
