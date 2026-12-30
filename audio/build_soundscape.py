"""Yingxian 1056 V5 physical acoustics and mastering. V2 edit helpers are read-only."""

import hashlib
import json
import re
import subprocess
import sys
import wave
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy.ndimage import maximum_filter1d, uniform_filter1d
from scipy.signal import butter, fftconvolve, lfilter, resample_poly, sosfilt, sosfiltfilt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.blender.cinematography import FPS, LAST, STEPS, TEMPLE, WIND_BELLS, WOOD

OUT = ROOT / 'audio'
SR = 48000
SPF = SR // FPS
SAMPLES = LAST * SPF
SEED = 10566731
WIND = OUT / 'sources/wind.wav'


def timeline():
    cues = []

    def cue(f, name, duration, level, pan, **params):
        n = (f - 1) * SPF
        cues.append(
            dict(
                frame=f,
                sample=n,
                seconds=n / SR,
                layer=name,
                duration=min(duration, (SAMPLES - n) / SR),
                peak_db=level,
                pan=pan,
                **params,
            )
        )

    cue(1, 'field', 75, -15, 0, source='sources/wind.wav')
    cue(913, 'sanctum', 13, -31, 0)
    for j, f in enumerate(TEMPLE):
        cue(f, 'temple', 13 if j != 1 else 8, [-8, -14, -7][j], [-0.28, 0.19, 0.23][j])
    for f, b in WIND_BELLS:
        p = round(0.75 * np.sin((b + 0.5) * np.pi / 4), 3)
        cue(f, 'eaves', 3.45, -17 if f in (316, 1458, 1468) else -22, float(p), bell_id=b)
    for j, f in enumerate(WOOD):
        cue(f, 'timber', 1.73, -12 if f in (337, 850) else -17, round(0.5 * np.cos(j), 3))
    for j, f in enumerate(STEPS):
        cue(f, 'steps', 0.68, -17 - 0.65 * j, (-1) ** j * 0.16)
    cue(415, 'reversal', 4.67, -21, -0.16)
    cue(724, 'unseat', 2.1, -13, 0.22)
    cue(850, 'seat', 1.8, -10, 0.11)
    wood_windows = [(1.0, 2.6), (3.10, 3.93), (5.85, 6.87), (7.22, 8.16), (10.03, 11.52), (11.84, 12.56)]
    step_windows = [(0.015, 0.67), (1.19, 1.81), (2.29, 2.89), (3.38, 3.93), (4.57, 5.18), (5.79, 6.42)]
    for j, c in enumerate(cues):
        if c['layer'] == 'temple':
            c.update(foley='gong', window_s=(0.34, 15.86), speed=0.63)
        if c['layer'] == 'steps':
            c.update(
                foley='steps', window_s=step_windows[STEPS.index(c['frame'])], speed=0.936 + 0.02 * (j % 4)
            )
        if c['layer'] == 'eaves':
            c.update(
                foley='bells',
                window_s=(1.55, 5.95) if j % 3 else (8.91, 12.93),
                speed=0.82 + (j * 11 % 13) * 0.021,
            )
            c['peak_db'] += 4
        if c['layer'] in ('timber', 'seat', 'unseat'):
            c.update(
                foley='timber',
                window_s=wood_windows[(j + int(c['frame'])) % len(wood_windows)],
                speed=0.64 + (j * 5 % 7) * 0.038,
            )
    return sorted(cues, key=lambda v: v['frame'])


def filtered(x, low, high, axis=0):
    return sosfilt(butter(3, (low, high), btype='band', fs=SR, output='sos'), x, axis=axis)


def env(t, attack, rate):
    return (1 - np.exp(-t / attack)) * np.exp(-t * rate)


def norm(x):
    return x / max(1.0e-9, np.max(np.abs(x)))


@lru_cache(None)
def source(name):
    with wave.open(str(OUT / f'sources/{name}.wav'), 'rb') as src:
        assert (src.getframerate(), src.getnchannels(), src.getsampwidth()) == (SR, 2, 2)
        return (
            np.frombuffer(src.readframes(src.getnframes()), dtype='<i2')
            .astype(float)
            .reshape((-1, 2))
            .mean(axis=1)
        )


def sample(c, t):
    # Locate the first impact in each isolated take, not the nominal time
    # in the recording brief. Keep a 1 ms pre-roll and pitch by resampling.
    a = source(c['foley'])
    left = int(c['window_s'][0] * SR)
    right = int(c['window_s'][1] * SR)
    raw = a[left:right]
    start = max(0, np.argmax(np.abs(raw) > np.max(np.abs(raw)) * 0.041) - 48)
    part = raw[start:]
    out = np.interp(t * SR * c['speed'], np.arange(len(part)), part, left=0, right=0)
    fade = (len(part) / c['speed'] / SR - t) / 0.038
    c['source_sample'] = left + int(start)
    return norm(out * np.clip(fade, 0, 1))


def measure(x=None, path=None):
    cmd = ['ffmpeg', '-hide_banner', '-nostats', '-nostdin']
    cmd += (
        ['-f', 'f32le', '-ar', str(SR), '-ac', '2', '-i', 'pipe:0'] if x is not None else ['-i', str(path)]
    )
    r = subprocess.run(
        cmd + ['-af', 'loudnorm=I=-14:TP=-1.5:LRA=12:print_format=json', '-f', 'null', '-'],
        input=x.astype('<f4').tobytes() if x is not None else None,
        capture_output=True,
        check=True,
    )
    data = r.stderr.decode()
    obj = json.loads(data[data.rfind('{') : data.rfind('}') + 1])
    return {k: float(obj['input_' + k]) for k in ('i', 'tp', 'lra', 'thresh')}


TAU = 2 * np.pi
PLAN = ROOT / 'docs/V5_ASTRA63_10X_PLAN.md'
LOCKS = (716, 740, 764, 805, 850)
LIGHTS = (1417, 1446, 1475, 1504, 1533)
# RT60, first specular returns in milliseconds, diffusion bandwidth, late-field coefficient
ROOMS = {
    'valley': (2.45, (31, 57, 119, 276, 427), 4450, 0.105),
    'tube': (1.22, (9, 16, 25, 31, 42, 57, 66, 85), 2950, 0.15),
    'studio': (0.22, (3, 6, 11, 17), 6200, 0.052),
    'hall': (4.6, (43, 62, 78, 111, 149, 181), 3300, 0.20),
}


