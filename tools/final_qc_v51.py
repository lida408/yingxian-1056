"""Independent output gates. Read the finished MP4 container and decoded samples."""

import ast
import json
import re
import subprocess
import wave
from pathlib import Path

import numpy as np
from final_aac_v51 import pcm
from final_cut_v51 import AUD, CACHE, EDITIONS, EDL, FRAMES, OUT, ROOT, SRC, cad, sha, target, write

CHECK = Path(
    'tools/frame_check.py'
)


def checked(cmd, **kwargs):
    return subprocess.check_output(cmd, text=True, **kwargs)


def measure(path, cuts):
    streams = json.loads(checked(['ffprobe', '-v', 'error', '-show_streams', '-of', 'json', str(path)]))[
        'streams'
    ]
    assert len(streams) == 2
    video, audio = streams
    spec = dict(
        codec_name='h264',
        profile='High',
        width=1920,
        height=1080,
        pix_fmt='yuv420p',
        r_frame_rate='24/1',
        avg_frame_rate='24/1',
        nb_frames=str(FRAMES),
        color_range='tv',
        color_space='bt709',
        color_transfer='bt709',
        color_primaries='bt709',
    )
    audio_spec = dict(codec_name='aac', channels=2, sample_rate='48000', channel_layout='stereo')
    for s, want in [(video, spec), (audio, audio_spec)]:
        for key, v in want.items():
            assert s[key] == v, (key, v, s[key])
        assert abs(float(s['start_time'])) < 0.001
        want.update(duration=s['duration'], bit_rate=s['bit_rate'])
    dur = float(video['duration'])
    assert abs(dur - FRAMES / 24) < 0.0001 and abs(dur - float(audio['duration'])) <= 0.04
    with path.open('rb') as file:
        header = file.read(1024 * 1024)
        assert 0 < header.find(b'moov') < header.find(b'mdat')
    log = subprocess.run(
        [
            'ffmpeg',
            '-nostdin',
            '-hide_banner',
            '-nostats',
            '-i',
            str(path),
            '-vn',
            '-af',
            'ebur128=peak=true',
            '-f',
            'null',
            '-',
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stderr
    (CACHE / (path.stem + '.ebur128.log')).write_text(log)
    end = log.rsplit('Summary:', 1)[1]
    stats = {
        k: float(re.search(p, end)[1])
        for k, p in [
            ('I_LUFS', r'I:\s+([-\d.]+) LUFS'),
            ('TP_dBTP', r'Peak:\s+([-\d.]+) dBFS'),
            ('LRA_LU', r'LRA:\s+([\d.]+) LU'),
        ]
    }
    decoded = pcm(path)
    assert np.isfinite(decoded).all()
    dc = decoded.mean(0, dtype=float)
    stats.update(
        clipped_samples=int((abs(decoded) >= 1).sum()),
        dc_per_channel=dc.tolist(),
        dc_6dp=np.round(dc, 6).tolist(),
    )
    print(path.name, 'duration', dur, stats, flush=True)
    frame_log = checked([str(ROOT / '.venv/bin/python3'), str(CHECK), str(path)])
    (CACHE / (path.stem + '.frames.log')).write_text(frame_log)
    print(frame_log, flush=True)
    n = int(re.search(r'帧数\s*(\d+)', frame_log)[1])
    duplicates, jumps = [
        ast.literal_eval(re.search(key + r'\s*(\[.*?\])', frame_log)[1]) for key in ('重复帧', '突变帧')
    ]
    return dict(
        video=spec,
        audio=audio_spec,
        ebur128=stats,
        frame_check=dict(
            frames=n, duplicates=duplicates, abrupt_0based=jumps, unmatched=sorted(set(jumps) - set(cuts))
        ),
        sha256=sha(path),
    )


def checksums(folder, n):
    lines = checked(['shasum', '-a', '256', '-c', 'SHA256SUMS.txt'], cwd=folder).strip().splitlines()
    assert len(lines) == n and all(x.endswith(': OK') for x in lines)
    print(folder.name, *lines, sep='\n', flush=True)
    return lines


def audit_edit(d):
    rows = d['frame_map']
    assert [r['final_frame'] for r in rows] == list(range(1, FRAMES + 1))
    order = [r['source_frame'] for r in rows]
    assert order == sorted(set(order)) and len(d['clips']) == 15
    assert order == [f for c in d['clips'] for f in range(c['source_first'], c['source_last'] + 1)]
    assert len(d['motion_audit']['values']) == 1800
    table = {r['source_frame']: r for r in rows}
    assert all(1 <= r['affine'][0] <= 1.045 for r in rows)
    errors = []
    for t in json.loads(cad.TRACKS.read_text())['tracks']:
        for f, u, v, _, _ in t['16x9']:
            m = table[f]['affine']
            got = table[f]['cad_px'][t['target']]
            predicted = np.reshape(m, (2, 3)) @ np.array([1920 * u, 1080 * (1 - v), 1.0])
            errors.append(float(np.linalg.norm(predicted - got)))
    assert len(errors) == 788 and max(errors) < 1e-8
    cues = json.loads((AUD / 'yingxian_final_cues.json').read_text())
    events = {e['source_frame']: e for e in cues['events']}
    markers = [42, 47, 316, 716, 740, 764, 805, 850, 862, 1417, 1446, 1475, 1504, 1533]
    for f in markers:
        assert events[f]['sample'] == 2000 * (table[f]['final_frame'] - 1)
    assert all(f in table for f in range(862, 888))
    parts = d['dialogue']
    assert len(parts) == 16
    gaps = [(q['start_sample'] - p['end_sample']) / 48000 for p, q in zip(parts, parts[1:])]
    assert min(gaps) >= 0.75
    for line in parts:
        assert line['atempo'] == 1 and line['native_samples'] == line['end_sample'] - line['start_sample']
        assert line['source_sha256'] == sha(AUD / 'narration_v5_yunyang' / line['file'])
        assert (
            (line['window'][0] - 1) * 2000
            <= line['start_sample']
            < line['end_sample']
            <= line['window'][1] * 2000
        )
    for key in ['', 'cn_']:
        meta = json.loads((AUD / f'yingxian_final_{key}mastering.json').read_text())
        assert sha(AUD / meta['master_wav']) == meta['master_sha256']
        with wave.open(str(AUD / meta['master_wav'])) as w:
            assert w.getparams()[:4] == (2, 3, 48000, FRAMES * 2000)
        assert meta['true_peak_dbtp'] <= -2.2 and meta['clipped'] == 0 and meta['dc'] == [0, 0]
    return dict(
        anchors=len(errors),
        max_affine_residual_px=max(errors),
        voice_clauses=len(parts),
        min_gap_s=min(gaps),
        judge_pause_source=316,
        judge_pause_output=table[316]['final_frame'],
        locks_and_lights={f: table[f]['final_frame'] for f in markers},
    )


def verify(d):
    cuts = [c['final_first'] - 1 for c in d['clips'][1:]]
    edit = audit_edit(d)
    print('edit', edit, flush=True)
    metrics = {ed: measure(target(ed), cuts) for ed in EDITIONS}
    write(CACHE / 'metrics.json', metrics)
    archive = checksums(SRC.parent, 5)
    for ed, m in metrics.items():
        frame = m['frame_check']
        l = m['ebur128']
        assert frame['frames'] == FRAMES and frame['duplicates'] == [] and frame['unmatched'] == [], (
            ed,
            frame,
        )
        assert -14.5 <= l['I_LUFS'] <= -13.5 and l['TP_dBTP'] <= -1.5
        assert max(map(abs, l['dc_per_channel'])) < 5e-7 and l['clipped_samples'] == 0, (ed, l)
    d['verification'] = dict(edit=edit, declared_cuts_0based=cuts, masters=metrics, V5_archive=archive)
    write(EDL, d)
    names = [target(e) for e in EDITIONS] + [EDL]
    (OUT / 'SHA256SUMS.txt').write_text(''.join(f'{sha(p)}  {p.name}\n' for p in names))
    checksums(OUT, 4)
