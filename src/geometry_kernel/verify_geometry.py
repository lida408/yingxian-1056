"""Fail-closed structural and mesh preflight. Uses only the standard library.

Topology is exact on indexed prototype surfaces. Support is a broad-phase
connectivity test through transformed bounding boxes, with a 3 mm joint
allowance. A connected envelope is necessary but not sufficient for bearing.
Collision scope is the column grid and post/bracket exclusion volumes.
"""

import argparse
import json
import sys
from collections import Counter, defaultdict
from itertools import combinations, product
from math import dist, floor, hypot, isfinite
from pathlib import Path

if __package__ in ('', None):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    __package__ = 'src.geometry_kernel'
from .cinema_site import HOUSES, PANORAMAS, TREE_CARDS, FilmSheet
from .core import cross, dot, sub
from .interference import neighbours
from .model import tower
from .palette import PALETTE
from .plaques import text
from .specs import CATALOG, ROOT, SPEC, SPIRE, STORIES


def check(predicate, message):
    if not predicate:
        raise ValueError(message)


def sheet_topology(m):
    """The two open horizon rolls and cutout leaf sheets are not load-bearing solids."""
    check(m.kind in ('leaf', 'skyline') and len(m.uv) == 3 * len(m.faces), 'Unknown sheet or UV size')
    check(all(isfinite(x) for v in m.vertices for x in v), 'Invalid surface coordinate')
    check(all(0 <= x <= 1 for v in m.uv for x in v), 'Invalid cutout UV')
    oriented = Counter()
    for j, tri in enumerate(m.faces):
        a, b, c = [m.vertices[k] for k in tri]
        n = cross(sub(b, a), sub(c, a))
        check(hypot(*n) > 1e-9, 'Degenerate photographic sheet')
        if m.kind == 'skyline':
            check(dot(n, (*a[:2], 0)) < 0, 'Ridge facing away from camera')
        u, v, w = m.uv[j * 3 : j * 3 + 3]
        check(
            abs((v[0] - u[0]) * (w[1] - u[1]) - (w[0] - u[0]) * (v[1] - u[1])) > 1e-9, 'Degenerate sheet UV'
        )
        oriented.update(zip(tri, tri[1:] + tri[:1]))
    check(set(oriented.values()) == {1}, 'Wrong sheet winding')
    border = [(i, j) for i, j in oriented if (j, i) not in oriented]
    check(len(border) == (4 if m.kind == 'leaf' else len(m.vertices)), 'Unexpected sheet boundary')
    check(len(set(i for i, j in border)) == len(border) == len(m.vertices), 'Broken sheet edge loop')
    if m.kind == 'skyline':
        check(all(m.vertices[a][2] == m.vertices[b][2] for a, b in border), 'Vertical seam in horizon')


def topology(m):
    if isinstance(m, FilmSheet):
        return sheet_topology(m)
    check(len(m.vertices) >= 4 and m.volume > 0, 'Zero volume')
    check(all(isfinite(t) for v in m.vertices for t in v), 'Non-finite vertex')
    half = set()
    links = defaultdict(dict)
    for f in m.faces:
        a, b, c = [m.vertices[k] for k in f]
        check(hypot(*cross(sub(b, a), sub(c, a))) > 1e-16, 'Degenerate triangle')
        for i, j, k in [f, f[1:] + f[:1], f[2:] + f[:2]]:
            check((i, j) not in half, 'Inconsistent winding / shared edge')
            half.add((i, j))
            links[i][j] = k
    check(all((j, i) in half for i, j in half), 'Open edge')
    check(len(m.vertices) == len(links), 'Unused vertex')
    for adj in links.values():
        j = next(iter(adj))
        for _ in range(len(adj)):
            j = adj.pop(j)
        check(not adj, 'Bow-tie vertex')
    # A prototype may contain disconnected carved details. Check each shell.
    edges = defaultdict(list)
    for n, f in enumerate(m.faces):
        for i in f:
            edges[i].append(n)
    unseen = set(range(len(m.faces)))
    while unseen:
        stack = [unseen.pop()]
        vol = 0.0
        while stack:
            f = m.faces[stack.pop()]
            a, b, c = [m.vertices[k] for k in f]
            vol += dot(a, cross(b, c))
            for k in f:
                for n in edges[k]:
                    if n in unseen:
                        unseen.remove(n)
                        stack.append(n)
        check(vol > 0, 'Inverted shell')