def db(x):
    return 10 ** (x / 20)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def mark(f):
    return (f - 1) * SPF


def blueprint():
    """Expand grouped rows in §03. Never round the timecode column back to a frame."""
    block = PLAN.read_text().split('## 03\u3000')[1].split('## 04\u3000')[0]
    result = {}
    for row in block.splitlines():
        if re.match(r'^\|\d', row):
            _, frames, _, name, design, levels, _ = row.split('|')
            for f, level in zip(frames.split(' / '), levels.split(' / '), strict=True):
                result[int(f)] = (name, design, float(level.replace('−', '-')))
    assert len(result) == 74
    return result


def timebase(n):
    return np.arange(n) / SR


def edge(t, attack=0.001, release=0.033):
    return np.sin(np.minimum(1.0, np.minimum(t / attack, (t[-1] - t) / release)) * np.pi / 2) ** 2


def pan(x, p):
    a = (1 + p) * np.pi / 4
    return np.column_stack((x * np.cos(a), x * np.sin(a)))


def delay(x, seconds):
    y = np.zeros_like(x)
    n = round(seconds * SR)
    y[n:] = x[: len(x) - n]
    return y


def air(rng, t, lo, hi):
    return norm(filtered(rng.standard_normal(len(t)), lo, hi))


def modes(t, f, ratios, decay, strike=0.001):
    """Damped modes. The faster losses of high modes darken each release."""
    return sum(g * np.sin(TAU * f * r * t) * env(t, strike, decay * r**0.66) for r, g in ratios)


def grains(rng, t, count, lo, hi, life, metal=False):
    # Poisson-like arrivals. Vary density, damping and spectral centroid independently.
    x = np.zeros_like(t)
    for pos in rng.integers(0, len(t), count):
        tau = life * rng.uniform(0.4, 1.7)
        z = t[: min(round(5 * tau * SR), len(t) - pos)]
        f = rng.uniform(lo, hi)
        rub = 0.6 * rng.standard_normal(len(z)) + np.sin(TAU * f * z)
        if metal:
            rub += 0.72 * np.sin(TAU * f * 1.58 * z)
        x[pos : pos + len(z)] += rub * env(z, 0.00019, 1 / tau) * rng.uniform(0.15, 1)
    return norm(filtered(x, lo * 0.64, min(16000, hi * 1.5)))


def take(c, t, name, start, end, speed, threshold=0.12):
    """Cut at an onset inside a measured window. Record the exact input sample."""
    a, b = round(SR * start), round(SR * end)
    x = source(name)[a:b]
    off = max(0, int(np.argmax(np.abs(x) > abs(x).max() * threshold)) - 24)
    x = x[off:]
    c.setdefault('takes', []).append(
        dict(source=f'sources/{name}.wav', window_s=[start, end], source_sample=a + off, speed=speed)
    )
    v = np.interp(t * SR * speed, np.arange(len(x)), x, right=0)
    return norm(v * np.clip((len(x) / speed / SR - t) / 0.028, 0, 1))


@lru_cache(1)
def wind_take():
    with wave.open(str(WIND), 'rb') as w:
        assert w.getparams()[:4] == (2, 2, SR, SAMPLES)
        x = np.frombuffer(w.readframes(SAMPLES), '<i2').reshape(-1, 2).astype(float)
    return filtered(x, 52, 14300)


def wind(c, t, width, cutoff, level=1):
    n = c['sample']
    x = wind_take()[n : n + len(t)]
    c.setdefault('takes', []).append(dict(source='sources/wind.wav', source_sample=n, speed=1))
    # Reduce anti-correlated low air before automating the stereo perspective.
    m = norm(filtered(x.mean(axis=1), 57, cutoff))
    s = norm(filtered((x[:, 0] - x[:, 1]) * 0.5, 210, cutoff)) * width
    return norm(np.column_stack((m + s, m - s))) * np.asarray(level)[..., None]


def wood(c, t, rng, window, speed, body, decay=17):
    hit = take(c, t, 'timber', *window, speed)
    contact = air(rng, t, 350, 5700) * env(t, 0.0004, 88)
    cavity = modes(t, body, [(1, 1), (1.64, 0.56), (2.82, 0.38), (4.17, 0.27), (6.4, 0.12)], decay)
    return norm(0.90 * hit + 0.76 * norm(cavity) + 0.46 * contact)


def friction(rng, t, f, rough=1):
    # Stick/slip (irregular pressure pulses through two cheek resonances).
    noise = air(rng, t, 140, 4200)
    pressure = 0.73 + 0.22 * np.sin(36 * t + 2 * np.sin(7 * t)) + 0.11 * np.sin(107 * t)
    pitch = f * (1 + 0.15 * np.sin(9 * t) + 0.085 * np.sin(22 * t) + 0.06 * noise)
    phase = TAU * np.cumsum(pitch) / SR
    x = np.maximum(0, np.sin(phase)) ** 6
    return norm((filtered(x, 90, 1760) + rough * 0.72 * noise) * pressure)


def bronze(c, t, rng, f, big=False):
    if big:
        # Couple the recorded 303 Hz strike to the second radial mode of this shell.
        raw = take(c, t, 'gong', 0.53, 15.85, 2.065 * f / 303)
        pairs = [
            (1, 1),
            (1.009, 0.61),
            (2.065, 0.45),
            (2.73, 0.30),
            (3.32, 0.17),
            (4.51, 0.13),
            (5.64, 0.11),
            (7.74, 0.068),
            (10.25, 0.047),
        ]
        tail = modes(t, f, pairs, 0.32, 0.028)
        return norm(0.74 * raw + 0.90 * norm(tail))
    bell = c['bell_id']
    speed = 0.70 + (bell * 5 % 13) * 0.026
    window = (8.95, 10.46) if bell % 3 == 1 else (1.64, 3.24)
    raw = take(c, t, 'bells', *window, speed)
    pairs = [(1, 1), (1.0048, 0.47), (2.38, 0.53), (3.91, 0.38), (5.46, 0.18), (7.24, 0.12)]
    tail = modes(t, f, pairs, 0.94 if bell != 46 else 0.78, 0.0025)
    return norm(0.69 * raw + 0.81 * norm(tail) + 0.26 * air(rng, t, 2500, 10500) * np.exp(-142 * t))


