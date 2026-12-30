"""Wave 2A. Assemble Yunyang clauses at their native lengths on the 48 kHz picture clock."""

from __future__ import annotations

import asyncio
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfiltfilt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from audio import build_soundscape as dsp

SR = 48000
OUT = ROOT / 'audio'
CACHE_DIR = OUT / 'narration_v5_yunyang'
BASE_MASTER = OUT / 'yingxian_v5_master.wav'
OUT_WAV = OUT / 'yingxian_v5_cn_narrated.wav'
OUT_MP3 = OUT / 'yingxian_v5_cn_narrated_preview.mp3'
OUT_ASS_16 = OUT / 'yingxian_v5_cn_16x9.ass'
OUT_ASS_9 = OUT / 'yingxian_v5_cn_9x16.ass'
OUT_JSON = OUT / 'yingxian_v5_cn_mastering.json'
VOICE, PITCH = 'zh-CN-YunyangNeural', '-2Hz'
PAD = round(0.14 * SR)
PRONUNCIATION_MAP = (
    ('1056 年', '一零五六年'),
    ('1.92', '一点九二'),
    ('塔刹', '塔岔'),
    ('恒山落叶松雕成', '恒山落叶松、雕成'),
    ('千年脊梁', '千年脊良'),
    ('《', ''),
    ('》', ''),
)
# Editorial windows, then individual performance in-points, native voice rates and subtitles.
WINDOWS = [
    (0.5, 9.25),
    (10.25, 19.75),
    (21.25, 27.75),
    (28.75, 36.5),
    (37.5, 46.25),
    (47.25, 57.0),
    (58.5, 70.5),
]
SCRIPT = [
    [
        (0.5, '-14%', '木塔怕震吗？'),
        (58 / 24, '-4%', '1056 年，六十七米高的应县木塔拔地而起，比巴黎圣母院早百余年。'),
    ],
    [
        (10.25, '-4%', '在这组模型里，榫口单侧预留 1.92 毫米。'),
        (15.0, '+2%', '五十四种、四百八十朵斗拱，合力为木塔减震。'),
    ],
    [(541 / 24, '+0%', '切开木塔，外五内九。'), (589 / 24, '+2%', '四道暗层斜撑环，锁稳七千吨木塔。')],
    [
        (28.75, '+0%', '五十七件老榆木，逐层咬合。'),
        (748 / 24, '+0%', '受震时不硬扛，靠榫卯细微滑移，卸掉震波。'),
    ],
    [
        (926 / 24, '-8%', '步入大殿，十一米高的辽代彩塑释迦牟尼，静坐微光里。'),
        (43.5, '+1%', '恒山落叶松雕成八角藻井。'),
    ],
    [
        (1139 / 24, '-4%', '从金代《释迦塔》，'),
        (49.0, '-4%', '到明代《天下奇观》、《峻极神工》，'),
        (1253 / 24, '-5%', '历代惊叹悬于檐下，铁链牵稳十一米塔刹。'),
    ],
    [
        (1405 / 24, '-6%', '五层灯，次第亮。'),
        (1540 / 24, '-5%', '风雪里，代代人守着万家灯火。'),
        (1609 / 24, '-4%', '它是雁门塞北，仍在呼吸的千年脊梁。'),
    ],
]


def neural_client():
    """Use edge-tts in the project interpreter, including an existing uv tools cache."""
    try:
        import edge_tts
    except ImportError:
        paths = sorted(
            Path.home().glob(
                '.cache/uv/archive-v*/*/lib/python%d.%d/site-packages/edge_tts' % sys.version_info[:2]
            )
        )
        if not paths:
            raise RuntimeError('A cache miss needs edge-tts in the project interpreter or uv cache')
        sys.path.append(str(paths[-1].parent))
        import edge_tts
    return edge_tts


