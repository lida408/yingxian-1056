"""Null the measured codec residual on the encode feed only, never on the WAV.
Each correction has a smooth sub-Hz envelope, confined to the quiet end of the
programme, zero at its boundaries. Reject any decode above half a ppm per side.
"""

import json
import subprocess

import numpy as np
from final_cut_v51 import AUD, CACHE, FRAMES, sha, write

AUDIO = ['-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-ac', '2']


def feed(cn):
    return CACHE / ('cn.f32' if cn else 'me.f32')


def args(cn):
    return ['-f', 'f32le', '-ar', '48000', '-ac', '2', '-i', str(feed(cn))]


def pcm(path):
    return np.frombuffer(
        subprocess.check_output(
            ['ffmpeg', '-v', 'error', '-i', str(path), '-map', '0:a:0', '-f', 'f32le', '-']
        ),
        '<f4',
    ).reshape(-1, 2)


def prepare(cn):
    meta = AUD / ('yingxian_final_' + ('cn_' if cn else '') + 'mastering.json')
    report = json.loads(meta.read_text())
    wav = AUD / report['master_wav']
    assert sha(wav) == report['master_sha256']
    y = pcm(wav).astype(float)
    assert len(y) == FRAMES * 2000
    tmp = feed(cn).with_suffix('.m4a')
    deltas = []
    for k in range(15):
        y.astype('<f4').tofile(feed(cn))
        subprocess.run(['ffmpeg', '-y', '-v', 'error', *args(cn), *AUDIO, str(tmp)], check=True)
        x = pcm(tmp)
        dc = x.mean(axis=0, dtype=float)
        print('cn' if cn else 'me', k, dc, flush=True)
        if max(abs(dc)) < 0.49e-6:
            assert np.isfinite(x).all() and abs(x).max() < 1
            report['aac_encode_feed'] = dict(dc=dc.tolist(), compensation=deltas, sha256=sha(feed(cn)))
            write(meta, report)
            return
        span = max(1.05, 3.72 - k * 0.31)
        n = round(span * 48000)
        window = np.sin(np.linspace(0, np.pi, n)) ** 2
        correction = -dc * len(x) / window.sum()
        assert max(abs(correction)) < 0.003
        y[-n:] += window[:, None] * correction
        deltas.append(dict(samples=n, gain=correction.tolist()))
    raise ValueError('AAC residual')


if __name__ == '__main__':
    for cn in [False, True]:
        prepare(cn)
