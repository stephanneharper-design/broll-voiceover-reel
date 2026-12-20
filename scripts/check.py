#!/usr/bin/env python3
"""QA the last render: a contact sheet at every scene change and a spread of caption moments, plus audio levels.

Usage:  PY check.py <project_dir> [--at 1.2,4.5] [--render renders/x.mp4]

Writes work/check.jpg (frames labelled with their time). Look for: title lines the same width and centred,
captions one word, readable and inside the safe zone, no set-up moments or empty frames at scene changes,
nothing below y 1470. A good master peaks around -1.5 to -4 dB.
"""
import argparse
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('project')
    ap.add_argument('--at', default='')
    ap.add_argument('--render', default='')
    a = ap.parse_args()
    proj = C.expand(a.project)
    last = C.load(os.path.join(proj, 'work', 'last_render.json')) or sys.exit('Run build.py first.')
    render = a.render and (a.render if os.path.isabs(a.render) else os.path.join(proj, a.render)) or last['full']
    times = [t + 0.1 for t in last['scene_starts']]
    caps = last['caption_times']
    if caps:
        step = max(1, len(caps) // 8)
        times += caps[::step][:8]
    times += [float(t) for t in a.at.split(',') if t.strip()]
    times = sorted({round(min(t, last['total'] - 0.05), 2) for t in times})[:32]
    font = os.path.join(C.FONTS, 'Inter-Bold.ttf').replace('\\', '/').replace(':', '\\:')
    work = os.path.join(proj, 'work', 'check')
    os.makedirs(work, exist_ok=True)
    for f in os.listdir(work):
        os.remove(os.path.join(work, f))
    for i, t in enumerate(times):
        C.ffmpeg(['-ss', f'{t:.3f}', '-i', render, '-frames:v', '1', '-vf',
                  f"scale=270:480,drawtext=fontfile='{font}':text='{t:.2f}s':x=6:y=6:fontsize=18:fontcolor=yellow"
                  f":box=1:boxcolor=black@0.6:boxborderw=3", os.path.join(work, f'{i:03d}.png')])
    cols = min(6, len(times))
    rows = -(-len(times) // cols)
    out = os.path.join(proj, 'work', 'check.jpg')
    C.ffmpeg(['-framerate', '1', '-i', os.path.join(work, '%03d.png'), '-vf',
              f'tile={cols}x{rows}:padding=4:color=white', '-frames:v', '1', '-q:v', '3', out])
    print('frames at: ' + ', '.join(f'{t:.2f}' for t in times))
    r = subprocess.run([C.tool('ffmpeg'), '-hide_banner', '-i', render, '-af', 'volumedetect', '-vn', '-f', 'null',
                        '-'], **C.TEXT)
    for line in r.stderr.splitlines():
        if 'max_volume' in line or 'mean_volume' in line:
            print('  ' + line.split(']')[-1].strip())
    print(f'OK {out}')


if __name__ == '__main__':
    main()
