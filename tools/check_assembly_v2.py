"""D05 kinematics. Audit all seating events and all moving frame centres."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.blender.cinematography import LOCKS, SEATS, STAGE_Z, travel
from src.geometry_kernel.model import museum
from tools.check_joints import _contacts, _pair, saddle_dimensions

ROOT = Path(__file__).resolve().parents[1]


def check(detail):
    parts = museum('D05', detail).instances
    assert len(parts) == 57 and all(it.meta['piece'] == j for j, it in enumerate(parts))
    # Validate the partial build after each individual group lands, not only
    # the final structure. Every bearing needs a seated support chain.
    hits = sorted({n for k, n in LOCKS.values()})
    for f in hits:
        installed = [it for i, it in enumerate(parts) if LOCKS[i][1] <= f]
        _, through, detached = _contacts(installed)
        if through or detached:
            raise ValueError((f, through, detached))
    bounds = [p.bounds() for p in parts]
    seen = set()
    for f in range(685, 889):
        moves = [travel(p, {}, f) for p in parts]
        boxes = [
            (tuple(x + y for x, y in zip(lo, m)), tuple(x + y for x, y in zip(hi, m)))
            for (lo, hi), m in zip(bounds, moves)
        ]
        for i, a in enumerate(parts):
            assert moves[i][2] >= STAGE_Z
            for j, b in enumerate(parts[:i]):
                if moves[i] == moves[j] or any(
                    boxes[i][0][k] >= boxes[j][1][k] - 1e-7 or boxes[i][1][k] <= boxes[j][0][k] + 1e-7
                    for k in range(3)
                ):
                    continue
                delta = tuple(
                    round((x + dx - y - dy) / a.scale[0], 7)
                    for x, y, dx, dy in zip(a.pos, b.pos, moves[i], moves[j])
                )
                if (i, j, delta) in seen:
                    continue
                seen.add((i, j, delta))
                if _pair(a.mesh, a.rot[2], b.mesh, b.rot[2], delta) == 2:
                    raise ValueError(('Surface penetration', i, j, f))
    assert all(t == (0.0, 0.0, STAGE_Z) for t in moves)
    return dict(
        detail=detail,
        parts=len(parts),
        frames=204,
        seat_groups=len(hits),
        timed_impacts=SEATS,
        unique_transforms=len(seen),
        detached_at_landing=0,
        detected_piercings=0,
        measured_mm=saddle_dimensions(parts),
        status='PASS',
    )


if __name__ == '__main__':
    data = [check(mode) for mode in ('web', 'film')]
    print(data)
    (ROOT / 'docs/assembly_v2.json').write_text(json.dumps(data, indent=2) + '\n')