def contacts(items, boxes, tolerance=0.00301):
    """Join supporting envelopes in size order. The ground is the root set."""
    parent = list(range(len(items) + 1))

    def root(a):
        while a != parent[a]:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    grid = defaultdict(list)
    broad = []
    anchor = len(items)
    for i, item in enumerate(items):
        if item.group == 'swift' or item.group == 'landscape' and isinstance(item.mesh, FilmSheet):
            continue
        lo, hi = boxes[i]
        if lo[2] <= tolerance:
            parent[i] = anchor
        cells = [
            range(floor((a - tolerance) / 1.15), floor((b + tolerance) / 1.15) + 1) for a, b in zip(lo, hi)
        ]
        large = len(cells[0]) * len(cells[1]) * len(cells[2]) > 2400
        if large:
            candidates = range(i)
            broad.append(i)
        else:
            candidates = set(broad)
            for key in product(*cells):
                candidates.update(grid[key])
                grid[key].append(i)
        for j in candidates:
            if items[j].group == 'swift':
                continue
            a, b = boxes[j]
            if (
                lo[0] <= b[0] + tolerance
                and lo[1] <= b[1] + tolerance
                and lo[2] <= b[2] + tolerance
                and hi[0] + tolerance >= a[0]
                and hi[1] + tolerance >= a[1]
                and hi[2] + tolerance >= a[2]
            ):
                u, v = root(i), root(j)
                if u != v:
                    parent[max(u, v)] = min(u, v)
    return [
        it
        for k, it in enumerate(items)
        if it.group != 'swift'
        and not (it.group == 'landscape' and isinstance(it.mesh, FilmSheet))
        and root(k) != root(anchor)
    ]


def grid_clearance(items, boxes):
    columns = [(k, it) for k, it in enumerate(items) if it.name == '柱' and 'axis_end' in it.meta]
    for level, st in enumerate(STORIES, 1):
        parts = Counter(it.meta['zone'] for _, it in columns if it.level == level)
        expect = dict(inner=8, **({'outer': 24} if level % 2 else {'balcony': 24}))
        if level == 1:
            expect['veranda'] = 24
        check(parts == expect, ('Post count', level, parts))
    errors = []
    for (_, a), (_, b) in combinations(columns, 2):
        if a.level != b.level:
            continue
        dist_min = dist(a.pos[:2], b.pos[:2]) - sum(dist(i.pos[:2], i.meta['axis_end'][:2]) for i in (a, b))
        if dist_min <= a.meta['radius'] + b.meta['radius']:
            errors.append(('post/post', a.pos, b.pos))
    for j, part in enumerate(items):
        if part.group != 'bracket':
            continue
        lo, hi = boxes[j]
        for k, col in columns:
            if lo[2] >= boxes[k][1][2] or hi[2] <= boxes[k][0][2]:
                continue
            r = col.meta['radius'] * 1.012
            # The whole tapered post is contained by this swept rectangle.
            x, y, _ = col.pos
            u, v, _ = col.meta['axis_end']
            dx = max(0, lo[0] - max(x, u), min(x, u) - hi[0])
            dy = max(0, lo[1] - max(y, v), min(y, v) - hi[1])
            if hypot(dx, dy) < r:
                errors.append(('post/bracket', col.pos, part.meta['assembly'], part.name))
    return len(columns), errors


