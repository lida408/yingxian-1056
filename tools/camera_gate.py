"""Film preflight in metres. Test both physical gates against the emitted solids."""

import json
import sys
from collections import Counter, defaultdict
from itertools import product
from math import cos, dist, floor, hypot, isfinite, sin
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.blender.cinematography import (
    ACTS,
    ASPECTS,
    CHEEK,
    CUTS,
    FPS,
    IGNITIONS,
    LAST,
    LOCKS,
    MATCH,
    SEATS,
    STAGE_Z,
    STILLS,
    ZERO_MB_FRAMES,
    cyclorama,
    flight,
    gate,
    local,
    timeline,
    travel,
)
from src.geometry_kernel.core import cross, dot, sub, unit
from src.geometry_kernel.model import tower
from src.geometry_kernel.specs import ROOT


def triangle_distance(p, a, b, c):
    """Euclidean point-to-triangle distance. Check face then clamped edges."""
    ab, ac, ap = sub(b, a), sub(c, a), sub(p, a)
    n = cross(ab, ac)
    if (
        dot(cross(ab, ap), n) >= 0
        and dot(cross(sub(c, b), sub(p, b)), n) >= 0
        and dot(cross(ap, ac), n) >= 0
    ):
        return abs(dot(ap, n)) / hypot(*n)

    def edge(x, y):
        u = sub(y, x)
        v = sub(p, x)
        t = max(0, min(1, dot(u, v) / dot(u, u)))
        return hypot(*(a - t * b for a, b in zip(v, u)))

    return min(edge(a, b), edge(b, c), edge(c, a))


def project(k, p):
    front = unit(sub(k.aim, k.eye))
    right = unit(cross(front, (0.0, 0.0, 1.0)))
    up = cross(right, front)
    v = sub(p, k.eye)
    z = dot(v, front)
    if z <= 0:
        return (1000.0, 1000.0)
    w, h = gate(k.aspect)
    return (0.5 + dot(right, v) * k.lens / (z * w), 0.5 + dot(up, v) * k.lens / (z * h))


def projected_height(k, base=(0, 0, 0), top=(0, 0, 67.31)):
    a, b = project(k, base), project(k, top)
    return b[1] - a[1], a, b


def inner_rings(scene):
    candidates = [
        i.pos
        for i in scene.instances
        if i.name == '斜戗' and i.meta.get('ring') == 'inner' and 0 < i.pos[0] < 1.4 and i.pos[1] > 4
    ]
    rings = sorted({p[2] for p in candidates})
    assert len(rings) == 4
    return [min((p for p in candidates if p[2] == z), key=lambda p: p[1]) for z in rings]


