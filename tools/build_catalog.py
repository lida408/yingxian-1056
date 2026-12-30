"""Recompile the modelling schedule. See docs/audit.md for evidence and limits."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = json.loads((ROOT / 'reference_pack/yingxian_measurements.json').read_text())
module = spec['cai_fen_module_mm']
profiles = []
roles = dict(corner='转角', column='柱头', infill='正面补间', diagonal='斜面补间')
zones = dict(veranda='副阶', outer='外檐', inner='内槽', balcony='平座')
# (band, zone, tiers, down-levers, jump projection, allowable span)
schedule = [
    (1, 'veranda', 5, 0, 35, 96),
    (1, 'outer', 7, 2, 33, 92),
    (3, 'outer', 6, 1, 34, 90),
    (5, 'outer', 6, 2, 33, 86),
    (7, 'outer', 6, 1, 32, 82),
    (9, 'outer', 5, 0, 35, 78),
    (2, 'balcony', 5, 0, 34, 86),
    (4, 'balcony', 5, 0, 33, 82),
    (6, 'balcony', 5, 0, 32, 78),
    (8, 'balcony', 4, 0, 35, 74),
    (1, 'inner', 6, 1, 27, 90),
    (3, 'inner', 5, 0, 30, 88),
    (5, 'inner', 5, 1, 29, 84),
    (7, 'inner', 5, 0, 28, 80),
    (9, 'inner', 4, 0, 32, 76),
    (2, 'inner', 4, 0, 26, 74),
    (4, 'inner', 4, 0, 25, 72),
    (6, 'inner', 4, 0, 25, 70),
    (8, 'inner', 4, 0, 24, 68),
]
for level, zone, tiers, ang, step, span in schedule:
    st = spec['stories'][level - 1]
    floor = (level + 2) // 2
    fen = module['fen_unit_lower'] + (module['fen_unit_upper'] - module['fen_unit_lower']) * (level - 1) / 8
    allowed = (['corner', 'infill'] if level % 2 else ['corner']) if zone == 'inner' else list(roles)
    for k, role in enumerate(allowed):
        fill = role in ('infill', 'diagonal')
        plinth = ('post' if role == 'diagonal' and level == 1 else 'hump') if fill else 'plain'
        rhythm = (
            'skip'
            if (zone == 'outer' and tiers >= 6 and role != 'infill') or role == 'diagonal'
            else 'full'
        )
        reach = step + [0, 0, -1, -3][k]
        width = span + [0, -4, -8, -12][k]
        prefix = f'{floor}F' if level % 2 else f'{floor}F平座层'
        profiles.append(
            dict(
                id=f'D{len(profiles) + 1:02}',
                level=level,
                story=st['id'],
                name=prefix + ' ' + zones[zone] + roles[role] + '铺作',
                zone=zone,
                role=role,
                tiers=tiers,
                chao=tiers - 3 - ang,
                ang=ang,
                rhythm=rhythm,
                plinth=plinth,
                axes_deg=[-67.5, 0, 67.5] if role == 'corner' else [0],
                fen_mm=fen,
                step_fen=reach,
                span_fen=width,
                mm=dict(
                    cai_height=15 * fen,
                    cai_width=10 * fen,
                    zhi=6 * fen,
                    full=21 * fen,
                    jump=reach * fen,
                    span=width * fen,
                ),
                source='inferred inner schedule'
                if zone == 'inner'
                else 'pack tier family, reconstructed variant',
            )
        )
# Veranda corner only. Plate 04 suggests longer first and second courses
# than the upper tie. Widths are modelling dimensions, not survey data.
first = profiles[0]
assert first['zone'] == 'veranda' and first['role'] == 'corner'
first['turn_fen'] = dict(lower=134, upper=192, tie=96, pitch=46, lower_seat=46, upper_seat=65, blade=62)
first['span_fen'] = first['turn_fen']['upper']
first['mm']['span'] = first['span_fen'] * first['fen_mm']
first['mm']['lower'] = first['turn_fen']['lower'] * first['fen_mm']
first['mm']['tie'] = first['turn_fen']['tie'] * first['fen_mm']
assert len(profiles) == 54
data = dict(
    schema=1,
    title='佛宫寺释迦塔 · 斗栱研习目录',
    status='Parametric reconstruction. Exact fabrication parameters for this model only. See audit.md.',
    profiles=profiles,
)
(ROOT / 'docs/dougong_54_catalog.json').write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')
