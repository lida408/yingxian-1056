"""V5 Wave 2A renderer and dual revision verifier. All Wave 1 assets are immutable."""

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from audio import build_soundscape as dsp
from src.blender.cinematography import ACTS, CUTS, FPS, LAST, MATCH, SEATS, STEPS, TEMPLE, WIND_BELLS, WOOD

OUT = ROOT / 'audio'
WAV = OUT / 'yingxian_master.wav'
REPORT = OUT / 'mastering_v2.json'
SHEET = OUT / 'cues.json'


def cues_v2():
    # Retain the original hinge and footfall samples. Two extra wooden accents
    # articulate the lower arms and inclined levers between the old impacts.
    cues = dsp.timeline()
    for event in cues:
        kind = event['layer']
        if kind == 'sanctum':
            event.update(frame=889, duration=10.0)
        if kind == 'reversal':
            event.update(frame=361, duration=6.0)
        if kind == 'unseat':
            event.update(frame=685, duration=1.55)
        if kind == 'timber' and event['frame'] in SEATS:
            st = 1 + SEATS.index(event['frame'])
            # Progressive timber weight across the 5 sequential Liao lock stages (base -> arms -> bearings -> ang -> cap)
            event.update(stage=st, duration=0.83, peak_db=(-13.2, -12.6, -12.0, -11.2, -10.4)[st - 1])
        event.update(sample=(event['frame'] - 1) * dsp.SPF, seconds=(event['frame'] - 1) / FPS)
    return sorted(cues, key=lambda e: e['frame'])


def validate():
    report = json.loads(REPORT.read_text())
    sheet = json.loads(SHEET.read_text())
    assert sheet['acts'] == [dict(first=a, last=b, name=n) for a, b, n in ACTS]
    assert sheet['cuts'] == list(CUTS) and sheet['match_in_shot_8'] == MATCH
    assert sheet['frames'] == LAST and sheet['fps'] == FPS
    cues = sheet['events']
    expected = cues_v2()
    # The DSP records the onset found inside each take at mix time. Locate
    # those onsets afresh before comparing the saved edit with this revision.
    for e in expected:
        if 'foley' in e:
            dsp.sample(e, np.zeros(1))
    assert cues == json.loads(json.dumps(expected))
    assert len(cues) == report['cues'] and sheet['samples_per_frame'] == 2000
    assert [(e['frame'], e['bell_id']) for e in cues if e['layer'] == 'eaves'] == WIND_BELLS
    assert [e['frame'] for e in cues if e.get('stage')] == list(SEATS)
    for name, marks in [('timber', WOOD), ('steps', STEPS), ('temple', TEMPLE)]:
        assert tuple(e['frame'] for e in cues if e['layer'] == name) == marks
    for event in cues:
        assert (
            event['sample'] == (event['frame'] - 1) * 2000 and event['seconds'] == event['sample'] / 48000
        )
        assert 0 <= event['sample'] < event['sample'] + round(event['duration'] * 48000) <= 3600000
    assert hashlib.sha256(WAV.read_bytes()).hexdigest() == report['master_sha256']
    info = json.loads(
        subprocess.check_output(
            ['ffprobe', '-v', 'error', '-select_streams', 'a:0', '-show_streams', '-of', 'json', str(WAV)]
        )
    )['streams'][0]
    assert info['channels'] == 2 and int(info['sample_rate']) == 48000 and info['codec_name'] == 'pcm_s24le'
    assert int(info['duration_ts']) == 3600000 and float(info['duration']) == 75
    stats = dsp.measure(path=WAV)
    assert abs(stats['i'] + 14) < 0.1 and -1.61 <= stats['tp'] <= -1.49, stats
    assert report['lufs'] == stats['i'] and report['true_peak_dbtp'] == stats['tp']
    validate_v5()
    return report


V5_WAV = OUT / 'yingxian_v5_master.wav'
V5_SHEET = OUT / 'yingxian_v5_cues.json'
V5_REPORT = OUT / 'yingxian_v5_mastering.json'
PROTECTED = {
    WAV: '5a24d70619e81062fa5e94dd16b4e4d17ee0f99aa4b8888b0b04502a8c7bb9f1',
    REPORT: 'e9844aaf2de3d571b1140575fa5bea2760a7939ea723c2a5a961b33f6521f528',
    SHEET: 'eb67aa74337b28ac67184467da9e22d465a6e7ca2d0e0ac3d0338afa64d2064f',
}


def locked():
    for path, digest in PROTECTED.items():
        assert dsp.sha(path) == digest, path