def synth_clause(cid, text, rate):
    CACHE_DIR.mkdir(exist_ok=True)
    spoken = text
    for old, new in PRONUNCIATION_MAP:
        spoken = spoken.replace(old, new)
    key = hashlib.sha256(f'{VOICE}|{rate}|{PITCH}|{spoken}'.encode()).hexdigest()[:10]
    media = CACHE_DIR / f'{cid}_{key}.mp3'
    if not media.exists() or media.stat().st_size < 1024:
        tts = neural_client()
        tmp = media.with_suffix('.part')
        for attempt in range(3):
            try:
                session = tts.Communicate(spoken, voice=VOICE, rate=rate, pitch=PITCH)
                asyncio.run(session.save(str(tmp)))
                if tmp.stat().st_size < 1024:
                    raise ValueError(f'{cid} incomplete')
                tmp.replace(media)
                break
            except Exception:
                if attempt == 2:
                    raise
                time.sleep(1.5 * (attempt + 1))
    trim = (
        'silenceremove=start_periods=1:start_silence=0.02:start_threshold=-45dB,'
        'areverse,silenceremove=start_periods=1:start_silence=0.05:start_threshold=-58dB,areverse'
    )
    pcm = subprocess.check_output(
        [
            'ffmpeg',
            '-v',
            'error',
            '-i',
            str(media),
            '-af',
            trim,
            '-ar',
            str(SR),
            '-ac',
            '1',
            '-f',
            'f32le',
            'pipe:1',
        ]
    )
    voice = np.frombuffer(pcm, '<f4').astype(float)
    assert len(voice) > 0.3 * SR and np.isfinite(voice).all()
    voice[:384] *= np.linspace(0, 1, 384)
    voice[-1440:] *= np.linspace(1, 0, 1440)
    return voice, spoken, media.name


def process_voice(signal, gain_db):
    # Supply a real tail to the filters. Trim the zero-input response at the
    # native end of each clause, well inside the 50 ms retained room tone.
    padded = np.pad(signal, (0, PAD)).astype('<f4')
    eq = (
        'highpass=f=76,equalizer=f=195:t=q:w=1.2:g=1.0,'
        'equalizer=f=3100:t=q:w=1.4:g=1.6,equalizer=f=6800:t=q:w=2:g=-1.8,'
        'acompressor=threshold=-19dB:ratio=2.6:attack=10:release=122:makeup=1.5'
    )
    raw = subprocess.run(
        [
            'ffmpeg',
            '-v',
            'error',
            '-f',
            'f32le',
            '-ac',
            '1',
            '-ar',
            str(SR),
            '-i',
            'pipe:0',
            '-af',
            eq,
            '-f',
            'f32le',
            'pipe:1',
        ],
        input=padded.tobytes(),
        capture_output=True,
        check=True,
    ).stdout
    v = np.frombuffer(raw, '<f4').astype(float)
    assert len(v) == len(padded)
    v = v[: len(signal)]
    v[-384:] *= np.linspace(1, 0, 384)
    loudness = dsp.measure(x=np.column_stack((v, v)))['i']
    assert np.isfinite(loudness)
    return v * dsp.db(-13.65 + gain_db - loudness)


def record_voice():
    voice = np.zeros(dsp.SAMPLES)
    cues, parts = [], []
    limits = [9.20, 19.25, 27.70, 36.48, 46.20, 56.80, 70.45]
    for i, (group, (first, last)) in enumerate(zip(SCRIPT, WINDOWS, strict=True)):
        name = f'CN{i + 1:02}'
        tempo = 1.0
        assert tempo == 1.0
        clauses = []
        for j, (start_s, rate, text) in enumerate(group):
            sub_id = name + chr(97 + j)
            native, spoken, file = synth_clause(sub_id, text, rate)
            level = {
                'CN01a': -1.2,
                'CN05a': -0.55,
                'CN05b': -0.6,
                'CN07a': -2.15,
                'CN07b': -0.55,
                'CN07c': -0.45,
            }.get(sub_id, 0)
            x = process_voice(native, level)
            a = round(start_s * SR)
            b = a + len(x)
            assert a % dsp.SPF == 0 and len(native) == len(x)
            assert a >= round(first * SR) and b <= round(last * SR), (sub_id, b / SR)
            assert not parts or parts[-1]['end_sample'] <= a
            voice[a:b] = x
            part = dict(
                id=sub_id,
                start_s=a / SR,
                end_s=b / SR,
                start_sample=a,
                end_sample=b,
                native_samples=len(native),
                text=text,
                spoken=spoken,
                rate=rate,
                voice=VOICE,
                pitch=PITCH,
                atempo=tempo,
                file=file,
                source_sha256=dsp.sha(CACHE_DIR / file),
            )
            if clauses:
                clauses[-1]['post_gap_s'] = (a - clauses[-1]['end_sample']) / SR
            clauses.append(part)
            parts.append(part)
            print(sub_id, f'{a / SR:.6f}..{b / SR:.6f}', text, flush=True)
        begin, end = clauses[0]['start_sample'], clauses[-1]['end_sample'] + PAD
        assert end <= round(limits[i] * SR) and end - begin <= round((last - first) * SR), (name, end / SR)
        assert not voice[end - PAD : end].any()
        rec = dict(
            id=name,
            window_s=[first, last],
            max_dur_s=last - first,
            start_s=begin / SR,
            end_s=end / SR,
            dur_s=(end - begin) / SR,
            start_sample=begin,
            end_sample=end,
            voice_end_s=(end - PAD) / SR,
            atempo=tempo,
            tempo=tempo,
            pad_s=PAD / SR,
            clauses=clauses,
        )
        if cues:
            gap = begin - cues[-1]['end_sample']
            assert gap >= round((1, 1.5, 1, 1.02, 1, 1.5)[i - 1] * SR)
            cues[-1]['gap_to_next_s'] = gap / SR
        cues.append(rec)
    assert not voice[dsp.mark(42) : dsp.mark(48)].any()
    assert not voice[dsp.mark(850) - 4800 : dsp.mark(850) + 4800].any()
    assert not voice[dsp.mark(1446) : dsp.mark(1533) + 6000].any()
    assert np.flatnonzero(voice)[-1] < round(70.5 * SR)
    return voice, cues, parts