def impulse(room, ch, rng):
    rt, taps, cutoff, diffuse = ROOMS[room]
    t = timebase(round(rt * SR))
    early = taps[0] * 0.001
    rise = np.clip((t - early) / (0.012 if room != 'hall' else 0.065), 0, 1)
    ir = (
        air(rng, t, 95, cutoff) * np.exp(-9.6 * t / rt) + air(rng, t, 71, 1080) * np.exp(-6.91 * t / rt)
    ) * rise
    ir *= diffuse / np.linalg.norm(ir)
    for i, ms in enumerate(taps):
        dt = ms * (0.94 if (i + ch) % 2 else 1.08)
        ir[round(dt * 0.001 * SR)] += (1 if i % 3 else -1) * diffuse * 1.32 * 0.80**i
    return ir


def spatial_returns(sends, end_frame):
    result = np.zeros_like(next(iter(sends.values())))
    for k, (room, bus) in enumerate(sends.items()):
        stop = mark(end_frame[room])
        active = np.flatnonzero(np.any(bus, axis=1))
        if not len(active):
            continue
        start = active[0]
        for ch in range(2):
            ir = impulse(room, ch, np.random.default_rng(SEED + k * 10 + ch))
            feed = bus[start : active[-1] + 1, ch] + 0.23 * bus[start : active[-1] + 1, 1 - ch]
            wet = fftconvolve(feed, ir)[: stop - start]
            # Let natural decay terminate short tails. Gate only on picture changes.
            size = min(len(wet), round((0.020 if room == 'studio' else 0.16) * SR))
            wet[-size:] *= np.linspace(1, 0, size) ** 2
            result[start : start + len(wet), ch] += wet
    return result


# Layout: layer, length in picture frames, starting azimuth, acoustic send, send gain.
# All grouped cues use a single peak calibration AFTER mixing their components.
def layout():
    events = {
        1: ('north_wind', 120, -0.62, 'valley', 0.47),
        13: ('gate_bell', 48, 0.42, 'valley', 0.88),
        22: ('temple', 111, -0.28, 'valley', 1.36),
        42: ('seismic', 21, 0, 'valley', 0.37),
        47: ('canyon', 39, -0.23, 'valley', 0.22),
        62: ('portal', 58, 0.12, 'valley', 0.66),
        121: ('updraft', 120, 0.09, 'valley', 0.48),
        228: ('timber', 23, -0.42, 'valley', 0.71),
        241: ('fiber', 120, -0.52, 'valley', 0.12),
        301: ('focus', 35, -0.74, 'valley', 0.13),
        337: ('timber', 14, 0, 'valley', 0.12),
        361: ('pullback', 84, 0, 'valley', 0.58),
        388: ('timber', 26, 0.37, 'valley', 0.9),
        445: ('sunbreak', 60, 0.04, 'valley', 1.06),
        505: ('section', 39, -0.84, 'tube', 0.62),
        544: ('stop', 141, 0, 'tube', 0.83),
        577: ('annulus', 108, 0, 'tube', 1.12),
        584: ('timber', 31, -0.33, 'tube', 1.04),
        610: ('cross_brace', 24, 0.44, 'tube', 0.88),
        636: ('cavity', 35, 0.25, 'tube', 0.94),
        685: ('unseat', 144, -0.43, 'studio', 0.5),
        829: ('reverse', 33, 0.43, 'studio', 0.5),
        862: ('shear', 26, 0, 'studio', 0.56),
        865: ('dust', 6, -0.56, 'studio', 0.3),
        873: ('dust', 4, 0.66, 'studio', 0.27),
        875: ('rebound', 13, 0.24, 'studio', 0.32),
        889: ('temple', 240, -0.11, 'hall', 1.25),
        909: ('timber', 28, 0.38, 'hall', 0.69),
        1041: ('timber', 10, -0.39, 'hall', 0.51),
        1045: ('caisson', 84, 0, 'hall', 1.48),
        1127: ('temple', 266, 0.17, 'valley', 1.25),
        1260: ('chain', 113, 0.46, 'valley', 0.85),
        1309: ('timber', 29, -0.31, 'valley', 1.23),
        1393: ('dusk', 168, 0, 'valley', 0.04),
        1552: ('temple', 227, -0.11, 'valley', 1.01),
        1561: ('city', 119, -0.08, 'valley', 0.42),
        1680: ('hold', 18, 0, 'valley', 0.07),
        1698: ('title', 100, 0, 'valley', 0.03),
        1798: ('fade', 3, 0, 'valley', 0),
    }
    for f, b in WIND_BELLS:
        az = {
            103: -0.58,
            193: 0.63,
            276: -0.57,
            316: -0.26,
            451: 0.52,
            523: 0.38,
            669: 0.19,
            904: -0.22,
            1243: 0.46,
            1324: -0.54,
            1378: 0.71,
            1458: -0.57,
            1468: 0.41,
            1520: 0.63,
            1609: -0.62,
            1704: 0.32,
        }[f]
        length = {276: 40, 316: 20, 523: 54, 669: 16, 904: 28, 1378: 15, 1520: 13, 1704: 94}.get(f, 58)
        room = 'tube' if f == 669 else 'hall' if f == 904 else 'valley'
        events[f] = ('eaves', length, az, room, 0.68 if f != 1704 else 0.39)
    for j, f in enumerate(LOCKS):
        events[f] = ('timber', (21, 21, 22, 23, 12)[j], (0, -0.41, 0.13, -0.58, 0.17)[j], 'studio', 0.61)
    for j, f in enumerate(STEPS):
        events[f] = ('steps', 16, (-1) ** j * (0.18 - 0.018 * j), 'hall', 0.15 + 0.21 * j)
    for j, f in enumerate((1148, 1193, 1233)):
        events[f] = ('inscription', 19, (-0.17, 0.14, 0.24)[j], 'valley', 0.25)
    for j, f in enumerate(LIGHTS):
        events[f] = ('ignition', 46, (-0.17, 0.34, -0.31, 0.21, 0.05)[j], 'valley', 0.44 + 0.098 * j)
    return events


