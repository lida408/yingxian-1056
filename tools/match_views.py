"""Fit pinhole cameras to marked pixels. Alters no geometry.

A tower-axis datum and central eave drips constrain projection. Outer corners
provide projected width cues. Each observed eave width spans opposing hips.
Plate 07 has no EXIF here, so its result is a comparison view, not a survey.
"""

import json
import math as m
import sys
from pathlib import Path

from scipy.optimize import least_squares

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.geometry_kernel.specs import COS, EAVES, PODIUM, ROOT, SPIRE

# Image height, tip row, upper-platform front row, drip centre rows,
# widest eave spans in pixels and approximate face heading.
plates = {
    'drone02': (1080, 75, 875, [801, 731, 615, 500, 390, 291], [455, 392, 376, 352, 336, 318], 0.0),
    'drone03': (1080, 169, 967, [901, 830, 712, 590, 483, 386], [454, 390, 382, 354, 336, 318], -45.0),
    'archive07': (1050, 124, 900, [820, 750, 629, 514, 411, 300], [471, 410, 393, 368, 340, 318], 0.0),
}


def compare(data):
    H, tip, foot, rows, widths, heading = data

    def residual(params):
        d, z, alpha, f = params
        c, s = m.cos(alpha), m.sin(alpha)

        def image(r, h, x=0):
            yy = d - r
            zz = h - z
            return H / 2 - f * (zz * c - yy * s) / (yy * c + zz * s), f * x / (yy * c + zz * s)

        errors = [
            image(0, SPIRE['z_tip'])[0] - tip,
            image(PODIUM['upper_oct_diameter'] / 2 * COS, PODIUM['total_podium_height'])[0] - foot,
        ]
        for e, y, w in zip(EAVES, rows, widths):
            r = e['outer']
            span = 2 * image(r * m.tan(m.pi / 8), e['z'] + e['rise'], r)[1]
            errors.extend([image(r, e['z'])[0] - y, 0.54 * (span - w)])
        if H == 1080:
            # Nominal horizon on the plain. Ridges create a band of uncertainty.
            horizon = 389 if heading == 0 else 469
            errors.append(0.85 * (H / 2 + f * m.tan(alpha) - horizon))
        return errors

    archive = H == 1050
    lower = (58 if archive else 85, 1.5 if archive else 27, -0.59, 540)
    upper = (232 if archive else 210, 10 if archive else 59, 0.62, 4200)
    fit = least_squares(
        residual,
        [166 if archive else 139, 4 if archive else 46, 0.27 if archive else -0.12, 1440],
        bounds=(lower, upper),
    )
    d, z, a, f = map(float, fit.x)
    target = z + d * m.tan(a)
    h = m.radians(heading)
    view = [[d * m.sin(h), -d * m.cos(h), z], [0, 0, target], m.degrees(2 * m.atan(0.5 * H / f)), 49]
    return dict(
        camera=view,
        observations=data,
        fit_residual_px=[round(x, 2) for x in residual(fit.x)],
        centerline_mae_px=round(sum(abs(x) for x in residual(fit.x)[2:14:2]) / 6, 2),
    )


if __name__ == '__main__':
    info = {k: compare(v) for k, v in plates.items()}
    for k, v in info.items():
        print(k, v['camera'], v['centerline_mae_px'])
    (ROOT / 'docs/camera_fit.json').write_text(json.dumps(info, indent=2) + '\n')
    (ROOT / 'web/public/assets/comparisons.json').write_text(
        json.dumps({k: v['camera'] for k, v in info.items()}, indent=2) + '\n'
    )
