#!/usr/bin/env python3
"""Build the reel from plan.json: b-roll scenes cut into short chunks, fitted title, one-word captions, voiceover.

Usage:  PY build.py <project_dir> [--plan-only] [--draft] [--safe]

  --plan-only  print the scene and chunk table and any warnings, render nothing (seconds)
  --draft      fast, phone-size encode only (to check timing)
  --safe       paint the Instagram unsafe areas red (layout check only, never for delivery)

plan.json (in the project):
{
  "slug": "moving-back-home",
  "title": ["I'M 34", "AND I'M MOVING", "BACK IN WITH", "MY PARENTS"],
  "scenes": [
    {"end": 6.10, "clip": "b1", "in": 2.0, "out": 9.5},
    {"end": 11.8, "clip": "b4", "in": 0.8, "out": 7.0, "x": 0.5, "y": 0.5},
    {"clip": "b7", "in": 3.0, "out": 12.0}
  ]
}
  title   the first spoken words, in capitals, split into lines. Every line is fitted to the same width, so short
          lines come out big and long lines small (aim for big / small / big, last line big). Each word appears
          the moment it is spoken; the title disappears when the first caption starts. [] for no title.
  scenes  in order. Each scene is ONE shot: the window clip in..out (seconds in that clip, set-up moments left
          out) is cut into chunks of at most 0.8 s, sampled evenly across the window. "end" is in voiceover time
          and should sit on a sentence start from sentences.json; leave it off the last scene. x / y (0-1) move
          the crop when a clip is wider or taller than 9:16 (0.5 = centre).
Optional keys: "grade" (an ffmpeg filter, "" for none), "tail" (seconds held after the last word, default 0.4),
"captionY" (default 1010), "captionSize" (default 66), "titleWidth" (default 900).

Writes renders/<slug>-vN.mp4 (1080x1920, 30 fps) and renders/<slug>-vN-phone.mp4 (720p, to send).
"""
import argparse
import hashlib
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

CHUNK = 24                       # frames: no b-roll chunk is longer than 0.8 s
GRADE = 'eq=contrast=1.10:brightness=0.031:saturation=1.32'
CAPTION_FONT = 'Inter-Bold.ttf'


def clean(w):
    return re.sub(r"[^\w']", '', w.lower())


def caption_text(w):
    t = w.lower().strip()
    t = re.sub(r'^[^\w$£€]+|[^\w%]+$', '', t)   # drop surrounding punctuation, keep 50% and $5
    return t.replace('—', '').replace('–', '') or w.lower()


def ts(t):
    cs = int(round(max(0.0, t) * 100))
    return f'{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}'


# ---------- planning ----------

