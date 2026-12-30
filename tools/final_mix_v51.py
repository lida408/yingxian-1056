"""V5.1 sound conform. Import only local DSP definitions, no scene or network runtime."""

import ast
import json
import subprocess
import types

import numpy as np
from final_cut_v51 import AUD, CACHE, FRAMES, ROOT, sha, write
from scipy.ndimage import uniform_filter1d
from scipy.signal import butter, sosfiltfilt

SR = 48000
N = 2000 * FRAMES
STARTS = [13, 59, 247, 376, 514, 582, 687, 758, 910, 1045, 1135, 1186, 1271, 1405, 1511, 1592]


# Select functions from the two project sound libraries without their CLI,
# TTS, or legacy timeline imports. Constants come from the locked cue sheet.
def library(path, attrs, voice=False):
    module = types.ModuleType(path.stem)
    module.__dict__.update(attrs, __file__=str(path))
    tree = ast.parse(path.read_text())

    def needed(node):
        if isinstance(node, ast.ImportFrom):
            return node.module not in ('src.blender.cinematography', 'audio')
        if isinstance(node, ast.FunctionDef):
            if voice:
                return node.name in ('process_voice', 'duck')
            return node.name not in ('timeline', 'preview', 'score', 'guard', 'soundscape')
        return isinstance(node, (ast.Import, ast.Assign))

    tree.body = [n for n in tree.body if needed(n)]
    exec(compile(tree, str(path), 'exec'), module.__dict__)
    return module


old = json.loads((AUD / 'yingxian_v5_cues.json').read_text())
dsp = library(
    AUD / 'build_soundscape.py',
    dict(
        FPS=24,
        LAST=1800,
        STEPS=tuple(e['frame'] for e in old['events'] if e['layer'] == 'steps'),
        WIND_BELLS=tuple((e['frame'], e['bell_id']) for e in old['events'] if e['layer'] == 'eaves'),
    ),
)
voice = library(ROOT / 'tools/build_cn_narration_and_ass.py', dict(dsp=dsp), True)
dsp.wind_take()  # Verify and cache all 75 s of the stereo location take before conform.
dsp.LAST = FRAMES
dsp.SAMPLES = N


def bus():
    return np.zeros((N, 2), np.float32)


