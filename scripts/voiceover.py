#!/usr/bin/env python3
"""Tighten a voiceover and time every word: transcribe, remove ALL pauses, drop false starts, align the words.

Usage:  PY voiceover.py <project_dir> <voiceover file> [--prompt "names, brand words"] [--drop 3.20-5.10,9.0-9.6]
                        [--model small.en]

Run it once without --drop, read the printed transcript (original times) and spot false starts and repeated
takes. Then run it again with --drop covering the earlier attempt of each repeated line (keep the later take).

How the pauses come out: every word span from Whisper (padded slightly) is intersected with the loud parts of
the file (ffmpeg silencedetect), so a word Whisper stretched over a pause is trimmed back to the real sound.
Pieces are joined with 6 ms fades so there are no clicks.

How the words are timed: each phrase of the tightened voiceover is re-transcribed on its own (never trust
whole-file word times near pauses). When the re-run hears the same number of words, its times are used;
otherwise the times are mapped across from the first pass.

Writes, in <project>:
  work/vo.wav          the tightened voiceover (48 kHz, about -14 LUFS)
  words.json           [{"w": "word", "s": start, "e": end}] in tightened time. Fix a misheard word by editing
                       "w" here (never the times), then build again.
  sentences.json       sentence start/end times in tightened time: scene changes go on these
  transcript.txt       both transcripts and what was cut
"""
import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

PAD_IN, PAD_OUT = 0.04, 0.07     # breathing room kept around each word
JOIN = 0.10                     # word spans closer than this are one piece
FADE = 0.006                    # 6 ms fade at every join
MIN_PIECE = 0.06


def merge(spans, gap=0.0):
    out = []
    for s, e in sorted(spans):
        if out and s <= out[-1][1] + gap:
            out[-1][1] = max(out[-1][1], e)
        else:
            out.append([s, e])
    return out


def intersect(a, b):
    out, i, j = [], 0, 0
    while i < len(a) and j < len(b):
        s, e = max(a[i][0], b[j][0]), min(a[i][1], b[j][1])
        if e > s:
            out.append([s, e])
        if a[i][1] < b[j][1]:
            i += 1
        else:
            j += 1
    return out


def parse_drop(txt):
    out = []
    for part in (txt or '').split(','):
        if part.strip():
            s, e = part.split('-')
            out.append([float(s), float(e)])
    return out