def build_cues():
    plan, positions = blueprint(), layout()
    assert plan.keys() == positions.keys()
    events = []
    for f, (name, design, target) in plan.items():
        layer, length, p, room, send = positions[f]
        c = dict(
            frame=f,
            sample=mark(f),
            seconds=mark(f) / SR,
            layer=layer,
            name=name,
            design=design,
            target_db=target,
            pan=p,
            duration=length / FPS,
            length_samples=length * SPF,
            room=room,
            send=send,
        )
        if f in dict(WIND_BELLS):
            c['bell_id'] = dict(WIND_BELLS)[f]
        if f in LOCKS:
            c.update(stage=LOCKS.index(f) + 1)
        if f in LIGHTS:
            i = LIGHTS.index(f)
            c.update(
                tier=i + 1,
                height_m=(9.5, 22.0, 31.5, 40.5, 49.0)[i],
                components={
                    k: dict(frame=f + d, sample=mark(f + d))
                    for k, d in [('wick', 0), ('shutter', 2), ('glow_peak', 5), ('steady', 19)]
                },
            )
        events.append(c)
    return events


def lock_sound(c, t, rng):
    i = c['stage'] - 1
    windows = [(2.01, 2.46), (3.19, 3.57), (6.46, 6.84), (7.535, 7.93), (11.01, 11.46)]
    base = (118, 165, 146, 126, 93)[i]
    v = wood(c, t, rng, windows[i], (0.72, 0.91, 0.83, 0.69, 0.77)[i], base, 15 - i)
    # Two fast secondary bearing surfaces, with the last pair converging at the centre.
    second = (9, 14, 4, 12, 8)[i]
    c.update(body_hz=base, contact_ms=[0, second, second + 17], pan_end=0)
    p = c['pan']
    contact = pan(v * np.exp(-t * 3.9), p * np.exp(-t * 37))
    for ms, g, side in ((second, 0.47, -p), (second + 17, 0.28, p * 0.34)):
        cheek = air(rng, t, 175, 2800) * env(t, 0.00053, 62)
        cheek += 0.68 * modes(t, base * 1.41, [(1, 0.76), (2.39, 0.36)], 28)
        contact += pan(delay(cheek, ms * 0.001) * g, side)
    skid = friction(rng, t, 168 + i * 21) * env(t, 0.0006, 24)
    return contact + pan(0.45 * skid, p * 0.58)


def ignition(c, t, rng):
    i = c['tier'] - 1
    p = c['pan']
    window = [(1.433, 1.72), (5.95, 6.26), (7.29, 7.5), (10.41, 10.79), (11.89, 12.32)][i]
    wick = air(rng, t, 1600, 10600) * env(t, 0.0004, 61)
    wick += 0.35 * grains(rng, t, 340, 2700, 7900, 0.0015) * env(t, 0.004, 8)
    wick += modes(t, 460 + i * 63, [(1, 0.36), (2.13, 0.24)], 119, 0.0006)
    shutter = wood(c, t, rng, window, 1.13 - 0.112 * i, 208 + 22 * i, 21 - i * 2)
    shutter *= np.exp(-t * (6 - i))
    opened = pan(shutter, p) + pan(delay(shutter, 0.024 + 0.003 * i) * (0.18 if i != 2 else 0.5), -p - 0.13)
    f = [146.83, 220.25, 293.66, 330.37, 440.49][i]
    c.update(glow_hz=f)
    glow = sum(
        g * np.sin(TAU * k * f * t + q) for k, g, q in [(1, 1, 0.2), (2.002, 0.32, 0), (3.007, 0.15, 0.6)]
    )
    glow += 0.57 * air(rng, t, 165, 1190)
    curve = np.interp(t, [0, 2 / 24, 5 / 24, 19 / 24, 1.38, t[-1]], [0, 0.13, 1, 0.44, 0.44, 0])
    return (
        pan(0.66 * norm(wick), p)
        + delay(opened, 2 / 24)
        + pan(0.35 * norm(glow) * curve * (1 + 0.025 * np.sin(19 * t + i)), p * 0.48)
    )


