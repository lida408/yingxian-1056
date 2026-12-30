"""Conform the vertical social master using existing numbered PNGs, never render."""

import argparse
import json
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.blender.cinematography import ACTS, FPS
from src.blender.render_cli import output_root, safe_output

FILE = ROOT / 'cloud_render/short45_edl.json'
# Inclusive camera frames, audio and timeline samples use half-open intervals.
# V5 portrait conform. Keep the slice onset, five lock impacts and five ignitions.
EDITS = (
    (1, 21, 104),
    (2, 181, 240),
    (4, 313, 360),
    (5, 457, 504),
    (6, 505, 576),
    (7, 601, 660),
    (8, 697, 828),
    (9, 829, 888),
    (10, 949, 1044),
    (11, 1081, 1128),
    (12, 1137, 1244),
    (13, 1333, 1392),
    (14, 1405, 1560),
    (15, 1681, 1800),
)


def edl():
    clips = []
    offset = 0
    for shot, start, end in EDITS:
        a, b, title = ACTS[shot - 1]
        assert a <= start <= end <= b
        n = end - start + 1
        clips.append(
            dict(
                shot=shot,
                title=title,
                first_frame=start,
                last_frame=end,
                output_first=offset + 1,
                output_last=offset + n,
                frames=n,
                audio_in_s=(start - 1) / FPS,
                audio_out_s=end / FPS,
                sample_in=(start - 1) * 2000,
                sample_out=end * 2000,
            )
        )
        offset += n
    assert offset == 48 * FPS
    return dict(
        version=5,
        aspect='9x16',
        source='v2_final_9x16',
        fps=FPS,
        frame_origin=1,
        frame_intervals='inclusive',
        audio_intervals='half-open',
        sample_rate=48000,
        source_audio='audio/yingxian_master.wav',
        frames=offset,
        duration_s=offset / FPS,
        clips=clips,
    )


def trim(track, source, target):
    import numpy as np

    # Python 3.11 wave cannot read FFmpeg's WAVE_FORMAT_EXTENSIBLE header.
    # Demux without resampling or requantizing. Offsets refer to PCM samples.
    raw_source = subprocess.check_output(
        [
            'ffmpeg',
            '-nostdin',
            '-v',
            'error',
            '-i',
            str(source),
            '-map',
            '0:a:0',
            '-c:a',
            'copy',
            '-f',
            's24le',
            'pipe:1',
        ]
    )
    if len(raw_source) != 3600000 * 6:
        raise ValueError('Invalid 24-bit stereo master length')
    with wave.open(str(target), 'wb') as out:
        out.setnchannels(2)
        out.setsampwidth(3)
        out.setframerate(48000)
        for i, c in enumerate(track['clips']):
            n = c['sample_out'] - c['sample_in']
            raw = raw_source[c['sample_in'] * 6 : c['sample_out'] * 6]
            assert len(raw) == n * 6
            # Preserve every picture boundary. Fade discontinuities inside
            # the last and first 5ms only. Never crossfade away samples.
            buf = np.frombuffer(raw, dtype=np.uint8).reshape(n, 2, 3).astype(np.int32)
            pcm = (buf[:, :, 0] | buf[:, :, 1] << 8 | buf[:, :, 2] << 16) << 8 >> 8
            if not i or track['clips'][i - 1]['sample_out'] != c['sample_in']:
                pcm[:240] = (pcm[:240] * np.linspace(0, 1, 240)[:, None]).round()
            if i == len(track['clips']) - 1 or track['clips'][i + 1]['sample_in'] != c['sample_out']:
                pcm[-240:] = (pcm[-240:] * np.linspace(1, 0, 240)[:, None]).round()
            out.writeframes((pcm[:, :, None] >> [0, 8, 16]).astype('uint8').tobytes())
    with wave.open(str(target), 'rb') as test:
        assert test.getnframes() == 2304000
        for clip in track['clips']:
            test.setpos((clip['output_first'] - 1) * 2000 + 240)
            n = clip['frames'] * 2000 - 480
            start = clip['sample_in'] + 240
            assert test.readframes(n) == raw_source[start * 6 : (start + n) * 6]


def conform():
    from cloud_render.pack_and_verify import inventory, pack

    path = output_root('final', '9x16')
    paths, params = inventory(path, 'final')
    track = json.loads(FILE.read_text())
    if params['aspect'] != '9x16' or track != edl():
        raise ValueError('EDL or orientation mismatch')
    ordered = [p for c in track['clips'] for p in paths[c['first_frame'] - 1 : c['last_frame']]]
    assert len(ordered) == track['frames']
    with tempfile.TemporaryDirectory() as tmp:
        audio = Path(tmp) / '48s.wav'
        trim(track, ROOT / track['source_audio'], audio)
        pack(ordered, safe_output(path / 'yingxian_v2_short48.mp4'), 'final', audio, 48)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    g = p.add_mutually_exclusive_group()
    g.add_argument('--write', action='store_true')
    g.add_argument('--pack', action='store_true')
    a = p.parse_args()
    if a.write:
        FILE.write_text(json.dumps(edl(), indent=2) + '\n')
    if a.pack:
        conform()
    if json.loads(FILE.read_text()) != edl():
        raise ValueError('Stale EDL')
    print('PASS · 48 seconds, 1152 vertical frames')