def rerecord(ids):
    dry = bus()
    sends = {k: bus() for k in dsp.ROOMS}
    overlaps = []
    notes = []
    events = []
    foley = []

    def place(x, a, room, send=0.0):
        assert 0 <= a < N and np.isfinite(x).all()
        x = x[: N - a]
        dry[a : a + len(x)] += x
        sends[room][a : a + len(x)] += x * send

    def bridge(f, delta, reason):
        i = ids[f] + delta
        overlaps.append(
            dict(type='J', at_cut=ids[f], source_cut=f, entry=i, prelap_s=-delta / 24, layer=reason)
        )
        return i

    # Start a high bronze answer, an air intake and a quiet low pressure wave
    # before their cuts. The final wood click is never repeated as an echo.
    for f, offset, label, hz, gain, room in [
        (121, -8, 'high eave answer', 912, -24, 'valley'),
        (505, -11, 'section pressure', 57, -22, 'tube'),
        (685, -6, 'air intake', 86, -26, 'studio'),
        (889, -7, 'air through the sanctuary door', 103, -29, 'hall'),
        (1393, -10, 'cold air into the first lamp', 62, -25, 'valley'),
    ]:
        j = bridge(f, offset, label)
        t = dsp.timebase(round((1.63 - offset / 24) * SR))
        rng = np.random.default_rng(2800 + f)
        if f == 121:
            sub = dsp.modes(t, hz, [(1, 1), (1.008, 0.41), (2.38, 0.55), (3.91, 0.19)], 2.25, 0.002)
            x = dsp.pan(sub, 0.39) + dsp.pan(dsp.delay(sub, 0.017) * 0.25, -0.54)
        else:
            pressure = dsp.air(rng, t, 40, hz * 3) + 0.44 * np.sin(dsp.TAU * hz * t)
            air = dsp.air(rng, t, 440, 2400)
            env = dsp.edge(t, -offset / 24, 0.48) * np.exp(-3.2 * np.maximum(0, t + offset / 24))
            x = dsp.pan(pressure * env, 0) + dsp.pan(0.32 * air * env, np.linspace(-0.52, 0.54, len(t)))
        place(dsp.norm(x * dsp.edge(t, 0.002, 0.22)[:, None]) * dsp.db(gain), dsp.mark(j), room, 0.78)
        foley.append(dict(frame=j, sample=dsp.mark(j), layer=label, hz=hz, target_db=gain))
    for cue in dsp.build_cues():
        f = cue['frame']
        assert f in ids, f
        j = ids[f]
        # Dry bronze strike enters nine frames ahead of the outdoor inscription.
        if f == 1127:
            j = bridge(1129, -9, 'bronze bell under the caisson')
        if f == 1552:
            assert j == bridge(1561, -9, 'bell into the town')
        if f == 1378:
            j = bridge(1393, -6, 'last high wind bell')
        start = dsp.mark(j)
        rng = np.random.default_rng(dsp.SEED + f)
        x = dsp.physical(cue, rng)
        t = dsp.timebase(len(x))
        attack = 0.019 if f in (1, 121, 361, 445, 577, 829, 1045, 1393, 1561, 1680, 1698) else 0.00037
        release = 0.17 if 'bell_id' in cue or cue['layer'] == 'temple' else 0.027
        if f == 1798:
            release = 0.1
        level = cue['target_db']
        x = dsp.norm(x)
        if f in (42, 47):
            sub = 41 if f == 42 else 49
            phase = dsp.TAU * (sub * t + 1.16 * (1 - np.exp(-9 * t)))
            punch = np.sin(phase) + 0.47 * np.sin(2 * phase) + 0.25 * np.sin(3 * phase + 0.4)
            x += dsp.pan(0.51 * punch * dsp.env(t, 0.003, 5.3 if f == 42 else 3.7), 0)
            level += 1.35
        if f in dsp.LOCKS:
            snap = dsp.air(rng, t, 1300, 6900) * dsp.env(t, 0.0002, 115)
            body = dsp.modes(t, 164 + cue['stage'] * 17, [(1, 1), (2.26, 0.56), (5.4, 0.27)], 38)
            x += dsp.pan(0.48 * dsp.norm(snap) + 0.21 * dsp.norm(body), cue['pan'] * 0.53)
            level += 0.85
        if f in dsp.LIGHTS or ('bell_id' in cue and f != 904):
            air = dsp.air(rng, t, 5000, 12600) * dsp.env(t, 0.0008, 15 if f in dsp.LIGHTS else 8)
            x += 0.10 * dsp.pan(air, 0.82) + 0.085 * dsp.pan(dsp.delay(air, 0.012), -0.86)
            if f in dsp.LIGHTS:
                x += dsp.pan(0.15 * dsp.delay(air, 2 / 24), -cue['pan'])
                level += 0.5
        x = dsp.norm(x * dsp.edge(t, attack, release)[:, None]) * dsp.db(level)
        place(x, start, cue['room'], cue['send'])
        if f in (850, 862, 544):
            # A lower-level resonant mode from the same strike, with no new attack at the cut.
            cut = 685 if f == 544 else 889
            tail = {850: 1.58, 862: 1.92, 544: 1.32}[f]
            u = dsp.timebase(dsp.mark(ids[cut]) - start + round(SR * tail))
            freq = {850: 93, 862: 54, 544: 72}[f]
            z = dsp.modes(
                u, freq, [(1, 1), (2.003, 0.29), (2.78, 0.16)], {544: 0.51, 850: 1.56, 862: 1.8}[f], 0.023
            )
            z *= dsp.edge(u, 0.018, 0.39)
            place(dsp.pan(dsp.norm(z) * dsp.db(-25 if f == 544 else -21), 0), start, 'tube', 0.45)
            overlaps.append(
                dict(
                    type='L',
                    at_cut=ids[cut],
                    source_cut=cut,
                    entry=j,
                    tail_s=tail,
                    layer=f'{freq} Hz structural decay',
                )
            )
        for key in ('landing_frame', 'last_frame', 'stop_frame', 'mirror_of'):
            if key in cue:
                cue[key] = ids.get(cue[key], ids[685] - 1)
        for part in cue.get('components', {}).values():
            part.update(frame=ids[part['frame']], sample=dsp.mark(ids[part['frame']]))
        cue.update(
            source_frame=f,
            frame=j,
            sample=start,
            seconds=start / SR,
            target_db=level,
            dry_peak_sample=start + int(np.argmax(abs(x)) // 2),
        )
        events.append(cue)
    for cut, f in [(1045, 889), (1129, 1127), (1561, 1552)]:
        overlaps.append(
            dict(
                type='L',
                at_cut=ids[cut],
                source_cut=cut,
                entry=next(c['frame'] for c in events if c['source_frame'] == f),
                layer='bronze partials and return',
                tail_s=min(3.2, (ids[1129] - ids[cut]) / 24) if cut == 1045 else 3.2,
                continues_under_bed=True,
            )
        )
    for i, (f, end, name, hz, level, p) in enumerate(dsp.SCORE):
        room = 'valley' if f < 505 or f >= 1393 else 'tube' if f < 685 else 'hall'
        a = ids[f]
        if f == 372:
            a = bridge(361, -6, 'first qin before the pullback')
        if f == 578:
            a = bridge(577, -8, 'bowed entry beneath the section')
        if f == 1417:
            a = bridge(1393, -8, 'low string dusk pickup')
        b = ids.get(end, ids[505] if end < 505 else ids[685])
        if f >= 1417:
            level += (
                np.interp(f, [1417, 1504, 1561, 1651], [0.2, 1.0, 1.5, 0.3]) if name != 'drum' else -0.25
            )
            p *= 1.15
        t = dsp.timebase((b - a) * 2000)
        mono = dsp.instrument(np.random.default_rng(4100 + i), t, name, hz)
        x = dsp.norm(dsp.pan(mono * dsp.edge(t, 0.00037, 0.043), p)) * dsp.db(level)
        place(x, dsp.mark(a), room, 1.21 if name != 'drum' else 0.82)
        notes.append(
            dict(
                source_frame=f,
                frame=a,
                sample=dsp.mark(a),
                stop_sample=dsp.mark(b),
                instrument=name,
                hz=hz,
                target_db=level,
                pan=p,
                room=room,
            )
        )
    wet = dsp.spatial_returns(sends, {k: FRAMES + 1 for k in sends})
    assert len(events) == 74 and len(notes) == 38
    print('Foley, notes, bridges', len(events), len(notes), len(overlaps), flush=True)
    return dsp.condition(dry + wet), dict(events=events, score=notes, additional=foley, overlaps=overlaps)


def dialogue(ids):
    source = json.loads((AUD / 'yingxian_v5_cn_mastering.json').read_text())
    mono = np.zeros(N)
    parts = []
    band = butter(3, [5500, 8500], fs=SR, output='sos', btype='band')
    bounds = [(1, 240), (241, 493), (505, 676), (685, 888), (889, 1128), (1129, 1380), (1393, 1697)]
    for f, oldline in zip(STARTS, source['sub_events'], strict=True):
        p = oldline.copy()
        p.pop('post_gap_s', None)
        cid = p['id']
        media = AUD / 'narration_v5_yunyang' / p['file']
        assert media.is_file() and sha(media) == p['source_sha256']
        filt = 'silenceremove=start_periods=1:start_silence=0.02:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_silence=0.05:start_threshold=-58dB,areverse'
        raw = subprocess.check_output(
            [
                'ffmpeg',
                '-v',
                'error',
                '-i',
                str(media),
                '-af',
                filt,
                '-ar',
                '48000',
                '-ac',
                '1',
                '-f',
                'f32le',
                '-',
            ]
        )
        native = np.frombuffer(raw, '<f4').astype(float)
        assert len(native) == p['native_samples'], cid
        native[:384] *= np.linspace(0, 1, 384)
        native[-1440:] *= np.linspace(1, 0, 1440)
        level = {
            'CN01a': -1.1,
            'CN05a': -0.62,
            'CN05b': -0.58,
            'CN07a': -1.7,
            'CN07b': -0.72,
            'CN07c': -0.62,
        }.get(cid, -0.12)
        x = voice.process_voice(native, level)
        sib = sosfiltfilt(band, x)
        rms = lambda s: np.sqrt(np.maximum(0, uniform_filter1d(s * s, 576)))
        key = rms(sib)
        db = (
            np.clip(20 * np.log10(1e-8 + key) + 32, 0, 10)
            * np.clip((key / (0.004 + rms(x)) - 0.10) * 3.7, 0, 1)
            * 0.51
        )
        reduction = uniform_filter1d(db, 1199)
        x -= sib * (1 - dsp.db(-reduction))
        a = dsp.mark(ids[f])
        b = a + len(x)
        low, high = bounds[int(cid[2:4]) - 1]
        assert dsp.mark(ids[low]) <= a < b <= ids[high] * 2000 and len(native) == len(x)
        if parts:
            gap = a - parts[-1]['end_sample']
            assert gap >= 36000, (cid, gap)
            parts[-1]['post_gap_s'] = gap / SR
        mono[a:b] = x
        p.update(
            source_in=f,
            frame=ids[f],
            start_sample=a,
            end_sample=b,
            start_s=a / SR,
            end_s=b / SR,
            atempo=1.0,
            window=[ids[low], ids[high]],
            deess_max_db=round(float(reduction.max()), 3),
        )
        parts.append(p)
    assert not mono[dsp.mark(ids[42]) : dsp.mark(ids[48])].any()
    assert not mono[dsp.mark(ids[850]) - 4000 : dsp.mark(ids[850]) + 4000].any()
    return mono, parts


def measure_aac(path):
    raw = subprocess.check_output(
        ['ffmpeg', '-v', 'error', '-i', str(path), '-map', '0:a:0', '-f', 'f32le', '-']
    )
    x = np.frombuffer(raw, '<f4').reshape(-1, 2).astype(float)
    assert np.isfinite(x).all()
    return dict(decoded_samples=len(x), dc=x.mean(0).tolist(), clipped=int((abs(x) >= 1.0).sum()))


def finish(x, cn):
    prefix = 'yingxian_final_' + ('cn_' if cn else '')
    path = AUD / (prefix + ('narrated.wav' if cn else 'master.wav'))
    x[:960] *= np.sin(np.linspace(0, np.pi / 2, 960))[:, None] ** 2
    x[-33600:] *= np.cos(np.linspace(0, np.pi / 2, 33600))[:, None] ** 2
    x[-1] = 0
    y, lim = dsp.limiter(x, goal=-14.0, ceiling=-2.78)
    y[-1] = 0
    # Check AAC in its MP4 time base before feeding the hardware video encoders.
    tmp = CACHE / (prefix + 'aac.m4a')
    for k in range(5):
        dsp.encode24(path, y)
        subprocess.run(
            [
                'ffmpeg',
                '-nostdin',
                '-v',
                'error',
                '-y',
                '-i',
                str(path),
                '-c:a',
                'aac',
                '-b:a',
                '192k',
                '-ar',
                '48000',
                str(tmp),
            ],
            check=True,
        )
        result = dict(**dsp.ebur128(tmp), **measure_aac(tmp))
        print(prefix, k, result, flush=True)
        if result['true_peak_dbtp'] > -1.7:
            y, lim = dsp.limiter(x, goal=-14.0, ceiling=lim['ceiling_dbtp'] - 0.48)
        elif max(map(abs, result['dc'])) < 0.0000005:
            break
        else:
            y *= dsp.db(0.009 * (-1) ** k * (k + 1))
    stats = dsp.audit(path)
    assert stats['true_peak_dbtp'] <= -2.2 and abs(stats['lufs'] + 14) < 0.25
    assert result['true_peak_dbtp'] <= -1.5 and abs(result['lufs'] + 14) <= 0.5
    stats.update(version='5.1', limiter=lim, aac_preview=result, master_wav=path.name)
    print(path.name, stats['ebur128'], stats['dc'], flush=True)
    return stats


def mix(d):
    ids = {r['source_frame']: r['final_frame'] for r in d['frame_map']}
    bed, cues = rerecord(ids)
    d['audio_overlaps'] = cues['overlaps']
    cues.update(version='5.1', fps=24, frames=FRAMES, sample_rate=SR, samples=N, samples_per_frame=2000)
    write(AUD / 'yingxian_final_cues.json', cues)
    mono, parts = dialogue(ids)
    d['dialogue'] = parts
    d['title_gap_s'] = (dsp.mark(ids[1698]) - parts[-1]['end_sample']) / SR
    base = finish(bed.copy(), False)
    write(AUD / 'yingxian_final_mastering.json', base)
    # Independent re-record from the same pre-limiter bus. Match vocal headroom.
    premix = voice.duck(bed * dsp.db(-14.35 - dsp.measure(x=bed)['i']), parts)
    narrated = finish(premix + mono[:, None], True)
    narrated.update(
        sub_events=parts,
        atempo=1.0,
        pitch='-2Hz',
        voice='zh-CN-YunyangNeural',
        title_gap_s=d['title_gap_s'],
        shortest_gap_s=min(x['post_gap_s'] for x in parts[:-1]),
        ducking='zero phase 180 / 5200 Hz, low-mid-air residual gains .72 / .38 / .64, 180 ms anticipation',
        deesser='5500..8500 Hz, 12 ms RMS, 25 ms smoothing, max 5.1 dB, zero phase',
    )
    write(AUD / 'yingxian_final_cn_mastering.json', narrated)