def physical(c, rng):
    f, p = c['frame'], c['pan']
    t = timebase(c['length_samples'])
    u = t / (len(t) / SR)
    mono = lambda x: pan(x, p)
    if f in LOCKS:
        return lock_sound(c, t, rng)
    if f in LIGHTS:
        return ignition(c, t, rng)
    if f == 1:
        c.update(pan_end=0.64, trajectory='left rear to right front', grains=740)
        snow = grains(rng, t, 740, 2900, 10900, 0.0022) * (0.23 + 0.77 * np.sin(np.pi * u))
        gust = wind(
            c, t, 0.66 - 0.31 * u, 9000, np.interp(t, [0, 0.7, 1.7, 2.55, 5], [0.46, 0.88, 1, 0.28, 0.17])
        )
        sweep = pan(0.78 * snow + 0.44 * air(rng, t, 650, 7100) * edge(t, 0.44, 0.57), p + 1.26 * u)
        return gust + sweep
    if f == 13 or 'bell_id' in c:
        b = c.get('bell_id', 0)
        hz = 743 + ((b * 41) % 219) - b * 5
        c['partial_hz'] = hz
        if f == 13:
            c['bell_id'] = 0
        ring = bronze(c, t, rng, hz)
        if f == 103:
            ring += 0.44 * delay(ring, 0.107)
        if f == 193:
            ring += 0.38 * grains(rng, t, 47, 2250, 7100, 0.011, True) * env(t, 0.08, 1.89)
        if f == 276:
            ring += 0.53 * grains(rng, t, 62, 3900, 12800, 0.003) * env(t, 0.33, 1.1)
        if f == 316:
            ring = 0.42 * ring + modes(t, 3960, [(1, 0.86), (1.59, 0.53), (2.4, 0.21)], 103, 0.00027)
        if f == 523:
            c['pan_end'] = 0.87
            return pan(ring * np.exp(-0.85 * t), p + 0.49 * u)
        if f == 669:
            ring += 0.57 * friction(rng, t, 277) * env(t, 0.003, 7)
        if f == 904:
            ring = filtered(ring, 230, 1350)
        if f in (13, 1378, 1609):
            ring = filtered(ring, 300, 5100 if f == 13 else 2900)
        return mono(ring)
    if f in (22, 889, 1127, 1552):
        hz = {22: 73.42, 889: 65.4, 1127: 73.42, 1552: 73.42}[f]
        c.update(hum_hz=hz, beating_hz=0.009 * hz)
        x = bronze(c, t, rng, hz, True)
        if f == 22:
            return mono(filtered(x, 45, 237) * edge(t, 0.099, 0.7))
        if f == 889:
            return mono(x) + pan(0.12 * air(rng, t, 86, 640) * edge(t, 0.5, 0.65), 0.26)
        if f == 1127:
            return mono(x) + wind(c, t, 0.64, 9750, 0.36 * edge(t, 0.59, 0.55))
        return mono(filtered(x, 46, 2200) * edge(t, 0.01, 3.35))
    if f == 42:
        c.update(band_hz=[38, 58], upper_hz=95, recoil_hz=9)
        # Exponential pitch fall with nine cycles per second of camera damping.
        phase = TAU * (38 * t + 20 / 6 * (1 - np.exp(-6 * t)))
        kick = np.sin(phase) + 0.41 * np.sin(TAU * 95 * t) + 0.18 * air(rng, t, 43, 138)
        return mono(kick * env(t, 0.003, 4.4) * (1 + 0.39 * np.cos(TAU * 9 * t)))
    if f == 47:
        c.update(echo_ms=[196, 397, 663, 981, 1258], tail_s=1.6)
        wavefront = (air(rng, t, 42, 329) + 0.64 * air(rng, t, 48, 103)) * env(t, 0.014, 5.6)
        y = mono(wavefront)
        for ms, q, g in zip(c['echo_ms'], [0.41, -0.6, 0.5, -0.36, 0.17], [0.61, 0.45, 0.31, 0.19, 0.085]):
            y += pan(delay(wavefront, ms / 1000) * g, q)
        return y * edge(t, 0.008, 0.16)[:, None]
    if f == 62:
        return mono(wood(c, t, rng, (7.29, 7.53), 0.68, 123) * np.exp(-4 * t)) + wind(c, t, 0.1, 1680, 0.51)
    if f == 121:
        return wind(c, t, 0.52, 8900, 0.58 + 0.42 * np.sin(np.pi * u)) + pan(
            air(rng, t, 400, 3650) * 0.32, -0.3 + 0.62 * u
        )
    if f in (228, 337, 388, 584, 909, 1309):
        window, speed, hz = {
            228: ((1.24, 2.02), 0.66, 117),
            337: ((5.95, 6.45), 0.62, 190),
            388: ((3.19, 3.83), 0.76, 158),
            584: ((6.45, 6.97), 0.68, 104),
            909: ((10.4, 11.01), 0.77, 182),
            1309: ((11.88, 12.47), 0.58, 103),
        }[f]
        body = wood(c, t, rng, window, speed, hz)
        if f in (228, 337, 909):
            body = 0.62 * body + friction(rng, t, hz) * edge(t, 0.031, 0.13)
        if f == 584:
            body += delay(body, 0.106) * 0.41
        if f == 1309:
            body = filtered(body, 68, 1190)
        return mono(body)
    if f == 241:
        rub = friction(rng, t, 194, 2.5) * env(t, 0.031, 1.24)
        return mono(filtered(rub, 430, 6100)) + wind(c, t, 0.13, 1370, 0.11)
    if f == 301:
        c['pan_end'] = 0
        return pan(
            air(rng, t, 2300, 8100) * edge(t, 0.27, 0.35) + 0.43 * grains(rng, t, 280, 1870, 5110, 0.006),
            p * (1 - u),
        )
    if f in (361, 445):
        opening = edge(t, 0.74, 0.21)
        a = wind(c, t, 0.34 + 0.32 * u, 9200) + pan(air(rng, t, 188, 3200) * opening * 0.66, 0)
        if f == 445:
            a += 0.32 * delay(a[:, ::-1], 0.026)
        return a
    if f == 505:
        c.update(arc_deg=120, pan_end=0.84, landing_frame=544)
        curve = 0.5 - 0.5 * np.cos(np.pi * u)
        woodface = take(c, t, 'timber', 1.23, 2.37, 0.65)
        fibers = (
            friction(rng, t, 146) * 0.58 + 0.5 * woodface + 0.28 * grains(rng, t, 710, 290, 1600, 0.006)
        )
        return (
            pan(fibers, p + 1.68 * curve)
            + wind(c, t, 0.61, 3900, 0.42)
            + pan(air(rng, t, 86, 673), 0.6 - 1.2 * curve)
        ) * edge(t, 0.48, 0.074)[:, None]
    if f == 544:
        c.update(resonance_hz=72, last_frame=684)
        stop = wood(c, t, rng, (11.01, 11.47), 0.61, 106, 10)
        tube = np.sin(TAU * 72 * t) + 0.21 * np.sin(TAU * 144.6 * t)
        return mono(stop + 0.35 * tube * (0.43 + 0.57 * np.exp(-0.67 * t)) * edge(t, 0.024, 0.31))
    if f == 577:
        return wind(c, t, 0.075, 1110, 0.57) + mono(air(rng, t, 93, 466) * (0.44 + 0.56 * np.exp(-2.8 * t)))
    if f == 610:
        return pan(friction(rng, t, 182) * edge(t, 0.045, 0.51), p - 0.79 * u) + pan(
            delay(friction(rng, t, 244), 0.056) * edge(t, 0.14, 0.44), -p + 0.74 * u
        )
    if f == 636:
        pressure = air(rng, t, 106, 327)
        return mono(
            (pressure + 0.46 * modes(t, 144, [(1, 1), (1.99, 0.51), (3.04, 0.32)], 1, 0.19))
            * edge(t, 0.34, 0.54)
        )
    if f in (685, 829):
        room = air(rng, t, 170, 1660)
        if f == 829:
            c.update(impact=False, mirror_of=685)
            return mono(room * edge(t, 0.045, 0.2))
        c.update(piece_count=57)
        lifted = grains(rng, t, 57, 440, 1980, 0.022) * env(t, 0.14, 1.53)
        return mono(0.17 * room + 0.51 * lifted + friction(rng, t, 148) * env(t, 0.082, 2.24))
    if f == 862:
        c['stop_frame'] = 888
        slide = np.sin(TAU * 2.19 * t) * np.exp(-1.1 * t)
        sub = np.sin(TAU * 54 * t + 0.84 * slide) + 0.31 * np.sin(TAU * 107 * t)
        return (pan(0.59 * sub, 0) + pan(friction(rng, t, 172), 0.93 * slide)) * edge(t, 0.077, 0.29)[
            :, None
        ]
    if f in (865, 873):
        return mono(
            grains(rng, t, 144 if f == 865 else 83, 2080 if f == 865 else 3310, 9700, 0.002)
            * np.exp(-12 * t)
        )
    if f == 875:
        return mono(
            (friction(rng, t, 348, 0.41) + 0.56 * friction(rng, t, 223))
            * env(t, 0.021, 5.6)
            * edge(t, 0.01, 0.079)
        )
    if f in STEPS:
        i = STEPS.index(f)
        at = (0.093, 1.25, 2.35, 3.473, 4.645, 5.754)[i]
        foot = filtered(take(c, t, 'steps', at, at + 0.54, 0.94 + 0.014 * (i % 3)), 68, 3490 - 230 * i)
        foot += 0.082 * np.max(np.abs(foot)) * modes(t, 97, [(1, 1), (2.18, 0.43)], 19)
        return mono(foot) + pan(delay(foot, 0.018 + i * 0.003) * (0.31 - 0.051 * i), -p)
    if f == 1041:
        spark = air(rng, t, 3210, 11140) * env(t, 0.0005, 116)
        return mono(spark + 0.11 * wood(c, t, rng, (7.3, 7.52), 1.12, 324) * np.exp(-35 * t))
    if f == 1045:
        return np.column_stack([air(rng, t, 134, 1750) for _ in range(2)]) * edge(t, 0.5, 0.44)[:, None]
    if f in (1148, 1193, 1233):
        return mono((air(rng, t, 732, 2890) + 0.4 * friction(rng, t, 264)) * edge(t, 0.14, 0.3))
    if f == 1260:
        link = grains(rng, t, 78, 1450, 6900, 0.023, True)
        tone = modes(t, 405, [(1, 0.51), (2.23, 0.42), (3.87, 0.28), (6.29, 0.13)], 1.9, 0.023)
        return mono(tone + 0.66 * link * edge(t, 0.071, 0.41))
    if f == 1393:
        return wind(c, t, 0.29, 940, np.interp(t, [0, 0.25, 1, 2, 7], [0.79, 0.43, 0.36, 0.51, 0.79]))
    if f in (1561, 1680, 1698, 1798):
        width = {1561: 0.85, 1680: 0.46, 1698: 0.35, 1798: 0.33}[f]
        fire = np.column_stack(
            [
                0.44 * air(rng, t, 121, 1080) + 0.54 * grains(rng, t, round(t[-1] * 73), 690, 4600, 0.007)
                for _ in range(2)
            ]
        )
        level = {1561: 1, 1680: 1 - 0.35 * u, 1698: db(-32 * u**2), 1798: 1}[f]
        return (wind(c, t, width, 2400 if f == 1561 else 1270) + fire) * np.asarray(level)[..., None]
    raise ValueError(f)