def clean(w):
    return re.sub(r"[^\w']", '', w.lower())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('project')
    ap.add_argument('voiceover')
    ap.add_argument('--prompt', default='')
    ap.add_argument('--drop', default='')
    ap.add_argument('--model', default='small.en')
    ap.add_argument('--noise', default='-38dB', help='silence threshold; raise toward -32dB in a noisy room')
    a = ap.parse_args()
    proj = C.expand(a.project)
    work = os.path.join(proj, 'work')
    os.makedirs(work, exist_ok=True)
    src = C.expand(a.voiceover)
    if not os.path.exists(src):
        sys.exit(f'Voiceover not found: {src}')

    # 1. ASCII-named mono WAV copy (accents and emoji in names break some tools). The original is never touched.
    raw = os.path.join(work, 'vo_raw.wav')
    C.ffmpeg(['-i', src, '-vn', '-ac', '1', '-ar', '48000', '-c:a', 'pcm_s16le', raw])
    dur = C.probe_audio(raw)

    # 2. First pass transcript (cached so the --drop re-run is quick)
    model = None
    cache = os.path.join(work, 'raw_words.json')
    meta = C.load(cache, {})
    if meta.get('src') == src and meta.get('mtime') == os.path.getmtime(src) and meta.get('prompt') == a.prompt:
        words, lines = meta['words'], meta['lines']
    else:
        model = C.whisper(a.model)
        words, lines = C.transcribe(model, raw, prompt=a.prompt or None)
        C.save(cache, {'src': src, 'mtime': os.path.getmtime(src), 'prompt': a.prompt, 'words': words,
                       'lines': lines})
    if not words:
        sys.exit('No speech found in the voiceover.')

    drop = parse_drop(a.drop)
    kept_words = [w for w in words if not any(s <= (w['s'] + w['e']) / 2 < e for s, e in drop)]

    # 3. Keep = padded word spans  ∩  loud parts of the file
    spans = merge([[max(0, w['s'] - PAD_IN), min(dur, w['e'] + PAD_OUT)] for w in kept_words], JOIN)
    quiet = C.silences(raw, noise=a.noise, d=0.08)
    loud, t = [], 0.0
    for s, e in quiet:
        if s > t:
            loud.append([t, s])
        t = max(t, e)
    if t < dur:
        loud.append([t, dur])
    loud = [[max(0, s - PAD_IN), min(dur, e + PAD_OUT)] for s, e in loud]
    keep = [p for p in intersect(spans, merge(loud)) if p[1] - p[0] >= MIN_PIECE]
    for s, e in drop:  # a dropped range never comes back through padding
        keep = [q for p in keep for q in ([[p[0], min(p[1], s)]] if p[0] < s else []) +
                ([[max(p[0], e), p[1]]] if p[1] > e else []) if q[1] - q[0] >= MIN_PIECE]
    if not keep:
        sys.exit('Nothing left to keep: check --drop and --noise.')

    # 4. Render the tightened voiceover
    parts, labels = [], []
    for i, (s, e) in enumerate(keep):
        d = e - s
        parts.append(f"[0:a]atrim={s:.4f}:{e:.4f},asetpts=PTS-STARTPTS,"
                     f"afade=t=in:d={FADE},afade=t=out:st={max(0, d - FADE):.4f}:d={FADE}[p{i}]")
        labels.append(f'[p{i}]')
    graph = ';'.join(parts) + ';' + ''.join(labels) + f'concat=n={len(keep)}:v=0:a=1,' \
        'loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[out]'
    script = os.path.join(work, 'vo_filter.txt')
    with open(script, 'w', encoding='utf-8') as f:
        f.write(graph)
    vo = os.path.join(work, 'vo.wav')
    C.ffmpeg(['-i', raw, '-filter_complex_script', script, '-map', '[out]', '-ac', '1', '-c:a', 'pcm_s16le', vo])

    # 5. Map original times into tightened time
    offs, acc = [], 0.0
    for s, e in keep:
        offs.append((s, e, acc))
        acc += e - s

    def remap(t):
        for s, e, o in offs:
            if t < s:
                return o
            if t <= e:
                return o + (t - s)
        return acc

    def piece_end(t):
        """End (tightened time) of the piece a word starting at t belongs to: words never run across a join."""
        for s, e, o in offs:
            if t <= e:
                return o + (e - s)
        return acc

    mapped = []
    for w in kept_words:
        s = remap(w['s'])
        e = min(remap(w['e']), piece_end(w['s']))
        mapped.append({'w': w['w'], 's': round(s, 3), 'e': round(max(e, s + 0.05), 3)})

    # 6. Per-phrase re-alignment on the tightened audio (phrases = Whisper's sentence segments)
    phrases, cur = [], []
    ends = {round(remap(l['e']), 2) for l in lines}
    for w in mapped:
        cur.append(w)
        if re.search(r'[.!?]$', w['w']) or round(w['e'], 2) in ends:
            phrases.append(cur)
            cur = []
    if cur:
        phrases.append(cur)
    if model is None:
        model = C.whisper(a.model)
    realigned = 0
    for ph in phrases:
        s0, e0 = max(0, ph[0]['s'] - 0.15), min(acc, ph[-1]['e'] + 0.15)
        got, _ = C.transcribe(model, vo, prompt=(a.prompt + ' ' + ' '.join(w['w'] for w in ph)).strip(),
                              start=s0, end=e0)
        got = [g for g in got if s0 - 0.05 <= g['s'] <= e0 + 0.05]
        if len(got) == len(ph) and sum(clean(g['w']) == clean(w['w']) for g, w in zip(got, ph)) >= 0.7 * len(ph):
            for g, w in zip(got, ph):
                w['s'], w['e'] = round(max(g['s'], 0), 3), round(max(g['e'], g['s'] + 0.05), 3)
            realigned += 1
    for i in range(1, len(mapped)):  # keep order strictly increasing
        if mapped[i]['s'] < mapped[i - 1]['s'] + 0.03:
            mapped[i]['s'] = round(mapped[i - 1]['s'] + 0.03, 3)
        mapped[i]['e'] = max(mapped[i]['e'], round(mapped[i]['s'] + 0.05, 3))
    for i in range(len(mapped) - 1):  # a word ends before the next one starts
        mapped[i]['e'] = round(max(mapped[i]['s'] + 0.03, min(mapped[i]['e'], mapped[i + 1]['s'])), 3)

    sentences, st = [], 0
    for i, w in enumerate(mapped):
        if re.search(r'[.!?]$', w['w']) or i == len(mapped) - 1:
            sentences.append({'start': mapped[st]['s'], 'end': w['e'],
                              'text': ' '.join(x['w'] for x in mapped[st:i + 1])})
            st = i + 1

    C.save(os.path.join(proj, 'words.json'), mapped)
    C.save(os.path.join(proj, 'sentences.json'), sentences)
    vo_dur = C.probe_audio(vo)
    removed = dur - acc
    report = [f'VOICEOVER {os.path.basename(src)}: {dur:.2f}s -> {vo_dur:.2f}s '
              f'({removed:.2f}s removed in {max(0, len(keep) - 1)} joins)', '']
    report.append('ORIGINAL (times in the original file, use these for --drop):')
    for l in lines:
        report.append(f"  {l['s']:6.2f}-{l['e']:6.2f}  {l['text']}")
    if drop:
        report.append('DROPPED: ' + ', '.join(f'{s:.2f}-{e:.2f}' for s, e in drop))
        report.append('  ' + ' '.join(w['w'] for w in words if w not in kept_words))
    report += ['', 'TIGHTENED SENTENCES (scene changes go on these starts):']
    for i, s in enumerate(sentences):
        report.append(f"  S{i + 1:<3} {s['start']:6.2f}-{s['end']:6.2f}  {s['text']}")
    report.append(f'\n{len(mapped)} words, {realigned}/{len(phrases)} phrases re-aligned on their own')
    txt = '\n'.join(report)
    with open(os.path.join(proj, 'transcript.txt'), 'w', encoding='utf-8') as f:
        f.write(txt + '\n')
    print(txt)
    print('OK words.json, sentences.json, work/vo.wav')


if __name__ == '__main__':
    main()