def film_report(s):
    nodes = s.anchors['collections_v2']
    kinds = Counter(x['label'].split('/')[0] for x in nodes)
    check(kinds['town'] == 300 and kinds['grove'] >= 220 and kinds['hero'] >= 12, ('Environment counts', kinds))
    check(sum(k.startswith('town/') for k in s.film_library) == len(HOUSES), 'Missing town prototype')
    lots = []
    for ob in nodes:
        label = ob['label']
        if label.startswith('town/'):
            x, y, z = ob['position']
            check(108 <= hypot(x, y) <= 320 and (y >= 0 or abs(x) > 28), 'Avenue or town exclusion')
            check(all(max(abs(x - a), abs(y - b)) > 22 for a, b in lots), 'Two compounds occupy one block')
            lots.append((x, y))
    for k, v in s.film_library.items():
        parts = v.instances
        check(not contacts(parts, [i.bounds() for i in parts]), 'Unseated components in ' + k)
        if k.startswith('hero/'):
            check(
                45 <= sum(i.meta.get('texture') in TREE_CARDS for i in parts) <= 80,
                'Invalid botanical count',
            )
    tex = Counter(it.meta.get('texture') for it in s.instances if it.meta.get('texture'))
    check(
        set(tex)
        == set(PANORAMAS)
        | set(TREE_CARDS)
        | {
            'shanxi_grey_brick',
            'roof_tiles_snow',
            'shanxi_winter_ground',
            'shanxi_snow_fields_aerial',
            'courtyard_bluestone_snow',
            'liao_caisson_ceiling',
            'mural_liao',
            'polychrome_beam',
            'red_wall_weathered',
            'buddha_gold_patina',
        },
        'Surface assignments',
    )
    check(
        not any(i.name in ('柏叶', '树冠', '桧柏', '恒山', '莲座彩绘') for i in s.instances),
        'Legacy V1 decoration',
    )
    murals = [i for i in s.instances if i.meta.get('texture') == 'mural_liao']
    check(len(murals) == 6 and {i.meta['bay'] for i in murals} == {1, 2, 3, 5, 6, 7}, 'Mural bays')
    for m in murals:
        check(
            abs(m.mesh.bounds[0][1] * 2 - 4.65) < 1.0e-6 and abs(m.mesh.bounds[2][1] * 2 - 7.18) < 1.0e-6,
            'Panel extent',
        )
    for key, (radius, lo, hi) in PANORAMAS.items():
        (panel,) = [i for i in s.instances if i.meta.get('texture') == key]
        check(panel.mesh.bounds[2] == (lo, hi) and not panel.meta['shadow'], 'Horizon datum')
        check(all(abs(hypot(x, y) - radius) < 1e-6 for x, y, z in panel.mesh.vertices), 'Horizon radius')
    check(
        sum('placement' in i.meta for i in s.instances)
        == sum(len(s.film_library[p['label']].instances) for p in nodes),
        'Lost instance',
    )
    return dict(
        collection_instances=kinds,
        collection_prototypes=len(s.film_library),
        town_prototypes=len(HOUSES),
        texture_placements=tex,
        hero_cards_per_tree=sum(i.name == '柏枝卡' for i in s.film_library['hero/00'].instances),
        skyline_radii_m=[780, 1280],
        open_cutout_sheets=sum(isinstance(i.mesh, FilmSheet) for i in s.instances),
    )