def duck(base, parts):
    # Complementary, zero-phase bands. Work as deltas so no EQ remains in pauses.
    low = sosfiltfilt(butter(4, 180, fs=SR, btype='lowpass', output='sos'), base, axis=0)
    air = sosfiltfilt(butter(4, 5200, fs=SR, btype='highpass', output='sos'), base, axis=0)
    presence = base - low - air
    key = np.zeros(len(base))
    for j, part in enumerate(parts):
        a, b = part['start_sample'], part['end_sample']
        key[a:b] = 1
        attack = round(0.18 * SR)
        release = round((0.096 if j == 0 else 0.35) * SR)
        # Short clause gaps hold the preceding gain instead of pumping it twice.
        if j and a - parts[j - 1]['end_sample'] < round(0.55 * SR):
            key[parts[j - 1]['end_sample'] : a] = 1
        key[a - attack : a] = np.maximum(
            key[a - attack : a], np.sin(np.linspace(0, np.pi / 2, attack)) ** 2
        )
        key[b : b + release] = np.cos(np.linspace(0, np.pi / 2, release)) ** 2
    return base - key[:, None] * (0.28 * low + 0.62 * presence + 0.36 * air)


def normalize(mix):
    # Reserve true-peak headroom before the two linear passes. Float throughout.
    feed, limiter = dsp.limiter(mix, goal=-15.5, ceiling=-4.26)
    cmd = [
        'ffmpeg',
        '-hide_banner',
        '-nostats',
        '-f',
        'f32le',
        '-ar',
        str(SR),
        '-ac',
        '2',
        '-i',
        'pipe:0',
        '-af',
    ]
    data = feed.astype('<f4').tobytes()

    def run(filt, output):
        p = subprocess.run(cmd + [filt] + output, input=data, capture_output=True, check=True)
        log = p.stderr.decode()
        return json.loads(log[log.rfind('{') : log.rfind('}') + 1]), p.stdout

    f = 'loudnorm=I=-14.0:TP=-2.2:LRA=9.5:linear=true'
    first, _ = run(f + ':print_format=json', ['-f', 'null', '-'])
    second, raw = run(
        f + f':measured_I={first["input_i"]}:measured_TP={first["input_tp"]}'
        f':measured_LRA={first["input_lra"]}:measured_thresh={first["input_thresh"]}'
        f':offset={first["target_offset"]}:print_format=json',
        ['-ar', str(SR), '-f', 'f32le', 'pipe:1'],
    )
    result = np.frombuffer(raw, '<f4').reshape(-1, 2).astype(float)
    assert len(result) == dsp.SAMPLES and second['normalization_type'] == 'linear', second
    result *= dsp.db(-14.10 - float(second['output_i']))
    return result, dict(filter=f, first=first, second=second, limiter=limiter)