# Original score, on a just fifth above the bell's D. The three appearances
# share open strings. The last five attacks follow the five wooden shoulders.
# (in frame, release boundary, instrument, frequency Hz, peak dBFS, azimuth)
SCORE = [
    (372, 447, 'qin', 146.83, -23, -0.29),
    (397, 503, 'cello', 110.12, -26, 0.16),
    (419, 491, 'qin', 220.25, -26, 0.31),
    (446, 504, 'xiao', 440.49, -27, -0.11),
    (472, 513, 'qin', 587.32, -28, -0.23),
    (554, 616, 'qin', 110.12, -26, 0.32),
    (578, 682, 'cello', 73.415, -26, -0.18),
    (600, 664, 'qin', 220.25, -27, -0.27),
    (634, 684, 'xiao', 330.37, -28, 0.19),
    (650, 682, 'qin', 440.49, -29, 0.31),
    (923, 1038, 'cello', 98, -28, 0.21),
    (950, 1031, 'qin', 196, -25, -0.33),
    (978, 1060, 'xiao', 392, -29, 0.19),
    (1014, 1110, 'qin', 293.66, -26, 0.24),
    (1036, 1126, 'cello', 146.83, -27, -0.24),
    (1053, 1115, 'xiao', 440.49, -28, 0.06),
    (1081, 1129, 'qin', 587.32, -28, -0.22),
    (1417, 1518, 'cello', 73.415, -24, -0.17),
    (1418, 1501, 'qin', 146.83, -22, -0.33),
    (1427, 1448, 'drum', 68, -26, 0),
    (1447, 1518, 'qin', 220.25, -22, 0.24),
    (1457, 1536, 'cello', 110.12, -24, 0.23),
    (1467, 1487, 'drum', 71, -26, 0),
    (1476, 1547, 'qin', 293.66, -21, -0.26),
    (1485, 1557, 'xiao', 330.37, -25, 0.12),
    (1501, 1589, 'cello', 98, -22, -0.26),
    (1505, 1567, 'qin', 392, -21, 0.29),
    (1515, 1536, 'drum', 65, -25, 0),
    (1534, 1609, 'qin', 440.49, -21, -0.19),
    (1538, 1593, 'xiao', 440.49, -24, 0.09),
    (1553, 1640, 'cello', 146.83, -22, 0.22),
    (1561, 1671, 'cello', 73.415, -21, -0.14),
    (1564, 1588, 'drum', 68, -24, 0),
    (1577, 1644, 'qin', 587.32, -23, 0.22),
    (1590, 1667, 'xiao', 392, -25, 0.16),
    (1612, 1696, 'qin', 220.25, -24, -0.31),
    (1630, 1697, 'cello', 110.12, -26, 0.24),
    (1651, 1698, 'qin', 293.66, -27, 0.17),
]


def plate(x, freqs):
    # Parallel damped resonances of the bridge and hollow body.
    from scipy.signal import iirpeak

    y = 0.37 * x
    for f, q, g in freqs:
        b, a = iirpeak(f, q, fs=SR)
        y += g * lfilter(b, a, x)
    return norm(y)