def verify(s):
    items = s.instances
    types = {p['id'] for p in CATALOG}
    brackets = [i for i in items if i.group == 'bracket']
    check({i.meta['type_id'] for i in brackets} == types and len(types) == 54, 'Missing profiles')
    assemblies = defaultdict(list)
    for i in brackets:
        assemblies[i.meta['assembly']].append(i)
    check(len(assemblies) == SPEC['monument']['approx_dougong_sets'], 'Set count')
    signatures = {}
    for key, parts in assemblies.items():
        tid = parts[0].meta['type_id']
        check(len(set(i.meta['piece'] for i in parts)) == len(parts), 'Fused ID')
        check(sum(i.name == '栌斗' for i in parts) == 1, 'Missing cap')
        # Translation and rotation invariant geometry fingerprint, no IDs.
        signatures[tid] = tuple(
            (
                round(p.mesh.volume * p.scale[0] * p.scale[1] * p.scale[2], 10),
                round(dist(p.pos, parts[0].pos), 6),
            )
            for p in parts
        )
    check(len(set(signatures.values())) == 54, 'Duplicate built profiles')
    prototypes = {}
    for i in items:
        prototypes.setdefault(i.mesh, i)
        check(all(isfinite(v) for v in (*i.rot, *i.pos, *i.scale)) and min(i.scale) > 0, 'Bad transform')
        check(i.mat in PALETTE, 'Missing material ' + i.mat)
    for m, inst in prototypes.items():
        try:
            topology(m)
        except Exception as exc:
            raise ValueError((inst.group, inst.name, inst.pos, exc)) from exc
    boxes = [i.bounds() for i in items]
    z = max(b[1][2] for it, b in zip(items, boxes) if it.group == 'spire')
    check(abs(z - SPEC['monument']['total_height_m']) < 0.0001, ('Tip', z))
    check(all(a['z_top_m'] == b['z_base_m'] for a, b in zip(STORIES, STORIES[1:])), 'Broken bands')
    for level in (2, 4, 6, 8):
        check(
            sum(it.level == level and it.meta.get('ring') == 'outer' for it in items)
            == 8 * STORIES[level - 1]['diagonal_braces_per_face'],
            ('Lower truss count', level),
        )
    for band in range(6):
        parts = {i.name for i in items if i.meta.get('band') == band}
        check(
            {'板瓦', '筒瓦', '瓦当', '滴水', '飞椽', '圆椽', '脊兽'} <= parts,
            ('Missing roof courses', band, parts),
        )
    bells = Counter(i.meta['bell_id'] for i in items if i.name == '风铎')
    check(len(bells) == 48 and set(bells.values()) == {2}, 'Bell count')
    chains = Counter(i.meta['chain_id'] for i in items if i.name == '铁链')
    check(len(chains) == SPIRE['wind_chains']['count'] and min(chains.values()) > 80, 'Chains')
    check(
        {i.name for i in items if i.group == 'plaque' and i.mat.startswith('sign')}
        == {text(j) for j in [*range(8), 9, 10, 11]},
        'Plaques',
    )
    clashes = list(neighbours(brackets))
    check(not clashes, ('Overlapping adjacent brackets', len(clashes), clashes[:1]))
    posts, fatal = grid_clearance(items, boxes)
    unsupported = contacts(items, boxes)
    if unsupported:
        print('Disconnected:', Counter((it.group, it.name) for it in unsupported).most_common(40))
        print('First:', [(i.name, i.pos, i.meta) for i in unsupported[:4]])
    if fatal:
        print('Exclusion volume violations:', fatal[:8])
    check(not unsupported and not fatal, f'{len(unsupported)} unsupported and {len(fatal)} column clashes')
    return dict(
        status='PASS',
        **({'cinema': film_report(s)} if s.detail == 'film' else {}),
        detail=s.detail,
        height_m=round(z, 4),
        levels=len(STORIES),
        columns=posts,
        profiles=len(signatures),
        assemblies=len(assemblies),
        pieces=len(brackets),
        prototypes=len(prototypes),
        instances=len(items),
        triangles=sum(len(i.mesh.faces) for i in items),
        groups=Counter(i.group for i in items),
        wind_chains=len(chains),
        bells=sum(bells.values()),
        tiles=Counter(i.name for i in items if i.name in ('板瓦', '筒瓦', '瓦当', '滴水')),
        disconnected_envelopes=len(unsupported),
        neighbouring_bracket_clashes=len(clashes),
        column_clashes=len(fatal),
        bad_prototypes=0,
        scope='Indexed topology, positive shells, 3mm envelope support and post/post + post/bracket exclusion. Flying birds and non-shadow-casting panorama sheets excluded from support. Sheet UVs and boundaries validated independently. Not a global solid interference proof.',
    )


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--detail', choices=['web', 'film', 'both'], default='both')
    args = p.parse_args()
    for lod in ['web', 'film'] if args.detail == 'both' else [args.detail]:
        report = verify(tower(lod))
        output = json.dumps(report, indent=2, ensure_ascii=False) + '\n'
        (ROOT / f'docs/geometry_{lod}.json').write_text(output)
        print(output)