def frame_checks(scene, aspect):
    keys = list(timeline(scene.anchors, aspect))
    assert len(keys) == 1800 and [k.frame for k in keys] == list(range(1, LAST + 1))
    assert Counter(k.shot for k in keys) == Counter({j: b - a + 1 for j, (a, b, _) in enumerate(ACTS, 1)})
    assert all(isfinite(t) for k in keys for t in (*k.eye, *k.aim, *k.focus, k.lens, k.aperture))
    assert all(dist(k.eye, k.focus) > 0.08 and hypot(*sub(k.eye, k.aim)[:2]) > 0.03 for k in keys)
    portrait = aspect == '9x16'
    lenses = (
        38 if portrait else 21,
        105,
        85,
        100,
        50,
        38,
        38,
        65,
        75,
        24 if portrait else 18,
        35 if portrait else 28,
        60,
        110,
        70,
        50,
    )
    assert len(ACTS) == len(lenses) == 15 and MATCH is None
    assert all(k.lens == lenses[k.shot - 1] for k in keys)
    assert keys[0].eye[1] < -80 and keys[119].eye[1] > -74
    passing = [k.frame for k in keys[:120] if k.eye[1] >= -77]
    assert len(passing) == 121 - passing[0]
    # Central bay half-width 2.93 m, crossbeam underside >6.60 m.
    for k in keys[:120]:
        x, y, z = k.eye
        if y < -76.68:
            assert abs(x) < 2.80 and z + (67.31 - z) * (-76.68 - y) / (-y) < 6.50
    assert ZERO_MB_FRAMES == {1, LAST, *CUTS, *(f - 1 for f in CUTS)}
    assert len(ZERO_MB_FRAMES) == 30
    for first, last in ((241, 300), (301, 360)):
        macro = keys[first - 1 : last]
        assert all(2.8 <= k.aperture <= 5.6 for k in macro)
        assert max(dist(k.focus, k.aim) for k in macro) > 0.05
        assert dist(macro[-1].focus, macro[-1].aim) < 1e-6
    assert all(k.wedge == 0 for k in keys[:505] + keys[684:])
    assert all(a.wedge < b.wedge for a, b in zip(keys[504:543], keys[505:544]))
    assert all(k.wedge == 1 for k in keys[543:684])
    assert keys[1258].lens == 60 and keys[1259].lens == 110
    assert dist(keys[1258].aim, keys[1259].aim) < 1e-6
    assert all(k.eye == keys[-1].eye and k.aim == keys[-1].aim for k in keys[1679:])
    assert all(0 <= k.wave <= 1 and 0 <= k.wedge <= 1 for k in keys)
    assert keys[0].wave == keys[-1].wave == 0 and keys[503].wave == keys[1392].wave == 1
    assert 0 < keys[444].wave < 1 and keys[1679].wave < 0.2
    # Audit the real section silhouette, including lower steps, sloping kerbs
    # and decorated masonry rather than reusing the lens solver's dimensions.
    import numpy as np

    terrace = np.array(
        [
            v
            for i in scene.instances
            if i.group == 'site' and i.mat in ('ashlar', 'stone') and i.name not in ('山门台阶', '甬道边')
            for v in i.vertices()
            if v[2] < 0.16 and max(abs(v[0]), abs(v[1])) < 30.5
        ]
    )
    assert len(terrace) > 500 and terrace[:, 1].min() < -29.8
    terrace = np.unique(terrace, axis=0)
    spans = {}
    margins = []
    for shot in (1, 6, 15):
        heights = []
        for k in keys:
            if k.act != shot:
                continue
            front = unit(sub(k.aim, k.eye))
            up = cross(unit(cross(front, (0.0, 0.0, 1.0))), front)
            vec = terrace - np.array(k.eye)
            idx = np.argmin((vec @ up) / (vec @ front))
            fill, a, b = projected_height(k, terrace[idx])
            margins.append(min(a[1], 1 - b[1]))
            heights.append(fill)
            if not (0 < a[1] < b[1] < 1 and abs(b[0] - 0.5) < 0.04):
                raise ValueError(('tower crop', aspect, k.frame, a, b))
            if aspect == '9x16' and not 0.78 <= fill <= 0.89:
                raise ValueError(('vertical fill', k.frame, fill))
        spans[shot] = [round(float(100 * m(heights)), 3) for m in (min, max)]
    # Verify Shot 2 lands cleanly on the ENTIRE iron spire in BOTH 16:9 and 9:16 (no clipped spire!)
    spire_xy = project(keys[239], (0, 0, 67.31))
    assert 0.25 < spire_xy[0] < 0.75 and 0.45 < spire_xy[1] < 0.96, (
        'Shot 2 spire clipped',
        aspect,
        spire_xy,
    )
    assert 0.45 < project(keys[1391], (0, 0, 67.31))[1] < 0.96
    # Rear X crossings are on the retained side of the south section, on the actual mesh.
    rings = inner_rings(scene)
    core_fills = []
    for k in keys[576:684]:
        points = [project(k, p) for p in rings]
        assert all(0.12 < x < 0.88 and 0.04 < y < 0.96 for x, y in points), (k.frame, points)
        core_fills.append(points[-1][1] - points[0][1])
    assert core_fills[0] > 0.48 and core_fills[-1] > 0.75
    assert all(a <= b + 1e-6 for a, b in zip(core_fills, core_fills[1:]))
    assert len(IGNITIONS) == 5
    for f, z, r, h, _ in IGNITIONS:
        for k in keys[f - 1 : f + 9]:
            for p in ((0, -r, z), (0, -r - 1, h)):
                x, y = project(k, p)
                assert 0.17 < x < 0.83 and 0.13 < y < 0.87, (aspect, k.frame, p, x, y)
    cx, cy = project(keys[1127], (0, 0, 15.591))
    assert 0.42 < cx < 0.58 and 0.42 < cy < 0.58
    fill, foot, head = projected_height(keys[1039], (0, -2.215, 4.4), (0, 1.49, 15.4))
    assert 0.0 < foot[1] < head[1] < 1, (aspect, foot, head)
    for n, j in [(1148, 2), (1193, 4), (1233, 5)]:
        x, y = project(keys[n - 1], scene.anchors['sign' + str(j)])
        assert 0.44 < x < 0.56 and 0.44 < y < 0.56
    # Confirm that the full lift fits in the isolated study, not just its seated endpoint.
    hero = scene.anchors['hero']
    parts = [it for it in scene.instances if it.meta.get('assembly') == hero['assembly']]
    assert len(parts) == len(LOCKS) == 57
    joint = local(hero, *CHEEK)
    for k in keys[300:360]:
        assert all(0.16 < t < 0.84 for t in project(k, joint)), (k.frame, project(k, joint))
    assert dist(joint, keys[359].focus) < 1e-8 and dist(joint, keys[360].focus) < 1e-8
    centre, yaw, (width, _, height) = cyclorama(hero)
    normal = np.array([-sin(yaw), cos(yaw), 0])
    tangent = np.array([cos(yaw), sin(yaw), 0])
    bg_margin = float('inf')
    counts = [len(part.mesh.vertices) for part in parts]
    vertices = np.array([p for part in parts for p in part.vertices()])
    indices = np.repeat(np.arange(len(parts)), counts)
    for part in parts:
        stage, seat = LOCKS[part.meta['piece']]
        assert travel(part, hero, seat) == (0.0, 0.0, STAGE_Z)
        for f in range(seat - 13, seat + 12):
            delta = travel(part, hero, f)
            assert delta[:2] == (0.0, 0.0) and delta[2] >= STAGE_Z
    # Same pinhole transform as project(), vectorized for every vertex on all 204 frames.
    bounds = []
    for k in keys[684:888]:
        moves = np.array([travel(part, hero, k.frame) for part in parts])
        offset = vertices + moves[indices] - k.eye
        front = unit(sub(k.aim, k.eye))
        right = unit(cross(front, (0, 0, 1)))
        depth = offset @ front
        assert depth.min() > 0
        basis = np.array([right, cross(right, front)])
        # A wider reverse angle can reveal the HDRI even with every piece in frame.
        for su, sv in product((-0.5, 0.5), repeat=2):
            ray = front + (np.array([su, sv]) * gate(aspect)) @ basis / k.lens
            assert normal @ ray > 0.0
            depth_bg = normal @ (np.array(centre) - k.eye) / (normal @ ray)
            assert depth_bg > depth.max()
            hit = np.array(k.eye) + depth_bg * ray - centre
            bg_margin = min(bg_margin, width / 2 - abs(hit @ tangent), height / 2 - abs(hit[2]))
        assert bg_margin > 0.50, (aspect, k.frame, bg_margin)
        uv = 0.5 + (offset @ basis.T) * k.lens / (depth[:, None] * gate(aspect))
        if uv.min() < 0.03 or uv.max() > 0.97:
            raise ValueError(('D05 margin', aspect, k.frame, uv.min(), uv.max()))
        bounds.append([*uv.min(0), *uv.max(0)])
    extents = [*np.min(bounds, axis=0)[:2], *np.max(bounds, axis=0)[2:]]
    return keys, dict(
        tower_percent=spans,
        portal_crossing_frame=passing[0],
        terrace_vertices=len(terrace),
        minimum_top_bottom_margin=round(float(min(margins)), 5),
        buddha_percent_at_1040=round(fill * 100, 3),
        hero_bounds=extents,
        cyclorama_margin_m=round(float(bg_margin), 4),
        hero_vertex_projections=len(vertices) * len(bounds),
        ring_span_percent=[round(100 * v, 3) for v in (core_fills[0], core_fills[-1])],
        ignition_frames=[r[0] for r in IGNITIONS],
    )