def silk(rng, t, f):
    """Fractional-delay Karplus–Strong loop with pluck-position comb and silk losses."""
    d = SR / f
    n = int(d)
    frac = d - n
    raw = rng.standard_normal(n)
    point = round(n * rng.uniform(0.13, 0.24))
    loop = raw - np.roll(raw, point)
    # Excite a touched node on the upper courses, preserving the open fifth.
    if f > 290:
        loop = 0.5 * (loop + np.roll(loop, n // 2))
    loop = filtered(loop, 80, 4600)
    loop -= loop.mean()
    x = np.empty_like(t)
    loss = np.exp(-2.05 / f)
    for start in range(0, len(x), n):
        count = min(n, len(x) - start)
        x[start : start + count] = loop[:count]
        smooth = 0.62 * loop + 0.19 * (np.roll(loop, 1) + np.roll(loop, -1))
        loop = loss * ((1 - frac) * smooth + frac * np.roll(smooth, 1))
    bridge = plate(x, [(111, 5, 0.72), (227, 8, 1.1), (461, 7, 1.2), (856, 9, 0.96), (1982, 7, 0.41)])
    return bridge + 0.115 * air(rng, t, 1600, 7350) * env(t, 0.0009, 43)


def instrument(rng, t, name, hz):
    if name == 'qin':
        return silk(rng, t, hz) * edge(t, 0.00085, 0.33)
    if name == 'drum':
        skin = modes(t, hz, [(1, 1), (1.594, 0.47), (2.135, 0.25), (2.296, 0.18), (3.17, 0.07)], 9, 0.004)
        palm = 0.31 * air(rng, t, 68, 763) * env(t, 0.002, 27)
        return (skin + palm + delay(skin, 0.177) * 0.21) * edge(t, 0.002, 0.18)
    bow = name == 'cello'
    flutter = np.interp(
        t, np.arange(0, t[-1] + 0.04, 0.04), rng.standard_normal(int(np.ceil(t[-1] / 0.04)) + 1)
    )
    vib = np.sin(TAU * (4.61 * t + 0.065 * np.sin(3.9 * t)) + rng.uniform(0, TAU))
    f = hz * (1 - 0.012 * np.exp(-12 * t) + 0.0021 * flutter + 0.004 * vib * np.clip(t / 0.49, 0, 1))
    phase = TAU * np.cumsum(f) / SR
    if bow:
        pressure = 0.84 + 0.08 * np.sin(3.53 * t) + 0.03 * flutter
        # Helmholtz stick-slip string, high partials softened by finite bow width.
        string = sum(np.sin(k * phase) * np.sinc(k * 0.054) / (k**1.12) for k in range(1, 23))
        x = pressure * string + 0.155 * air(rng, t, 650, 4430) * (0.86 + 0.14 * np.sin(phase))
        y = plate(x, [(97, 4, 0.97), (175, 7, 0.84), (279, 6, 1.04), (455, 7, 0.89), (1193, 5, 0.63)])
        return y * edge(t, 0.68, 0.84)
    jet = air(rng, t, 620, 6040)
    breath = 0.70 + 0.14 * np.sin(3.35 * t) + 0.048 * flutter
    core = (
        np.sin(phase)
        + (0.12 + 0.09 * breath) * np.sin(phase * 2 + 0.4)
        + 0.09 * np.sin(phase * 3 + 0.57)
        + 0.034 * np.sin(4 * phase)
    )
    bore = core * breath + (0.26 + 0.09 * core) * jet
    return bore * edge(t, 0.33, 0.45) + 0.19 * jet * edge(t, 0.096, 0.29)


def stereo_bus():
    return np.zeros((SAMPLES, 2), np.float32)


def score():
    stem = stereo_bus()
    sends = {s: stereo_bus() for s in ('tube', 'hall', 'valley')}
    notes = []
    for i, (f, end, name, hz, level, p) in enumerate(SCORE):
        room = 'valley' if f < 505 or f >= 1393 else 'tube' if f < 685 else 'hall'
        t = timebase(mark(end) - mark(f))
        z = instrument(np.random.default_rng(4100 + i), t, name, hz)
        dry = norm(pan(z, p)) * db(level)
        stem[mark(f) : mark(end)] += dry
        sends[room][mark(f) : mark(end)] += dry * (0.82 if name == 'drum' else 1.18)
        notes.append(
            dict(
                frame=f,
                sample=mark(f),
                stop_sample=mark(end),
                instrument=name,
                hz=hz,
                target_db=level,
                pan=p,
                room=room,
            )
        )
    stem += spatial_returns(sends, dict(tube=685, hall=1158, valley=1698))
    # A long FFT includes both exterior passages. Verify roundoff, then null the gap exactly.
    assert np.max(abs(stem[mark(685) : mark(889)])) < 1e-7
    stem[mark(685) : mark(889)] = 0
    assert not stem[mark(1698) :].any()
    return stem, notes


def soundscape():
    events = build_cues()
    dry = stereo_bus()
    sends = {room: stereo_bus() for room in ROOMS}
    for c in events:
        start = c['sample']
        stop = start + c['length_samples']
        f = c['frame']
        x = physical(c, np.random.default_rng(SEED + f))
        assert x.shape == (stop - start, 2) and np.isfinite(x).all() and abs(x).max() > 0
        attack = 0.021 if f in (1, 121, 361, 445, 577, 829, 1045, 1393, 1561, 1680, 1698) else 0.00041
        release = 0.17 if 'bell_id' in c or c['layer'] == 'temple' else 0.016
        if f != 1798:
            x *= edge(timebase(len(x)), attack, release)[:, None]
        else:
            x *= edge(timebase(len(x)), 0.002, 0.100)[:, None]
        x = norm(x) * db(c['target_db'])
        c['dry_peak_db'] = round(float(20 * np.log10(abs(x).max())), 5)
        c['dry_peak_sample'] = start + int(np.argmax(abs(x)) // 2)
        dry[start:stop] += x
        sends[c['room']][start:stop] += x * c['send']
    wet = spatial_returns(sends, dict(studio=888, hall=1161, tube=685, valley=1798))
    # Split exterior returns at the hard cut. No outside field on the assembly stage.
    wet[mark(685) - 2400 : mark(685)] *= np.linspace(1, 0, 2400)[:, None]
    del sends
    music, notes = score()
    return dry + wet + music, events, notes


def condition(x):
    """Zero-phase rumble filter and M/S mono bass. Keep all filters off the timing clock."""
    mid = 0.5 * (x[:, 0] + x[:, 1])
    side = 0.5 * (x[:, 0] - x[:, 1])
    mid = sosfiltfilt(butter(3, 23, btype='highpass', fs=SR, output='sos'), mid)
    side = 0.89 * sosfiltfilt(butter(6, 180, btype='highpass', fs=SR, output='sos'), side)
    return np.column_stack((mid + side, mid - side))


def peak4(x):
    """Linked 192 kHz intersample maxima, chunked with FIR handles."""
    p = np.empty(len(x))
    for i in range(0, len(x), SR * 4):
        a, b = max(i - 64, 0), min(i + SR * 4, len(x))
        for ch in range(2):
            up = resample_poly(x[a : b + 64, ch], 4, 1, window=('kaiser', 8.5))
            q = np.max(np.abs(up[4 * (i - a) : 4 * (b - a)].reshape(-1, 4)), axis=1)
            p[i:b] = q if ch == 0 else np.maximum(p[i:b], q)
    return p


def limiter(x, goal=-14.0, ceiling=-1.86):
    # The peak detector runs once. Look 7ms ahead and hold a further 14ms,
    # then add a quieter release follower. FIR smoothing stays inside lookahead.
    peaks = peak4(x)
    fast = maximum_filter1d(peaks, 1009, origin=168)
    slow = uniform_filter1d(fast, 3361, origin=1248)
    peak_env = np.maximum(fast, 0.77 * slow)
    ceiling_amp = db(ceiling)
    gain_db = goal - measure(x=x)['i']
    for _ in range(6):
        scalar = db(gain_db)
        gain = np.minimum(1, ceiling_amp / np.maximum(1.0e-9, peak_env * scalar))
        gain = uniform_filter1d(uniform_filter1d(gain, 241), 193)
        y = x * (gain * scalar)[:, None]
        levels = measure(x=y)
        if abs(levels['i'] - goal) < 0.04:
            break
        gain_db += (goal - levels['i']) * 1.10
    data = dict(
        detector_hz=SR * 4,
        lookahead_ms=7,
        side_highpass_hz=180,
        ceiling_dbtp=ceiling,
        gain_db=round(gain_db, 4),
        max_reduction_db=round(float(-20 * np.log10(gain.min())), 3),
        limited_percent=round(float(np.mean(gain < 0.999) * 100), 3),
    )
    return y, data


def guard(x):
    # Reset the stage on the single empty frame after the shear. Remove any
    # pre-ring from zero-phase processing at that boundary and at the very end.
    a, b = mark(888), mark(889)
    x[a - 192 : a] *= np.linspace(1, 0, 192)[:, None]
    x[a:b] = 0
    x[b : b + 64] *= np.linspace(0, 1, 64)[:, None]
    x[:96] *= np.linspace(0, 1, 96)[:, None]
    x[-4800:] *= np.cos(np.linspace(0, np.pi / 2, 4800))[:, None] ** 2
    x[-1] = 0
    return x


def encode24(path, x):
    """Single quantization with exact integer zero mean and no intermediate file."""
    assert x.shape == (SAMPLES, 2) and np.isfinite(x).all() and np.max(abs(x)) < 0.999
    active = np.max(abs(x), axis=1) > 0.00012
    v = np.array(x, dtype=float) * (1 << 23)
    v[active] -= v.sum(axis=0) / active.sum()
    pcm = np.rint(v).astype('<i4')
    # Distribute the last rounding remainders at sub-LSB precision in the active programme.
    for ch in range(2):
        error = int(pcm[:, ch].sum(dtype=np.int64))
        if error:
            positions = np.flatnonzero(active)
            selection = np.linspace(0, len(positions) - 1, abs(error), dtype=int)
            pcm[positions[selection], ch] -= np.sign(error)
    assert not pcm.sum(axis=0, dtype=np.int64).any()
    assert not pcm[-1].any() and abs(pcm).max() < 8388607
    raw = pcm.view('u1').reshape(-1, 4)[:, :3].tobytes()
    with wave.open(str(path), 'wb') as w:
        w.setparams((2, 3, SR, SAMPLES, 'NONE', 'not compressed'))
        w.writeframes(raw)


def load24(path):
    with wave.open(str(path), 'rb') as w:
        assert w.getparams()[:4] == (2, 3, SR, SAMPLES)
        v = np.frombuffer(w.readframes(SAMPLES), 'u1').reshape(-1, 3).astype(np.int32)
    pcm = ((v[:, 2] << 24) | (v[:, 1] << 16) | (v[:, 0] << 8)) >> 8
    pcm = pcm.reshape(SAMPLES, 2)
    assert not pcm.sum(axis=0, dtype=np.int64).any() and not pcm[-1].any()
    assert np.max(abs(pcm)) < 8388607
    return pcm.astype(float) / (1 << 23)


def ebur128(path=None, media=None):
    args = [
        'ffmpeg',
        '-hide_banner',
        '-nostats',
        '-i',
        str(path) if path else 'pipe:0',
        '-af',
        'ebur128=peak=true',
        '-f',
        'null',
        '-',
    ]
    logs = subprocess.run(args, input=media, capture_output=True, check=True).stderr.decode()
    summary = logs.rsplit('Summary:', 1)[-1]
    return {
        key: float(re.search(expr, summary)[1])
        for key, expr in (
            ('lufs', r'I:\s+([-0-9.]+) LUFS'),
            ('lra', r'LRA:\s+([0-9.]+) LU'),
            ('true_peak_dbtp', r'Peak:\s+([-0-9.]+) dBFS'),
        )
    }


def preview(path, mp3, rate):
    subprocess.run(
        ['ffmpeg', '-v', 'error', '-y', '-i', str(path), '-c:a', 'libmp3lame', '-b:a', rate, str(mp3)],
        check=True,
    )


def audit(path):
    y = load24(path)
    stats = measure(path=path)
    return dict(
        lufs=stats['i'],
        lra=stats['lra'],
        true_peak_dbtp=stats['tp'],
        ebur128=ebur128(path),
        peak_4x_dbtp=round(float(20 * np.log10(peak4(y).max())), 4),
        frames=LAST,
        samples=len(y),
        sample_rate=SR,
        duration_s=len(y) / SR,
        channels=2,
        codec='pcm_s24le',
        dc=y.mean(axis=0).tolist(),
        clipped=int(np.sum(abs(y) >= 1)),
        nonfinite=int(np.sum(~np.isfinite(y))),
        last_sample=y[-1].tolist(),
        master_sha256=sha(path),
    )


if __name__ == '__main__':
    from audio.render_audio import main

    main()
