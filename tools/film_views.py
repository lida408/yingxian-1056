"""Export the V2 optical settings for review. Never modify the interactive exhibit."""

import json
import sys
from math import atan, degrees, dist
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.blender.cinematography import ACTS, ASPECTS, CUTS, FPS, LAST, MATCH, SEATS, STILLS, gate, timeline
from src.geometry_kernel import plaques, timber_frame
from src.geometry_kernel.core import Scene


def optics():
    s = Scene('film')
    timber_frame.build(s)
    plaques.build(s)
    frames = (
        {f for a, b, _ in ACTS for f in (a, b)}
        | set(STILLS)
        | set(SEATS)
        | {1259, MATCH, 1363, 1148, 1193, 1233, 1722}
    )
    records = {}
    for aspect in ASPECTS:
        sensor = gate(aspect)
        records[aspect] = [
            dict(
                frame=k.frame,
                shot=k.shot,
                eye_m=k.eye,
                target_m=k.aim,
                focal_mm=round(k.lens, 4),
                f_stop=k.aperture if not k.title else 22,
                vfov_degrees=round(degrees(2 * atan(sensor[1] / (2 * k.lens))), 4),
                focus_m=round(dist(k.eye, k.focus), 5),
                warmth=k.wave,
                section=k.wedge,
                title=k.title,
            )
            for k in timeline(s.anchors, aspect)
            if k.frame in frames
        ]
    return dict(fps=FPS, total_frames=LAST, stills=STILLS, cut_in=CUTS, match=MATCH, samples=records)


if __name__ == '__main__':
    data = optics()
    path = ROOT / 'docs/camera_samples_v2.json'
    path.write_text(json.dumps(data, indent=2) + '\n')
    print(path.name, len(data['samples']['9x16']), 'poses per physical gate')