def aac_test(path):
    bitstream = subprocess.check_output(
        ['ffmpeg', '-v', 'error', '-i', str(path), '-c:a', 'aac', '-b:a', '192k', '-f', 'adts', 'pipe:1']
    )
    result = dsp.ebur128(media=bitstream)
    raw = subprocess.run(
        ['ffmpeg', '-v', 'error', '-i', 'pipe:0', '-f', 'f32le', 'pipe:1'],
        input=bitstream,
        capture_output=True,
        check=True,
    ).stdout
    decoded = np.frombuffer(raw, '<f4').reshape(-1, 2)
    result['peak_4x_dbtp'] = round(float(20 * np.log10(dsp.peak4(decoded).max())), 4)
    assert max(result['peak_4x_dbtp'], result['true_peak_dbtp']) <= -1.5, result
    return result


def ass_time(sample):
    cs = round(sample * 100 / SR)
    return f'{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}'


def write_ass(path, width, height, parts):
    vertical = height > width
    size, margin = (47, 194) if vertical else (44, 64)
    header = f"""[Script Info]
Title: 应县木塔 · 1056 | V5.0 cn_award
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
ScaledBorderAndShadow: yes
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: NarrSub,PingFang SC,{size},&H00F6F8FB,&H000000FF,&H00120E0A,&H90080604,0,0,0,0,100,100,1,0,1,2.6,1.8,2,64,64,{margin},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    # Contain the two-line mobile caption in the bottom 22%. No V4 callout cards.
    split_after = {
        'CN01b': '拔地而起，',
        'CN02a': '模型里，',
        'CN02b': '斗拱，',
        'CN04b': '硬扛，',
        'CN05a': '高的',
        'CN06c': '檐下，',
    }
    lines = [header.rstrip()]
    for part in parts:
        txt, cid = part['text'], part['id']
        if vertical and cid in split_after:
            cut = split_after[cid]
            txt = txt.replace(cut, cut + r'\N', 1)
        a, b = ass_time(part['start_sample']), ass_time(part['end_sample'])
        lines.append(f'Dialogue: 1,{a},{b},NarrSub,{cid},0,0,0,,{{\\fad(65,85)}}{txt}')
    path.write_text('\n'.join(lines) + '\n', encoding='utf-8')


def main():
    voice, cues, parts = record_voice()
    base = dsp.load24(BASE_MASTER)
    info = json.loads((OUT / 'yingxian_v5_mastering.json').read_text())
    assert dsp.sha(BASE_MASTER) == info['master_sha256']
    mix = duck(base, parts) + voice[:, None]
    output, passes = normalize(mix)
    # Null the reset frame again after crossover filtering. The closing fade is already in the bed.
    output[dsp.mark(888) : dsp.mark(889)] = 0
    output[-1] = 0
    dsp.encode24(OUT_WAV, output)
    metrics = dsp.audit(OUT_WAV)
    print('PCM', metrics, flush=True)
    for m in (metrics, metrics['ebur128']):
        assert abs(m['lufs'] + 14.1) <= 0.25 and m['true_peak_dbtp'] <= -2.2, m
    assert metrics['peak_4x_dbtp'] <= -2.2
    aac = aac_test(OUT_WAV)
    dsp.preview(OUT_WAV, OUT_MP3, '192k')
    write_ass(OUT_ASS_16, 1920, 1080, parts)
    write_ass(OUT_ASS_9, 1080, 1920, parts)
    last = int(np.flatnonzero(voice)[-1])
    report = dict(
        version='5.0',
        voice=VOICE,
        pitch=PITCH,
        atempo=1.0,
        base_master=BASE_MASTER.name,
        base_sha256=info['master_sha256'],
        master_wav=OUT_WAV.name,
        preview_mp3=OUT_MP3.name,
        ass_16x9=OUT_ASS_16.name,
        ass_9x16=OUT_ASS_9.name,
        duration_s=dsp.SAMPLES / SR,
        samples=dsp.SAMPLES,
        sample_rate=SR,
        last_voice_sample=last,
        last_voice_s=last / SR,
        metrics=metrics,
        ebur128=metrics['ebur128'],
        aac_192k=aac,
        normalization=passes,
        ducking=dict(crossovers_hz=[180, 5200], gains=[0.72, 0.38, 0.64], phase='zero'),
        timing='Half-open clause intervals. Cue ends include 6720 samples of silence.',
        cues=cues,
        sub_events=parts,
        gold_callouts=[],
        hashes={p.name: dsp.sha(p) for p in [OUT_WAV, OUT_MP3, OUT_ASS_16, OUT_ASS_9]},
    )
    OUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False) + '\n', encoding='utf8')
    print('PASS cn_award', metrics['ebur128'], 'AAC 192k', aac, 'last voice sample', last)


if __name__ == '__main__':
    main()