def plan_chunks(plan, clips, sentences, vo_dur, tail):
    total = vo_dur + tail
    scenes, start, warns = [], 0.0, []
    starts = [s['start'] for s in sentences]
    for i, sc in enumerate(plan['scenes']):
        if sc['clip'] not in clips:
            sys.exit(f"Scene {i + 1}: clip {sc['clip']} is not in broll.json")
        end = sc.get('end', total) if i < len(plan['scenes']) - 1 else total
        if end <= start:
            sys.exit(f'Scene {i + 1} ends ({end}) before it starts ({start:.2f}). Ends must increase.')
        f0, f1 = round(start * C.FPS), round(end * C.FPS)
        frames = f1 - f0
        n = max(1, math.ceil(frames / CHUNK))
        sizes = [frames // n + (1 if k < frames % n else 0) for k in range(n)]
        clip = clips[sc['clip']]
        a, b = float(sc.get('in', 0)), float(sc.get('out', clip['duration']))
        b = min(b, clip['duration'] - 0.05)
        win = b - a
        if win <= 0:
            sys.exit(f"Scene {i + 1}: window {a}-{b} is empty for {sc['clip']}")
        chunks = []
        for k, fr in enumerate(sizes):
            d = fr / C.FPS
            src = a if n == 1 else a + k * max(0.0, win - d) / (n - 1)
            chunks.append({'src': round(src, 3), 'frames': fr})
        if win < frames / C.FPS:
            warns.append(f"scene {i + 1}: window {win:.1f}s is shorter than the scene {frames / C.FPS:.1f}s, "
                         'so chunks repeat footage. Widen the window or shorten the scene.')
        if i and starts and min(abs(start - s) for s in starts) > 0.2:
            warns.append(f'scene {i + 1} starts at {start:.2f}s, not on a sentence start.')
        if i < len(plan['scenes']) - 1 and not 3.0 <= frames / C.FPS <= 8.0:
            warns.append(f'scene {i + 1} is {frames / C.FPS:.1f}s (aim for about 4-7s).')
        scenes.append({'i': i + 1, 'clip': sc['clip'], 'start': start, 'end': end, 'in': a, 'out': b,
                       'x': float(sc.get('x', 0.5)), 'y': float(sc.get('y', 0.5)), 'chunks': chunks})
        start = end
    return scenes, total, warns


# ---------- picture ----------

def cut_chunks(scenes, clips, grade, cache):
    os.makedirs(cache, exist_ok=True)
    files = []
    for sc in scenes:
        clip = clips[sc['clip']]
        color = C.vfilter_for(clip, grade)
        vf = ((color + ',') if color else '') + \
            f"scale={C.W}:{C.H}:force_original_aspect_ratio=increase:flags=lanczos," \
            f"crop={C.W}:{C.H}:(iw-{C.W})*{sc['x']}:(ih-{C.H})*{sc['y']},fps={C.FPS},setsar=1,format=yuv420p"
        for ch in sc['chunks']:
            key = hashlib.md5(f"{clip['path']}|{os.path.getmtime(clip['path'])}|{ch['src']}|{ch['frames']}|{vf}"
                              .encode()).hexdigest()[:16]
            out = os.path.join(cache, f'{key}.mp4')
            if not os.path.exists(out):
                C.ffmpeg(['-ss', f"{ch['src']:.3f}", '-i', clip['path'], '-vf', vf, '-frames:v', str(ch['frames']),
                          '-an', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '12', '-pix_fmt', 'yuv420p',
                          '-r', str(C.FPS), out + '.tmp.mp4'])
                got = C.frame_count(out + '.tmp.mp4')
                if got < ch['frames']:   # clip ended early: hold the last frame
                    C.ffmpeg(['-i', out + '.tmp.mp4', '-vf', f"tpad=stop_mode=clone:stop={ch['frames'] - got}",
                              '-frames:v', str(ch['frames']), '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '12',
                              '-pix_fmt', 'yuv420p', out])
                    os.remove(out + '.tmp.mp4')
                else:
                    os.replace(out + '.tmp.mp4', out)
            files.append(out)
    return files


# ---------- title (Pillow images, so every line fits the same width exactly) ----------

def title_images(lines, title_words, font_file, width, work):
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    if not lines:
        return []
    rows, k = [], 0
    for line in lines:
        ws = line.split()
        probe = ImageFont.truetype(font_file, 200)
        l, t, r, b = probe.getbbox(line)
        size = min(560, max(40, 200 * width / max(1, r - l)))
        font = ImageFont.truetype(font_file, round(size))
        l, t, r, b = font.getbbox(line)
        xs, pos = [], 0
        for wi, w in enumerate(ws):
            xs.append(font.getlength(line[:pos]) if pos else 0)
            pos += len(w) + 1
        rows.append({'font': font, 'words': ws, 'xs': xs, 'bbox': (l, t, r, b), 'first': k})
        k += len(ws)
    heights = [r['bbox'][3] - r['bbox'][1] for r in rows]
    gap = max(22, round(0.2 * min(heights)))
    y = C.H // 2 - (sum(heights) + gap * (len(rows) - 1)) // 2
    for r, h in zip(rows, heights):
        r['y'] = y - r['bbox'][1]
        r['x'] = C.W // 2 - (r['bbox'][2] - r['bbox'][0]) // 2 - r['bbox'][0]
        y += h + gap
    paths = []
    for n in range(1, k + 1):                       # state n: the first n words are visible
        txt = Image.new('RGBA', (C.W, C.H), (0, 0, 0, 0))
        d = ImageDraw.Draw(txt)
        for r in rows:
            for j, w in enumerate(r['words']):
                if r['first'] + j < n:
                    d.text((r['x'] + r['xs'][j], r['y']), w, font=r['font'], fill=(255, 255, 255, 255))
        shadow = Image.new('RGBA', (C.W, C.H), (0, 0, 0, 0))
        shadow.putalpha(txt.getchannel('A').point(lambda v: v * 0.45))
        shadow = shadow.filter(ImageFilter.GaussianBlur(10))
        out = Image.alpha_composite(Image.new('RGBA', (C.W, C.H), (0, 0, 0, 0)), shadow)
        out.alpha_composite(txt)
        p = os.path.join(work, f'title_{n:02d}.png')
        out.save(p)
        paths.append(p)
    return paths


# ---------- captions (ASS, rendered by libass) ----------

def caption_events(words, first, total, tail):
    ev = []
    mn = 10 / C.FPS
    prev_end = 0.0
    for i in range(first, len(words)):
        w = words[i]
        s = max(w['s'], prev_end)
        nxt = words[i + 1]['s'] if i + 1 < len(words) else None
        if nxt is None:
            e = total
        elif nxt - w['e'] < 0.6:
            e = nxt
        else:
            e = w['e'] + 0.25
        if e - s < mn and s - w['s'] < 0.15:     # small words ("and", "a") still get ~10 frames
            e = s + mn
        e = min(e, total)
        if e > s:
            ev.append((s, e, caption_text(w['w'])))
            prev_end = e
    return ev


def write_ass(events, path, y, size, font_family):
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {C.W}
PlayResY: {C.H}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,{font_family},{size},&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1
Style: Shd,{font_family},{size},&H50000000,&H50000000,&H50000000,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = []
    for s, e, t in events:
        t = t.replace('{', '(').replace('}', ')')
        lines.append(f'Dialogue: 0,{ts(s)},{ts(e)},Shd,,0,0,0,,{{\\pos(540,{y + 3})\\bord3\\blur9}}{t}')
        lines.append(f'Dialogue: 1,{ts(s)},{ts(e)},Cap,,0,0,0,,{{\\pos(540,{y})}}{t}')
    with open(path, 'w', encoding='utf-8') as f:
        f.write(head + '\n'.join(lines) + '\n')


def safe_guide():
    s, red = C.SAFE, 'red@0.28'
    return (f",drawbox=x=0:y=0:w={C.W}:h={s['top']}:color={red}:t=fill"
            f",drawbox=x=0:y={s['bottom_y']}:w={C.W}:h={C.H - s['bottom_y']}:color={red}:t=fill"
            f",drawbox=x={C.W - s['right_col']}:y={s['right_col_from_y']}:w={s['right_col']}"
            f":h={s['bottom_y'] - s['right_col_from_y']}:color={red}:t=fill")


def next_version(renders, slug):
    n = 1
    while os.path.exists(os.path.join(renders, f'{slug}-v{n}.mp4')) or \
            os.path.exists(os.path.join(renders, f'{slug}-v{n}-phone.mp4')):
        n += 1
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('project')
    ap.add_argument('--plan-only', action='store_true')
    ap.add_argument('--draft', action='store_true')
    ap.add_argument('--safe', action='store_true')
    a = ap.parse_args()
    proj = C.expand(a.project)
    work = os.path.join(proj, 'work')
    plan = C.load(os.path.join(proj, 'plan.json')) or sys.exit('plan.json missing (see the usage at the top).')
    clips = C.load(os.path.join(proj, 'broll.json')) or sys.exit('broll.json missing: run broll.py first.')
    words = C.load(os.path.join(proj, 'words.json')) or sys.exit('words.json missing: run voiceover.py first.')
    sentences = C.load(os.path.join(proj, 'sentences.json'), [])
    vo = os.path.join(work, 'vo.wav')
    vo_dur = C.probe_audio(vo)
    tail = float(plan.get('tail', 0.4))
    slug = re.sub(r'[^a-z0-9-]+', '-', plan.get('slug', os.path.basename(proj)).lower()).strip('-') or 'reel'

    scenes, total, warns = plan_chunks(plan, clips, sentences, vo_dur, tail)
    print(f'REEL {total:.2f}s, {len(scenes)} scenes, {sum(len(s["chunks"]) for s in scenes)} chunks')
    for s in scenes:
        lens = sorted({c['frames'] for c in s['chunks']})
        print(f"  {s['i']:>2}  {s['start']:6.2f}-{s['end']:6.2f}  {s['clip']:<4} window {s['in']:.1f}-{s['out']:.1f}s"
              f"  {len(s['chunks'])} chunks of {'/'.join(map(str, lens))} frames")

    title = plan.get('title', [])
    title_words = ' '.join(title).split()
    k = len(title_words)
    if k > len(words):
        sys.exit('The title has more words than the voiceover.')
    spoken = [clean(w['w']) for w in words[:k]]
    if [clean(w) for w in title_words] != spoken:
        warns.append('title words differ from the first spoken words: ' + ' '.join(w['w'] for w in words[:k]))
    for w in warns:
        print('WARNING ' + w)
    if a.plan_only:
        return

    env = C.load(os.path.join(C.SK, '.env.json'), {})
    title_font = os.path.join(C.FONTS, env.get('title_font', 'YoungSerif-Regular.ttf'))
    if not os.path.exists(title_font):
        title_font = os.path.join(C.FONTS, 'YoungSerif-Regular.ttf')

    # picture
    files = cut_chunks(scenes, clips, plan.get('grade', GRADE), os.path.join(work, 'chunks'))
    lst = os.path.join(work, 'chunks.txt')
    with open(lst, 'w', encoding='utf-8') as f:
        f.writelines(f"file '{p.replace(chr(92), '/')}'\n" for p in files)
    broll = os.path.join(work, 'broll.mp4')
    C.ffmpeg(['-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', broll])

    # title states and captions
    for old in [f for f in os.listdir(work) if f.startswith('title_') and f.endswith('.png')]:
        os.remove(os.path.join(work, old))
    pngs = title_images(title, title_words, title_font, int(plan.get('titleWidth', 900)), work)
    first_cap = words[k]['s'] if k < len(words) else total
    from PIL import ImageFont
    cap_family = ImageFont.truetype(os.path.join(C.FONTS, CAPTION_FONT), 10).getname()[0]
    ass = os.path.join(work, 'captions.ass')
    events = caption_events(words, k, total, tail)
    write_ass(events, ass, int(plan.get('captionY', 1010)), int(plan.get('captionSize', 66)), cap_family)

    # one pass: b-roll + title states + captions + voiceover
    inputs = ['-i', broll, '-i', vo]
    fc, last = [], '[0:v]'
    for n, p in enumerate(pngs):
        s = words[n]['s']
        e = words[n + 1]['s'] if n + 1 < k else first_cap
        inputs += ['-loop', '1', '-t', f'{total:.3f}', '-i', p]
        fc.append(f"{last}[{n + 2}:v]overlay=0:0:enable='between(t,{s:.3f},{e - 0.001:.3f})'[t{n}]")
        last = f'[t{n}]'
    ass_arg = ass.replace('\\', '/').replace(':', '\\:')
    fonts_arg = C.FONTS.replace('\\', '/').replace(':', '\\:')
    fc.append(f"{last}ass='{ass_arg}':fontsdir='{fonts_arg}'{safe_guide() if a.safe else ''},format=yuv420p[v]")
    fc.append(f'[1:a]apad=whole_dur={total:.3f},aresample=48000[a]')
    renders = os.path.join(proj, 'renders')
    os.makedirs(renders, exist_ok=True)
    v = next_version(renders, slug)
    tag = '-safe' if a.safe else ''
    full = os.path.join(renders, f'{slug}-v{v}{tag}.mp4')
    phone = os.path.join(renders, f'{slug}-v{v}{tag}-phone.mp4')
    script = os.path.join(work, 'final_filter.txt')
    with open(script, 'w', encoding='utf-8') as f:
        f.write(';'.join(fc))
    common = ['-filter_complex_script', script, '-map', '[v]', '-map', '[a]', '-t', f'{total:.3f}', '-r', str(C.FPS)]
    if a.draft:
        C.ffmpeg([*inputs, *common, '-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '26', '-s', '720x1280',
                  '-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart', phone])
        print(f'OK draft {phone}')
        return
    C.ffmpeg([*inputs, *common, '-c:v', 'libx264', '-preset', 'medium', '-crf', '16', '-pix_fmt', 'yuv420p',
              '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', full])
    C.ffmpeg(['-i', full, '-vf', 'scale=720:1280:flags=lanczos', '-c:v', 'libx264', '-preset', 'medium', '-crf', '23',
              '-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart', phone])
    C.save(os.path.join(work, 'last_render.json'), {
        'full': full, 'phone': phone, 'total': total,
        'scene_starts': [s['start'] for s in scenes],
        'caption_times': [round((s + e) / 2, 2) for s, e, _ in events]})
    print(f'OK {full}\nOK {phone}  ({os.path.getsize(phone) / 1e6:.1f} MB)')


if __name__ == '__main__':
    main()