def render_v5():
    locked()
    mix, events, score = dsp.soundscape()
    print(f'V5 • {len(events)} physical cues, {len(score)} score voices', flush=True)
    y, metadata = dsp.limiter(dsp.guard(dsp.condition(mix)))
    dsp.encode24(V5_WAV, y)
    stats = dsp.audit(V5_WAV)
    print(stats, metadata, flush=True)
    dsp.preview(V5_WAV, V5_WAV.with_suffix('.mp3'), '320k')
    sheet = dict(
        version='5.0',
        frames=LAST,
        sample_rate=dsp.SR,
        frame_origin=1,
        samples_per_frame=dsp.SPF,
        fps=FPS,
        cuts=CUTS,
        match_in_shot_8=MATCH,
        acts=[dict(first=a, last=b, name=n) for a, b, n in ACTS],
        events=events,
        score=score,
        spaces=dsp.ROOMS,
        target_definition='Peak dBFS per stereo cue before shared returns and mastering',
    )
    V5_SHEET.write_text(json.dumps(sheet, indent=2, ensure_ascii=False) + '\n')
    stats.update(
        version='5.0',
        cues=len(events),
        score_notes=len(score),
        limiter=metadata,
        sheet_sha256=dsp.sha(V5_SHEET),
        mp3_sha256=dsp.sha(V5_WAV.with_suffix('.mp3')),
        sources={p.name: dsp.sha(p) for p in sorted((OUT / 'sources').glob('*.wav'))},
    )
    V5_REPORT.write_text(json.dumps(stats, indent=2) + '\n')


def validate_v5():
    locked()
    sheet = json.loads(V5_SHEET.read_text())
    report = json.loads(V5_REPORT.read_text())
    assert sheet['sample_rate'] == 48000 and sheet['samples_per_frame'] == 2000
    assert sheet['frames'] == 1800 and sheet['fps'] == 24 and sheet['cuts'] == list(CUTS)
    assert sheet['acts'] == [dict(first=a, last=b, name=n) for a, b, n in ACTS]
    assert report['sheet_sha256'] == dsp.sha(V5_SHEET)
    assert report['mp3_sha256'] == dsp.sha(V5_WAV.with_suffix('.mp3'))
    for name, digest in report['sources'].items():
        assert dsp.sha(OUT / 'sources' / name) == digest
    events = sheet['events']
    assert len(events) == report['cues'] == 74
    assert len(sheet['score']) == len(dsp.SCORE) == report['score_notes']
    for e, expected in zip(events, dsp.build_cues(), strict=True):
        assert all(e[k] == v for k, v in expected.items()), e
        assert e['sample'] <= e['dry_peak_sample'] < e['sample'] + e['length_samples'] <= dsp.SAMPLES
        assert e['dry_peak_db'] == e['target_db'] and -1 <= e['pan'] <= 1
    assert [(e['frame'], e['bell_id']) for e in events if e['layer'] == 'eaves'] == WIND_BELLS
    assert tuple(e['frame'] for e in events if e['layer'] == 'steps') == STEPS
    assert tuple(e['frame'] for e in events if e['layer'] == 'timber') == WOOD
    assert tuple(e['frame'] for e in events if e.get('stage')) == SEATS
    assert tuple(e['frame'] for e in events if e.get('tier')) == dsp.LIGHTS
    for tag in ('stage', 'tier'):
        assert len({e['takes'][0]['source_sample'] for e in events if tag in e}) == 5
    for n in sheet['score']:
        assert n['stop_sample'] <= dsp.mark(685) or dsp.mark(889) <= n['sample'] < n[
            'stop_sample'
        ] <= dsp.mark(1698)
    stats = dsp.audit(V5_WAV)
    assert all(report[k] == v for k, v in stats.items()), stats
    for m in (stats, stats['ebur128']):
        assert abs(m['lufs'] + 14) <= 0.35 and m['true_peak_dbtp'] <= -1.65 and m['lra'] >= 6, m
    assert stats['peak_4x_dbtp'] <= -1.65
    assert not dsp.load24(V5_WAV)[dsp.mark(888) : dsp.mark(889)].any()
    return report


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--check', action='store_true')
    mode.add_argument('--v5', action='store_true')
    if not parser.parse_args().check:
        render_v5()
    legacy = validate()
    print('PASS Wave 1', legacy['cues'], 'events • V5', json.loads(V5_REPORT.read_text())['ebur128'])


if __name__ == '__main__':
    main()