def clearance(scene, keys):
    # Each camera segment is sampled at most 5 cm apart, also at midpoints.
    # Skip hard cuts including the F1260 lens match. Never interpolate between sets.
    pts = [(k.frame, k.eye) for k in keys]
    speed = []
    for k, q in zip(keys, keys[1:]):
        if q.frame in (*CUTS, MATCH):
            continue
        d = dist(k.eye, q.eye)
        speed.append((d * FPS, q.frame))
        n = max(2, int(d / 0.05) + 1)
        pts.extend(
            (k.frame + j / n, tuple(a + (b - a) * j / n for a, b in zip(k.eye, q.eye))) for j in range(1, n)
        )
    cells = defaultdict(list)
    for f, p in pts:
        cells[tuple(floor(v) for v in p)].append((f, p))
    bells = {}
    birds = defaultdict(list)
    for it in scene.instances:
        if it.group == 'bells':
            p = it.meta['pivot']
            bells[p] = max(bells.get(p, 0.0), max(dist(v, p) for v in it.vertices()))
        if it.group == 'swift':
            birds[it.meta['bird']].extend(it.vertices())
    bell = min(dist(p, hub) - r for _, p in pts for hub, r in bells.items())
    avian = 100.0
    for j, vs in birds.items():
        center = tuple((min(a) + max(a)) / 2 for a in zip(*vs))
        r = max(dist(v, center) for v in vs)
        avian = min(avian, min(dist(p, flight(f, j, center)[0]) - r for f, p in pts))
    if min(bell, avian) < 0.03:
        raise ValueError(('moving envelope', keys[0].aspect, bell, avian))
    nearest = (0.31, None, None)
    for it in scene.instances:
        if it.group in ('swift', 'bells', 'landscape'):
            continue
        # No camera descends to the outer plain. Check its analytic grade
        # separately to avoid using the giant annular sector's bounding box.
        if it.group == 'terrain':
            continue
        lo, hi = it.bounds()
        spans = [range(floor(a - 0.31), floor(b + 0.31) + 1) for a, b in zip(lo, hi)]
        near = (
            pts
            if len(spans[0]) * len(spans[1]) * len(spans[2]) > len(cells)
            else (pair for xyz in product(*spans) for pair in cells.get(xyz, ()))
        )
        vs = None
        for f, p in near:
            if any(x < a - 0.31 or x > b + 0.31 for x, a, b in zip(p, lo, hi)):
                continue
            if vs is None:
                vs = list(it.vertices())
            for tri in it.mesh.faces:
                a, b, c = (vs[j] for j in tri)
                if any(
                    x < min(i, j, k) - nearest[0] or x > max(i, j, k) + nearest[0]
                    for x, i, j, k in zip(p, a, b, c)
                ):
                    continue
                d = triangle_distance(p, a, b, c)
                if d < nearest[0]:
                    nearest = (d, f, it.name)
    from src.geometry_kernel.cinema_site import grade

    terrain = min(p[2] - grade(*p[:2]) for _, p in pts if hypot(*p[:2]) >= 90)
    # Isolated stage is a rigid translation. Compare to its moving component bounds.
    hero = scene.anchors['hero']
    stage_dist = min(dist(p, local(hero, 0, -1.0, STAGE_Z + 1.7)) - 3.85 for f, p in pts if 685 <= f <= 888)
    assert min(terrain, stage_dist) > 0.30
    if nearest[0] < 0.016:
        raise ValueError(('static clearance', keys[0].aspect, nearest))
    return dict(
        samples=len(pts),
        minimum_distance_m=nearest[0],
        nearest_frame=nearest[1],
        nearest_part=nearest[2],
        max_speed_mps=max(speed)[0],
        bells_m=bell,
        swifts_m=avian,
        ground_m=terrain,
        assembly_stage_m=stage_dist,
    )


def check(detail='film'):
    from src.blender.render_cli import revision

    scene = tower(detail)
    report = dict(
        source=revision(),
        status='PASS',
        frames=LAST,
        fps=FPS,
        seconds=LAST / FPS,
        lookdev=STILLS,
        shots=len(ACTS),
        zero_shutter=sorted(ZERO_MB_FRAMES),
        cuts=CUTS,
        match=MATCH,
        joinery_impacts=SEATS,
        aspects={},
    )
    for aspect in ASPECTS:
        keys, summary = frame_checks(scene, aspect)
        summary.update(clearance(scene, keys))
        report['aspects'][aspect] = summary
    (ROOT / 'docs/camera_gate_v2.json').write_text(json.dumps(report, indent=2, ensure_ascii=False) + '\n')
    return report


if __name__ == '__main__':
    print(check())
